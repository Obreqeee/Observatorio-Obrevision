/* Refugio de Quibar (asistente IA) dentro del panel interactivo.
   La casita del catálogo abre el refugio: las barras superior y lateral salen de la pantalla y la escena
   del asistente (servida por el panel en /asistente/) ocupa toda la ventana. "Volver al observatorio"
   deshace la animación. Mientras el refugio está abierto, el modo por voz y los sonidos del panel quedan
   en pausa, para que nunca haya dos programas usando el micrófono o los parlantes a la vez. */
(() => {
  'use strict';
  const html = document.documentElement;
  const ESPERA_MAX_MS = 90000;        // la primera carga de los modelos puede tardar
  const SIN_USO_MS = 180000;          // 3 min sin tocar el refugio: vuelve al catálogo
  const R = { abierto: false, ultimo: 0, capa: null, marco: null, msg: null, sub: null, reintentar: null, vigia: 0, espera: 0 };

  function crear() {
    if (R.capa) return;
    const capa = document.createElement('div');
    capa.id = 'refugioIA'; capa.className = 'refugio-ia';
    capa.setAttribute('role', 'dialog'); capa.setAttribute('aria-modal', 'true'); capa.setAttribute('aria-label', 'Refugio de Quibar, asistente');
    capa.innerHTML = '<div class="refugio-ia-cargando" role="status" aria-live="polite">'
      + '<img src="/assets/brands/refugio-quibar.webp?v=2" alt="" draggable="false">'
      + '<span class="refugio-ia-msg">Quibar está preparando su refugio…</span>'
      + '<small class="refugio-ia-sub"></small>'
      + '<button type="button" class="refugio-ia-volver" hidden>Volver al observatorio</button></div>'
      + '<iframe title="Refugio de Quibar" allow="autoplay" referrerpolicy="same-origin"></iframe>';
    document.body.appendChild(capa);
    R.capa = capa; R.marco = capa.querySelector('iframe');
    R.msg = capa.querySelector('.refugio-ia-msg'); R.sub = capa.querySelector('.refugio-ia-sub');
    R.reintentar = capa.querySelector('.refugio-ia-volver');
    R.reintentar.addEventListener('click', () => cerrar());
    R.marco.addEventListener('load', () => {
      if (R.abierto && R.marco.src.includes('/asistente/')) setTimeout(() => R.capa.classList.add('listo'), 150);
    });
  }

  async function estado() {
    const r = await fetch('/api/refugio/estado', { cache: 'no-store' });
    if (!r.ok) throw new Error('estado');
    return r.json();
  }

  function pausarPanel() {
    // Nada del panel debe sonar ni escuchar mientras habla Quibar.
    try { if (typeof state !== 'undefined' && state.voice) window.VoiceMode?.exit({ silent: true }); } catch (e) { /* */ }
    try { window.MiniGames?.stop(); } catch (e) { /* */ }
    try { if (typeof stopSong === 'function') stopSong(); } catch (e) { /* */ }
    try { window.Habla?.stop?.(); } catch (e) { /* */ }
    try { if ('speechSynthesis' in window) speechSynthesis.cancel(); } catch (e) { /* */ }
    document.querySelectorAll('audio').forEach((a) => { try { a.pause(); } catch (e) { /* */ } });
    try { if (typeof state !== 'undefined' && state.accessOpen && typeof openAccess === 'function') openAccess(); } catch (e) { /* */ }
    try { if (typeof state !== 'undefined' && state.sidebar && typeof setSidebar === 'function') setSidebar(false); } catch (e) { /* */ }
  }

  function aviso(msg, sub, conVolver) {
    R.msg.textContent = msg; R.sub.textContent = sub || ''; R.reintentar.hidden = !conVolver;
  }

  async function esperarAsistente() {
    const t0 = Date.now();
    let e = await estado();
    if (!e.instalado) { aviso('El asistente Quibar no está instalado en este equipo.', 'Falta la carpeta panel_asistente_quibar junto al panel.', true); return false; }
    if (e.modo === 'no') { aviso('El asistente Quibar está desactivado en este equipo.', '', true); return false; }
    if (!e.disponible) {
      await fetch('/api/refugio/iniciar', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-ObreVision-Refugio': '1' }, body: '{}' });
      while (R.abierto && !e.disponible && Date.now() - t0 < ESPERA_MAX_MS) {
        aviso('Quibar está despertando…', Date.now() - t0 > 8000 ? 'La primera vez del día puede tardar un poco.' : '', Date.now() - t0 > 15000);
        await new Promise((ok) => { R.espera = setTimeout(ok, 1200); });
        try { e = await estado(); } catch (err) { /* sigue esperando */ }
      }
    }
    if (!R.abierto) return false;
    if (!e.disponible) { aviso('Quibar no pudo despertar ahora.', 'Puedes seguir explorando el observatorio e intentarlo en un rato.', true); return false; }
    return true;
  }

  async function abrir() {
    if (R.abierto) return;
    crear();
    R.abierto = true; R.ultimo = Date.now();
    pausarPanel();
    R.capa.classList.remove('listo');
    aviso('Quibar está preparando su refugio…', '', false);
    html.classList.add('refugio-abriendo');
    window.OVRefugio.abierto = true;
    await new Promise((ok) => setTimeout(ok, matchMedia('(prefers-reduced-motion: reduce)').matches || html.classList.contains('ov-liviano') ? 0 : 380));
    if (!R.abierto) return;
    html.classList.add('refugio-abierto');
    html.classList.remove('refugio-abriendo');
    clearInterval(R.vigia);
    R.vigia = setInterval(() => { if (R.abierto && Date.now() - R.ultimo > SIN_USO_MS) cerrar(); }, 5000);
    let ok = false;
    try { ok = await esperarAsistente(); } catch (e) { aviso('No pude comunicarme con el asistente.', '', true); }
    if (ok && R.abierto) R.marco.src = `/asistente/?embebido=1&t=${Date.now()}`;
  }

  function cerrar() {
    if (!R.abierto) return;
    R.abierto = false;
    clearTimeout(R.espera); clearInterval(R.vigia);
    // Cierra la sesión del asistente (micrófono y audio liberados) y descarga la escena.
    fetch('/asistente/api/asistente/cerrar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"motivo":"volver"}' }).catch(() => {});
    try { R.marco.src = 'about:blank'; } catch (e) { /* */ }
    R.capa.classList.remove('listo');
    html.classList.remove('refugio-abierto');
    html.classList.add('refugio-abriendo');
    window.OVRefugio.abierto = false;
    setTimeout(() => html.classList.remove('refugio-abriendo'), 60);
    try { if (typeof resetActivity === 'function') resetActivity(); } catch (e) { /* */ }
    // Avisa al panel que el refugio se cerró (los ajustes de voz compartidos se releen).
    try { window.dispatchEvent(new CustomEvent('ov-refugio-cerrado')); } catch (e) { /* */ }
    setTimeout(() => { if (!window.VoiceMode?.active) document.querySelector('.refugio-entrada')?.focus({ preventScroll: true }); }, 450);
  }

  window.addEventListener('message', (ev) => {
    if (ev.origin !== location.origin || !ev.data || ev.data.origen !== 'refugio-quibar' || ev.source !== R.marco?.contentWindow) return;
    if (ev.data.tipo === 'volver') cerrar();
    else if (ev.data.tipo === 'modoVoz') {
      // Mantener el dedo 5 s dentro del refugio: el mismo modo para personas ciegas que en el panel (pantalla
      // limpia, todo por voz, con Quibar respondiendo las preguntas libres).
      cerrar();
      setTimeout(() => { try { window.A11y?.setVoice(true); } catch (e) { /* */ } }, 350);
    }
    else if (ev.data.tipo === 'actividad' || ev.data.tipo === 'listo') {
      R.ultimo = Date.now();
      if (ev.data.tipo === 'listo') R.capa.classList.add('listo');
    }
  });
  document.addEventListener('keydown', (ev) => { if (R.abierto && ev.key === 'Escape') { ev.stopImmediatePropagation(); cerrar(); } }, true);

  window.OVRefugio = { abierto: false, abrir, cerrar };
})();
