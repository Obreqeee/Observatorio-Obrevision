/* ObreVision IA: interfaz local, sin dependencias de CDN ni conexión externa. */
'use strict';
const $=id=>document.getElementById(id);
const stage=$('stage'),imagen=$('imagen'),boxes=$('boxes');
let estado=null,lastFrame=-1,down=false,pan=false,lastPan=null,lastControl=0;
const avisosVistos=new Set(),nodos=new Map();
let ultimoToken='';
function emitir(tipo,datos={}){
  const payload=JSON.stringify({tipo,...datos});
  fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:payload,keepalive:tipo==='soltar'||tipo==='salir'}).catch(()=>{});
}
function pos(e){const r=stage.getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))];}
function mouseDown(e){if(e.target.closest('button')||estado?.sin_video||!estado?.frame_seq)return;if(e.button===0 && estado?.modo==='cursor'){down=true;stage.setPointerCapture(e.pointerId);emitir('mantener',{pos:pos(e)});}else if(e.button===2&&estado?.modo==='cursor'){pan=true;lastPan=pos(e);stage.setPointerCapture(e.pointerId);}e.preventDefault();}
function mouseMove(e){if(!estado||estado.modo!=='cursor')return;const p=pos(e);if(pan&&lastPan){emitir('pan',{pos:p,dx:p[0]-lastPan[0],dy:p[1]-lastPan[1]});lastPan=p;}else if(down){if(performance.now()-lastControl>27){emitir('puntero',{pos:p});lastControl=performance.now();}}}
function mouseUp(e){if(e.button===0&&down){down=false;emitir('soltar',{pos:pos(e)});}if(e.button===2){pan=false;lastPan=null;}}
stage.addEventListener('pointerdown',mouseDown);stage.addEventListener('pointermove',mouseMove);stage.addEventListener('pointerup',mouseUp);stage.addEventListener('pointercancel',e=>{if(down){down=false;emitir('soltar',{pos:pos(e)})}pan=false;lastPan=null;});
stage.addEventListener('lostpointercapture',()=>{if(down){down=false;emitir('soltar',{pos:[.5,.5]})}pan=false;});
stage.addEventListener('contextmenu',e=>e.preventDefault());
stage.addEventListener('wheel',e=>{if(estado?.modo==='cursor'){emitir('zoom',{pos:pos(e),delta:e.deltaY});e.preventDefault()}},{passive:false});
$('salir').onclick=()=>{emitir('salir');$('estadoSistema').textContent='Regresando al menú…';};
$('pantallaCompleta').onclick=()=>{if(!document.fullscreenElement){stage.requestFullscreen?.().catch(()=>{});}else document.exitFullscreen?.().catch(()=>{});};
document.addEventListener('keydown',e=>{if(e.key==='Escape'){emitir('salir')}else if(e.key.toLowerCase()==='f'){stage.requestFullscreen?.().catch(()=>{})}});
function rectEstilo(elemento,r){const [x1,y1,x2,y2]=r;elemento.style.left=(x1*100)+'%';elemento.style.top=(y1*100)+'%';elemento.style.width=(Math.max(0,x2-x1)*100)+'%';elemento.style.height=(Math.max(0,y2-y1)*100)+'%';}
function pintarCajas(d){const presentes=new Set();const grupos=[...(d.pendientes||[]).map(r=>({...r,clase:'pendiente'})),...(d.confirmados||[]).map(r=>({...r,clase:'confirmado'}))];
  boxes.classList.toggle('muchas-aves',grupos.length>12);
  for(const r of grupos){const id=String(r.id);presentes.add(id);let el=nodos.get(id);if(!el){el=document.createElement('div');el.className='ave';el.innerHTML='<div class="etiqueta"><span class="check">✓</span><div class="datos"><strong></strong><span class="sub"></span></div></div><div class="anillo"><svg viewBox="0 0 60 60"><circle cx="30" cy="30" r="25"/><circle class="avance" cx="30" cy="30" r="25"/></svg><b></b></div>';boxes.append(el);nodos.set(id,el);}el.className='ave '+(r.cooldown?'esperando':r.clase);rectEstilo(el,r.bbox);const titulo=el.querySelector('strong'),sub=el.querySelector('.sub'),anillo=el.querySelector('.anillo');titulo.textContent=r.clase==='confirmado'?r.nombre:(r.cooldown?'Reconocimiento en espera':'Analizando '+r.nombre);sub.textContent=r.clase==='confirmado'?`${r.confianza.toFixed(0)} % de confianza · ${Math.ceil(r.restante)} s`:(r.cooldown?'Enfriamiento por especie':`Escaneo ${Math.min(99,Math.round(r.progreso*100))}%`);anillo.style.display=r.clase==='pendiente'&&!r.cooldown?'block':'none';if(!r.cooldown&&r.clase==='pendiente'){anillo.querySelector('.avance').style.strokeDashoffset=String(157*(1-r.progreso));anillo.querySelector('b').textContent=`${Math.min(99,Math.round(r.progreso*100))}%`;} }
  for(const [id,el] of nodos){if(!presentes.has(id)){el.remove();nodos.delete(id);}}
}
function lanzarCelebracion(av){const alertas=$('alertas'),celebracion=$('celebracion');let t=document.createElement('div');t.className='toast';t.innerHTML='<span class="medalla">🏆</span><div class="texto"><small>✦ ¡Nuevo descubrimiento!</small><strong></strong><em>Identificación registrada en ObreVision</em></div>';t.querySelector('strong').textContent=av.nombre;alertas.prepend(t);setTimeout(()=>t.remove(),4800);
  const centroX=(av.bbox[0]+av.bbox[2])/2,centroY=(av.bbox[1]+av.bbox[3])/2;
  const avatar=document.createElement('div');avatar.className='icono-volador';avatar.style.left=(100*centroX)+'%';avatar.style.top=(100*centroY)+'%';let halo=document.createElement('div');halo.className='brillo-icono';avatar.append(halo);
  if(av.avatar){const img=document.createElement('img');img.alt='Icono de '+av.nombre;img.src=av.avatar;avatar.append(img)}else{const fallback=document.createElement('span');fallback.textContent='🐦';avatar.append(fallback)}
  celebracion.append(avatar);setTimeout(()=>avatar.remove(),3700);
  for(let i=0;i<40;i++){let pieza=document.createElement('i');pieza.className='confeti';pieza.style.left=(Math.random()*100)+'%';pieza.style.background=['#8cffe0','#f0d078','#54cfea','#ffc7ce'][i%4];pieza.style.animationDelay=(Math.random()*.9)+'s';pieza.style.setProperty('--rot',(Math.random()*360)+'deg');celebracion.append(pieza);setTimeout(()=>pieza.remove(),4200)}
}
function pintar(d){estado=d;const esperando=!!d.sin_video||!d.frame_seq;$('sinVideo').hidden=!esperando;$('detalleSenal').textContent=d.mensaje||'Preparando el visor…';if(esperando&&down){down=false;emitir('soltar',{pos:[.5,.5]});} const ratio=(d.ancho||1280)/(d.alto||720);stage.style.setProperty('--ratio',ratio);$('modo').textContent=d.modo==='multiple'?'Detección múltiple · Sin límite':'Cursor · Mantener clic para detectar';$('ayuda').textContent=d.modo==='multiple'?'Se analizan todas las aves visibles · Los recuadros permanecen 30 segundos':'Mantén clic izquierdo para escanear · Rueda: zoom · Clic derecho: mover vista';$('zoom').textContent=(d.zoom||1).toFixed(2)+'×';$('fps').textContent=`Video ${(d.fps_captura||0).toFixed(0)} · Visor ${(d.fps_visor||0).toFixed(0)} FPS`;$('estadoSistema').textContent=d.mensaje||'Reconocimiento YOLO en ejecución';let foco=$('reticula');if(d.modo==='cursor'&&d.foco){foco.classList.add('activa');rectEstilo(foco,d.foco)}else{foco.classList.remove('activa')}pintarCajas(d);let error=$('error');error.hidden=!d.error;if(d.error)error.textContent='MySQL: '+d.error;
  for(const av of d.notificaciones||[]){if(!avisosVistos.has(av.id)){avisosVistos.add(av.id);lanzarCelebracion(av);}}if(avisosVistos.size>1500)avisosVistos.clear();
}
// Transporte desacoplado: video hasta ~30 FPS, estados/recuadros ~12 FPS.
// Una petición en vuelo por canal, sin cola de fotogramas antiguos.
let estadoEnCurso=false,videoEnCurso=false,ultimaURL='';
async function cicloEstado(){
  if(estadoEnCurso)return;estadoEnCurso=true;
  try{const r=await fetch('/api/state',{cache:'no-store'});if(r.ok)pintar(await r.json());}
  catch(_){$('estadoSistema').textContent='Esperando conexión con el detector…';$('sinVideo').hidden=false;$('detalleSenal').textContent='Esperando conexión con el detector…';}
  finally{estadoEnCurso=false;}
}
async function cicloVideo(){
  if(videoEnCurso)return;videoEnCurso=true;
  try{
    const r=await fetch('/api/frame?since='+lastFrame,{cache:'no-store'});
    if(r.status===204)return; // No transferir ni decodificar el mismo fotograma.
    if(!r.ok)return;
    const seq=Number(r.headers.get('X-Frame-Seq'));
    if(!Number.isFinite(seq)||seq<=lastFrame)return;
    const blob=await r.blob();
    const url=URL.createObjectURL(blob);
    const anterior=ultimaURL;
    imagen.src=url;ultimaURL=url;lastFrame=seq;
    // Soltar también cuando WebKitGTK no alcanza a emitir 'load'.
    if(anterior)setTimeout(()=>URL.revokeObjectURL(anterior),300);
  }catch(_){}finally{videoEnCurso=false;}
}
setInterval(cicloEstado,85);
setInterval(cicloVideo,33);
cicloEstado();cicloVideo();
