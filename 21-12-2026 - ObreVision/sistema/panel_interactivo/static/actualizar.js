/* «Actualizar el sistema»: botón al final del panel de Accesibilidad.
 * Trae ya la información nueva cargada en ObreGestor (fichas, imágenes, juegos, preguntas, avistamientos
 * y la información de Quibar) sin cerrar el panel. Mientras carga se muestra el fondo del refugio
 * (el mismo de la pantalla de reposo). Solo aparece donde se ve el botón de Accesibilidad.
 * No hace pedidos externos: habla solo con el servidor local del panel (/api/sistema/actualizar). */
(() => {
  'use strict';
  const textos = {
    es: { secSistema: 'Sistema', actualizarSistema: 'Actualizar el sistema',
      actualizarAyuda: 'Carga la información nueva de ObreGestor (fichas, imágenes, juegos y Quibar) sin cerrar el panel.',
      actTitulo: 'Actualizando el sistema…', actBuscando: 'Buscando información nueva',
      actPasoBd: 'Base de datos', actPasoCatalogo: 'Catálogo, fichas y juegos', actPasoQuibar: 'Asistente Quibar',
      actBdOk: 'Base de datos conectada', actBdNo: 'Sin conexión: se usa la información guardada en este equipo',
      actCatalogoOk: n => `${n} especies al día`, actQuibarOk: n => `Quibar al día${n != null ? ` (${n} documentos)` : ''}`,
      actQuibarApagado: 'Quibar tomará la información nueva al abrirse', actQuibarNo: 'Quibar no respondió; se actualizará solo en un minuto',
      actQuibarSinBd: 'Quibar sin conexión con la base; usa su copia guardada', actQuibarNoInstalado: 'Quibar no está instalado en este equipo',
      actFin: 'Sistema actualizado', actFinParcial: 'Actualización incompleta', actListo: 'Listo. El panel ya muestra la información nueva.', actError: 'No se pudo actualizar todo. El panel sigue con la información anterior.' },
    en: { secSistema: 'System', actualizarSistema: 'Update the system',
      actualizarAyuda: 'Loads new information from ObreGestor (species, images, games and Quibar) without closing the panel.',
      actTitulo: 'Updating the system…', actBuscando: 'Looking for new information',
      actPasoBd: 'Database', actPasoCatalogo: 'Catalogue, species and games', actPasoQuibar: 'Quibar assistant',
      actBdOk: 'Database connected', actBdNo: 'No connection: using the information saved on this device',
      actCatalogoOk: n => `${n} species up to date`, actQuibarOk: n => `Quibar up to date${n != null ? ` (${n} documents)` : ''}`,
      actQuibarApagado: 'Quibar will load the new information when it opens', actQuibarNo: 'Quibar did not answer; it will update by itself within a minute',
      actQuibarSinBd: 'Quibar has no database connection; it uses its saved copy', actQuibarNoInstalado: 'Quibar is not installed on this device',
      actFin: 'System updated', actFinParcial: 'Update incomplete', actListo: 'Done. The panel now shows the new information.', actError: 'Not everything could be updated. The panel keeps the previous information.' },
    pt: { secSistema: 'Sistema', actualizarSistema: 'Atualizar o sistema',
      actualizarAyuda: 'Carrega as informações novas do ObreGestor (fichas, imagens, jogos e Quibar) sem fechar o painel.',
      actTitulo: 'Atualizando o sistema…', actBuscando: 'Buscando informações novas',
      actPasoBd: 'Banco de dados', actPasoCatalogo: 'Catálogo, fichas e jogos', actPasoQuibar: 'Assistente Quibar',
      actBdOk: 'Banco de dados conectado', actBdNo: 'Sem conexão: usando as informações salvas neste equipamento',
      actCatalogoOk: n => `${n} espécies atualizadas`, actQuibarOk: n => `Quibar atualizado${n != null ? ` (${n} documentos)` : ''}`,
      actQuibarApagado: 'O Quibar carregará as informações novas ao abrir', actQuibarNo: 'O Quibar não respondeu; ele se atualizará sozinho em um minuto',
      actQuibarSinBd: 'Quibar sem conexão com o banco; usa a cópia salva', actQuibarNoInstalado: 'O Quibar não está instalado neste equipamento',
      actFin: 'Sistema atualizado', actFinParcial: 'Atualização incompleta', actListo: 'Pronto. O painel já mostra as informações novas.', actError: 'Não foi possível atualizar tudo. O painel mantém as informações anteriores.' },
  };
  const t = (k, ...a) => {
    const v = (textos[state.lang] || textos.es)[k] ?? textos.es[k];
    return typeof v === 'function' ? v(...a) : v;
  };
  const panel = document.querySelector('#accessPanel');
  if (!panel) return;
  let ocupado = false;

  /* ---------- botón dentro de Accesibilidad ---------- */
  function insertar() {
    if (panel.hidden || panel.querySelector('[data-ov-actualizar]')) return;
    const bloque = document.createElement('div');
    bloque.className = 'ov-act-bloque';
    bloque.innerHTML = `<h3 class="access-section">${ico('refresh-cw')} ${esc(t('secSistema'))}</h3>
<div class="access-row column"><button type="button" class="secondary-btn ov-act-boton" data-ov-actualizar>${ico('refresh-cw')} ${esc(t('actualizarSistema'))}</button><small>${esc(t('actualizarAyuda'))}</small></div>`;
    panel.append(bloque);
  }
  new MutationObserver(insertar).observe(panel, { childList: true, attributes: true, attributeFilter: ['hidden'] });
  panel.addEventListener('click', (e) => {
    if (!e.target.closest('[data-ov-actualizar]')) return;
    e.preventDefault(); e.stopPropagation();
    actualizar();
  }, true);
  insertar();

  /* ---------- pantalla de carga con el fondo del refugio ---------- */
  let capa = null;
  function crearCapa() {
    if (capa) return capa;
    capa = document.createElement('div');
    capa.id = 'ovActualizar';
    capa.className = 'ov-actualizar';
    capa.hidden = true;
    capa.setAttribute('role', 'alertdialog');
    capa.setAttribute('aria-modal', 'true');
    capa.innerHTML = `<img class="ov-act-fondo" alt="" decoding="async"><div class="ov-act-velo"></div>
<div class="ov-act-caja"><span class="ov-act-kicker">OBREVISION · COLBÚN</span><span class="ov-act-giro" aria-hidden="true"></span>
<h2 class="ov-act-titulo"></h2><p class="ov-act-estado" aria-live="polite"></p>
<ul class="ov-act-pasos"><li data-paso="bd"></li><li data-paso="catalogo"></li><li data-paso="quibar"></li></ul></div>`;
    document.body.append(capa);
    return capa;
  }
  const escena = () => {
    const pool = new Date().getMonth() === 11 ? ['sentado', 'observando', 'navidad'] : ['sentado', 'observando'];
    return pool[Math.floor(Math.random() * pool.length)];
  };
  function paso(id, estado, texto) {
    const li = capa.querySelector(`[data-paso="${id}"]`);
    li.dataset.estado = estado;
    if (texto) li.textContent = texto;
  }
  function estado(texto) {
    capa.querySelector('.ov-act-estado').textContent = texto;
    if (state.reader || state.voice) window.A11y?.announce?.(texto);
  }
  const esperar = (ms) => new Promise((r) => setTimeout(r, ms));
  async function pedir() {
    const control = new AbortController();
    const reloj = setTimeout(() => control.abort(), 45000);
    try {
      const r = await fetch('/api/sistema/actualizar', { method: 'POST', cache: 'no-store', signal: control.signal,
        headers: { 'Content-Type': 'application/json', 'X-ObreVision-Sistema': '1' }, body: '{}' });
      if (!r.ok) throw Error('HTTP ' + r.status);
      return await r.json();
    } finally { clearTimeout(reloj); }
  }

  async function actualizar() {
    if (ocupado) return;
    ocupado = true;
    if (state.accessOpen) panel.querySelector('[data-action="closeAccess"]')?.click();
    crearCapa();
    capa.classList.toggle('quieto', !!(state.reduced || matchMedia('(prefers-reduced-motion: reduce)').matches));
    capa.querySelector('.ov-act-fondo').src = `/assets/refugio/${escena()}.webp?v=15`;
    capa.querySelector('.ov-act-titulo').textContent = t('actTitulo');
    paso('bd', 'activo', t('actPasoBd'));
    paso('catalogo', 'espera', t('actPasoCatalogo'));
    paso('quibar', 'espera', t('actPasoQuibar'));
    capa.hidden = false;
    requestAnimationFrame(() => capa.classList.add('visible'));
    estado(t('actBuscando'));
    try { resetActivity(); } catch {}
    const inicio = performance.now();
    let todoBien = true;
    try {
      let res = null;
      try { res = await pedir(); } catch (e) { console.warn('[Actualizar] servidor:', e.message); todoBien = false; }
      paso('bd', res?.mysql ? 'ok' : 'aviso', res?.mysql ? t('actBdOk') : t('actBdNo'));
      paso('quibar', 'activo');
      const q = res?.quibar || {};
      if (q.estado === 'actualizado') paso('quibar', q.mysql === false ? 'aviso' : 'ok', q.mysql === false ? t('actQuibarSinBd') : t('actQuibarOk', q.documentos));
      else if (q.estado === 'apagado') paso('quibar', 'ok', t('actQuibarApagado'));
      else if (q.estado === 'no_instalado') paso('quibar', 'aviso', t('actQuibarNoInstalado'));
      else paso('quibar', 'aviso', t('actQuibarNo'));
      paso('catalogo', 'activo');
      try {
        const c = await window.OVRecargarContenido();
        paso('catalogo', 'ok', t('actCatalogoOk', c.especies));
      } catch (e) {
        console.warn('[Actualizar] catálogo:', e.message);
        paso('catalogo', 'error', t('actPasoCatalogo'));
        todoBien = false;
      }
    } finally {
      const falta = 2200 - (performance.now() - inicio);
      if (falta > 0) await esperar(falta);
      capa.querySelector('.ov-act-titulo').textContent = todoBien ? t('actFin') : t('actFinParcial');
      estado(todoBien ? t('actListo') : t('actError'));
      capa.classList.toggle('con-aviso', !todoBien);
      capa.classList.add('fin');
      await esperar(todoBien ? 1500 : 3000);
      capa.classList.remove('visible', 'fin');
      await esperar(250);
      capa.hidden = true;
      ocupado = false;
      try { resetActivity(); } catch {}
    }
  }
  window.OVActualizarSistema = actualizar;
})();
