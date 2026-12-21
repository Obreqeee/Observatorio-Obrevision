"use strict";
/* ObreVision 3.5 · Voz del panel (un solo camino para toda la aplicación)
 *
 * La voz es la de Quibar (el asistente que corre junto al panel): el panel, el modo por voz y el
 * refugio hablan igual. Si el asistente no está, la voz local (Piper o espeak-ng). El texto
 * se pide a /api/tts y el audio se reproduce con WebAudio: así no depende del motor
 * de la ventana y el final de cada
 * frase se detecta con precisión. Si no, se usa la voz del navegador (Windows).
 *
 * Mientras suena una frase se prepara la siguiente, y las frases repetidas
 * (menús, opciones) quedan guardadas, así que la segunda vez suenan al instante.
 */
(() => {
  const H = { mode: "none", status: null, ctx: null, cache: new Map(), seq: 0, src: null };
  const synth = window.speechSynthesis;
  const hasBrowserVoice = () => Boolean(synth) && typeof SpeechSynthesisUtterance !== "undefined";
  const rate = () => state.voiceRate || 1;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  /** Contexto de audio compartido (modo por voz, sonidos de apoyo). Se activa con el primer toque. */
  function audioContext() {
    try {
      if (!H.ctx) {
        const C = window.AudioContext || window.webkitAudioContext;
        H.ctx = C ? new C() : null;
      }
      if (H.ctx?.state === "suspended") H.ctx.resume().catch(() => {});
    } catch {}
    return H.ctx;
  }
  const ready = fetch("/api/tts/status")
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null)
    .then((s) => {
      H.status = s;
      H.mode = s?.available && (window.AudioContext || window.webkitAudioContext) ? "server" : hasBrowserVoice() ? "browser" : "none";
      return H.mode;
    });

  function chunksOf(text) {
    const parts = String(text).replace(/\s+/g, " ").trim().match(/[^.!?;]+[.!?;]*/g) || [];
    const out = [];
    for (const p of parts) {
      const last = out.length - 1;
      if (last >= 0 && out[last].length + p.length < 200) out[last] += " " + p.trim();
      else out.push(p.trim());
    }
    return out.filter(Boolean);
  }
  function pickVoice() {
    if (!hasBrowserVoice()) return null;
    const voices = (synth.getVoices() || []).filter(v => v.localService === true);
    const pref = state.lang === "pt" && !state.voice ? ["pt-br","pt-pt","pt"] : state.lang === "es" || state.voice ? ["es-cl", "es-419", "es-us", "es-mx", "es-ar", "es-es", "es"] : ["en-us", "en-gb", "en"];
    for (const p of pref) {
      const v = voices.find((x) => (x.lang || "").replace("_", "-").toLowerCase().startsWith(p));
      if (v) return v;
    }
    return null;
  }

  /* ---------- Voz del servidor ---------- */
  function fetchBuffer(text) {
    const key = rate().toFixed(2) + "|" + text;
    let p = H.cache.get(key);
    if (p) {
      H.cache.delete(key);
      H.cache.set(key, p);
      return p;
    }
    p = fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-ObreVision-Voice": "1" },
      body: JSON.stringify({ text, rate: rate() }),
    })
      .then((r) => {
        if (!r.ok) throw new Error("tts " + r.status);
        return r.arrayBuffer();
      })
      .then((ab) => new Promise((resolve, reject) => audioContext().decodeAudioData(ab, resolve, reject)));
    p.catch(() => H.cache.delete(key));
    H.cache.set(key, p);
    if (H.cache.size > 160) H.cache.delete(H.cache.keys().next().value);
    return p;
  }
  function playBuffer(buf, seq) {
    return new Promise((resolve) => {
      const ctx = audioContext();
      if (!ctx || seq !== H.seq) return resolve();
      const src = ctx.createBufferSource();
      const gain = ctx.createGain();
      src.buffer = buf;
      gain.gain.value = state.voiceVolume;
      src.connect(gain).connect(ctx.destination);
      let done = false;
      const t = setTimeout(fin, buf.duration * 1000 + 800);
      function fin() {
        if (done) return;
        done = true;
        clearTimeout(t);
        if (H.src === src) H.src = null;
        resolve();
      }
      src.onended = fin;
      H.src = src;
      src.start();
    });
  }
  async function speakServer(chunks, seq) {
    let next = fetchBuffer(chunks[0]);
    for (let i = 0; i < chunks.length; i++) {
      let buf;
      try {
        buf = await next;
      } catch (e) {
        console.warn("Voz del servidor no disponible; se usa la del navegador", e);
        if (!hasBrowserVoice()) return seq === H.seq;
        return speakBrowser(chunks.slice(i), seq);
      }
      if (i + 1 < chunks.length) next = fetchBuffer(chunks[i + 1]);
      if (seq !== H.seq) return false;
      await playBuffer(buf, seq);
      if (seq !== H.seq) return false;
    }
    return true;
  }

  /* ---------- Voz del navegador ---------- */
  function speakOne(text) {
    return new Promise((resolve) => {
      const u = new SpeechSynthesisUtterance(text);
      const v = pickVoice();
      if (!v) { setTimeout(resolve, Math.min(4000, text.length * 40)); return; }
      u.voice = v;
      u.lang = v?.lang || (state.lang === "pt" && !state.voice ? "pt-BR" : state.lang === "en" && !state.voice ? "en-US" : "es-CL");
      u.volume = state.voiceVolume;
      u.rate = 0.95 * rate();
      let done = false;
      // Respaldo por si el motor no avisa el final de la frase.
      const t = setTimeout(fin, 2500 + (text.length * 80) / rate());
      function fin() {
        if (done) return;
        done = true;
        clearTimeout(t);
        resolve();
      }
      u.onend = fin;
      u.onerror = fin;
      try {
        synth.speak(u);
      } catch {
        fin();
      }
    });
  }
  async function speakBrowser(chunks, seq) {
    if (synth.speaking || synth.pending) await wait(60); // tras cancelar, algunos motores pierden la frase siguiente
    for (const c of chunks) {
      if (seq !== H.seq) return false;
      await speakOne(c);
    }
    return seq === H.seq;
  }

  function stopOutput() {
    try {
      H.src?.stop();
    } catch {}
    H.src = null;
    try {
      synth?.cancel();
    } catch {}
  }
  /** Habla el texto. Resuelve true si terminó y false si otra frase o un toque la interrumpió. */
  async function speak(text) {
    text = String(text || "").trim();
    const seq = ++H.seq;
    stopOutput();
    if (!text) return true;
    await ready;
    if (seq !== H.seq) return false;
    const chunks = chunksOf(text);
    // La voz de Quibar es en español: la narración en inglés o portugués usa la voz del navegador.
    const spanish = state.voice || state.lang === "es";
    if (H.mode === "server" && (spanish || !hasBrowserVoice())) return speakServer(chunks, seq);
    if (H.mode === "server") return speakBrowser(chunks, seq);
    if (H.mode === "browser") return speakBrowser(chunks, seq);
    await wait(Math.min(4000, text.length * 40)); // sin voz: al menos se respeta el tiempo de lectura del subtítulo
    return seq === H.seq;
  }
  function stop() {
    H.seq++;
    stopOutput();
  }
  /** Prepara en segundo plano el audio de las próximas frases (solo con voz del servidor). */
  function prefetch(texts) {
    if (H.mode !== "server") return;
    for (const t of [].concat(texts)) {
      const first = chunksOf(t || "")[0];
      if (first) fetchBuffer(first).catch(() => {});
    }
  }

  /* ---------- Ajustes de voz compartidos con el refugio de Quibar ----------
   * Velocidad y volumen se guardan en localStorage ("ov-voz"): el refugio (mismo origen, /asistente/)
   * los lee y también los cambia. Al terminar la visita (reinicio de accesibilidad) se borran. */
  const PREF = "ov-voz";
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  function savePrefs() {
    try {
      localStorage.setItem(PREF, JSON.stringify({ velocidad: clamp(Number(state.voiceRate) || 1, 0.7, 1.4), volumen: clamp(Number(state.voiceVolume ?? 0.65), 0, 1), t: Date.now() }));
    } catch {}
  }
  function loadPrefs() {
    try {
      const p = JSON.parse(localStorage.getItem(PREF) || "null");
      if (!p) return false;
      if (Number.isFinite(p.velocidad)) state.voiceRate = clamp(p.velocidad, 0.7, 1.4);
      // Sin volumen guardado (el refugio solo cambió la velocidad o volvió a lo normal): volumen normal del panel.
      state.voiceVolume = Number.isFinite(p.volumen) ? clamp(p.volumen, 0, 1) : 0.65;
      const r = document.getElementById("rateSlider"), v = document.getElementById("voiceSlider");
      if (r) r.value = state.voiceRate;
      if (v) v.value = state.voiceVolume;
      return true;
    } catch {
      return false;
    }
  }
  function clearPrefs() {
    try { localStorage.removeItem(PREF); } catch {}
  }
  clearPrefs(); // el panel parte con los ajustes de fábrica (no los de la visita anterior)
  document.addEventListener("input", (e) => {
    if (e.target?.id === "rateSlider" || e.target?.id === "voiceSlider") setTimeout(savePrefs, 0);
  });
  window.addEventListener("storage", (e) => { if (e.key === PREF) loadPrefs(); });
  window.addEventListener("ov-refugio-cerrado", loadPrefs);

  window.Habla = {
    savePrefs,
    loadPrefs,
    clearPrefs,
    speak,
    stop,
    prefetch,
    pickVoice,
    chunksOf,
    audioContext,
    ready,
    get mode() {
      return H.mode;
    },
  };
})();
