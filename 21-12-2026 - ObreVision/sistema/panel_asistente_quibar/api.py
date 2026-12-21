"""Servidor local de ObreVision Voice: interfaz única + API del asistente (contrato §3).

Rutas:
  GET  /                              interfaz del refugio
  GET  /api/asistente/estado          modelos, datos, audio, sesión
  POST /api/asistente/sesion          {voz, accesible}  -> {sesion, saludo, audio}
  POST /api/asistente/turno           {sesion}          -> 202; el resultado llega por eventos
  POST /api/asistente/texto           {sesion, texto}   -> respuesta completa
  POST /api/asistente/detener | repetir | fin_audio | cerrar | borrar | reporte
  GET  /api/asistente/recorrido?sesion=
  GET  /api/asistente/eventos         SSE: estado, transcrito, resolucion, fragmento, cancelado, error, latido
  POST /api/asistente/voz             WAV con la voz de Quibar para el panel · GET/POST /api/asistente/preferencias  velocidad
  GET  /api/tts/<id>                  WAV de un fragmento   ·  GET /api/tts/frase?texto=  frases de la interfaz
  GET  /media/<ruta>                  imágenes del catálogo ·  GET /api/evaluacion  resultados de la prueba
Solo escucha en 127.0.0.1.
"""
from __future__ import annotations

import json
import logging
import queue
import threading
import time
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_from_directory

from config import BASE, CFG, contenido_dir
import orquestador as orq_mod
from audio import captura, token as tok
from generacion import llm
from stt import motor as stt
from tts import motor as tts

log = logging.getLogger('obv.api')
ESTATICO = BASE / 'interfaz'
app = Flask(__name__, static_folder=None)
app.config['JSON_AS_ASCII'] = False
_subs: list[queue.Queue] = []
_subs_lock = threading.Lock()
_orq: orq_mod.Orquestador | None = None
_receptor = None
_refrescar_fichas = None
_actualizar_lock = threading.Lock()


def emitir(evento: str, datos: dict) -> None:
    msg = f'event: {evento}\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n'
    with _subs_lock:
        for q in list(_subs):
            try:
                q.put_nowait(msg)
            except queue.Full:
                _subs.remove(q)


def configurar(orq, receptor=None, refrescar_fichas=None):
    global _orq, _receptor, _refrescar_fichas
    _orq, _receptor, _refrescar_fichas = orq, receptor, refrescar_fichas
    orq_mod.conectar_emisor(emitir)


def _json():
    return request.get_json(silent=True) or {}


def _error(codigo, http=400, detalle=''):
    return jsonify({'ok': False, 'codigo': codigo, 'detalle': detalle}), http


@app.after_request
def cabeceras(r):
    r.headers['X-Content-Type-Options'] = 'nosniff'
    r.headers['Cache-Control'] = r.headers.get('Cache-Control', 'no-store')
    return r


# ------------------------------------------------------------------- interfaz
@app.get('/')
def inicio():
    return send_from_directory(ESTATICO, 'index.html')


@app.get('/favicon.ico')
def favicon():
    return send_from_directory(ESTATICO / 'img', 'logo_obrevision.png')


@app.get('/estatico/<path:ruta>')
def estatico(ruta):
    r = send_from_directory(ESTATICO, ruta)
    r.headers['Cache-Control'] = 'max-age=3600'
    return r


@app.get('/media/<path:ruta>')
def media(ruta):
    base = contenido_dir().resolve()
    destino = (base / ruta).resolve()
    if base not in destino.parents or destino.suffix.lower() not in ('.webp', '.png', '.jpg', '.jpeg', '.gif'):
        abort(404)
    r = send_from_directory(base, ruta)
    r.headers['Cache-Control'] = 'max-age=86400'
    return r


# ------------------------------------------------------------------- estado
@app.get('/api/asistente/estado')
def estado():
    f = _orq.cerebro.fichas
    return jsonify({
        'ok': True, **_orq.info(),
        'modelos': {'stt': stt.estado(), 'tts': tts.estado(), 'llm': llm.estado()},
        'datos': {'origen': f.origen, 'especies': len(f.especies), 'con_ficha': sum(f.tiene_ficha(i) for i in f.especies),
                  'pasajes': len(_orq.cerebro.conocimiento.pasajes),
                  'documentos': _orq.cerebro.conocimiento.documentos,
                  'receptor': _receptor.estado if _receptor else None},
        'audio': {'captura': captura.estado(), 'token': tok.estado()},
        'config': {'url_volver': CFG['url_volver'], 'inactividad_s': CFG['inactividad_s']},
        'especies': [{'id': i, 'nombre': e['nombre_comun'], 'imagen_url': f'/media/{f.imagen(i)}' if f.imagen(i) else ''}
                     for i, e in sorted(f.especies.items())],
    })


