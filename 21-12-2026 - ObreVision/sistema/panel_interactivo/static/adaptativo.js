/* ObreVision · fluidez adaptativa y calibración (Jetson).
   Solo actúa si la página se abre con ?adaptar=1, ?medir=N o ?fps=1 (lo pone el lanzador de Linux).
   En Windows no hay parámetros y este archivo no hace nada.

   No limita los FPS ni quita funciones ni animaciones. Mide la fluidez real mientras algo se mueve
   (al tocar la pantalla, al abrir la pantalla de espera) y, si no alcanza, cambia solo lo más caro de
   dibujar en WebKitGTK por equivalentes planos (adaptativo.css):
     nivel 1: desenfoques de fondo (backdrop-filter) -> paneles algo más opacos.
     nivel 2: además, sombras por filtro (drop-shadow) de las imágenes que se animan.
   El nivel queda guardado por modo de dibujado y resolución. ?adaptar=reset vuelve a empezar. */
(() => {
  const q = new URLSearchParams(location.search);
  const adaptar = q.get('adaptar') === '1' || q.get('adaptar') === 'reset';
  const medir = Math.max(0, Math.min(120, parseInt(q.get('medir') || '0', 10) || 0));
  const render = (q.get('render') || '').replace(/[^a-z0-9-]/g, '').slice(0, 20);
  if (q.get('fps') === '1') {
    setTimeout(() => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'F8' })), 1500);
  }
  if (!adaptar && !medir) return;

  const root = document.documentElement;
  const clave = `ov-ajuste:${render || 'x'}:${screen.width}x${screen.height}`;
  let nivel = 0;
  try {
    if (q.get('adaptar') === 'reset') localStorage.removeItem(clave);
    nivel = Math.min(2, Math.max(0, parseInt(localStorage.getItem(clave) || '0', 10) || 0));
  } catch (e) { /* almacenamiento no disponible: se empieza en 0 */ }

  function aplicar(n, guardar) {
    nivel = n;
    root.classList.toggle('ov-ajuste-1', n >= 1);
    root.classList.toggle('ov-ajuste-2', n >= 2);
    if (guardar) { try { localStorage.setItem(clave, String(n)); } catch (e) { /* sin almacenamiento */ } }
  }
  if (adaptar && !medir) aplicar(nivel, false);

  function enviar(datos) {
    return fetch('/api/rendimiento', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-ObreVision-Rendimiento': '1' },
      body: JSON.stringify(Object.assign({ render, nivel, ancho: innerWidth, alto: innerHeight, dpr: devicePixelRatio }, datos)),
    }).catch(() => {});
  }

  // Cuenta cuadros con requestAnimationFrame durante 'ms'. Devuelve los intervalos entre cuadros.
  function muestrear(ms) {
    return new Promise((listo) => {
      const intervalos = []; let previo = 0; let inicio = 0;
      function cuadro(t) {
        if (!inicio) inicio = t;
        if (previo) intervalos.push(t - previo);
        previo = t;
        if (t - inicio < ms && !document.hidden) requestAnimationFrame(cuadro); else listo(intervalos);
      }
      requestAnimationFrame(cuadro);
    });
  }
  function resumen(iv) {
    if (iv.length < 8) return null;
    const orden = [...iv].sort((a, b) => a - b);
    const total = iv.reduce((a, b) => a + b, 0);
    return {
      fps: 1000 * iv.length / total,
      fps_p10: 1000 / orden[Math.floor(orden.length * 0.9)],
      fps_min: 1000 / orden[orden.length - 1],
      frame_ms: total / iv.length,
    };
  }
  const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

  // Mueve el catálogo de ida y vuelta (obliga a volver a dibujar cada cuadro, como al deslizar con el dedo).
  function moverCatalogo(ms) {
    const el = document.querySelector('.catalog-scroll');
    if (!el) return;
    const horizontal = el.scrollWidth - el.clientWidth > el.scrollHeight - el.clientHeight;
    const max = Math.max(0, horizontal ? el.scrollWidth - el.clientWidth : el.scrollHeight - el.clientHeight);
    if (!max) return;
    const t0 = performance.now();
    (function paso(t) {
      const f = ((t - t0) / 2400) % 2; const pos = max * (f < 1 ? f : 2 - f);
      if (horizontal) el.scrollLeft = pos; else el.scrollTop = pos;
      if (t - t0 < ms) requestAnimationFrame(paso);
    })(t0);
  }

  // ---------------------------------------------------------------- calibración (?medir=N)
  if (medir) {
    aplicar(0, false);
    window.addEventListener('load', async () => {
      await esperar(5000);                                  // que termine de cargar el catálogo
      const mitad = Math.max(3000, medir * 500);
      window.OVIdle?.force();                               // pantalla de espera: paisaje + aves en vuelo
      await esperar(1200);
      const reposo = resumen(await muestrear(mitad));
      document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
      await esperar(1200);
      moverCatalogo(mitad);
      const catalogo = resumen(await muestrear(mitad));
      if (reposo) await enviar(Object.assign({ tipo: 'medir-espera', segundos: mitad / 1000 }, reposo));
      if (catalogo) await enviar(Object.assign({ tipo: 'medir-catalogo', segundos: mitad / 1000 }, catalogo));
      await enviar({ tipo: 'medir-fin' });
    }, { once: true });
    return;
  }

  // ---------------------------------------------------------------- ajuste adaptativo (?adaptar=1)
  // Objetivo: al menos el 70 % de la frecuencia de la pantalla (42 FPS en 60 Hz) con cosas moviéndose.
  let hz = 60; let midiendo = false; let malos = 0; let ultima = 0;
  muestrear(1000).then((iv) => { const r = resumen(iv); if (r && r.fps > 50) hz = r.fps > 100 ? 120 : (r.fps > 70 ? 75 : 60); });

  async function evaluar(tipo) {
    if (midiendo || nivel >= 2 || document.hidden) return;
    const ahora = performance.now();
    if (ahora - ultima < 4000) return;
    midiendo = true; ultima = ahora;
    try {
      const r = resumen(await muestrear(2200));
      if (!r) return;
      if (r.fps < hz * 0.7) malos += 1; else malos = Math.max(0, malos - 1);
      if (malos >= 2) {                                    // dos mediciones seguidas bajo el objetivo
        aplicar(nivel + 1, true);
        malos = 0;
        enviar(Object.assign({ tipo: 'ajuste-' + tipo }, r));
      }
    } finally { midiendo = false; }
  }
  window.addEventListener('pointerdown', () => evaluar('toque'), { passive: true, capture: true });
  window.addEventListener('wheel', () => evaluar('rueda'), { passive: true, capture: true });
  // La pantalla de espera (aves que llegan, se van, duermen) también anima mucho: se evalúa al cambiar de fase.
  let fase = 'active';
  setInterval(() => {
    let f = 'active';
    try { f = window.OVIdle?.phase?.() || 'active'; } catch (e) { /* sin pantalla de espera */ }
    if (f !== fase) { fase = f; if (f !== 'active') evaluar('espera'); }
  }, 1500);
})();
