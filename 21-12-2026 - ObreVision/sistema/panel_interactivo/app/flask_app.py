"""Optional Flask integration; install Flask to run this adapter.

Both adapters use the same Repository; no UI or database schema changes are needed.
"""
from .repository import Repository,QUIZ_EN,BASE
from .exit_control import verify_pin,new_exit_event
import base64,binascii
from .image_cache import image_response
from . import microfono,stt,tts,catalogo_local,rutas_recursos as rr

def create_app():
    from flask import Flask, jsonify, send_file, abort, request
    app=Flask(__name__,static_folder=str(BASE/'static'),static_url_path='')
    app.exit_event=new_exit_event()
    @app.get('/assets/<path:relative>')
    def asset(relative):
        try:return send_file(rr.asset_path(relative),max_age=0)
        except (OSError,ValueError):return abort(404)
    def repo():return catalogo_local.repositorio(Repository)

    @app.post('/api/exit')
    def close_app():
        origin=request.headers.get('Origin','')
        if origin and origin!=request.host_url.rstrip('/'):
            return jsonify(error='forbidden_origin'),403
        if request.headers.get('X-ObreVision-Exit')!='1':
            return jsonify(error='forbidden_request'),403
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or not verify_pin(data.get('pin')):
            return jsonify(error='incorrect_pin'),403
        app.exit_event.set()
        return jsonify(ok=True,exiting=True)
    @app.get('/api/stt/status')
    def stt_status():return jsonify(stt.status())
    @app.post('/api/stt')
    def speech_to_text():
        # Same contract as server.py: base64 PCM 16-bit mono 16 kHz, processed in memory only.
        origin=request.headers.get('Origin','')
        if origin and origin!=request.host_url.rstrip('/'):
            return jsonify(error='forbidden_origin'),403
        if request.headers.get('X-ObreVision-Voice')!='1':
            return jsonify(error='forbidden_request'),403
        max_audio=stt.MAX_SECONDS*stt.SAMPLE_RATE*2
        if (request.content_length or 0)>max_audio*4//3+64*1024:
            return jsonify(error='invalid_length'),400
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or data.get('rate')!=stt.SAMPLE_RATE or not isinstance(data.get('audio'),str):
            return jsonify(error='invalid_request'),400
        try:pcm=base64.b64decode(data['audio'],validate=True)
        except (binascii.Error,ValueError):return jsonify(error='invalid_audio'),400
        if not pcm or len(pcm)>max_audio or len(pcm)%2:return jsonify(error='invalid_audio'),400
        try:text=stt.recognize(pcm,stt.clean_grammar(data.get('grammar')))
        except stt.SttUnavailable as exc:return jsonify(error='stt_unavailable',reason=exc.reason),503
        return jsonify(text=text)
    def voice_request(max_len):
        origin=request.headers.get('Origin','')
        if origin and origin!=request.host_url.rstrip('/'):return None,(jsonify(error='forbidden_origin'),403)
        if request.headers.get('X-ObreVision-Voice')!='1':return None,(jsonify(error='forbidden_request'),403)
        if (request.content_length or 0)>max_len:return None,(jsonify(error='invalid_length'),400)
        data=request.get_json(silent=True)
        return (data if isinstance(data,dict) else {}),None
    @app.get('/api/tts/status')
    def tts_status():return jsonify(tts.status())
    @app.post('/api/tts')
    def text_to_speech():
        from io import BytesIO
        data,err=voice_request(4096)
        if err:return err
        text=tts.clean_text(data.get('text'))
        if not text:return jsonify(error='invalid_text'),400
        try:wav=tts.synthesize(text,data.get('rate',1.0))
        except tts.TtsUnavailable as exc:return jsonify(error='tts_unavailable',reason=exc.reason),503
        return send_file(BytesIO(wav),mimetype='audio/wav',max_age=0)
    @app.get('/api/listen/status')
    def listen_status():return jsonify(microfono.status())
    @app.post('/api/listen')
    def listen():
        data,err=voice_request(64*1024)
        if err:return err
        try:return jsonify(microfono.listen(data.get('grammar')))
        except microfono.MicBusy:return jsonify(error='busy'),409
        except (microfono.MicUnavailable,stt.SttUnavailable) as exc:return jsonify(error='listen_unavailable',reason=exc.reason),503
    @app.post('/api/listen/stop')
    def listen_stop():
        data,err=voice_request(256)
        if err:return err
        return jsonify(ok=microfono.stop(bool(data.get('cancel'))))
    @app.get('/')
    def home():return app.send_static_file('index.html')
    @app.get('/api/health')
    def health():
        r=repo();return jsonify(ok=True,driver=r.driver,offline=isinstance(r,catalogo_local.RepositorioLocal))
    @app.get('/api/games')
    def games():return jsonify(items=repo().game_rows())
    @app.get('/api/game-content/<code>/<kind>')
    def game_content(code,kind):
        d=repo().game_content(code,kind)
        return jsonify(d) if d is not None else ('',404)
    @app.post('/api/event')
    def event():
        origin=request.headers.get('Origin','')
        if origin and origin!=request.host_url.rstrip('/'):return jsonify(error='forbidden_origin'),403
        if request.headers.get('X-ObreVision-Event')!='1':return jsonify(error='forbidden_request'),403
        if (request.content_length or 0)>1024:return jsonify(error='invalid_length'),400
        data=request.get_json(silent=True)
        if not isinstance(data,dict):return jsonify(error='invalid_request'),400
        try:repo().store_event(data)
        except ValueError:return jsonify(error='invalid_event'),400
        return jsonify(ok=True)
    @app.get('/api/catalog')
    def catalog():
        r=repo();data=r.catalog();data.update(catalogo_local.info(r))
        if not isinstance(r,catalogo_local.RepositorioLocal):catalogo_local.programar_exportacion(r)
        return jsonify(data)
    @app.get('/api/recent')
    def recent():
        response=jsonify(repo().recent_feed())
        response.headers['Cache-Control']='no-store'
        return response
    @app.get('/api/quiz')
    def quiz():return jsonify(items=repo().quiz(),translationsEn=QUIZ_EN)
    @app.get('/api/species/<int:ident>')
    def species(ident):
        bird=repo().detail(ident)
        return jsonify(bird) if bird else ('',404)
    @app.get('/api/sightings/<int:ident>/image')
    def sighting_image(ident):
        from io import BytesIO
        row=repo().sighting_image(ident)
        if not row:abort(404)
        response=send_file(BytesIO(row['bytes']),mimetype=row['mime'],max_age=0)
        response.headers['Cache-Control']='no-store'
        return response
    @app.get('/api/images/<int:ident>')
    @app.get('/api/resources/<int:ident>')
    def image(ident):
        from io import BytesIO
        repository=repo()
        row=repository.resource_blob(ident) if request.path.startswith('/api/resources/') else repository.image_blob(ident)
        if not row:abort(404)
        result=image_response(bytes(row['imagen_blob']),row['tipo_mime'] or 'image/jpeg',thumbnail=request.path.startswith('/api/images/') and request.args.get('thumb')=='1',expected_hash=request.args.get('h'))
        if result is None:return jsonify(error='resource_version_changed'),409
        data,mime,verified=result
        response=send_file(BytesIO(data),mimetype=mime,max_age=3600 if verified else 0)
        response.headers['Cache-Control']='private, max-age=3600' if verified else 'no-store'
        return response
    return app

if __name__=='__main__':create_app().run(host='127.0.0.1',port=8765,debug=False)