# ------------------------------------------------------------------- actualizar ahora
@app.post('/api/asistente/actualizar')
def actualizar_ahora():
    """Botón «Actualizar el sistema» del panel: trae YA desde MySQL las fichas y la información
    de Quibar (sin esperar el ciclo de 60 s ni reiniciar). Solo lectura; nunca escribe en la base."""
    if not _actualizar_lock.acquire(timeout=25):
        return _error('ocupado', 409, 'ya se está actualizando')
    t0 = time.monotonic()
    try:
        info = {'ok': True, 'fichas': None, 'documentos': None, 'cambio': False, 'mysql': False, 'error': ''}
        if _refrescar_fichas is not None:
            try:
                info['fichas'] = _refrescar_fichas(forzar=True)
            except Exception as exc:  # noqa: BLE001
                info['error'] = type(exc).__name__
        if _receptor is not None:
            try:
                info['cambio'] = bool(_receptor.ciclo())
                info['mysql'] = bool(_receptor.estado.get('conectado'))
                info['documentos'] = _receptor.estado.get('documentos')
                if info['cambio']:
                    log.info('Información del asistente actualizada a pedido del panel (%s documentos).', info['documentos'])
            except Exception as exc:  # noqa: BLE001
                _receptor.estado.update(conectado=False, error=type(exc).__name__)
                info['error'] = info['error'] or type(exc).__name__
        info['pasajes'] = len(_orq.cerebro.conocimiento.pasajes) if _orq else None
        info['ms'] = int((time.monotonic() - t0) * 1000)
        return jsonify(info)
    finally:
        _actualizar_lock.release()


@app.get('/api/evaluacion')
def evaluacion():
    p = BASE / 'evaluacion' / 'resultados.json'
    if not p.is_file():
        return jsonify({'ok': False, 'codigo': 'sin_resultados'})
    return Response(p.read_text(encoding='utf-8'), mimetype='application/json')


# ------------------------------------------------------------------- sesión y turnos
@app.post('/api/asistente/sesion')
def sesion():
    d = _json()
    return jsonify({'ok': True, **_orq.iniciar_sesion(voz=bool(d.get('voz', True)), accesible=bool(d.get('accesible')), hablar=bool(d.get('hablar', True)))})


def _con_sesion(fn):
    sid = _json().get('sesion') or request.args.get('sesion', '')
    try:
        return fn(sid)
    except LookupError as exc:
        return _error('sesion', 404, str(exc))
    except PermissionError as exc:
        return _error('sin_permiso_voz', 403, str(exc))
    except RuntimeError as exc:
        return _error('ocupado', 409, str(exc))
    except ValueError as exc:
        return _error('entrada', 400, str(exc))


@app.post('/api/asistente/turno')
def turno():
    return _con_sesion(lambda sid: (_orq.turno_voz(sid), (jsonify({'ok': True}), 202))[1])


@app.post('/api/asistente/texto')
def texto():
    return _con_sesion(lambda sid: jsonify({'ok': True, 'respuesta': _orq.turno_texto(sid, _json().get('texto', ''), str(_json().get('cid', '')))}))


@app.post('/api/asistente/detener')
def detener():
    _orq.detener()
    return jsonify({'ok': True})


@app.post('/api/asistente/repetir')
def repetir():
    return _con_sesion(lambda sid: jsonify({'ok': True, **_orq.repetir(sid)}))


@app.post('/api/asistente/fin_audio')
def fin_audio():
    return _con_sesion(lambda sid: (_orq.fin_audio(sid), jsonify({'ok': True}))[1])


@app.post('/api/asistente/cerrar')
def cerrar():
    _orq.cerrar_sesion(motivo=_json().get('motivo', 'usuario'))
    return jsonify({'ok': True})


@app.post('/api/asistente/borrar')
def borrar():
    return _con_sesion(lambda sid: (_orq.borrar_recorrido(sid), jsonify({'ok': True}))[1])


@app.post('/api/asistente/reporte')
def reporte():
    return _con_sesion(lambda sid: (_orq.reportar(sid, int(_json().get('turno', 0))), jsonify({'ok': True}))[1])


@app.get('/api/asistente/recorrido')
def recorrido():
    return _con_sesion(lambda sid: jsonify({'ok': True, 'recorrido': _orq._sesion(sid).recorrido}))


@app.get('/api/asistente/eventos')
def eventos():
    q: queue.Queue = queue.Queue(maxsize=200)
    with _subs_lock:
        _subs.append(q)

    def flujo():
        try:
            yield f'event: estado\ndata: {json.dumps(_orq.info())}\n\n'
            while True:
                try:
                    yield q.get(timeout=15)
                except queue.Empty:
                    yield f'event: latido\ndata: {{"t": {int(time.time())}}}\n\n'
        finally:
            with _subs_lock:
                if q in _subs:
                    _subs.remove(q)
    return Response(flujo(), mimetype='text/event-stream', headers={'X-Accel-Buffering': 'no'})


# ------------------------------------------------------------------- voz de salida
@app.get('/api/tts/frase')
def tts_frase():
    texto = request.args.get('texto', '')[:300]
    try:
        datos = tts.sintetizar(texto, velocidad=_velocidad_arg(request.args.get('v')))
    except Exception:  # noqa: BLE001
        return '', 204
    return Response(datos, mimetype='audio/wav', headers={'Cache-Control': 'max-age=3600'})


