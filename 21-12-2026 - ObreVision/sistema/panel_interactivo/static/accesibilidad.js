"use strict";
/* ObreVision 3.3 · Accesibilidad
 *
 * Tres ejes independientes que se combinan con cualquier pantalla:
 *  1. Visión: tamaño de texto por niveles (el diseño se reorganiza, no se estira),
 *     alto contraste y corrección de color para daltonismo (solo fotos/ilustraciones;
 *     la interfaz cambia a una paleta segura y nunca comunica solo con color).
 *  2. Voz: narración al tocar para baja visión (primer toque escucha, segundo elige)
 *     y acceso al "modo por voz" (modovoz.js), una pantalla dedicada donde el panel
 *     habla y la persona responde con su voz.
 *  3. Sonidos de apoyo (earcons) sintetizados con WebAudio: no requieren archivos.
 *
 * Depende de las funciones globales de app.js ($, esc, ico, state, T, tr, palette…).
 */
(() => {
  const TEXT_LEVELS = [1, 1.25, 1.5, 1.75, 2];
  const SAFE_PALETTES = {
    protan: ["#0072B2", "#E69F00", "#56B4E9", "#CC79A7", "#5F6B73", "#B95300", "#F0C808", "#364C70"],
    deutan: ["#1261A0", "#E69F00", "#56B4E9", "#9A68BC", "#5F6B73", "#B95300", "#F0C808", "#364C70"],
    tritan: ["#247845", "#BC355F", "#4F9953", "#A66C91", "#575961", "#B95300", "#E2AF30", "#263B31"],
  };
  const ORIGINAL_PALETTE = [...palette];
  Object.assign(tr.es, {
    accessTitle: "Explora a tu manera",
    accessSubtitle: "Estos ajustes se combinan entre sí y vuelven a la normalidad cuando la pantalla queda en reposo.",
    secVision: "Visión",
    secVoice: "Voz y sonido",
    secMotion: "Movimiento",
    fontSize: "Tamaño del texto",
    textSmaller: "Texto más pequeño",
    textBigger: "Texto más grande",
    highContrast: "Alto contraste",
    cvdTitle: "Ayuda para daltonismo",
    cvdNone: "Sin filtro",
    cvdProtan: "Protanopía",
    cvdDeutan: "Deuteranopía",
    cvdTritan: "Tritanopía",
    cvdProtanLong: "Protanopía: dificultad con el rojo",
    cvdDeutanLong: "Deuteranopía: dificultad con el verde",
    cvdTritanLong: "Tritanopía: dificultad con el azul",
    cvdHelp: "Ajusta los colores y refuerza bordes y símbolos. No corrige la visión del color.",
    voiceMode: "Modo por voz",
    voiceModeInfo: "Pantalla guiada por voz para personas ciegas o con baja visión: el panel habla y tú respondes con tu voz. También se activa manteniendo el dedo 5 segundos en la pantalla.",
    voiceModeBtn: "Activar modo por voz",
    screenReader: "Narración al tocar (baja visión)",
    screenReaderInfo: "Primer toque: escucha la opción. Segundo toque: selecciónala.",
    voiceRate: "Velocidad de la voz",
    voiceVolume: "Volumen",
    testVoice: "Probar voz",
    testVoiceText: "Hola. Así suena la voz de ObreVision.",
    reduceMotion: "Reducir animaciones",
    resetAll: "Restablecer todo",
    longPressHint: "Para personas ciegas: mantén el dedo 5 segundos en cualquier parte de la pantalla y se activará el modo por voz.",
    settingsInfo: "Es la misma voz de Quibar. La velocidad y el volumen también se usan en el refugio de Quibar.",
    slower: "Más lenta",
    faster: "Más rápida",
    normalSpeed: "Normal",
    vResetDone: "Ajustes restablecidos.",
  });
  Object.assign(tr.en, {
    accessTitle: "Explore your way",
    accessSubtitle: "These settings combine with each other and reset when the screen goes idle.",
    secVision: "Vision",
    secVoice: "Voice and sound",
    secMotion: "Motion",
    fontSize: "Text size",
    textSmaller: "Smaller text",
    textBigger: "Bigger text",
    highContrast: "High contrast",
    cvdTitle: "Colour-blindness aid",
    cvdNone: "No filter",
    cvdProtan: "Protanopia",
    cvdDeutan: "Deuteranopia",
    cvdTritan: "Tritanopia",
    cvdProtanLong: "Protanopia: difficulty with red",
    cvdDeutanLong: "Deuteranopia: difficulty with green",
    cvdTritanLong: "Tritanopia: difficulty with blue",
    cvdHelp: "Adjusts colours and reinforces borders and symbols. Does not correct colour vision.",
    voiceMode: "Voice mode",
    voiceModeInfo: "Voice-guided screen for blind or low-vision visitors: the panel talks and you answer with your voice (in Spanish). It also turns on by holding a finger on the screen for 5 seconds.",
    voiceModeBtn: "Turn on voice mode",
    screenReader: "Read on touch (low vision)",
    screenReaderInfo: "First tap: hear the option. Second tap: activate it.",
    voiceRate: "Speech rate",
    voiceVolume: "Volume",
    testVoice: "Test voice",
    testVoiceText: "Hello. This is how ObreVision sounds.",
    reduceMotion: "Reduce animation",
    resetAll: "Reset everything",
    longPressHint: "For blind visitors: hold a finger anywhere on the screen for 5 seconds to turn on voice mode.",
    settingsInfo: "Spanish narration uses Quibar's voice. Speed and volume also apply in Quibar's refuge.",
    slower: "Slower",
    faster: "Faster",
    normalSpeed: "Normal",
    vResetDone: "Settings reset.",
  });

  Object.assign(state, { voice: false, cvd: "none", voiceRate: 1 });

  const html = document.documentElement;

  /* ---------------- Sonidos de apoyo ---------------- */
  const customSounds = {};
  const ctx = () => window.Habla?.audioContext() || null; // contexto de audio compartido con la voz
  const EARCONS = {
    tick: [[1250], 0.035, "sine", 0.06],
    edge: [[300, 220], 0.07, "triangle", 0.11],
    activate: [[880], 0.05, "sine", 0.1],
    ok: [[660, 880, 1175], 0.11, "sine", 0.15],
    bad: [[392, 311], 0.15, "triangle", 0.11],
    win: [[523, 659, 784, 1047], 0.14, "sine", 0.15],
    hint: [[740, 740], 0.09, "sine", 0.09],
    // Modo por voz: cada momento tiene su sonido, porque la persona no ve el estado.
    enter: [[523, 784, 1047], 0.1, "sine", 0.14],
    leave: [[784, 523], 0.1, "sine", 0.12],
    turn: [[880, 1320], 0.09, "sine", 0.16],
    listen: [[1175], 0.09, "sine", 0.17],
    listenEnd: [[784], 0.08, "sine", 0.14],
    ready: [[988, 988], 0.06, "square", 0.05],
    cancel: [[440, 330], 0.08, "triangle", 0.1],
    wait: [[300], 0.05, "triangle", 0.06],
  };
  function earcon(kind) {
    const file = customSounds[kind];
    if (file) {
      try {
        const a = new Audio(file);
        a.volume = state.voiceVolume;
        a.play().catch(() => {});
        return;
      } catch {}
    }
    const def = EARCONS[kind];
    const c = def && ctx();
    if (!c) return;
    const [freqs, dur, type, gain] = def;
    if(state.voiceVolume<=0)return;
    const vol = Math.max(0.0002, gain * (state.voiceVolume ?? 0.6));
    const t0 = c.currentTime + 0.01;
    freqs.forEach((f, i) => {
      const o = c.createOscillator(),
        g = c.createGain(),
        st = t0 + i * dur * 0.85;
      o.type = type;
      o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, st);
      g.gain.exponentialRampToValueAtTime(vol, st + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0001, st + dur);
      o.connect(g).connect(c.destination);
      o.start(st);
      o.stop(st + dur + 0.03);
    });
  }
  fetch("/assets/minijuegos/sonidos/sonidos.json")
    .then((r) => (r.ok ? r.json() : {}))
    .then((cfg) => {
      const map = { ok: "acierto", bad: "error", win: "victoria" };
      for (const [k, f] of Object.entries(map)) if (cfg && cfg[f]) customSounds[k] = "/assets/minijuegos/sonidos/" + encodeURIComponent(cfg[f]);
    })
    .catch(() => {});

  /* ---------------- Voz (habla.js decide si usa la voz del servidor o la del navegador) ---------------- */
  function caption(text) {
    const el = $("#voiceCaption");
    if (el) el.textContent = text;
  }
  function speak(text) {
    text = String(text || "").trim();
    if (!text) return Promise.resolve(true);
    caption(text);
    return window.Habla ? Habla.speak(text) : Promise.resolve(false);
  }
  function stopSpeech() {
    window.Habla?.stop();
  }
  /** Anuncia solo si la narración al tocar está activa. Los juegos lo usan para sus enunciados. */
  function announce(text) {
    if (state.reader) speak(text);
  }
  const pickVoice = () => window.Habla?.pickVoice() || null;

  /* ---------------- Aplicar ajustes visuales ---------------- */
  function textLevel() {
    return state.font >= 1.75 ? "xl" : state.font >= 1.5 ? "l" : state.font >= 1.25 ? "m" : "s";
  }
  function apply() {
    html.style.setProperty("--font-scale", state.font);
    html.dataset.text = textLevel();
    html.dataset.cvd = state.cvd;
    const target = SAFE_PALETTES[state.cvd] || ORIGINAL_PALETTE;
    if (palette.some((v,i)=>v!==target[i])) palette.splice(0, palette.length, ...target);
    const bar = $("#voiceBar");
    if (bar) bar.hidden = !state.reader;
  }
  function rerenderLayout() {
    // El catálogo cambia de 3×3 a 3×2 o 2×2 según el tamaño de letra; el resto se adapta por CSS.
    if (state.scene === "home") renderHome();
    else if (state.scene === "mg") window.MiniGames?.render();
    else if (state.scene === "id") window.Identify?.render();
    if (state.detailId !== null) renderDetail(state.detail || db.birds.find((b) => b.id === state.detailId));
  }

  /* ---------------- Panel ---------------- */
  function sw(kind, label, on, info = "") {
    return `<div class="access-row ${info ? "has-info" : ""}"><div class="access-text"><span class="access-label" id="lbl-${kind}">${esc(label)}</span>${info ? `<small>${esc(info)}</small>` : ""}</div><button id="setting-${kind}" class="switch ${on ? "on" : ""}" data-action="a11yToggle" data-kind="${kind}" role="switch" aria-checked="${on}" aria-label="${esc(label)}"></button></div>`;
  }
  function renderPanel() {
    const panel = $("#accessPanel");
    if (!panel) return;
    const y = panel.scrollTop;
    const pct = Math.round(state.font * 100);
    const cvds = [
      ["none", T("cvdNone"), T("cvdNone")],
      ["protan", T("cvdProtan"), T("cvdProtanLong")],
      ["deutan", T("cvdDeutan"), T("cvdDeutanLong")],
      ["tritan", T("cvdTritan"), T("cvdTritanLong")],
    ];
    panel.innerHTML = `<div class="access-header compact"><button class="close-btn" data-action="closeAccess" aria-label="${esc(T("close"))}">${ico("x")}</button></div>
<h3 class="access-section">${ico("eye")} ${esc(T("secVision"))}</h3>
<div class="access-row"><span class="access-label">${esc(T("fontSize"))}</span><div class="scale-actions"><button data-action="a11yTextDown" aria-label="${esc(T("textSmaller"))}" ${state.font <= TEXT_LEVELS[0] ? "disabled" : ""}>A−</button><b aria-live="polite">${pct}%</b><button data-action="a11yTextUp" aria-label="${esc(T("textBigger"))}" ${state.font >= TEXT_LEVELS.at(-1) ? "disabled" : ""}>A+</button></div></div>
${sw("contrast", T("highContrast"), state.highContrast)}
<div class="access-row column"><span class="access-label">${esc(T("cvdTitle"))}</span><div class="cvd-options" role="radiogroup" aria-label="${esc(T("cvdTitle"))}">${cvds
      .map(
        ([k, short, long]) =>
          `<button class="cvd-option ${state.cvd === k ? "active" : ""}" data-action="a11yCvd" data-kind="${k}" role="radio" aria-checked="${state.cvd === k}" aria-label="${esc(long)}"><span class="cvd-swatch cvd-${k}" aria-hidden="true"></span>${esc(short)}</button>`,
      )
      .join("")}</div><small>${esc(T("cvdHelp"))}</small></div>
${sw("reader", T("screenReader"), state.reader)}
<h3 class="access-section">${ico("volume-2")} ${esc(T("secVoice"))}</h3>
<div class="access-row column voice-settings"><label class="access-label" for="rateSlider">${esc(T("voiceRate"))} <b class="voice-value" data-voice-value="rate">${voiceRateText()}</b></label><input id="rateSlider" type="range" min="0.7" max="1.4" step="0.1" value="${state.voiceRate || 1}" aria-valuetext="${voiceRateText()}">
<label class="access-label" for="voiceSlider">${esc(T("voiceVolume"))} <b class="voice-value" data-voice-value="vol">${Math.round((state.voiceVolume ?? 0.65) * 100)}%</b></label><input id="voiceSlider" type="range" min="0" max="1" step="0.05" value="${state.voiceVolume ?? 0.65}">
<button class="secondary-btn" data-action="a11yTestVoice">${ico("volume-2")} ${esc(T("testVoice"))}</button><small>${esc(T("settingsInfo"))}</small></div>
<h3 class="access-section">${ico("sparkles")} ${esc(T("secMotion"))}</h3>
${sw("motion", T("reduceMotion"), state.reduced)}
<button class="secondary-btn access-reset" data-action="a11yReset">${ico("rotate-cw")} ${esc(T("resetAll"))}</button>`;
    panel.scrollTop = y;
  }

  function voiceRateText() {
    const r = Number(state.voiceRate) || 1;
    return r < 0.95 ? `${T("slower")} (${r.toFixed(1)}×)` : r > 1.05 ? `${T("faster")} (${r.toFixed(1)}×)` : `${T("normalSpeed")} (1.0×)`;
  }
  // Muestra el valor junto al control mientras se mueve (velocidad y volumen).
  document.addEventListener("input", (e) => {
    const panel = $("#accessPanel");
    if (!panel || !panel.contains(e.target)) return;
    if (e.target.id === "rateSlider") {
      state.voiceRate = Number(e.target.value) || 1;
      const b = panel.querySelector('[data-voice-value="rate"]');
      if (b) b.textContent = voiceRateText();
      e.target.setAttribute("aria-valuetext", voiceRateText());
    } else if (e.target.id === "voiceSlider") {
      const b = panel.querySelector('[data-voice-value="vol"]');
      if (b) b.textContent = Math.round(Number(e.target.value) * 100) + "%";
    }
  });
  document.addEventListener("change", (e) => {
    if ($("#accessPanel")?.contains(e.target) && (e.target.id === "rateSlider" || e.target.id === "voiceSlider")) speak(T("testVoiceText"));
  });

  /* ---------------- Acciones ---------------- */
  function setText(delta) {
    let i = TEXT_LEVELS.findIndex((v) => Math.abs(v - state.font) < 0.01);
    if (i < 0) i = 0;
    i = Math.max(0, Math.min(TEXT_LEVELS.length - 1, i + delta));
    state.font = TEXT_LEVELS[i];
    applySettings();
    rerenderLayout();
    const panel=$("#accessPanel");
    const value=panel.querySelector('.scale-actions b');if(value)value.textContent=Math.round(state.font*100)+'%';
    panel.querySelector('[data-action="a11yTextDown"]').disabled=state.font<=TEXT_LEVELS[0];
    panel.querySelector('[data-action="a11yTextUp"]').disabled=state.font>=TEXT_LEVELS.at(-1);
    announce(`${T("fontSize")} ${Math.round(state.font * 100)}%`);
  }
  /** El modo por voz vive en modovoz.js; acá solo se enciende o apaga. */
  function setVoice(on, { silent = false } = {}) {
    if (!window.VoiceMode) return;
    if (on) {
      state.reader = false;
      delete state.armed;
      document.querySelectorAll(".reader-armed").forEach((x) => x.classList.remove("reader-armed"));
      if (state.accessOpen) openAccess();
      VoiceMode.enter();
    } else VoiceMode.exit({ silent });
  }
  function toggle(kind) {
    if (kind === "reader") {
      state.reader = !state.reader;
      if (!state.reader) {
        stopSpeech();
        delete state.armed;
      }
    } else if (kind === "motion") state.reduced = !state.reduced;
    else if (kind === "contrast") state.highContrast = !state.highContrast;
    applySettings();
    renderPanel();
  }
  function setCvd(kind) {
    state.cvd = ["protan", "deutan", "tritan"].includes(kind) ? kind : "none";
    applySettings();
    render();
    renderPanel();
  }
  function reset({ silent = false } = {}) {
    setVoice(false, { silent: true });
    Object.assign(state, {
      reader: false,
      cvd: "none",
      font: 1,
      highContrast: false,
      voiceRate: 1,
      voiceVolume: 0.65,
      reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,
    });
    delete state.armed;
    window.Habla?.clearPrefs?.(); // velocidad y volumen compartidos con el refugio vuelven a los de fábrica
    applySettings();
    if (state.accessOpen) renderPanel();
    if (!silent) speak(T("vResetDone"));
  }
  function act(action, el) {
    switch (action) {
      case "a11yTextUp":
        return setText(1);
      case "a11yTextDown":
        return setText(-1);
      case "a11yToggle":
        return toggle(el?.dataset.kind);
      case "a11yCvd":
        return setCvd(el?.dataset.kind);
      case "a11yTestVoice":
        return speak(T("testVoiceText"));
      case "a11yReset":
        reset();
        render();
        return;
      case "a11yVoiceOn":
        return setVoice(true);
    }
  }

  /* ---------------- Inicio ---------------- */
  function init() {
    document.addEventListener("input", (e) => {
      if (e.target?.id === "rateSlider") state.voiceRate = Number(e.target.value) || 1;
    });
    apply();
  }

  window.A11y = {
    apply,
    renderPanel,
    act,
    speak,
    announce,
    stopSpeech,
    earcon,
    setVoice,
    reset,
    textLevel,
    pickVoice,
    voiceActive: () => Boolean(window.VoiceMode?.active),
    // Columnas × filas del catálogo según el tamaño de letra y el alto de la pantalla.
    gridLayout: () => {
      const tall = (window.innerHeight || 1080) >= 900;
      if (state.font >= 1.75) return tall ? [2, 2] : [2, 1];
      if (state.font >= 1.5) return tall ? [2, 2] : [3, 1];
      if (state.font >= 1.25) return [3, 2];
      return catalogGrid();
    },
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
