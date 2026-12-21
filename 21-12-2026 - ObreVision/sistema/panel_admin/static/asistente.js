'use strict';
/* ObreGestor · Asistente Quibar.
   Reportes de equivocaciones, información complementaria (por especie y general), archivos .txt/.md
   y comportamiento (personalidad, comunicación y wiki del sistema). Todo se guarda como texto en MySQL;
   Quibar lo toma en un minuto como máximo y guarda una copia para seguir funcionando sin conexión.
   Usa las funciones de app.js: api, esc, icon, $, toast, decisionDialog, replaceIcons, actor, view. */
const QA={nuevos:0,tab:'resumen',estado:'nuevo',especie:null,especies:[],reportes:[],docs:[],comp:[],tablas:true,editor:null};
const QA_TABS=[['resumen','Resumen'],['reportes','Equivocaciones'],['especies','Por especie'],['general','Información general'],['comportamiento','Comportamiento']];
const QA_ESTADOS={nuevo:'Nuevo',revisado:'Revisado',corregido:'Corregido',descartado:'Descartado'};
const QA_RUTAS={generado:'Redactó el modelo',extracto:'Texto de la ficha',plantilla:'Respuesta preparada',aclaracion:'Pidió aclarar',abstencion:'Dijo no saber',dialogo:'Conversación',sistema:'Explicó el panel'};
const QA_WIKI=[['descripcion','Descripción'],['habitat','Hábitat'],['alimentacion','Alimentación'],['estado_conservacion','Estado de conservación'],['actividad','Actividad'],['tipo_presencia','Tipo de presencia'],['dato_curioso','Dato curioso']];
const QA_MAX_ARCHIVO=200*1024, QA_MAX_TEXTO=200000;
const qaCampo=c=>{if(!c)return '';const w=QA_WIKI.find(([k])=>k===c);const t=w?w[1]:String(c).replace(/_/g,' ');return t.charAt(0).toUpperCase()+t.slice(1)};
const qaDev=()=>actor?.rol==='obregestor_admin';
const qaFecha=v=>{if(!v)return '—';const d=new Date(String(v).replace(' ','T'));return isNaN(d)?String(v):d.toLocaleString('es-CL',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'})};
const qaNum=n=>Number(n||0).toLocaleString('es-CL');
const qaCorto=(t,n=110)=>{t=String(t||'');return t.length>n?t.slice(0,n-1)+'…':t};

async function asistenteView(tab){
 if(tab)QA.tab=tab;
 $('#pageActions').innerHTML=`<span class="pill">Texto en MySQL · sin imágenes ni audio</span>`;
 $('#content').innerHTML=`<section class="panel qa"><div class="ob-tabs" role="tablist">${QA_TABS.map(([k,t])=>`<button class="outline ${k===QA.tab?'tab-active':''}" role="tab" aria-selected="${k===QA.tab}" data-qa-tab="${k}">${t}${k==='reportes'?`<span class="qa-count" id="qaNuevos" ${QA.nuevos?'':'hidden'}>${QA.nuevos>99?'99+':QA.nuevos||''}</span>`:''}</button>`).join('')}</div><div id="qaBody"><div class="notice blue">Consultando MySQL…</div></div></section>`;
 document.querySelectorAll('[data-qa-tab]').forEach(b=>b.onclick=()=>asistenteView(b.dataset.qaTab).catch(e=>toast(e.message,true)));
 const pintar={resumen:qaResumen,reportes:qaReportes,especies:qaEspecies,general:qaGeneral,comportamiento:qaComportamiento}[QA.tab]||qaResumen;
 const actual=QA.tab;
 try{await pintar();}catch(e){if(view==='asistente'&&QA.tab===actual)$('#qaBody').innerHTML=`<div class="notice">${esc(e.message)}</div>`;throw e;}
 if(view==='asistente')replaceIcons($('#content'));
}
function qaBody(html){if(view!=='asistente')return null;const b=$('#qaBody');b.innerHTML=html;replaceIcons(b);return b}
function qaMarcarNuevos(n){QA.nuevos=Number(n||0);const el=$('#qaNuevos');if(!el)return;el.hidden=!n;el.textContent=n>99?'99+':String(n||'')}

/* ------------------------------------------------------------------ Resumen */
async function qaResumen(){
 const r=await api('asistente/resumen');QA.tablas=r.tablas;
 const s=r.servicio||{},rep=r.reportes||{},doc=r.documentos||{};
 qaMarcarNuevos(rep.nuevo||0);
 const kpi=(t,v,i,extra='')=>`<div class="panel kpi"><div class="kpi-top"><div class="k-icon">${icon(i)}</div>${extra}</div><strong>${esc(v)}</strong><p>${esc(t)}</p></div>`;
 const est={listo:['Listo','success'],cargando:['Cargando','warn'],error:['Con error','warn'],no_disponible:['No disponible','warn'],desactivado:['Desactivado','']};
 const modelo=(k,n)=>{const e=(s.modelos||{})[k]||'desconocido';const [t,c]=est[e]||[e,''];const det=(s.detalle_modelos||{})[k];return `<div class="qa-line"><span>${n}</span><span class="pill ${c}" ${det?`title="${esc(det)}"`:''}>${esc(t)}</span></div>`};
 const base=s.base==='MySQL'?'<span class="pill success">MySQL</span>':s.base?`<span class="pill warn">${esc(s.base)}</span>`:'<span class="pill">—</span>';
 qaBody(`${r.tablas?'':`<div class="notice"><b>Falta preparar MySQL.</b> Ejecuta una vez <code>panel_admin/database/asistente_quibar.sql</code> en MySQL Workbench con el usuario root. Crea 3 tablas solo de texto y carga la información que Quibar ya conoce. Mientras tanto, Quibar funciona con sus archivos locales.</div>`}
 <div class="kpi-grid">${kpi('Equivocaciones por revisar',qaNum(rep.nuevo),'circle-help',rep.nuevo?'<span class="pill warn">Nuevas</span>':'')}${kpi('Información por especie',qaNum(doc.especie),'bird')}${kpi('Información general',qaNum(doc.general),'book-open')}${kpi('Quibar en este equipo',s.en_linea?'Encendido':'Apagado','message-circle',s.en_linea?'<span class="pill success">En línea</span>':'<span class="pill">Sin respuesta</span>')}</div>
 <div class="split"><section class="panel"><div class="section-title"><h2>Cómo aprende Quibar</h2>${icon('book-open')}</div>
  <ol class="qa-pasos"><li><b>La ficha wiki de cada especie.</b> Lee los mismos campos que ves en <i>Especies</i> (descripción, hábitat, alimentación, conservación, actividad, presencia y dato curioso). Si corriges la ficha, Quibar responde con la ficha corregida.</li>
  <li><b>Información complementaria.</b> Lo que agregues en <i>Por especie</i> e <i>Información general</i>, escrito aquí o cargado desde un archivo .txt o .md.</li>
  <li><b>Comportamiento.</b> Su personalidad, su forma de comunicarse y la wiki del sistema para explicar el panel.</li></ol>
  <div class="notice blue">Los cambios llegan a Quibar en un minuto como máximo. Quibar guarda una copia en el equipo: si MySQL se desconecta, sigue respondiendo con lo último que recibió. Las reglas de seguridad (no inventar datos y no salir de los temas del observatorio) son fijas y no se editan aquí.</div></section>
 <section class="panel"><div class="section-title"><h2>Estado del asistente</h2>${icon('activity')}</div>${s.en_linea?`
  ${modelo('llm','Modelo de lenguaje')}${modelo('stt','Reconocimiento de voz')}${modelo('tts','Voz de Quibar')}
  <div class="qa-line"><span>Información desde</span>${base}</div>
  <div class="qa-line"><span>Especies · pasajes indexados</span><b>${esc(s.especies??'—')} · ${qaNum(s.pasajes)}</b></div>
  <div class="qa-line"><span>Última lectura de MySQL</span><b>${qaFecha(s.base_ultimo)}</b></div>
  ${s.reportes_pendientes?`<div class="qa-line"><span>Reportes esperando conexión</span><span class="pill warn">${qaNum(s.reportes_pendientes)}</span></div>`:''}
  ${s.base_error?`<div class="notice">${esc(s.base_error)}</div>`:''}`
  :`<div class="empty">${icon('message-circle')}<strong>Quibar no está corriendo en este equipo</strong><p class="muted">Se enciende junto al panel interactivo. La información que guardes aquí igual queda en MySQL y la tomará al encender.</p></div>`}</section></div>`);
}

/* ------------------------------------------------------------ Equivocaciones */
async function qaReportes(){
 const filas=await api('asistente/reportes?estado='+encodeURIComponent(QA.estado));QA.reportes=filas;
 if(QA.estado==='nuevo')qaMarcarNuevos(filas.length);
 const opciones=[['nuevo','Por revisar'],['revisado','Revisados'],['corregido','Corregidos'],['descartado','Descartados'],['todos','Todos']];
 const tabla=filas.length?`<div class="table-scroll"><table><thead><tr><th>Fecha</th><th>Pregunta del visitante</th><th>Especie</th><th>Cómo respondió</th><th>Vía</th><th>Estado</th><th></th></tr></thead><tbody>${filas.map((r,i)=>`<tr><td class="qa-nowrap">${qaFecha(r.creado_en)}</td><td>${esc(qaCorto(r.pregunta,90))}</td><td>${esc(r.especie||'—')}</td><td>${esc(QA_RUTAS[r.ruta]||r.ruta||'—')}</td><td>${r.via==='voz'?'Voz':'Texto'}</td><td><span class="pill ${r.estado==='nuevo'?'warn':r.estado==='corregido'?'success':''}">${esc(QA_ESTADOS[r.estado]||r.estado)}</span></td><td class="actions-cell"><button class="outline" data-qa-reporte="${i}">${icon('search')} Revisar</button></td></tr>`).join('')}</tbody></table></div>`
  :`<div class="empty">${icon('check')}<strong>${QA.estado==='nuevo'?'No hay equivocaciones por revisar':'Sin reportes en este filtro'}</strong><p class="muted">Cuando un visitante toca «No era lo que pregunté», la pregunta y la respuesta llegan aquí. No se guarda audio.</p></div>`;
 const b=qaBody(`<div class="qa-toolbar"><label>Mostrar <select id="qaEstado">${opciones.map(([k,t])=>`<option value="${k}" ${k===QA.estado?'selected':''}>${t}</option>`).join('')}</select></label><span class="muted">${qaNum(filas.length)} reporte(s)</span></div>${tabla}`);
 if(!b)return;
 $('#qaEstado').onchange=e=>{QA.estado=e.target.value;qaReportes().catch(err=>toast(err.message,true))};
 b.querySelectorAll('[data-qa-reporte]').forEach(x=>x.onclick=()=>qaReporteDetalle(QA.reportes[Number(x.dataset.qaReporte)]));
}
function qaReporteDetalle(r){
 if(!r)return;
 const dato=(t,v)=>v?`<div class="qa-dato"><span>${t}</span><b>${esc(v)}</b></div>`:'';
 qaModal({kicker:'EQUIVOCACIÓN REPORTADA',titulo:'Revisar respuesta de Quibar',cuerpo:`
  <div class="qa-chat"><div class="qa-q"><span>Visitante</span>${esc(r.pregunta)}</div><div class="qa-a"><span>Quibar</span>${esc(r.respuesta||'(sin texto)')}</div></div>
  <div class="qa-datos">${dato('Fecha',qaFecha(r.creado_en))}${dato('Especie',r.especie)}${dato('Cómo respondió',QA_RUTAS[r.ruta]||r.ruta)}${dato('Dato consultado',qaCampo(r.campo))}${dato('Vía',r.via==='voz'?'Voz':'Texto')}${dato('Fuente usada',r.origen_respuesta)}${dato('Estado',QA_ESTADOS[r.estado])}${dato('Revisado por',r.revisado_por&&`${r.revisado_por} · ${qaFecha(r.revisado_en)}`)}</div>
  <div class="form-grid qa-form"><label class="full">Nota interna (opcional)<textarea id="qaNota" maxlength="1000" rows="3" placeholder="Qué estaba mal o qué se hizo">${esc(r.nota||'')}</textarea></label></div>
  <div class="notice blue">Si la respuesta tenía un dato equivocado de la ficha, corrígelo en <i>Especies</i>. Si faltaba información, usa «Corregir con información» y Quibar la tendrá en un minuto.</div>`,
  pie:`<button type="button" class="ghost danger" data-qa-accion="descartado">Descartar</button><button type="button" class="outline" data-qa-accion="revisado">${icon('check')} Marcar revisado</button>${r.id_especie?`<button type="button" class="outline" data-qa-ficha>${icon('bird')} Ir a la ficha</button>`:''}<button type="button" class="primary" data-qa-corregir>${icon('plus')} Corregir con información</button>`});
 const m=$('#qaModal');
 m.querySelectorAll('[data-qa-accion]').forEach(b=>b.onclick=async()=>{b.disabled=true;try{const x=await api('asistente/reporte',{method:'POST',body:{id_reporte:r.id_reporte,estado:b.dataset.qaAccion,nota:$('#qaNota').value}});toast(x.mensaje);qaCerrarModal();await qaReportes();}catch(e){toast(e.message,true);b.disabled=false}});
 m.querySelector('[data-qa-ficha]')?.addEventListener('click',()=>{qaCerrarModal();goto('especies')});
 m.querySelector('[data-qa-corregir]').onclick=()=>{
  const tema=qaCampo(r.campo)||'Corrección';
  qaEditor({ambito:r.id_especie?'especie':'general',id_especie:r.id_especie||null,id_reporte:r.id_reporte,origen:'correccion',
   titulo:qaCorto(`${r.especie?r.especie+': ':''}${tema}`,150),
   contenido:`## ${tema}\n`,
   ayuda:`Pregunta del visitante: «${qaCorto(r.pregunta,160)}». Escribe la información correcta; al guardar, el reporte queda como corregido.`},async()=>{QA.estado='nuevo';await qaReportes()});
 };
}

/* --------------------------------------------------------------- Documentos */
function qaTablaDocs(docs){
 if(!docs.length)return `<div class="empty">${icon('book-open')}<strong>Sin información complementaria todavía</strong><p class="muted">Agrega un texto o carga un archivo .txt o .md.</p></div>`;
 return `<div class="table-scroll"><table class="qa-tabla-docs"><thead><tr><th>Información</th><th>Tamaño</th><th>Actualizado</th><th>Estado</th><th></th></tr></thead><tbody>${docs.map((d,i)=>`<tr class="${d.activo?'':'qa-inactivo'}"><td><b>${esc(d.titulo)}</b>${d.origen==='semilla'?' <span class="pill">Inicial</span>':d.origen==='correccion'?' <span class="pill">Corrección</span>':''}${d.fuente?`<br><small class="muted">Fuente: ${esc(qaCorto(d.fuente,70))}</small>`:''}</td><td class="qa-nowrap">${qaNum(d.caracteres)} car.<br><small class="muted">${esc((d.formato||'md').toUpperCase())} · v${esc(d.version)}</small></td><td class="qa-nowrap">${qaFecha(d.actualizado_en)}${d.actualizado_por?`<br><small class="muted">${esc(d.actualizado_por)}</small>`:''}</td><td><span class="pill ${d.activo?'success':''}">${d.activo?'En uso':'Pausada'}</span></td><td class="actions-cell"><div class="qa-acciones"><button class="outline" data-qa-editar="${i}" title="Editar" aria-label="Editar">${icon('pencil')}</button><button class="outline" data-qa-activo="${i}">${d.activo?'Pausar':'Activar'}</button><button class="outline danger" data-qa-borrar="${i}" title="Eliminar" aria-label="Eliminar">${icon('x')}</button></div></td></tr>`).join('')}</tbody></table></div>`;
}
function qaBotonesDocs(contexto,recargar){
 const b=$('#qaBody');
 b.querySelector('[data-qa-nuevo]')?.addEventListener('click',()=>qaEditor({...contexto},recargar));
 b.querySelector('[data-qa-subir]')?.addEventListener('click',()=>qaEditor({...contexto},recargar,true));
 b.querySelectorAll('[data-qa-editar]').forEach(x=>x.onclick=async()=>{try{const d=await api('asistente/documento?id='+QA.docs[Number(x.dataset.qaEditar)].id_documento);qaEditor(d,recargar)}catch(e){toast(e.message,true)}});
 b.querySelectorAll('[data-qa-activo]').forEach(x=>x.onclick=async()=>{const d=QA.docs[Number(x.dataset.qaActivo)];x.disabled=true;try{const r=await api('asistente/documento-estado',{method:'POST',body:{id_documento:d.id_documento,activo:!d.activo}});toast(r.mensaje);await recargar()}catch(e){toast(e.message,true);x.disabled=false}});
 b.querySelectorAll('[data-qa-borrar]').forEach(x=>x.onclick=async()=>{const d=QA.docs[Number(x.dataset.qaBorrar)];
  if(!await decisionDialog({title:'Eliminar información',description:`Se eliminará «${d.titulo}» y Quibar dejará de usarla. Si solo quieres dejar de usarla por un tiempo, usa «Pausar».`,danger:true,ok:'Eliminar'}))return;
  try{const r=await api('asistente/documento-eliminar',{method:'POST',body:{id_documento:d.id_documento}});toast(r.mensaje);await recargar()}catch(e){toast(e.message,true)}});
}
const qaBotonesNuevo=()=>`<div class="qa-toolbar-end"><button class="outline" data-qa-subir>${icon('upload')} Cargar .txt o .md</button><button class="primary" data-qa-nuevo>${icon('plus')} Agregar información</button></div>`;

async function qaEspecies(){
 QA.especies=await api('asistente/especies');
 if(!QA.especies.length){qaBody(`<div class="empty">${icon('bird')}<strong>No hay especies en el catálogo</strong></div>`);return}
 if(!QA.especies.some(e=>Number(e.id_especie)===Number(QA.especie)))QA.especie=QA.especies[0].id_especie;
 const lista=QA.especies.map(e=>`<button class="qa-esp ${Number(e.id_especie)===Number(QA.especie)?'activo':''}" data-qa-esp="${e.id_especie}"><span><b>${esc(e.nombre_comun)}</b><i>${esc(e.nombre_cientifico||'')}</i></span><span class="pill ${e.documentos?'success':''}">${e.documentos}</span></button>`).join('');
 const b=qaBody(`<div class="qa-especies"><aside class="qa-lista"><input id="qaBuscarEsp" type="search" placeholder="Buscar especie…" aria-label="Buscar especie"><div id="qaListaEsp">${lista}</div></aside><div id="qaEspDetalle"><div class="notice blue">Cargando ficha…</div></div></div>`);
 if(!b)return;
 const norm=v=>String(v||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');
 $('#qaBuscarEsp').oninput=e=>{const q=norm(e.target.value);b.querySelectorAll('[data-qa-esp]').forEach(x=>x.hidden=q&&!norm(x.textContent).includes(q))};
 b.querySelectorAll('[data-qa-esp]').forEach(x=>x.onclick=()=>{QA.especie=Number(x.dataset.qaEsp);b.querySelectorAll('[data-qa-esp]').forEach(y=>y.classList.toggle('activo',y===x));qaEspecieDetalle().catch(e=>toast(e.message,true))});
 await qaEspecieDetalle();
}
async function qaEspecieDetalle(){
 const id=QA.especie;
 const [w,docs]=await Promise.all([api('asistente/wiki?id_especie='+id),QA.tablas!==false?api('asistente/documentos?ambito=especie&id_especie='+id).catch(e=>{if(/tablas/i.test(e.message)){QA.tablas=false;return []}throw e}):[]]);
 if(view!=='asistente'||QA.tab!=='especies'||QA.especie!==id)return;
 QA.docs=docs;
 const campos=QA_WIKI.filter(([k])=>String(w[k]||'').trim());
 const destino=$('#qaEspDetalle');
 destino.innerHTML=`<section class="qa-wiki"><div class="section-title"><div><h2>${esc(w.nombre_comun)}</h2><small class="muted"><i>${esc(w.nombre_cientifico||'')}</i>${w.nombre_categoria?' · '+esc(w.nombre_categoria):''}${w.visible?'':' · <b>oculta en el panel</b>'}</small></div><button class="outline" data-qa-ir-especies>${icon('pencil')} Editar ficha</button></div>
  <p class="muted qa-nota">Quibar ya lee esta ficha wiki. Para cambiarla, edítala en <i>Especies</i>.</p>
  ${campos.length?`<dl class="qa-campos">${campos.map(([k,t])=>`<div><dt>${t}</dt><dd>${esc(w[k])}</dd></div>`).join('')}</dl>`:'<div class="notice">Esta ficha no tiene texto todavía: Quibar no tendrá qué contar de esta especie hasta completarla.</div>'}</section>
  <section class="qa-docs"><div class="section-title"><div><h2>Información complementaria</h2><small class="muted">Lo que Quibar sabe además de la ficha: nidos, comportamiento, historias del lugar, datos del guía…</small></div></div>
  ${QA.tablas===false?`<div class="notice">Falta ejecutar <code>asistente_quibar.sql</code> para guardar información complementaria.</div>`:qaBotonesNuevo()+qaTablaDocs(docs)}</section>`;
 replaceIcons(destino);
 destino.querySelector('[data-qa-ir-especies]').onclick=()=>goto('especies');
 if(QA.tablas!==false)qaBotonesDocs({ambito:'especie',id_especie:id,nombre:w.nombre_comun},async()=>{await qaEspecieDetalle();qaActualizarConteo()});
}
async function qaActualizarConteo(){try{const l=await api('asistente/especies');QA.especies=l;l.forEach(e=>{const p=document.querySelector(`[data-qa-esp="${e.id_especie}"] .pill`);if(p){p.textContent=e.documentos;p.classList.toggle('success',!!e.documentos)}})}catch{}}

async function qaGeneral(){
 QA.docs=await api('asistente/documentos?ambito=general');
 const b=qaBody(`<div class="section-title"><div><h2>Información general</h2><small class="muted">Temas que no son de una sola especie: el humedal, la laguna de Angostura, migración, buenas prácticas de observación, el centro…</small></div></div>${qaBotonesNuevo()}${qaTablaDocs(QA.docs)}<p class="muted qa-nota">Lo que explica el funcionamiento del panel (juegos, accesibilidad, Refugio…) está en <i>Comportamiento › Wiki del sistema</i>.</p>`);
 if(b)qaBotonesDocs({ambito:'general'},qaGeneral);
}

/* ------------------------------------------------------- Editor de documentos */
function qaFrontMatter(texto){
 const t=texto.replace(/^﻿/,'').replace(/\r\n?/g,'\n');const meta={};
 if(!t.startsWith('---\n'))return {meta,cuerpo:t};
 const fin=t.indexOf('\n---',4);if(fin<0)return {meta,cuerpo:t};
 t.slice(4,fin).split('\n').forEach(l=>{const i=l.indexOf(':');if(i>0)meta[l.slice(0,i).trim().toLowerCase()]=l.slice(i+1).trim()});
 return {meta,cuerpo:t.slice(fin+4).replace(/^[^\n]*\n/,'').trim()};
}
function qaEditor(doc,alGuardar,abrirArchivo=false){
 const nuevo=!doc.id_documento;
 const lugar=doc.ambito==='especie'?(doc.nombre||QA.especies.find(e=>Number(e.id_especie)===Number(doc.id_especie))?.nombre_comun||'la especie'):'información general';
 qaModal({kicker:nuevo?'NUEVA INFORMACIÓN':'EDITAR INFORMACIÓN',titulo:doc.ambito==='especie'?`Información de ${lugar}`:'Información general',ancho:true,cuerpo:`
  ${doc.ayuda?`<div class="notice blue">${esc(doc.ayuda)}</div>`:''}
  <div class="form-grid qa-form"><label>Título<input id="qaTitulo" maxlength="160" required value="${esc(doc.titulo||'')}" placeholder="Ej.: Nidos flotantes de la huala"></label>
  <label>Fuente (opcional)<input id="qaFuente" maxlength="255" value="${esc(doc.fuente||'')}" placeholder="Libro, sitio web o «Guía del centro»"></label>
  <div class="full qa-campo-contenido"><div class="qa-label-fila"><label for="qaContenido">Contenido</label><button type="button" class="ghost qa-mini" id="qaArchivoBtn">${icon('upload')} Cargar archivo .txt o .md</button><input type="file" id="qaArchivo" class="qa-oculto" accept=".txt,.md,text/plain,text/markdown" tabindex="-1" aria-hidden="true"></div>
  <textarea id="qaContenido" rows="16" spellcheck="true" placeholder="## Tema&#10;Escribe frases completas. Cada título ## es un tema que Quibar puede encontrar por separado.">${esc(doc.contenido||'')}</textarea></div>
  <div class="full qa-ayuda"><span id="qaCuenta"></span><span>Consejo: separa los temas con títulos <code>## Nombre del tema</code>. Quibar busca por tema y responde con las frases de ese tema.</span></div></div>`,
  pie:`<button type="button" class="ghost" data-qa-cerrar>Cancelar</button><button type="button" class="primary" id="qaGuardarDoc">${icon('check')} Guardar</button>`});
 const area=$('#qaContenido'),cuenta=$('#qaCuenta');let formato=doc.formato||'md';
 const contar=()=>{const n=area.value.length;cuenta.textContent=`${qaNum(n)} / ${qaNum(QA_MAX_TEXTO)} caracteres`;cuenta.classList.toggle('qa-excede',n>QA_MAX_TEXTO)};
 area.oninput=contar;contar();
 const archivo=$('#qaArchivo');
 $('#qaArchivoBtn').onclick=()=>archivo.click();
 archivo.onchange=()=>{const f=archivo.files[0];archivo.value='';if(!f)return;
  const ext=(f.name.split('.').pop()||'').toLowerCase();
  if(!['txt','md'].includes(ext)){toast('Solo archivos .txt o .md.',true);return}
  if(f.size>QA_MAX_ARCHIVO){toast('El archivo supera 200 KB. Divídelo en partes.',true);return}
  const lector=new FileReader();
  lector.onload=()=>{let texto=String(lector.result||'');
   if(texto.includes('�')){toast('El archivo no está en UTF-8. Guárdalo como UTF-8 y vuelve a cargarlo.',true);return}
   const {meta,cuerpo}=qaFrontMatter(texto);formato=ext;
   area.value=cuerpo;contar();
   if(!$('#qaTitulo').value.trim())$('#qaTitulo').value=(meta.titulo||f.name.replace(/\.(txt|md)$/i,'').replace(/[_-]+/g,' ')).slice(0,160);
   if(meta.fuente&&!$('#qaFuente').value.trim())$('#qaFuente').value=meta.fuente.slice(0,255);
   toast(`Archivo «${f.name}» cargado en el cuadro. Revisa y guarda.`)};
  lector.onerror=()=>toast('No se pudo leer el archivo.',true);
  lector.readAsText(f,'utf-8')};
 if(abrirArchivo)setTimeout(()=>archivo.click(),60);
 $('#qaGuardarDoc').onclick=async e=>{const btn=e.currentTarget;
  const titulo=$('#qaTitulo').value.trim(),contenido=area.value.trim();
  if(titulo.length<3){toast('Escribe un título.',true);$('#qaTitulo').focus();return}
  if(contenido.length<20){toast('El contenido es muy corto.',true);area.focus();return}
  if(contenido.length>QA_MAX_TEXTO){toast('El contenido supera 200.000 caracteres.',true);return}
  btn.disabled=true;
  try{const r=await api('asistente/documento',{method:'POST',body:{id_documento:doc.id_documento||null,ambito:doc.ambito,id_especie:doc.id_especie||null,titulo,contenido,fuente:$('#qaFuente').value.trim(),formato,origen:doc.origen||(formato==='txt'||abrirArchivo?'archivo':'manual'),id_reporte:doc.id_reporte||null}});
   toast(r.mensaje);qaCerrarModal();if(alGuardar)await alGuardar();}
  catch(err){toast(err.message,true);btn.disabled=false}};
 setTimeout(()=>(doc.titulo?area:$('#qaTitulo')).focus(),40);
}

/* ------------------------------------------------------------ Comportamiento */
const QA_COMP_AYUDA={
 personalidad:'Quién es Quibar y cómo se siente al hablar: su carácter, su tono y su forma de ser. Va en cada respuesta del modelo, por eso es breve.',
 comunicacion:'Cómo conversa con el visitante: largo de las respuestas, trato, si hace una pregunta de vuelta, cómo saluda y se despide.',
 sistema:'Lo que Quibar sabe del panel ObreVision para explicarlo: cómo buscar un ave, los juegos, accesibilidad, el Refugio. Usa un título ## por tema.',
 accesible:'Se agrega solo cuando la pregunta llega desde el modo por voz para personas ciegas (pantalla limpia, sin chat): por ejemplo, no decir «mira», describir colores y tamaños con palabras y usar frases cortas.'};
async function qaComportamiento(){
 QA.comp=await api('asistente/comportamiento');
 const dev=qaDev();
 const b=qaBody(`${dev?'':'<div class="notice">Solo Desarrollador puede cambiar el comportamiento de Quibar. Aquí puedes leerlo.</div>'}
 <div class="notice blue">Las reglas de seguridad son fijas y no se editan aquí: Quibar no inventa datos, responde solo con la información del observatorio y dice «no lo sé» cuando no tiene el dato.</div>
 <div class="qa-comp">${QA.comp.map((c,i)=>`<section class="qa-comp-card ${c.clave==='sistema'?'qa-ancho':''}"><div class="section-title"><div><h2>${i+1}. ${esc(c.titulo)}</h2><small class="muted">${esc(QA_COMP_AYUDA[c.clave]||'')}</small></div><span class="pill">${c.version?`v${esc(c.version)}`:'Sin guardar'}</span></div>
  <textarea data-qa-comp="${i}" rows="${c.clave==='sistema'?18:9}" maxlength="${c.maximo}" ${dev?'':'readonly'}>${esc(c.contenido||'')}</textarea>
  <div class="qa-comp-pie"><span class="muted" data-qa-cuenta="${i}"></span><span class="muted">${c.actualizado_en?`Guardado ${qaFecha(c.actualizado_en)}${c.actualizado_por?' por '+esc(c.actualizado_por):''}`:''}</span>${dev?`<span class="qa-toolbar-end"><button class="ghost" data-qa-restaurar="${i}" ${c.predeterminado?'':'disabled'}>${icon('refresh-cw')} Texto original</button><button class="primary" data-qa-guardar="${i}">${icon('check')} Guardar</button></span>`:''}</div></section>`).join('')}</div>`);
 if(!b)return;
 b.querySelectorAll('[data-qa-comp]').forEach(t=>{const i=Number(t.dataset.qaComp),c=QA.comp[i],el=b.querySelector(`[data-qa-cuenta="${i}"]`);const f=()=>{el.textContent=`${qaNum(t.value.length)} / ${qaNum(c.maximo)} caracteres`;el.classList.toggle('qa-excede',t.value.length>=c.maximo)};t.oninput=f;f()});
 b.querySelectorAll('[data-qa-restaurar]').forEach(x=>x.onclick=async()=>{const i=Number(x.dataset.qaRestaurar),c=QA.comp[i];
  if(!await decisionDialog({title:'Volver al texto original',description:`Se pondrá el texto original de «${c.titulo}» en el cuadro. No se guarda hasta que presiones Guardar.`,ok:'Poner texto original'}))return;
  const t=b.querySelector(`[data-qa-comp="${i}"]`);t.value=c.predeterminado;t.dispatchEvent(new Event('input'));t.focus()});
 b.querySelectorAll('[data-qa-guardar]').forEach(x=>x.onclick=async()=>{const i=Number(x.dataset.qaGuardar),c=QA.comp[i],t=b.querySelector(`[data-qa-comp="${i}"]`);
  if(t.value.trim().length<20){toast('El texto es muy corto.',true);return}
  x.disabled=true;try{const r=await api('asistente/comportamiento',{method:'POST',body:{clave:c.clave,contenido:t.value}});toast(r.mensaje);await qaComportamiento()}catch(e){toast(e.message,true);x.disabled=false}});
}

/* ------------------------------------------------------------- Modal propio */
let qaFocoPrevio=null;
function qaModal({kicker='',titulo='',cuerpo='',pie='',ancho=false}){
 let m=$('#qaModal');
 if(!m){m=document.createElement('div');m.id='qaModal';m.className='modal-backdrop hide';m.setAttribute('role','presentation');document.body.appendChild(m);
  m.addEventListener('mousedown',e=>{if(e.target===m)qaCerrarModal()});}
 qaFocoPrevio=document.activeElement;
 m.innerHTML=`<div class="modal-card qa-modal ${ancho?'qa-modal-ancho':''}" role="dialog" aria-modal="true" aria-labelledby="qaModalTitulo"><div class="modal-head"><div><p class="section-kicker">${esc(kicker)}</p><h2 id="qaModalTitulo">${esc(titulo)}</h2></div><button type="button" class="icon-btn" data-qa-cerrar aria-label="Cerrar">${icon('x')}</button></div><div class="qa-modal-cuerpo">${cuerpo}</div><div class="modal-foot">${pie}</div></div>`;
 m.classList.remove('hide');replaceIcons(m);
 m.querySelectorAll('[data-qa-cerrar]').forEach(b=>b.onclick=qaCerrarModal);
 setTimeout(()=>m.querySelector('textarea,input,button.primary')?.focus(),30);
}
function qaCerrarModal(){const m=$('#qaModal');if(!m||m.classList.contains('hide'))return;m.classList.add('hide');m.innerHTML='';if(qaFocoPrevio?.isConnected)qaFocoPrevio.focus()}
window.addEventListener('keydown',e=>{const m=$('#qaModal');if(!m||m.classList.contains('hide'))return;
 if(e.key==='Escape'&&!decisionOpen){e.preventDefault();e.stopImmediatePropagation();qaCerrarModal()}
 else if(e.key==='Tab'){const f=[...m.querySelectorAll('button:not([disabled]),input:not(.qa-oculto),textarea,select')].filter(x=>x.offsetParent!==null);if(!f.length)return;const a=f[0],z=f[f.length-1];if(e.shiftKey&&document.activeElement===a){e.preventDefault();z.focus()}else if(!e.shiftKey&&document.activeElement===z){e.preventDefault();a.focus()}}},true);