def _velocidad_arg(valor):
    try:
        return float(valor) if valor not in (None, '') else None
    except (TypeError, ValueError):
        return None


@app.route('/api/asistente/preferencias', methods=['GET', 'POST'])
def preferencias():
    """Velocidad de la voz de Quibar. La fija el refugio y también el panel (modo por voz y narración)."""
    if request.method == 'POST':
        tts.fijar_velocidad(_json().get('velocidad', 1.0))
    return jsonify({'ok': True, 'velocidad': tts.velocidad()})


@app.post('/api/asistente/voz')
def voz_panel():
    """La voz de Quibar para el panel interactivo (modo por voz, narración, ayudas): el panel ya no usa una voz
    distinta. Recibe {texto, velocidad} y devuelve un WAV. Solo escucha en 127.0.0.1."""
    d = _json()
    texto = ' '.join(str(d.get('texto') or '').split())[:600]
    if not texto:
        return _error('texto_vacio')
    if _orq is not None:
        _orq.ultimo_panel = texto                # si el micrófono lo capta de vuelta, no se toma como pregunta
    try:
        datos = tts.sintetizar(texto, velocidad=_velocidad_arg(d.get('velocidad')) or 1.0)
    except Exception as exc:  # noqa: BLE001
        return _error('voz_no_disponible', 503, type(exc).__name__)
    return Response(datos, mimetype='audio/wav')


# ------------------------------------------------------- modo para personas ciegas (panel)
# El panel graba una sola vez: primero prueba sus comandos (rápidos, gramática cerrada) y, si lo dicho no es
# un comando, manda ese mismo audio aquí. Pantalla limpia, sin chat: el panel dice la respuesta con esta voz.
MAX_PCM = 16000 * 2 * 12            # 12 s de PCM16 mono a 16 kHz


def _frases(lista) -> list[str]:
    """Opciones de la pantalla del modo por voz (contexto para Whisper): solo texto corto."""
    if not isinstance(lista, list):
        return []
    return [' '.join(str(f).split())[:60] for f in lista[:12] if isinstance(f, str) and f.strip()]


@app.post('/api/asistente/oir')
def oir_panel():
    """El modo por voz del panel escucha con el micrófono de Quibar (si la ventana del panel no puede)."""
    try:
        r = _orq.oir(_frases(_json().get('frases')))
    except tok.Ocupado as exc:
        return _error('audio_ocupado', 409, str(exc))
    except RuntimeError as exc:
        return _error('ocupado', 409, str(exc))
    except captura.MicOcupado as exc:
        return _error('audio_ocupado', 409, str(exc))
    except captura.MicNoDisponible as exc:
        return _error('mic_no_disponible', 503, str(exc))
    except stt.SttNoDisponible as exc:
        return _error('stt_no_disponible', 503, str(exc))
    return jsonify({'ok': True, **r})


@app.post('/api/asistente/oir/detener')
def oir_detener():
    _orq.dejar_de_oir(conservar=bool(_json().get('terminar')))
    return jsonify({'ok': True})


@app.post('/api/asistente/escuchar')
def escuchar_pcm():
    import base64
    import binascii
    d = _json()
    if int(d.get('rate') or 16000) != 16000:
        return _error('formato', detalle='se espera PCM16 mono a 16 kHz')
    try:
        pcm = base64.b64decode(str(d.get('audio') or ''), validate=True)
    except (binascii.Error, ValueError):
        return _error('formato', detalle='audio no es base64')
    if len(pcm) < 16000 * 2 * 0.3 or len(pcm) > MAX_PCM or len(pcm) % 2:
        return _error('formato', detalle='duración fuera de rango')
    try:
        tr = _orq.transcribir_pcm(pcm, _frases(d.get('frases')))
    except stt.SttNoDisponible as exc:
        return _error('stt_no_disponible', 503, str(exc))
    finally:
        del pcm                                  # el audio no se guarda
    return jsonify({'ok': True, 'texto': tr.get('texto', ''), 'ms': tr.get('ms'), 'descartado': tr.get('descartado', '')})


@app.post('/api/asistente/preguntar')
def preguntar_accesible():
    d = _json()
    try:
        r = _orq.preguntar_accesible(str(d.get('texto') or ''), str(d.get('cid') or ''))
    except ValueError as exc:
        return _error('entrada', 400, str(exc))
    except RuntimeError as exc:
        return _error('ocupado', 409, str(exc))
    except LookupError as exc:
        return _error('sesion', 404, str(exc))
    return jsonify({'ok': True, 'texto': (r or {}).get('texto', ''), 'repetido': bool((r or {}).get('repetido')),
                    'tipo': (r or {}).get('tipo', '')})


@app.post('/api/asistente/preguntar/fin')
def preguntar_fin():
    _orq.terminar_accesible()
    return jsonify({'ok': True})


@app.get('/api/tts/<ident>')
def tts_audio(ident):
    datos = tts.tomar_audio(ident)
    if datos is None:
        abort(404)
    return Response(datos, mimetype='audio/wav')
