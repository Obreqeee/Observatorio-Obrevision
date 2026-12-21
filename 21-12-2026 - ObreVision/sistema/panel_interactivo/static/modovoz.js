"use strict";
/* ObreVision 3.5 · Modo por voz
 *
 * Pantalla dedicada para personas ciegas o con baja visión. El panel habla y la
 * persona responde hablando. Todo funciona sin internet.
 *
 *  - Entrar: mantener el dedo 5 s en cualquier parte (lo indica la placa en braille).
 *  - Hablar: después de un tono de "te toca", un toque en la pantalla abre el micrófono.
 *    El micrófono solo escucha en ese momento: no capta la sala ni los cantos del panel.
 *  - Volver al menú: decir "menú" o mantener el dedo 5 s (con cuenta regresiva hablada).
 *  - Salir: botón de arriba a la derecha o decir "salir"; siempre se pide confirmación.
 *  - Si nadie responde, a los 10 s se repiten las opciones; tras 3 veces, se sale solo.
 *  - Lo corto e importante (dónde estás, qué elegiste) no se interrumpe. Las opciones,
 *    las descripciones largas y los cantos se cortan con un toque.
 *
 * Cada respuesta se transcribe en el servidor local con Vosk y una lista cerrada de
 * palabras esperadas. WebView2 captura el micrófono en Windows. La voz del panel sale de habla.js (voz del
 * servidor con Piper/espeak-ng, o la del navegador). Si no hay reconocimiento o
 * micrófono, se usa un modo de toques: un toque lee la siguiente opción y mantener
 * el dedo 1 s la elige.
 */
(() => {
  const SILENCE_MS = 10000;
  const MAX_REPEATS = 3;
  const HOLD_READY_MS = 1200;
  const HOLD_COUNT_MS = 2200;
  const HOLD_MENU_MS = 5000;
  const ROUNDS = 5;
  const NUM_WORDS = ["Uno", "Dos", "Tres", "Cuatro", "Cinco", "Seis", "Siete", "Ocho", "Nueve", "Diez"];
  const ORDINALS = [
    ["uno", "primero", "primera", "1"],
    ["dos", "segundo", "segunda", "2"],
    ["tres", "tercero", "tercera", "3"],
    ["cuatro", "cuarto", "cuarta", "4"],
    ["cinco", "quinto", "quinta", "5"],
    ["seis", "sexto", "sexta", "6"],
    ["siete", "septimo", "septima", "7"],
    ["ocho", "octavo", "octava", "8"],
    ["nueve", "noveno", "novena", "9"],
    ["diez", "decimo", "decima", "10"],
  ];
  // Palabras que no sirven para distinguir una opción de otra.
  const STOP = new Set(
    "de del la el los las y a al en un una ave aves pato comun grande chileno blanca sur negro cuello que quiero por favor me gustaria lo es ese esa este esta".split(" "),
  );
  const FEMININE = new Set([3, 7, 10, 11, 13]); // tagua, huala, becacina, garza, lechuza
  const CATEGORY_WORDS = {
    1: ["acuáticas", "acuática", "agua"],
    2: ["ribera", "orilla", "orillas"],
    3: ["migratorias", "migratoria", "playeras", "playera"],
    4: ["nocturnas", "nocturna", "noche", "crepusculares"],
    5: ["rapaces", "rapaz"],
    6: ["bosque", "matorral", "bosques"],
    7: ["comunes", "común", "generalistas"],
    8: ["raras", "rara", "ocasionales"],
  };
  const GLOBAL = [
    { id: "exit", words: ["salir", "salir del modo", "terminar"] },
    { id: "menu", words: ["menú", "menú principal", "inicio", "al inicio"] },
    { id: "back", words: ["volver", "atrás", "regresar"] },
    { id: "repeat", words: ["repetir", "repite", "otra vez", "de nuevo"] },
    { id: "help", words: ["ayuda", "ayúdame", "qué puedo decir", "instrucciones"] },
    { id: "quiet", words: ["silencio", "cállate", "detente", "basta"] },
    // La voz se ajusta hablando (la persona no ve los controles): mismos valores que el refugio de Quibar.
    { id: "slower", words: ["más lento", "más despacio", "habla más lento", "lento", "despacio"] },
    { id: "faster", words: ["más rápido", "habla más rápido", "rápido"] },
    { id: "louder", words: ["más fuerte", "más volumen", "sube el volumen", "subir volumen"] },
    { id: "softer", words: ["más bajo", "más suave", "baja el volumen", "bajar volumen", "menos volumen"] },
  ];
  const STATUS = {
    speaking: "Escucha…",
    playing: "Sonando el canto…",
    turn: "Tu turno: toca la pantalla y habla",
    turnScan: "Toca para escuchar las opciones",
    listening: "Te escucho…",
    thinking: "Pensando…",
    idle: "",
  };

  const VM = {
    active: false,
    quibar: false, // el asistente Quibar está instalado: se le pueden hacer preguntas libres
    asked: 0, // preguntas libres en esta visita (la invitación a seguir preguntando se dice las primeras veces)
    quibar: false, // el asistente está instalado y activado en este equipo
    token: 0,
    node: null,
    firstTime: true,
    scan: false,
    stt: { available: false, reason: "" },
    listen: { available: false, reason: "" },
    capture: null, // "server": API de compatibilidad · "browser": graba WebView2 · null: toques
    traits: null,
    mic: null,
    actx: null,
    speaking: false,
    interruptible: true,
    listening: false,
    thinking: false,
    stopRecording: null,
    audio: null,
    silenceTimer: 0,
    repeats: 0,
    misses: 0,
    scanIdx: -1,
    game: null,
    sound: null,
    lastInput: 0,
    watchdog: 0,
    hintTimers: [],
    swallowClickUntil: 0,
  };
  const P = { id: null, x: 0, y: 0, t: 0, stage: 0, moved: false, target: null, timers: [] };
  const own = new Set(); // punteros que empezaron dentro del modo por voz

  /* ---------------- Utilidades ---------------- */
  const norm = (s) =>
    String(s || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9 ]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  const has = (said, phrase) => phrase && (" " + said + " ").includes(" " + phrase + " ");
  const birdById = (id) => db.birds.find((b) => b.id === Number(id));
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
  const art = (b) => (FEMININE.has(b.id) ? "la" : "el");
  const that = (b) => (FEMININE.has(b.id) ? "esa" : "ese");
  const ofArt = (b) => (FEMININE.has(b.id) ? "de la" : "del");
  const bname = (b) => b.name.charAt(0).toLowerCase() + b.name.slice(1);
  const callUrl = (id) => {
    const f = audioFiles[id];
    if (!f) return null;
    return f.startsWith("/") ? f : "/assets/audio/" + encodeURIComponent(f);
  };
  const withCall = () => db.birds.filter((b) => b.gameEnabled!==false && callUrl(b.id));
  const traitHas = (b, q, v) => (VM.traits?.especies?.[String(b.id)]?.[q] || []).includes(v);
  const earcon = (k) => window.A11y?.earcon(k);
  const fnv = (x) => (typeof x === "function" ? x() : x);
  function shortText(text, max = 220) {
    const t = String(text || "").replace(/\s+/g, " ").trim();
    if (t.length <= max) return t;
    const cut = t.slice(0, max);
    const dot = cut.lastIndexOf(". ");
    return (dot > 60 ? cut.slice(0, dot + 1) : cut.replace(/\s+\S*$/, "") + "…").trim();
  }
  function ago(time) {
    const d = time ? new Date(String(time).replace(" ", "T")) : null;
    if (!d || isNaN(d)) return "";
    const min = Math.round((Date.now() - d.getTime()) / 60000);
    if (min < 1) return min > -2 ? "hace un momento" : "";
    if (min < 60) return `hace ${min} ${min === 1 ? "minuto" : "minutos"}`;
    const h = Math.round(min / 60);
    return h <= 24 ? `hace ${h} ${h === 1 ? "hora" : "horas"}` : "";
  }

  /* ---------------- Pantalla ---------------- */
  const BACKGROUNDS = [...new Set(Object.values(habitatFiles))];
  let bgTimer = 0;
  let bgIndex = 0;
  let sizeObserver = null;
  function buildStage() {
    let stage = $("#voiceStage");
    if (stage?.classList.contains("vm-leaving")) {
      stage.remove();
      stage = null;
    }
    if (stage) return stage;
    stage = document.createElement("section");
    stage.id = "voiceStage";
    stage.className = "vm-stage";
    stage.setAttribute("aria-label", "Modo por voz");
    stage.innerHTML = `<div class="vm-bg" aria-hidden="true"><div class="vm-bg-layer show"></div><div class="vm-bg-layer"></div><div class="vm-blur"><div class="vm-blur-inner"><div class="vm-blur-layer show"></div><div class="vm-blur-layer"></div></div></div><div class="vm-shade"></div></div>
<div class="vm-content">
  <span class="vm-kicker">MODO POR VOZ</span>
  <h1 class="vm-title"></h1>
  <div class="vm-mic" data-state="speaking" aria-hidden="true"><span class="vm-halo"></span><span class="vm-wave"></span><span class="vm-wave"></span><div class="vm-quibar" data-anim="idle"><span class="vm-q-shadow"></span><div class="vm-q-body"><img class="vm-q-img" alt="" draggable="false" src="${quibarSrc("caminando")}"></div><div class="vm-q-fx"><span class="vm-q-z">z</span><span class="vm-q-z">Z</span><span class="vm-q-z">z</span><span class="vm-q-z">Z</span><span class="vm-q-z">z</span><span class="vm-q-note">♪</span><span class="vm-q-note">♫</span><span class="vm-q-star">★</span><span class="vm-q-star">★</span><span class="vm-q-star">★</span><span class="vm-q-dots"><i></i><i></i><i></i></span><span class="vm-q-flash"></span></div></div></div>
  <p class="vm-status" role="status"></p>
  <p class="vm-caption" aria-live="polite"></p>
  <p class="vm-heard" hidden></p>
  <ol class="vm-options"></ol>
  <div class="vm-confirm" hidden><button class="vm-yes" data-vm="yes">Sí, salir</button><button class="vm-no" data-vm="no">No, continuar</button></div>
</div>
<p class="vm-hint"></p>
<div class="vm-settings" aria-label="Ajustes de voz"><label>Velocidad <input id="rateSlider" type="range" min="0.7" max="1.4" step="0.1" value="${state.voiceRate}" aria-label="Velocidad de voz"></label><label>Volumen <input id="voiceSlider" type="range" min="0" max="1" step="0.05" value="${state.voiceVolume}" aria-label="Volumen de voz"></label></div>
<div class="vm-suspend" hidden><div class="vm-suspend-box"><span class="vm-kicker">OBREVISION · COLBÚN</span><strong>Quibar se fue a descansar</strong><span>Toca la pantalla para despertarlo</span></div></div>
<div class="vm-hold" hidden><svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="52"/><circle class="vm-hold-fill" cx="60" cy="60" r="52"/></svg><span class="vm-hold-text">Volviendo al menú…</span></div>`;
    $("#app").insertBefore(stage, $(".workspace"));
    // La zona difuminada es una copia desenfocada del fondo que se mueve en sentido contrario
    // a su ventana: funciona en cualquier motor (no depende de backdrop-filter).
    const layers = [...stage.querySelectorAll(".vm-bg-layer")];
    const blurs = [...stage.querySelectorAll(".vm-blur-layer")];
    const show = (i, file) => {
      for (const set of [layers, blurs]) {
        set[i].style.backgroundImage = `url('/assets/habitats/${file}')`;
        set[i].classList.add("show");
        set[1 - i].classList.remove("show");
      }
    };
    show(0, BACKGROUNDS[0]);
    Q.preload = QUIBAR_POSES.map((p) => Object.assign(new Image(), { src: quibarSrc(p) }));
    // La copia desenfocada debe medir lo mismo que el fondo, también si cambia el diseño o la ventana.
    syncSize();
    sizeObserver?.disconnect();
    sizeObserver = typeof ResizeObserver !== "undefined" ? new ResizeObserver(syncSize) : null;
    if (sizeObserver) sizeObserver.observe(stage);
    else window.addEventListener("resize", syncSize);
    clearInterval(bgTimer);
    bgIndex = 0;
    let front = 0;
    // Recorre los fondos de cada categoría con un fundido suave.
    bgTimer = setInterval(() => {
      // En modo liviano (Jetson) queda un solo paisaje: el fundido de pantalla completa es lo que
      // más procesador gastaba en esta pantalla.
      if (state.reduced || document.hidden || document.documentElement.classList.contains("ov-liviano")) return;
      bgIndex = (bgIndex + 1) % BACKGROUNDS.length;
      front = 1 - front;
      show(front, BACKGROUNDS[bgIndex]);
    }, 9000);
    return stage;
  }
  function syncSize() {
    const stage = $("#voiceStage");
    if (!stage) return;
    stage.style.setProperty("--vm-w", stage.clientWidth + "px");
    stage.style.setProperty("--vm-h", stage.clientHeight + "px");
  }
  function removeStage() {
    clearInterval(bgTimer);
    sizeObserver?.disconnect();
    sizeObserver = null;
    window.removeEventListener("resize", syncSize);
    $("#voiceStage")?.remove();
  }
  /* ---------------- Quibar, la mascota ----------------
   * Una imagen por pose (static/quibar) y movimientos con CSS (solo transform y opacity, livianos
   * para la Jetson). La pose sale del estado del diálogo; encima pueden ir un gesto corto
   * (saludar, celebrar, "ups") o el estado de reposo (fotos a los 50 s, siesta a los 90 s y
   * suspensión a los 2 min sin uso). No cambia la voz, los tiempos ni el micrófono. */
  const QUIBAR_POSES = ["caminando", "hablando", "saludando", "sentado", "foto", "durmiendo"];
  const IDLE_PHOTO_MS = 50000;
  const IDLE_NAP_MS = 90000;
  const IDLE_SUSPEND_MS = 120000;
  const Q = { pose: "", gesture: null, gestureTimer: 0, idle: "", context: "", talkAlt: false, talkTimer: 0, ticker: 0, busyAt: 0, suspended: false, entering: false, preload: [] };
  function quibarSrc(pose) {
    return `/quibar/quibar_${pose}.webp`;
  }
  function quibarEl() {
    return $("#voiceStage .vm-quibar");
  }
  function quibarUpdate() {
    const el = quibarEl();
    if (!el) return;
    const s = $("#voiceStage .vm-mic")?.dataset.state || "idle";
    let pose = "hablando";
    let anim = "idle";
    if (Q.entering) [pose, anim] = Q.entering === "fall" ? ["sentado", "fall"] : ["caminando", "run"];
    else if (Q.suspended || Q.idle === "sleep") [pose, anim] = ["durmiendo", "sleep"];
    else if (Q.gesture) [pose, anim] = Q.gesture;
    else if (Q.idle === "drowsy") [pose, anim] = ["sentado", "drowsy"];
    else if (Q.idle === "photo") [pose, anim] = ["foto", "photo"];
    else if (s === "speaking") [pose, anim] = Q.context === "recent" ? ["foto", "talk"] : [Q.talkAlt ? "caminando" : "hablando", "talk"];
    else if (s === "playing") [pose, anim] = ["caminando", "dance"];
    else if (s === "turn") [pose, anim] = ["sentado", "wait"];
    else if (s === "listening") [pose, anim] = ["sentado", "listen"];
    else if (s === "thinking") [pose, anim] = ["sentado", "think"];
    if (pose !== Q.pose) {
      Q.pose = pose;
      el.querySelector(".vm-q-img").src = quibarSrc(pose);
    }
    el.dataset.anim = anim;
    el.dataset.pose = pose;
  }
  /** Gesto corto que se superpone a la pose del estado: greet, celebrate, oops, wake. */
  function quibarGesture(kind, ms = 2200) {
    const poses = { greet: ["saludando", "wave"], celebrate: ["caminando", "jump"], oops: ["hablando", "shake"], wake: ["saludando", "hop"] };
    clearTimeout(Q.gestureTimer);
    Q.gesture = poses[kind] || null;
    quibarUpdate();
    Q.gestureTimer = setTimeout(() => {
      Q.gesture = null;
      quibarUpdate();
    }, ms);
  }
  /** Mientras habla alterna de vez en cuando con la pose de señalar, para que no se vea quieto. */
  function quibarTalk(on) {
    clearTimeout(Q.talkTimer);
    Q.talkAlt = false;
    if (!on) return;
    const next = () => {
      Q.talkTimer = setTimeout(() => {
        Q.talkAlt = !Q.talkAlt;
        quibarUpdate();
        next();
      }, Q.talkAlt ? 1300 : 2600 + Math.random() * 2200);
    };
    next();
  }
  /** Entrada al activar el modo: corre desde la derecha o cae desde arriba, al azar. */
  function quibarEnter() {
    Q.entering = Math.random() < 0.5 ? "run" : "fall";
    quibarUpdate();
    return new Promise((resolve) =>
      setTimeout(() => {
        Q.entering = false;
        quibarUpdate();
        resolve();
      }, state.reduced ? 0 : 1500),
    );
  }
  function setIdle(kind, status = "") {
    Q.idle = kind;
    quibarUpdate();
    if (status) {
      const el = $("#voiceStage .vm-status");
      if (el) el.textContent = status;
    }
  }
  /** Reloj del reposo: cuenta el tiempo en silencio, desde que Quibar terminó de hablar, sonar o
   * escuchar y nadie tocó la pantalla: fotos a los 50 s, siesta a los 90 s y suspensión a los 2 min. */
  function quibarTick() {
    if (!VM.active || Q.suspended || Q.entering) return;
    const now = Date.now();
    const busy = VM.speaking || VM.audio || VM.listening || VM.thinking || P.id !== null;
    if (busy && !["drowsy", "sleep"].includes(Q.idle)) {
      Q.busyAt = now;
      return;
    }
    const quiet = now - Math.max(VM.lastInput, Q.busyAt);
    if (quiet >= IDLE_SUSPEND_MS && Q.idle === "sleep") return suspend();
    if (quiet >= IDLE_NAP_MS && !["drowsy", "sleep"].includes(Q.idle)) return nap();
    if (quiet >= IDLE_PHOTO_MS && !Q.idle) setIdle("photo", "Quibar está sacando fotos…");
  }
  async function nap() {
    const tok = VM.token;
    setIdle("drowsy");
    await speak("Me voy a tomar una siesta. Si quieres seguir, toca la pantalla.", { interruptible: true });
    if (tok === VM.token && VM.active && Q.idle === "drowsy") setIdle("sleep", "Quibar está tomando una siesta…");
  }
  function suspend() {
    Q.suspended = true;
    VM.token++; // corta cualquier diálogo pendiente
    clearTimeout(VM.silenceTimer);
    stopSpeech();
    stopAudio();
    VM.stopRecording?.(false);
    VM.listening = VM.thinking = false;
    quibarTalk(false);
    const s = $("#voiceStage .vm-suspend");
    if (s) s.hidden = false;
    $("#voiceStage")?.classList.add("vm-suspended");
    quibarUpdate();
  }
  /** Despierta: desde la suspensión vuelve al menú con saludo; desde la siesta sigue donde estaba. */
  function wake() {
    const wasSuspended = Q.suspended;
    Q.suspended = false;
    Q.idle = "";
    Q.busyAt = Date.now();
    VM.lastInput = Date.now();
    const s = $("#voiceStage .vm-suspend");
    if (s) s.hidden = true;
    $("#voiceStage")?.classList.remove("vm-suspended");
    earcon("enter");
    quibarGesture("wake", 1700);
    setTimeout(() => quibarGesture("greet", 2600), 900);
    if (wasSuspended) {
      VM.firstTime = true;
      VM.game = null;
      return enterNode(mainNode);
    }
    VM.token++;
    stopSpeech();
    return speak("¡Ya desperté!", { interruptible: false }).then((ok) => ok && VM.active && VM.node && speakPrompt(VM.node));
  }
  function setState(s) {
    const stage = $("#voiceStage");
    if (!stage) return;
    const label = s === "turn" && VM.scan ? STATUS.turnScan : STATUS[s] ?? "";
    stage.querySelector(".vm-mic").dataset.state = s;
    stage.querySelector(".vm-status").textContent = label;
    quibarTalk(s === "speaking");
    quibarUpdate();
  }
  function setCaption(text) {
    const el = $("#voiceStage .vm-caption");
    if (el) el.textContent = text;
  }
  function setHeard(text) {
    const el = $("#voiceStage .vm-heard");
    if (!el) return;
    el.hidden = !text;
    el.textContent = text ? `Escuché: «${text}»` : "";
  }
  function renderNode(node) {
    const stage = $("#voiceStage");
    if (!stage) return;
    stage.querySelector(".vm-title").textContent = node.title || "";
    const opts = visibleOptions(node);
    stage.querySelector(".vm-options").innerHTML = node.confirm
      ? ""
      : opts
          .map(
            (o, i) =>
              `<li class="${i === VM.scanIdx ? "current" : ""}">${node.listStyle === "plain" ? "" : `<b>${i + 1}</b>`}<span>${esc(o.label)}</span></li>`,
          )
          .join("");
    stage.querySelector(".vm-confirm").hidden = !node.confirm;
    stage.querySelector(".vm-hint").textContent = VM.scan
      ? "Modo de toques: toca para escuchar cada opción · mantén 1 segundo para elegirla · mantén 5 segundos para volver al menú"
      : "Toca la pantalla para hablar · Di «menú» o mantén presionado 5 segundos para volver al menú";
  }
  function markScan() {
    $("#voiceStage .vm-options")
      ?.querySelectorAll("li")
      .forEach((li, i) => li.classList.toggle("current", i === VM.scanIdx));
  }

  /* ---------------- Voz del panel (habla.js: servidor o navegador) ---------------- */
  let speakSeq = 0;
  /** Habla y resuelve true si terminó, false si alguien la interrumpió. */
  async function speak(text, { interruptible = true } = {}) {
    text = String(text || "").trim();
    const seq = ++speakSeq;
    if (!text) return true;
    VM.speaking = true;
    VM.interruptible = interruptible;
    setCaption(text);
    setState("speaking");
    const ok = await Habla.speak(text);
    if (seq !== speakSeq) return false;
    VM.speaking = false;
    return ok;
  }
  function stopSpeech() {
    speakSeq++;
    VM.speaking = false;
    Habla.stop();
  }

  /* ---------------- Cantos ---------------- */
  function audioCtx() {
    VM.actx = Habla.audioContext();
    return VM.actx;
  }
  /** Reproduce el canto; pan -1 (izquierda) a 1 (derecha). Resuelve "ended" o "stopped". */
  function playCall(id, { pan = null, maxMs = 12000 } = {}) {
    stopAudio();
    const url = callUrl(id);
    if (!url) return Promise.resolve("missing");
    return new Promise((resolve) => {
      const a = new Audio(url);
      a.volume = state.voiceVolume;
      let done = false;
      const t = setTimeout(() => fin("ended"), maxMs);
      function fin(why) {
        if (done) return;
        done = true;
        clearTimeout(t);
        try {
          a.pause();
        } catch {}
        if (VM.audio?.el === a) VM.audio = null;
        resolve(why);
      }
      if (pan !== null) {
        const ctx = audioCtx();
        if (ctx?.createStereoPanner) {
          try {
            const src = ctx.createMediaElementSource(a);
            const panner = ctx.createStereoPanner();
            panner.pan.value = pan;
            src.connect(panner).connect(ctx.destination);
          } catch (e) {
            console.warn("Estéreo no disponible", e);
          }
        }
      }
      a.onended = () => fin("ended");
      a.onerror = () => fin("ended");
      VM.audio = { el: a, stop: () => fin("stopped") };
      setCaption("");
      setState("playing");
      // Si el motor bloquea la reproducción automática, se reproduce por WebAudio (el contexto ya está activo).
      a.play().catch(() => playDecoded(url, pan, maxMs, fin));
    });
  }
  const decoded = new Map();
  function playDecoded(url, pan, maxMs, fin) {
    const ctx = audioCtx();
    if (!ctx) return fin("ended");
    let p = decoded.get(url);
    if (!p) {
      p = fetch(url)
        .then((r) => r.arrayBuffer())
        .then((ab) => new Promise((ok, ko) => ctx.decodeAudioData(ab, ok, ko)));
      p.catch(() => decoded.delete(url));
      decoded.set(url, p);
      if (decoded.size > 10) decoded.delete(decoded.keys().next().value);
    }
    p.then((buf) => {
      if (!VM.audio) return fin("stopped");
      const src = ctx.createBufferSource();
      src.buffer = buf;
      let node = src;
      if (pan !== null && ctx.createStereoPanner) {
        const panner = ctx.createStereoPanner();
        panner.pan.value = pan;
        node = node.connect(panner);
      }
      const gain = ctx.createGain();
      gain.gain.value = state.voiceVolume;
      node.connect(gain).connect(ctx.destination);
      src.onended = () => fin("ended");
      const stop = VM.audio.stop;
      VM.audio.stop = () => {
        try {
          src.stop();
        } catch {}
        stop();
      };
      src.start(0, 0, maxMs / 1000);
    }).catch(() => fin("ended"));
  }
  function stopAudio() {
    VM.audio?.stop();
  }

  /* ---------------- Micrófono y reconocimiento ---------------- */
  async function checkStt() {
    try {
      const r = await fetch("/api/stt/status");
      VM.stt = r.ok ? await r.json() : { available: false, reason: "error" };
    } catch {
      VM.stt = { available: false, reason: "error" };
    }
  }
  async function checkListen() {
    try {
      const r = await fetch("/api/listen/status");
      VM.listen = r.ok ? await r.json() : { available: false, reason: "error" };
    } catch {
      VM.listen = { available: false, reason: "error" };
    }
  }
  const voiceHeaders = { "Content-Type": "application/json", "X-ObreVision-Voice": "1" };
  async function ensureMic() {
    if (VM.mic) return true;
    if (!navigator.mediaDevices?.getUserMedia) return false;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      const ctx = audioCtx();
      if (!ctx) {
        stream.getTracks().forEach((t) => t.stop());
        return false;
      }
      VM.mic = { stream, source: ctx.createMediaStreamSource(stream) };
      return true;
    } catch (e) {
      console.warn("Micrófono no disponible", e?.name || e);
      return false;
    }
  }
  function releaseMic() {
    if (!VM.mic) return;
    try {
      VM.mic.source.disconnect();
    } catch {}
    VM.mic.stream.getTracks().forEach((t) => t.stop());
    VM.mic = null;
  }
  /** Graba hasta que la persona deja de hablar. Devuelve PCM 16 kHz o null si no habló. */
  /**
   * Graba hasta que la persona deja de hablar. Devuelve PCM 16 kHz o null si no habló.
   * Pensado para salas con ruido (igual que la escucha de Quibar):
   *  - el ruido de fondo se mide siempre (percentil 30 de lo último sin voz) y se recuerda entre turnos;
   *  - la voz empieza con ~90 ms seguidos sobre el umbral (un golpe no abre la escucha);
   *  - termina con un umbral más bajo, para no cortar el final de una palabra suave;
   *  - un ruido parejo (sin el vaivén de las sílabas) se toma como ruido y cierra la escucha;
   *  - se guardan ~350 ms previos a la voz, para no perder la primera sílaba, y el silencio final se recorta.
   */
  function record({ maxMs = 8000, silenceMs = 1100, noSpeechMs = 4500 } = {}) {
    return new Promise((resolve) => {
      const ctx = VM.actx;
      const proc = ctx.createScriptProcessor(2048, 1, 1);
      const frameMs = (2048 / ctx.sampleRate) * 1000;
      const chunks = [];
      const t0 = performance.now();
      const noise = [];
      let recent = [];
      let speech = false;
      let startIdx = 0;
      let lastVoiceIdx = 0;
      let run = 0;
      let quietMs = 0;
      let steadyMs = 0;
      let voicedMs = 0;
      let done = false;
      const floor = () => (noise.length >= 5 ? [...noise].sort((a, b) => a - b)[Math.floor(noise.length * 0.3)] : VM.noiseFloor || 0.004);
      function finish(keep) {
        if (done) return;
        done = true;
        VM.stopRecording = null;
        try {
          VM.mic?.source.disconnect(proc);
          proc.disconnect();
        } catch {}
        if (noise.length >= 5) VM.noiseFloor = floor();
        if (!keep || !speech || voicedMs < 250) return resolve(null);
        const tail = Math.ceil(300 / frameMs);
        resolve(toPCM16(chunks.slice(startIdx, Math.min(chunks.length, lastVoiceIdx + 1 + tail)), ctx.sampleRate));
      }
      VM.stopRecording = finish;
      proc.onaudioprocess = (e) => {
        const d = e.inputBuffer.getChannelData(0);
        chunks.push(new Float32Array(d));
        let sum = 0;
        for (let i = 0; i < d.length; i++) sum += d[i] * d[i];
        const rms = Math.sqrt(sum / d.length);
        const now = performance.now();
        const f = floor();
        const on = Math.max(0.01, f * 3);
        const off = Math.max(0.007, f * 1.8);
        if (!speech) {
          run = rms > on ? run + 1 : 0;
          if (run * frameMs >= 90) {
            speech = true;
            startIdx = Math.max(0, chunks.length - run - Math.ceil(350 / frameMs));
            lastVoiceIdx = chunks.length - 1;
            voicedMs = run * frameMs;
          } else {
            if (rms <= on) noise.push(rms), noise.length > 80 && noise.shift();
            if (now - t0 > noSpeechMs) return finish(false);
          }
        } else {
          recent.push(rms);
          if (recent.length > Math.round(720 / frameMs)) recent.shift();
          let steady = false;
          if (recent.length * frameMs >= 600) {
            const m = recent.reduce((a, b) => a + b, 0) / recent.length;
            const sd = Math.sqrt(recent.reduce((a, b) => a + (b - m) * (b - m), 0) / recent.length);
            steady = m > 0 && sd / m < 0.2;
          }
          if (steady) {
            steadyMs += frameMs;
            noise.push(rms), noise.length > 80 && noise.shift();
          } else steadyMs = 0;
          if (rms > off && !steady) {
            quietMs = 0;
            voicedMs += frameMs;
            lastVoiceIdx = chunks.length - 1;
          } else quietMs += frameMs;
          if (quietMs >= silenceMs || steadyMs >= 900) return finish(true);
        }
        if (now - t0 > maxMs) finish(true);
      };
      VM.mic.source.connect(proc);
      proc.connect(ctx.destination); // necesario para que el procesador reciba audio; su salida es silencio
    });
  }
  function toPCM16(chunks, rate) {
    const len = chunks.reduce((a, c) => a + c.length, 0);
    const data = new Float32Array(len);
    let o = 0;
    for (const c of chunks) {
      data.set(c, o);
      o += c.length;
    }
    const ratio = rate / 16000;
    const out = new Int16Array(Math.floor(len / ratio));
    for (let i = 0; i < out.length; i++) {
      const start = Math.floor(i * ratio);
      const end = Math.max(start + 1, Math.min(len, Math.floor((i + 1) * ratio)));
      let s = 0;
      for (let j = start; j < end; j++) s += data[j];
      const v = Math.max(-1, Math.min(1, s / (end - start)));
      out[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
    }
    return out;
  }
  function toBase64(int16) {
    const bytes = new Uint8Array(int16.buffer);
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }
  async function transcribe(pcm, grammar) {
    const r = await fetch("/api/stt", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-ObreVision-Voice": "1" },
      body: JSON.stringify({ rate: 16000, audio: toBase64(pcm), grammar }),
    });
    if (r.status === 503) {
      VM.stt = { available: false, reason: (await r.json().catch(() => ({}))).reason || "unavailable" };
      const err = new Error("stt_unavailable");
      err.unavailable = true;
      throw err;
    }
    if (!r.ok) throw new Error("stt " + r.status);
    const d = await r.json();
    return { text: d.text || "", unk: Number(d.unk) || 0 };
  }
  /** Palabras que el reconocedor puede esperar en esta pantalla (vocabulario cerrado). */
  function grammarFor(node) {
    const set = new Set(["sí", "si", "no"]);
    const add = (phrase) => {
      const raw = String(phrase).toLowerCase().trim();
      if (!raw) return;
      set.add(raw);
      set.add(norm(raw));
      for (const w of raw.split(/\s+/)) if (w.length > 1) set.add(w), set.add(norm(w));
    };
    for (const o of node.options || []) (o.words || []).forEach(add);
    GLOBAL.forEach((g) => g.words.forEach(add));
    visibleOptions(node).forEach((_, i) => ORDINALS[i]?.slice(0, 3).forEach(add));
    return [...set].filter((w) => /^[a-záéíóúüñ' ]{1,60}$/.test(w)).slice(0, 400);
  }

  /* ---------------- Interpretar lo que dijo ---------------- */
  function keysOf(option) {
    if (option._keys) return option._keys;
    const strong = new Set();
    const weak = new Set();
    for (const w of option.words || []) {
      const n = norm(w);
      if (!n) continue;
      strong.add(n);
      const tokens = n.split(" ");
      if (tokens.length > 1)
        for (const t of tokens) {
          if (t.length < 3) continue;
          (STOP.has(t) ? weak : strong).add(t);
        }
    }
    option._keys = { strong: [...strong], weak: [...weak] };
    return option._keys;
  }
  function ordinalIn(said) {
    const words = said.split(" ");
    for (let i = 0; i < ORDINALS.length; i++) if (ORDINALS[i].some((w) => words.includes(w))) return i;
    return -1;
  }
  /** Busca la opción que mejor calza con lo dicho: palabras clave, número o parte del nombre. */
  function matchOption(raw, options) {
    const said = norm(raw);
    if (!said) return {};
    let best = null;
    let second = null;
    for (const o of options) {
      let score = 0;
      for (const k of keysOf(o).strong) if (has(said, k)) score += k.length + (k.includes(" ") ? 8 : 0);
      if (!score) continue;
      if (!best || score > best.score) {
        second = best;
        best = { o, score };
      } else if (!second || score > second.score) second = { o, score };
    }
    if (best) return second && second.score === best.score ? { ambiguous: [best.o, second.o] } : { option: best.o };
    const visible = options.filter((o) => !o.hidden);
    const n = ordinalIn(said);
    if (n >= 0 && n < visible.length) return { option: visible[n] };
    const weak = options.filter((o) => keysOf(o).weak.some((k) => has(said, k)));
    if (weak.length === 1) return { option: weak[0] };
    if (weak.length > 1) return { ambiguous: weak };
    return {};
  }
  function matchGlobal(said, node) {
    const taken = new Set((node.options || []).flatMap((o) => keysOf(o).strong));
    for (const g of GLOBAL) if (g.words.some((w) => !taken.has(norm(w)) && has(said, norm(w)))) return g.id;
    return null;
  }
  /**
   * @param raw  lo que reconoció la gramática cerrada (comandos)
   * @param heard.pcm  el mismo audio, por si no era un comando y hay que preguntárselo a Quibar
   * @param heard.unk  palabras que quedaron fuera de la gramática: muchas = era una pregunta libre
   */
  function handleText(raw, { pcm = null, unk = 0 } = {}) {
    if (!VM.active || !VM.node) return;
    VM.lastInput = Date.now();
    const node = VM.node;
    setHeard(raw);
    const said = norm(raw);
    const free = Boolean(pcm) && canAsk(node) && !(VM.quibarDown && Date.now() - VM.quibarDown < 60000);
    if (!said) return free && pcmSeconds(pcm) >= 0.6 ? askQuibar(pcm) : notUnderstood(!pcm);
    // Un comando dicho solo ("menú", "la tres", "más lento") se atiende al tiro. Si además hubo varias palabras
    // desconocidas ("¿qué come el cisne de cuello negro?") era una pregunta: va a Quibar.
    const g = matchGlobal(said, node);
    const res = matchOption(said, node.options || []);
    const secs = pcmSeconds(pcm);
    const looksQuestion = QUESTION.test(said) && g !== "help";
    const command = !free || unk === 0 || (!looksQuestion && secs < 2.6 && (unk === 1 || secs < 1.8));
    if (command) {
      if (g) return runGlobal(g);
      if (res.option) return choose(res.option);
      if (res.ambiguous) return ambiguous(res.ambiguous);
    }
    if (free) return askQuibar(pcm, { global: g, option: res.option });
    return notUnderstood(false);
  }
  function runGlobal(id) {
    if (id === "exit") return openExitConfirm();
    if (id === "menu") return goMenu();
    if (id === "back") return goBack();
    if (id === "repeat") return repeat();
    if (id === "help") return help();
    if (id === "quiet") {
      stopSpeech();
      stopAudio();
      return askTurn();
    }
    if (["slower", "faster", "louder", "softer"].includes(id)) return adjustVoice(id);
  }
  /** "Más lento", "más fuerte"…: cambia la voz y lo confirma con la voz nueva. Se guarda para el refugio. */
  async function adjustVoice(id) {
    const tok = VM.token;
    stopSpeech();
    let msg;
    if (id === "slower" || id === "faster") {
      const now = Number(state.voiceRate) || 1;
      const next = Math.min(1.4, Math.max(0.7, Math.round((now + (id === "faster" ? 0.1 : -0.1)) * 10) / 10));
      msg = next === now
        ? id === "faster" ? "Ya estoy hablando lo más rápido que puedo." : "Ya estoy hablando lo más lento que puedo."
        : id === "faster" ? "Listo, ahora hablo más rápido." : "Listo, ahora hablo más lento.";
      state.voiceRate = next;
    } else {
      const now = Number(state.voiceVolume ?? 0.65);
      const next = Math.min(1, Math.max(0.15, Math.round((now + (id === "louder" ? 0.15 : -0.15)) * 100) / 100));
      msg = next === now
        ? id === "louder" ? "Ese es mi volumen más alto." : "Ese es mi volumen más bajo, para que me sigas escuchando."
        : id === "louder" ? "Listo, ahora hablo más fuerte." : "Listo, ahora hablo más bajo.";
      state.voiceVolume = next;
    }
    const r = $("#rateSlider"), v = $("#voiceSlider");
    if (r) r.value = state.voiceRate;
    if (v) v.value = state.voiceVolume;
    window.Habla?.savePrefs?.();
    if (await speak(msg, { interruptible: false })) if (tok === VM.token && VM.node) speakPrompt(VM.node);
  }

  /* ---------------- Preguntas libres a Quibar ----------------
   * Un solo oído: lo que la persona dice se graba una vez. Primero se prueba como comando (Vosk, gramática
   * cerrada, rápido). Si no era un comando, ese mismo audio va al asistente Quibar: Whisper lo transcribe
   * completo, el mismo modelo de Quibar responde (con la instrucción «Modo para personas ciegas» de
   * ObreGestor) y la respuesta se dice con la misma voz de todo el modo. Sin chat ni texto en pantalla. */
  const NO_FREE = /^(who-|where-|exit$)/; // durante un juego, lo dicho es una respuesta del juego
  const QUESTION = /^(que|como|cual|cuales|donde|adonde|por que|porque|para que|cuanto|cuanta|cuantos|cuantas|cuando|quien|quienes|es verdad|sabias|cuentame|hablame|dime|explicame|me puedes|puedes|podrias|hay|existe|existen|tienen|tiene|vive|viven|come|comen)\b/;
  const canAsk = (node) => VM.quibar && !VM.scan && !NO_FREE.test(node?.id || "");
  const pcmSeconds = (pcm) => (pcm ? (pcm.byteLength ?? pcm.length * 2) / 32000 : 0);
  function pcmBase64(pcm) {
    return typeof pcm === "string" ? pcm : toBase64(pcm);
  }
  async function quibarPost(path, body) {
    const r = await fetch("/asistente/api/asistente/" + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok || data.ok === false) {
      const err = new Error(data.codigo || data.error || "asistente " + r.status);
      err.status = r.status;
      throw err;
    }
    return data;
  }
  /** Sonido suave y periódico mientras Quibar piensa (la persona no ve la pantalla). */
  function thinkingSound(on) {
    clearInterval(VM.thinkTimer);
    VM.thinkTimer = null;
    if (!on) return;
    earcon("wait");
    VM.thinkTimer = setInterval(() => VM.thinking && earcon("tick"), 1600);
  }
  /** Lo que se puede decir en esta pantalla: contexto para Whisper (acierta más las opciones). */
  function phrasesFor(node) {
    return visibleOptions(node)
      .slice(0, 8)
      .map((o) => String(o.label || "").slice(0, 60))
      .filter(Boolean);
  }
  const whisperOnly = () => VM.capture === "quibar" || (VM.capture === "browser" && !VM.stt.available);
  function startThinking() {
    VM.thinking = true;
    setState("thinking");
    thinkingSound(true);
  }
  function stopThinking() {
    thinkingSound(false);
    VM.thinking = false;
  }
  /** Whisper (del asistente) transcribe el audio que grabó el panel; luego se interpreta la frase. */
  async function askQuibar(pcm, fallback = {}) {
    const tok = VM.token;
    startThinking();
    let heard = "";
    let down = false;
    try {
      heard = (await quibarPost("escuchar", { rate: 16000, audio: pcmBase64(pcm), frases: phrasesFor(VM.node) })).texto || "";
    } catch (e) {
      console.warn("Quibar escuchar", e);
      if (e.status === 502 || e.status === 503) (VM.quibarDown = Date.now()), (down = true);
    }
    if (tok !== VM.token || !VM.active) return stopThinking();
    if (!norm(heard)) {
      stopThinking();
      if (fallback.global) return runGlobal(fallback.global);
      if (fallback.option) return choose(fallback.option);
      if (down && whisperOnly()) return switchToScan("El reconocimiento de voz no está disponible.");
      if (down) return quibarUnavailable(tok);
      return notUnderstood(true);
    }
    return heardByWhisper(heard, tok);
  }
  /**
   * Interpreta una frase completa (Whisper): un comando o una opción se atienden; una pregunta va a Quibar.
   * Durante un juego (o sin asistente) solo se aceptan comandos y opciones.
   */
  async function heardByWhisper(heard, tok = VM.token) {
    const node = VM.node;
    const said = norm(heard);
    VM.lastInput = Date.now();
    if (said) setHeard(heard);
    if (!said) {
      stopThinking();
      return notUnderstood(true);
    }
    const free = canAsk(node) && !(VM.quibarDown && Date.now() - VM.quibarDown < 60000);
    const words = said.split(" ").length;
    const question = QUESTION.test(said);
    const g = matchGlobal(said, node);
    if (g && (words <= 6 || !free)) return stopThinking(), runGlobal(g);
    if (!question || !free) {
      const r = matchOption(said, node.options || []);
      if (r.option) return stopThinking(), choose(r.option);
      if (r.ambiguous && (!free || words <= 4)) return stopThinking(), ambiguous(r.ambiguous);
    }
    if (!free) return stopThinking(), notUnderstood(false);
    if (!VM.thinking) startThinking();
    let answer = "";
    try {
      answer = (await quibarPost("preguntar", { texto: heard, cid: "vm-" + Date.now().toString(36) })).texto || "";
    } catch (e) {
      console.warn("Quibar preguntar", e);
      if (e.status === 502 || e.status === 503) VM.quibarDown = Date.now();
    }
    stopThinking();
    if (tok !== VM.token || !VM.active) return;
    VM.misses = 0;
    if (!answer.trim()) return quibarUnavailable(tok);
    VM.asked++;
    VM.lastAnswer = answer;
    const tail = VM.asked <= 2 ? " Si quieres, pregúntame otra cosa, o di «menú» para volver al inicio." : "";
    if (await speak(answer + tail)) if (tok === VM.token && VM.active) askTurn();
  }
  /** Escucha con el micrófono de Quibar: lo usa el modo por voz cuando la ventana no puede usar el micrófono. */
  async function startQuibarListening() {
    const tok = VM.token;
    clearTimeout(VM.silenceTimer);
    VM.listening = true;
    setState("listening");
    setCaption("");
    setHeard("");
    earcon("listen");
    await new Promise((r) => setTimeout(r, 220)); // que el tono no entre en la grabación
    if (tok !== VM.token || !VM.listening) return;
    VM.stopRecording = (keep) => {
      VM.stopRecording = null;
      fetch("/asistente/api/asistente/oir/detener", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ terminar: Boolean(keep) }),
      }).catch(() => {});
    };
    let res = null;
    let err = null;
    try {
      res = await quibarPost("oir", { frases: phrasesFor(VM.node) });
    } catch (e) {
      err = e;
    }
    VM.stopRecording = null;
    VM.listening = false;
    if (tok !== VM.token || !VM.active) return;
    earcon("listenEnd");
    if (err) {
      console.warn("Quibar oír", err);
      VM.micFails = (VM.micFails || 0) + 1;
      if (err.status === 502 || err.status === 503 || VM.micFails >= 3) return switchToScan("No pude usar el micrófono.");
      return notUnderstood(true);
    }
    VM.micFails = 0;
    if (!res.habla) return notUnderstood(true);
    return heardByWhisper(res.texto || "", tok);
  }
  async function quibarUnavailable(tok) {
    earcon("cancel");
    quibarGesture("oops", 1800);
    const ok = await speak("Ahora no puedo responder preguntas libres, pero sí puedo contarte de cada ave desde las opciones.");
    if (ok && tok === VM.token) speakPrompt(VM.node);
  }
  /** Al salir del modo se olvida la conversación (la memoria es solo de esta visita). */
  function endQuibarTalk() {
    thinkingSound(false);
    VM.lastAnswer = "";
    if (!VM.asked) return;
    fetch("/asistente/api/asistente/preguntar/fin", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
  }
  async function notUnderstood(empty) {
    VM.misses++;
    const tok = VM.token;
    const hint = VM.misses >= 2 ? " Puedes decir el número de la opción, o «ayuda»." : "";
    earcon("cancel");
    quibarGesture("oops", 1800);
    const ok = await speak((empty ? "No te escuché." : "No te entendí.") + hint);
    if (ok && tok === VM.token) speakPrompt(VM.node);
  }
  async function ambiguous(options) {
    const tok = VM.token;
    const visible = visibleOptions(VM.node);
    const parts = options.map((o) => {
      const i = visible.indexOf(o);
      return i >= 0 ? `${NUM_WORDS[i]}: ${o.label}` : o.label;
    });
    const allNumbered = options.every((o) => visible.includes(o));
    const ok = await speak(`Hay más de una opción parecida: ${parts.join(". ")}. ¿Cuál quieres? ${allNumbered ? "Di su número." : "Di su nombre completo."}`);
    if (ok && tok === VM.token) askTurn();
  }
  function choose(option) {
    VM.misses = 0;
    clearTimeout(VM.silenceTimer);
    stopSpeech();
    stopAudio();
    option.run();
  }

  /* ---------------- Motor de diálogo ---------------- */
  function visibleOptions(node) {
    return (node?.options || []).filter((o) => !o.hidden);
  }
  // Los textos que piden "decir" algo solo se leen cuando hay micrófono; en el modo de toques
  // se leen las opciones numeradas, que es lo que la persona va a recorrer tocando.
  function optionsSpeech(node) {
    if (node.optionsSpeech && !VM.scan) return fnv(node.optionsSpeech);
    const opts = visibleOptions(node);
    let list = "";
    if (opts.length && !node.confirm) {
      if (node.listStyle === "plain") {
        const labels = opts.map((o) => o.label.toLowerCase());
        list = labels.length > 1 ? labels.slice(0, -1).join(", ") + " o " + labels.at(-1) + "." : labels[0] + ".";
      } else list = opts.map((o, i) => `${NUM_WORDS[i]}: ${o.label}${o.extra ? ", " + o.extra : ""}.`).join(" ");
    }
    return [fnv(node.question), list, VM.scan ? "" : fnv(node.hint)].filter(Boolean).join(" ");
  }
  /**
   * Entra a una pantalla del diálogo. `factory` crea el nodo (puede ser asíncrono) o devuelve
   * null si ya redirigió. `lead` es un aviso corto que no se interrumpe (por ejemplo, la
   * respuesta del juego) y `more` un texto largo que sí se puede cortar.
   */
  async function enterNode(factory, { lead = "", more = "" } = {}) {
    if (!VM.active) return;
    const tok = ++VM.token;
    VM.lastAnswer = ""; // «repetir» vuelve a referirse a esta pantalla
    clearTimeout(VM.silenceTimer);
    stopAudio();
    stopSpeech();
    VM.stopRecording?.(false);
    const node = typeof factory === "function" ? await factory() : factory;
    if (tok !== VM.token || !VM.active || !node) return;
    node.factory = node.factory || factory;
    VM.node = node;
    Q.context = String(node.id || "").startsWith("recent") ? "recent" : "";
    VM.repeats = 0;
    VM.misses = 0;
    VM.scanIdx = -1;
    renderNode(node);
    Habla.prefetch([lead, more, fnv(node.announce), fnv(node.intro), optionsSpeech(node)]);
    if (lead && !(await speak(lead, { interruptible: false }))) return;
    if (tok !== VM.token) return;
    if (more && !(await speak(more))) return;
    if (tok !== VM.token) return;
    const announce = fnv(node.announce);
    if (announce && !(await speak(announce, { interruptible: false }))) return;
    if (tok !== VM.token) return;
    if (node.enter) {
      const go = await node.enter(tok);
      if (go === false || tok !== VM.token) return;
    }
    speakPrompt(node, { intro: true });
  }
  async function speakPrompt(node, { intro = false } = {}) {
    const tok = VM.token;
    if (intro && node.intro && !(await speak(fnv(node.intro)))) return;
    if (tok !== VM.token) return;
    const text = optionsSpeech(node);
    if (text && !(await speak(text))) return;
    if (tok !== VM.token) return;
    const after = fnv(node.after);
    if (after && !(await speak(after))) return;
    if (tok !== VM.token) return;
    askTurn();
  }
  function askTurn() {
    if (!VM.active) return;
    if (VM.node?.id === "main") VM.firstTime = false;
    earcon("turn");
    setCaption("");
    setState("turn");
    clearTimeout(VM.silenceTimer);
    VM.silenceTimer = setTimeout(onSilence, SILENCE_MS);
  }
  async function onSilence() {
    if (!VM.active || VM.listening || VM.thinking) return;
    VM.repeats++;
    const tok = VM.token;
    if (VM.repeats >= MAX_REPEATS) return; // Quibar sigue en reposo: fotos, siesta y suspensión
    if (VM.repeats === MAX_REPEATS - 1 && !(await speak(VM.scan ? "Si quieres responder, toca la pantalla." : "Si quieres responder, toca la pantalla y habla.")))
      return;
    if (tok === VM.token) speakPrompt(VM.node);
  }
  function goMenu() {
    earcon("leave");
    enterNode(mainNode);
  }
  async function goBack() {
    const parent = VM.node?.parent;
    if (parent) return enterNode(parent);
    const tok = VM.token;
    if (await speak("Ya estás en el menú principal.")) if (tok === VM.token) speakPrompt(VM.node);
  }
  async function repeat() {
    if (VM.lastAnswer) {
      // Lo último fue una respuesta de Quibar: se repite esa respuesta.
      const tok = VM.token;
      if (await speak(VM.lastAnswer)) if (tok === VM.token) askTurn();
      return;
    }
    if (VM.node?.onRepeat) return VM.node.onRepeat();
    speakPrompt(VM.node, { intro: true });
  }
  async function help() {
    const tok = VM.token;
    const text = VM.scan
      ? "Ayuda. Toca la pantalla una vez para escuchar cada opción. Cuando escuches la que quieres, mantén el dedo un segundo, hasta oír un sonido, y suelta. Para volver al menú, mantén el dedo cinco segundos. Para salir, usa el botón de arriba a la derecha."
      : `Ayuda. Cuando escuches este sonido, toca la pantalla una vez y di tu respuesta. Puedes decir el nombre o el número de una opción. También puedes decir: repetir, volver, menú o salir. Para cambiar mi voz, di: más lento, más rápido, más fuerte o más bajo.${VM.quibar ? " Y si tienes una pregunta sobre las aves, hazla con tus palabras: yo te respondo." : ""} Para volver al menú, también puedes mantener el dedo en la pantalla cinco segundos.`;
    if (await speak(text)) if (tok === VM.token) speakPrompt(VM.node);
  }

  /* ---------------- Escuchar ---------------- */
  async function startListening() {
    if (VM.capture === "server") return startServerListening();
    if (VM.capture === "quibar") return startQuibarListening();
    const tok = VM.token;
    if (!(await ensureMic())) return switchToScan("No pude usar el micrófono.");
    if (tok !== VM.token || !VM.active) return;
    clearTimeout(VM.silenceTimer);
    VM.listening = true;
    setState("listening");
    setCaption("");
    setHeard("");
    earcon("listen");
    await new Promise((r) => setTimeout(r, 170)); // que el tono no entre en la grabación
    if (tok !== VM.token || !VM.listening) return;
    const pcm = await record();
    VM.listening = false;
    if (tok !== VM.token || !VM.active) return;
    earcon("listenEnd");
    if (!pcm) return handleText("");
    if (!VM.stt.available) return askQuibar(pcm); // sin reconocedor de comandos: Whisper oye todo
    VM.thinking = true;
    setState("thinking");
    let text = "";
    let unk = 0;
    try {
      ({ text, unk } = await transcribe(pcm, grammarFor(VM.node)));
    } catch (e) {
      VM.thinking = false;
      if (e.unavailable && VM.quibar) return askQuibar(pcm); // el reconocedor de comandos falló: oye Whisper
      if (e.unavailable) return switchToScan("El reconocimiento de voz no está disponible.");
      console.warn("Reconocimiento", e);
    }
    VM.thinking = false;
    if (tok !== VM.token || !VM.active) return;
    handleText(text, { pcm, unk });
  }
  /** El servidor graba el micrófono hasta que la persona calla y devuelve el texto (compatibilidad). */
  async function startServerListening() {
    const tok = VM.token;
    clearTimeout(VM.silenceTimer);
    VM.listening = true;
    setState("listening");
    setCaption("");
    setHeard("");
    earcon("listen");
    await new Promise((r) => setTimeout(r, 170)); // que el tono no entre en la grabación
    if (tok !== VM.token || !VM.listening) return;
    VM.stopRecording = (keep) => {
      VM.stopRecording = null;
      fetch("/api/listen/stop", { method: "POST", headers: voiceHeaders, body: JSON.stringify({ cancel: !keep }) }).catch(() => {});
    };
    let res = null;
    let unavailable = false;
    try {
      const r = await fetch("/api/listen", { method: "POST", headers: voiceHeaders, body: JSON.stringify({ grammar: grammarFor(VM.node), keep: canAsk(VM.node) }) });
      if (r.status === 503) unavailable = true;
      else if (r.ok) res = await r.json();
      else console.warn("Escucha", r.status);
    } catch (e) {
      console.warn("Escucha", e);
    }
    VM.stopRecording = null;
    VM.listening = false;
    if (tok !== VM.token || !VM.active) return;
    earcon("listenEnd");
    if (unavailable) return switchToScan("El micrófono no está disponible.");
    if (!res || res.cancelled) return res?.cancelled ? undefined : handleText("");
    handleText(res.speech ? res.text || "" : "", { pcm: res.speech ? res.audio || null : null, unk: Number(res.unk) || 0 });
  }
  async function switchToScan(reason) {
    VM.scan = true;
    VM.capture = null;
    VM.listening = false;
    VM.thinking = false;
    releaseMic();
    renderNode(VM.node);
    const tok = VM.token;
    const ok = await speak(
      `${reason} Usaremos toques: toca la pantalla una vez para escuchar cada opción, y cuando escuches la que quieres, mantén el dedo un segundo y suelta.`,
    );
    if (ok && tok === VM.token) speakPrompt(VM.node);
  }

  /* ---------------- Modo de toques (sin micrófono) ---------------- */
  function scanOptions(node) {
    const list = [...visibleOptions(node)];
    if (node.onRepeat) list.push({ label: "Escuchar otra vez", run: node.onRepeat });
    if (node.parent && !node.confirm) list.push({ label: "Volver", run: goBack });
    return list;
  }
  async function scanNext(delta = 1) {
    const opts = scanOptions(VM.node);
    if (!opts.length) return speakPrompt(VM.node);
    VM.scanIdx = (VM.scanIdx + delta + opts.length) % opts.length;
    markScan();
    earcon("tick");
    const o = opts[VM.scanIdx];
    const tok = VM.token;
    if (await speak(`${o.label}${o.extra ? ", " + o.extra : ""}.`)) if (tok === VM.token) askTurn();
  }
  async function scanChoose() {
    const o = scanOptions(VM.node)[VM.scanIdx];
    if (!o) {
      const tok = VM.token;
      if (await speak("Primero toca una vez para escuchar las opciones.")) if (tok === VM.token) askTurn();
      return;
    }
    earcon("activate");
    choose(o);
  }

  /* ---------------- Pantallas del diálogo ---------------- */
  function birdOption(b, parent) {
    return { label: b.name, words: [b.name], hidden: true, run: () => enterNode(() => birdNode(b, parent)) };
  }
  function mainNode() {
    const first = VM.firstTime;
    return {
      id: "main",
      title: "¿Qué te gustaría hacer?",
      announce: first ? "¡Hola! Soy Quibar, tu guía en Angostura. Bienvenido al panel interactivo de ObreVisión." : "Menú principal.",
      question: "¿Qué te gustaría hacer?",
      options: [
        {
          label: "Saber qué aves registró hace poco el visor artificial",
          words: ["registradas", "registrada", "registro", "visor", "recientes", "reciente", "hace poco", "cámara", "avistamientos", "hoy"],
          run: () => enterNode(() => recentNode(mainNode)),
        },
        {
          label: "Conocer sobre aves de la zona",
          words: ["conocer", "aprender", "aves de la zona", "zona", "información"],
          run: () => enterNode(learnNode),
        },
        {
          label: "Jugar un minijuego de sonidos",
          words: ["jugar", "juego", "juegos", "minijuego", "sonidos"],
          run: () => enterNode(gamesNode),
        },
      ],
      after: first
        ? VM.scan
          ? "No hay reconocimiento de voz en este equipo, así que usaremos toques. Toca la pantalla una vez para escuchar cada opción. Cuando escuches la que quieres, mantén el dedo un segundo, hasta oír un sonido, y suelta."
          : "Cuando escuches este sonido, toca la pantalla una vez y dime lo que quieres." +
            (VM.quibar ? " También puedes hacerme cualquier pregunta sobre las aves." : "")
        : "",
    };
  }
  async function recentNode(parent) {
    let items = [];
    try {
      const r = await fetch("/api/recent");
      items = r.ok ? (await r.json()).items || [] : [];
    } catch {}
    const seen = new Set();
    const list = [];
    for (const it of items) {
      const b = birdById(it.id_especie);
      if (!b || seen.has(b.id)) continue;
      seen.add(b.id);
      list.push({ b, when: ago(it.time) });
      if (list.length >= 6) break;
    }
    const self = () => recentNode(parent);
    if (!list.length)
      return {
        id: "recent-empty",
        title: "Aves registradas por el visor",
        announce: "Aves registradas por el visor.",
        options: [],
        parent,
        enter: async (tok) => {
          const ok = await speak("Por ahora el visor artificial no ha registrado aves recientemente. Te llevo de vuelta.");
          if (ok && tok === VM.token) enterNode(parent);
          return false;
        },
      };
    return {
      id: "recent",
      title: "Aves registradas por el visor",
      announce: "Aves registradas por el visor.",
      intro: list.length === 1 ? "El visor artificial registró hace poco un ave." : `El visor artificial registró hace poco ${list.length} especies.`,
      question: list.length === 1 ? "¿Quieres escuchar su ficha?" : "¿De cuál quieres escuchar su ficha?",
      options: list.map(({ b, when }) => ({ label: b.name, extra: when, words: [b.name], run: () => enterNode(() => birdNode(b, self)) })),
      hint: "Di su nombre o su número.",
      parent,
    };
  }
  function learnNode() {
    return {
      id: "learn",
      title: "Conocer aves de la zona",
      announce: "Conocer aves de la zona.",
      question: "¿Qué prefieres?",
      options: [
        {
          label: "Escuchar sobre un ave al azar",
          words: ["azar", "al azar", "aleatoria", "aleatorio", "cualquiera", "sorpresa", "sorpréndeme"],
          run: () => {
            const b = pick(db.birds);
            enterNode(() => birdNode(b, learnNode, `Te tocó ${art(b)} ${bname(b)}.`));
          },
        },
        {
          label: "Las aves que registró hoy el visor",
          words: ["hoy", "registradas", "registro", "visor", "recientes", "cámara"],
          run: () => enterNode(() => recentNode(learnNode)),
        },
        {
          label: "Buscar un ave en especial",
          words: ["buscar", "busca", "especial", "específica", "elegir"],
          run: () => enterNode(searchNode),
        },
        ...db.birds.map((b) => birdOption(b, learnNode)),
      ],
      hint: "También puedes decir directamente el nombre de un ave.",
      parent: mainNode,
    };
  }
  function searchNode() {
    return {
      id: "search",
      title: "Buscar un ave",
      announce: "Buscar un ave.",
      question: "Si sabes su nombre, dímelo. Si no, elige:",
      options: [
        {
          label: "Buscar por hábitat",
          words: ["hábitat", "hábitats", "habitat", "tipo", "categoría", "grupo", "grupos", "lugar"],
          run: () => enterNode(habitatNode),
        },
        {
          label: "Reconocerla por su canto",
          words: ["canto", "sonido", "suena", "reconocer", "escuché", "escuchar"],
          run: () => enterNode(bySoundNode),
        },
        ...db.birds.map((b) => birdOption(b, searchNode)),
      ],
      parent: learnNode,
    };
  }
  function habitatNode() {
    const cats = db.categories.filter((c) => db.birds.some((b) => b.categoryId === c.id));
    return {
      id: "habitat",
      title: "Buscar por hábitat",
      announce: "Buscar por hábitat.",
      question: `Hay ${cats.length} grupos de aves. ¿Cuál quieres conocer?`,
      options: [
        ...cats.map((c) => ({ label: c.name, words: [c.name, ...(CATEGORY_WORDS[c.id] || [])], run: () => enterNode(() => categoryNode(c)) })),
        ...db.birds.map((b) => birdOption(b, habitatNode)),
      ],
      parent: searchNode,
    };
  }
  function categoryNode(cat) {
    const birds = db.birds.filter((b) => b.categoryId === cat.id);
    const self = () => categoryNode(cat);
    if (birds.length === 1) return birdNode(birds[0], habitatNode, `En ${cat.name.toLowerCase()} hay un ave: ${art(birds[0])} ${bname(birds[0])}.`);
    return {
      id: "cat-" + cat.id,
      title: cat.name,
      announce: cat.name + ".",
      question: `En este grupo hay ${birds.length} aves. ¿Cuál quieres conocer?`,
      options: birds.map((b) => ({ label: b.name, words: [b.name], run: () => enterNode(() => birdNode(b, self)) })),
      parent: habitatNode,
    };
  }
  function birdNode(b, parent, lead) {
    const self = () => birdNode(b, parent);
    async function fact(prefix, key) {
      const tok = VM.token;
      if (await speak(prefix + detailText(b, key))) if (tok === VM.token) speakPrompt(VM.node);
    }
    async function song() {
      const tok = VM.token;
      if (!callUrl(b.id)) {
        if (!(await speak("Todavía no tenemos el canto de esta ave."))) return;
      } else if ((await playCall(b.id, { maxMs: 20000 })) === "stopped") return;
      if (tok === VM.token) speakPrompt(VM.node);
    }
    return {
      id: "bird-" + b.id,
      title: b.name,
      announce: lead || b.name + ".",
      intro: `Nombre científico: ${b.scientific}. ${detailText(b, "description")}`,
      question: "¿Qué más quieres saber?",
      options: [
        { label: "Escuchar su canto", words: ["canto", "cantar", "sonido", "escuchar", "cómo suena", "suena"], run: song },
        { label: "Qué come", words: ["come", "comida", "alimentación", "alimenta", "comer"], run: () => fact("Qué come: ", "food") },
        { label: "Dónde vive", words: ["vive", "hábitat", "habitat", "dónde", "encontrar", "encuentra"], run: () => fact("Dónde vive: ", "habitat") },
        { label: "Un dato curioso", words: ["curioso", "dato", "curiosidad", "sabías"], run: () => fact("Dato curioso: ", "curiosity") },
        { label: "Elegir otra ave", words: ["otra", "otra ave", "cambiar", "más aves"], run: () => enterNode(parent || learnNode) },
      ],
      parent: parent || learnNode,
      factory: self,
    };
  }
  function bySoundNode() {
    const loop = (filter) => () => {
      let cands = withCall().filter((b) => !VM.traits || filter(b));
      if (!cands.length) cands = withCall();
      VM.sound = shuffle(cands);
      enterNode(() => soundLoopNode(0));
    };
    return {
      id: "bysound",
      title: "Reconocer un ave por su canto",
      announce: "Reconocer un ave por su canto.",
      intro: "Te haré escuchar cantos, uno por uno, hasta que reconozcas el que escuchaste.",
      question: "¿Dónde escuchaste el ave?",
      options: [
        { label: "En el agua", words: ["agua", "laguna", "lago", "río", "nadando"], run: loop((b) => traitHas(b, "donde", "nadando")) },
        { label: "En la orilla o el barro", words: ["orilla", "barro", "playa", "ribera"], run: loop((b) => traitHas(b, "donde", "orilla")) },
        {
          label: "En el bosque o el campo",
          words: ["bosque", "matorral", "arbustos", "árboles", "campo"],
          run: loop((b) => traitHas(b, "donde", "bosque") || traitHas(b, "donde", "campo")),
        },
        { label: "De noche", words: ["noche", "oscuro", "atardecer"], run: loop((b) => traitHas(b, "momento", "noche")) },
        { label: "No lo sé", words: ["no sé", "no lo sé", "ni idea", "cualquiera", "todas", "todos"], run: loop(() => true) },
      ],
      parent: searchNode,
    };
  }
  function soundLoopNode(i) {
    const list = VM.sound || [];
    const c = list[i];
    if (!c) return soundEndNode();
    const play = async () => {
      const tok = VM.token;
      const r = await playCall(c.id, { maxMs: 12000 });
      if (tok === VM.token && r !== "stopped") speakPrompt(VM.node);
    };
    return {
      id: "sound-" + i,
      title: `Canto ${i + 1} de ${list.length}`,
      announce: `Canto ${NUM_WORDS[i]?.toLowerCase() || i + 1} de ${list.length}.`,
      enter: async (tok) => tok === VM.token && (await playCall(c.id, { maxMs: 12000 })) !== "stopped",
      question: "¿Es el que escuchaste?",
      options: [
        {
          label: "Sí, es este",
          words: ["sí", "es este", "es ese", "ese", "este", "esa", "correcto", "eso"],
          run: () => enterNode(() => birdNode(c, bySoundNode, `¡Lo encontraste! Es el canto ${ofArt(c)} ${bname(c)}.`)),
        },
        {
          label: "No, el siguiente",
          words: ["siguiente", "no", "otro", "próximo", "sigue"],
          run: () => enterNode(() => soundLoopNode(i + 1)),
        },
      ],
      optionsSpeech: "¿Es el que escuchaste? Di sí, siguiente, o repetir.",
      onRepeat: play,
      parent: bySoundNode,
    };
  }
  function soundEndNode() {
    return {
      id: "sound-end",
      title: "Fin de los cantos",
      announce: "Esos fueron todos los cantos de ese grupo.",
      question: "¿Quieres escucharlos otra vez?",
      options: [
        { label: "Sí, otra vez", words: ["sí", "otra vez", "de nuevo", "repetir"], run: () => enterNode(() => soundLoopNode(0)) },
        { label: "No, buscar de otra forma", words: ["no", "buscar", "otra forma"], run: () => enterNode(searchNode) },
      ],
      optionsSpeech: "¿Quieres escucharlos otra vez? Di sí o no.",
      parent: bySoundNode,
    };
  }

  /* ---------------- Juegos de sonidos ---------------- */
  function gamesNode() {
    return {
      id: "games",
      title: "Minijuegos de sonidos",
      announce: "Minijuegos de sonidos.",
      question: "¿Cuál quieres jugar?",
      options: [
        {
          label: "Quién canta",
          extra: "escucha un canto y adivina qué ave es",
          words: ["quién", "quién canta", "adivina", "adivinar"],
          run: startWho,
        },
        {
          label: "Dónde canta",
          extra: "con audífonos, descubre si el ave canta a tu izquierda, al centro o a tu derecha",
          words: ["dónde", "dónde canta", "audífonos", "lado", "lados"],
          run: startWhere,
        },
      ],
      parent: mainNode,
    };
  }
  function starsText(n) {
    return `${n === 1 ? "Ganaste una estrella" : `Ganaste ${n} estrellas`}.`;
  }
  function startWho() {
    const pool = shuffle(withCall()).slice(0, ROUNDS);
    VM.game = {
      kind: "who",
      idx: 0,
      score: 0,
      max: pool.length * 3,
      rounds: pool.map((b) => ({ b, opts: shuffle([b, ...shuffle(db.birds.filter((x) => x.gameEnabled!==false && x.id !== b.id)).slice(0, 2)]), attempts: 0, removed: [] })),
    };
    enterNode(whoRoundNode);
  }
  function whoRoundNode() {
    const g = VM.game;
    const r = g.rounds[g.idx];
    const remaining = r.opts.filter((o) => !r.removed.includes(o.id));
    const replay = async () => {
      const tok = VM.token;
      if ((await playCall(r.b.id)) !== "stopped" && tok === VM.token) speakPrompt(VM.node);
    };
    return {
      id: `who-${g.idx}-${r.removed.length}`,
      title: `¿Quién canta? · Ronda ${g.idx + 1} de ${g.rounds.length}`,
      announce: r.removed.length ? "" : `Ronda ${NUM_WORDS[g.idx].toLowerCase()} de ${g.rounds.length}. Escucha.`,
      enter: async (tok) => tok === VM.token && (await playCall(r.b.id)) !== "stopped",
      question: "¿Quién canta?",
      options: remaining.map((o) => ({ label: o.name, words: [o.name], run: () => whoAnswer(o) })),
      hint: "Para escucharlo otra vez, di repetir.",
      onRepeat: replay,
      parent: gamesNode,
    };
  }
  function whoAnswer(o) {
    const g = VM.game;
    const r = g.rounds[g.idx];
    if (o.id !== r.b.id) {
      r.attempts++;
      r.removed.push(o.id);
      earcon("bad");
      quibarGesture("oops", 1800);
      const left = r.opts.filter((x) => !r.removed.includes(x.id));
      if (left.length > 1) return enterNode(whoRoundNode, { lead: `No, ${that(o)} es ${art(o)} ${bname(o)}.`, more: "Escucha otra vez." });
    }
    const stars = Math.max(1, 3 - r.attempts);
    g.score += stars;
    earcon("ok");
    if (o.id === r.b.id) quibarGesture("celebrate", 2200);
    const lead = o.id === r.b.id ? `¡Sí! Es ${art(r.b)} ${bname(r.b)}.` : `No, ${that(o)} es ${art(o)} ${bname(o)}. Cantaba ${art(r.b)} ${bname(r.b)}.`;
    const more = `${shortText(detailText(r.b, "curiosity") || detailText(r.b, "description"), 180)} ${starsText(stars)}`;
    g.idx++;
    enterNode(g.idx < g.rounds.length ? whoRoundNode : gameEndNode, { lead, more });
  }
  const ZONES = {
    left: { label: "Izquierda", words: ["izquierda", "izquierdo", "a la izquierda"], pan: -0.95, say: "a la izquierda" },
    center: { label: "Centro", words: ["centro", "medio", "al centro", "al medio", "frente", "adelante"], pan: 0, say: "al centro" },
    right: { label: "Derecha", words: ["derecha", "derecho", "a la derecha"], pan: 0.95, say: "a la derecha" },
  };
  function startWhere() {
    const pool = shuffle(withCall()).slice(0, ROUNDS);
    VM.game = {
      kind: "where",
      idx: 0,
      score: 0,
      max: pool.length * 3,
      rounds: pool.map((b) => ({ b, zone: pick(Object.keys(ZONES)), attempts: 0, removed: [] })),
    };
    enterNode(whereRoundNode);
  }
  function whereRoundNode() {
    const g = VM.game;
    const r = g.rounds[g.idx];
    const play = () => playCall(r.b.id, { pan: ZONES[r.zone].pan });
    const replay = async () => {
      const tok = VM.token;
      if ((await play()) !== "stopped" && tok === VM.token) speakPrompt(VM.node);
    };
    return {
      id: `where-${g.idx}-${r.removed.length}`,
      title: `¿Dónde canta? · Ronda ${g.idx + 1} de ${g.rounds.length}`,
      announce: r.removed.length
        ? ""
        : `Ronda ${NUM_WORDS[g.idx].toLowerCase()} de ${g.rounds.length}.${g.idx === 0 ? " Si tienes audífonos, póntelos." : ""} Escucha.`,
      enter: async (tok) => tok === VM.token && (await play()) !== "stopped",
      question: "¿Por dónde canta?",
      options: Object.entries(ZONES)
        .filter(([z]) => !r.removed.includes(z))
        .map(([z, info]) => ({ label: info.label, words: info.words, run: () => whereAnswer(z) })),
      listStyle: "plain",
      hint: "O di repetir para escucharlo otra vez.",
      onRepeat: replay,
      parent: gamesNode,
    };
  }
  function whereAnswer(zone) {
    const g = VM.game;
    const r = g.rounds[g.idx];
    if (zone !== r.zone) {
      r.attempts++;
      r.removed.push(zone);
      earcon("bad");
      quibarGesture("oops", 1800);
      if (Object.keys(ZONES).length - r.removed.length > 1)
        return enterNode(whereRoundNode, { lead: "No, no canta por ese lado.", more: "Escucha otra vez." });
    }
    const stars = Math.max(1, 3 - r.attempts);
    g.score += stars;
    earcon("ok");
    if (zone === r.zone) quibarGesture("celebrate", 2200);
    const lead = zone === r.zone ? `¡Muy bien! Cantaba ${ZONES[r.zone].say}.` : `Cantaba ${ZONES[r.zone].say}.`;
    const more = `Era ${art(r.b)} ${bname(r.b)}. ${starsText(stars)}`;
    g.idx++;
    enterNode(g.idx < g.rounds.length ? whereRoundNode : gameEndNode, { lead, more });
  }
  function gameEndNode() {
    const g = VM.game;
    const ratio = g.max ? g.score / g.max : 0;
    const msg =
      ratio >= 0.8
        ? "¡Tienes un oído de pajarero!"
        : ratio >= 0.5
          ? "¡Muy bien! Tu oído se está entrenando."
          : "¡Buen comienzo! Cada vez que juegues, reconocerás más cantos.";
    return {
      id: "game-end",
      title: "¡Juego terminado!",
      announce: "¡Terminaste el juego!",
      intro: `Ganaste ${g.score} de ${g.max} estrellas. ${msg}`,
      question: "¿Qué quieres hacer ahora?",
      options: [
        { label: "Jugar otra vez", words: ["otra vez", "de nuevo", "jugar otra vez", "jugar", "repetir"], run: () => (g.kind === "who" ? startWho() : startWhere()) },
        { label: "Elegir otro juego", words: ["otro juego", "otro", "cambiar", "elegir"], run: () => enterNode(gamesNode) },
      ],
      hint: "También puedes decir menú.",
      parent: gamesNode,
    };
  }

  /* ---------------- Salir con confirmación ---------------- */
  function openExitConfirm() {
    if (VM.node?.id === "exit") return;
    const back = VM.node?.factory || mainNode;
    enterNode({
      id: "exit",
      title: "¿Salir del modo por voz?",
      announce: "¿Quieres salir del modo por voz?",
      question: VM.scan ? "Toca para escuchar las opciones." : "Toca la pantalla y di sí para salir, o no para continuar.",
      options: [
        { label: "Sí, salir", words: ["sí", "salir", "claro", "bueno"], run: () => exit() },
        { label: "No, continuar", words: ["no", "continuar", "seguir", "cancelar"], run: () => enterNode(back) },
      ],
      confirm: true,
      parent: back,
    });
  }

  /* ---------------- Toques y teclado ---------------- */
  function idleVisible() {
    const idle = $("#idleScreen");
    return idle && !idle.hidden;
  }
  const intercepting = () => VM.active && !state.exitOpen && !idleVisible();
  function swallow(e) {
    e.stopPropagation();
    if (e.cancelable && e.type !== "pointerdown") e.preventDefault();
  }
  function clearHold() {
    P.timers.forEach(clearTimeout);
    P.timers = [];
    const hold = $("#voiceStage .vm-hold");
    if (hold) hold.hidden = true;
  }
  function showHold() {
    const hold = $("#voiceStage .vm-hold");
    if (!hold) return;
    hold.hidden = false;
    const fill = hold.querySelector(".vm-hold-fill");
    fill.style.animation = "none";
    void fill.getBoundingClientRect();
    fill.style.animation = "";
    hold.querySelector(".vm-hold-text").textContent = "Volviendo al menú…";
  }
  function onDown(e) {
    if (e.target?.closest?.(".vm-settings")) { VM.lastInput=Date.now(); resetActivity(); return; }
    if (!intercepting()) return;
    own.add(e.pointerId);
    swallow(e);
    VM.lastInput = Date.now();
    resetActivity();
    if (P.id !== null) return;
    Object.assign(P, { id: e.pointerId, x: e.clientX, y: e.clientY, t: performance.now(), stage: 0, moved: false });
    P.target = e.target?.closest?.("[data-vm], #accessBtn") || null;
    if (Q.suspended || Q.idle === "sleep" || Q.idle === "drowsy") return; // el toque solo despierta
    P.timers = [
      setTimeout(() => {
        P.stage = 1;
        if (VM.scan) earcon("ready");
      }, HOLD_READY_MS),
      setTimeout(() => {
        P.stage = 2;
        showHold();
        stopAudio();
        speak("Volviendo al menú.", { interruptible: false });
      }, HOLD_COUNT_MS),
      setTimeout(() => earcon("tick"), 3200),
      setTimeout(() => earcon("tick"), 4200),
      setTimeout(() => {
        P.stage = 3;
        clearHold();
        goMenu();
      }, HOLD_MENU_MS),
    ];
  }
  function onMove(e) {
    if (e.target?.closest?.(".vm-settings")) { VM.lastInput=Date.now(); resetActivity(); return; }
    if (!own.has(e.pointerId) || !VM.active) return;
    swallow(e);
    if (e.pointerId === P.id && !P.moved && Math.hypot(e.clientX - P.x, e.clientY - P.y) > 40 && P.stage < 2) {
      P.moved = true;
      clearHold();
    }
  }
  function onUp(e) {
    if (e.target?.closest?.(".vm-settings")) { VM.lastInput=Date.now(); resetActivity(); return; }
    if (!own.has(e.pointerId)) return; // el toque que activó el modo termina normalmente en la app
    own.delete(e.pointerId);
    if (!VM.active) return;
    swallow(e);
    // Si este toque sale del modo, su "click" no debe llegar a lo que quede debajo.
    VM.swallowClickUntil = Date.now() + 700;
    if (e.pointerId !== P.id) return;
    const { stage, moved, target } = P;
    clearHold();
    P.id = null;
    if (e.type === "pointercancel") return;
    if (Q.suspended || Q.idle === "sleep" || Q.idle === "drowsy") return wake();
    if (Q.idle) setIdle(""); // estaba sacando fotos: vuelve a la pose normal y sigue el toque
    if (moved || stage >= 3) return;
    if (stage === 2) {
      // Soltó durante la cuenta regresiva: se cancela y sigue donde estaba.
      stopSpeech();
      earcon("cancel");
      return speakPrompt(VM.node);
    }
    if (stage === 1 && VM.scan) return scanChoose();
    if (target?.id === "accessBtn") return openExitConfirm();
    if (target?.dataset.vm && VM.node?.confirm) return choose(VM.node.options[target.dataset.vm === "yes" ? 0 : 1]);
    onTap();
  }
  /** Un toque: corta lo interrumpible y abre el micrófono (o lee la siguiente opción). */
  function onTap() {
    VM.lastInput = Date.now();
    VM.repeats = 0;
    if (VM.listening) return VM.stopRecording?.(true); // otro toque = "terminé de hablar"
    if (VM.thinking) return earcon("wait");
    if (VM.speaking && !VM.interruptible) return earcon("wait");
    clearTimeout(VM.silenceTimer);
    stopSpeech();
    stopAudio();
    if (VM.scan) return scanNext(1);
    startListening();
  }
  function blockEvent(e) {
    if (e.target?.closest?.(".vm-settings")) { VM.lastInput=Date.now(); resetActivity(); return; }
    const late = e.type === "click" && Date.now() < VM.swallowClickUntil;
    if (!intercepting() && !late) return;
    e.stopPropagation();
    if (e.cancelable && (e.type === "click" || e.type === "contextmenu" || e.type === "dblclick")) e.preventDefault();
  }
  function onKey(e) {
    if (e.target?.closest?.(".vm-settings")) { VM.lastInput=Date.now(); resetActivity(); return; }
    if (!intercepting()) return;
    if (Q.suspended || Q.idle === "sleep" || Q.idle === "drowsy") {
      e.preventDefault();
      e.stopPropagation();
      return wake();
    }
    if (Q.idle) setIdle("");
    const k = e.key;
    let handled = true;
    if (k === " " || k === "Enter") onTap();
    else if (k === "Escape") VM.node?.id === "exit" ? choose(VM.node.options[1]) : openExitConfirm();
    else if (k === "Backspace" || k === "Home") goMenu();
    else if (k === "ArrowRight" || k === "ArrowDown") scanNext(1);
    else if (k === "ArrowLeft" || k === "ArrowUp") scanNext(-1);
    else if (/^[1-9]$/.test(k)) {
      const o = (VM.scan ? scanOptions(VM.node) : visibleOptions(VM.node))[Number(k) - 1];
      if (o) choose(o);
    } else if (!(e.ctrlKey || e.metaKey)) handled = false;
    if (handled) {
      e.preventDefault();
      e.stopPropagation();
      VM.lastInput = Date.now();
      resetActivity();
    }
  }

  /* ---------------- Entrar y salir ---------------- */
  /** Aviso mientras se mantiene el dedo para activar el modo (desde app.js). */
  function holdHint(on) {
    VM.hintTimers.forEach(clearTimeout);
    VM.hintTimers = [];
    if (!on) {
      if (!VM.active) Habla.stop();
      return;
    }
    Habla.audioContext(); // el dedo en la pantalla es un gesto: deja el audio habilitado
    Habla.speak("Mantén presionado para activar el modo por voz.");
    for (let t = 0; t < 3500; t += 700) VM.hintTimers.push(setTimeout(() => earcon("tick"), t));
  }
  async function enter() {
    if (VM.active) return;
    holdHint(false);
    VM.active = true;
    VM.firstTime = true;
    VM.lastInput = Date.now();
    state.voice = true;
    window.MiniGames?.stop();
    stopSong();
    if (state.roulette) closeRoulette();
    if (state.detailId !== null) closeDetail();
    if (state.accessOpen) openAccess();
    VM.previousLanguage=state.lang;
    if (state.lang !== "es") {
      state.lang = "es"; // el diálogo y el modelo de voz están en español
      render();
    }
    state.gameMode = "voice";
    Object.assign(Q, { gesture: null, idle: "", context: "", suspended: false, busyAt: Date.now() });
    buildStage();
    document.documentElement.classList.add("vm-on");
    const entrance = quibarEnter();
    updateAppLanguage();
    $("#voiceStage .vm-title").textContent = "Activando el modo por voz…";
    setState("thinking");
    audioCtx();
    earcon("enter");
    const [traits, refugio] = await Promise.all([
      window.Identify?.load?.() || null,
      fetch("/api/refugio/estado", { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
      window.MiniGames?.loadConfig?.(), checkStt(), checkListen(), Habla.ready,
    ]);
    if (!VM.active) return;
    VM.traits = traits;
    VM.quibar = Boolean(refugio?.instalado && refugio.modo !== "no");
    // Windows: captura en WebView2 y solicita permiso al entrar.
    // Quién escucha: 1) el micrófono del equipo con Vosk (Jetson); 2) la ventana del panel (WebView2), con Vosk
    // para los comandos y Whisper de Quibar para lo demás, o solo Whisper si falta Vosk; 3) el micrófono de
    // Quibar (el mismo del refugio) si la ventana no puede usar el micrófono; 4) toques.
    const quibarUp = VM.quibar && Boolean(refugio?.disponible || refugio?.iniciando);
    if (VM.listen.available) VM.capture = "server";
    else if ((VM.stt.available || quibarUp) && (await ensureMic())) VM.capture = "browser";
    else if (quibarUp) VM.capture = "quibar";
    else VM.capture = null;
    VM.scan = !VM.capture;
    if (!VM.active) return;
    clearInterval(VM.watchdog);
    VM.watchdog = setInterval(() => {
      // Red de seguridad por si el diálogo queda trabado (sin hablar ni pasar a reposo) 6 minutos
      // sin toques. No actúa en el reposo de Quibar: duerme hasta que alguien toque la pantalla.
      if (VM.active && !Q.suspended && !Q.idle && Date.now() - Math.max(VM.lastInput, Q.busyAt) > 360000) exit({ silent: true });
    }, 15000);
    clearInterval(Q.ticker);
    Q.ticker = setInterval(quibarTick, 1000);
    await entrance;
    if (!VM.active) return;
    quibarGesture("greet", 3800);
    enterNode(mainNode);
  }
  function exit({ silent = false } = {}) {
    if (!VM.active) return;
    VM.active = false;
    endQuibarTalk();
    VM.asked = 0;
    VM.token++;
    clearTimeout(VM.silenceTimer);
    clearInterval(VM.watchdog);
    clearHold();
    P.id = null;
    own.clear();
    stopAudio();
    stopSpeech();
    VM.stopRecording?.(false);
    VM.listening = VM.thinking = false;
    releaseMic();
    VM.node = null;
    VM.game = null;
    state.voice = false;
    if(VM.previousLanguage)state.lang=VM.previousLanguage;
    if (state.gameMode === "voice") state.gameMode = null;
    clearInterval(Q.ticker);
    clearTimeout(Q.gestureTimer);
    quibarTalk(false);
    Object.assign(Q, { gesture: null, idle: "", suspended: false, entering: false });
    const stage = $("#voiceStage");
    if (!silent && stage && !state.reduced) {
      // Se despide y sale corriendo; la pantalla del modo se quita al terminar la animación.
      stage.classList.add("vm-leaving");
      stage.querySelector(".vm-quibar")?.setAttribute("data-anim", "leave");
      const img = stage.querySelector(".vm-q-img");
      if (img) img.src = quibarSrc("caminando");
      setTimeout(() => {
        if (VM.active) return;
        document.documentElement.classList.remove("vm-on");
        removeStage();
      }, 900);
    } else {
      document.documentElement.classList.remove("vm-on");
      removeStage();
    }
    render();
    resetActivity();
    earcon("leave");
    if (!silent) window.A11y?.speak("Saliste del modo por voz.");
  }

  function init() {
    // Las poses de Quibar se cargan de antemano: así la entrada no espera a ninguna imagen.
    Q.preload = QUIBAR_POSES.map((p) => Object.assign(new Image(), { src: quibarSrc(p) }));
    const opts = { capture: true, passive: false };
    window.addEventListener("pointerdown", onDown, opts);
    window.addEventListener("pointermove", onMove, opts);
    window.addEventListener("pointerup", onUp, opts);
    window.addEventListener("pointercancel", onUp, opts);
    for (const t of ["click", "dblclick", "mousedown", "mouseup", "touchstart", "touchmove", "touchend", "contextmenu", "wheel"])
      window.addEventListener(t, blockEvent, opts);
    window.addEventListener("keydown", onKey, true);
  }

  window.VoiceMode = {
    enter,
    exit,
    holdHint,
    /** Entrega texto como si la persona lo hubiera dicho (útil para pruebas y teclados externos). */
    handle: handleText,
    matchOption,
    norm,
    get active() {
      return VM.active;
    },
    /** Quién escucha: "server", "browser", "quibar" o null (toques). Útil para el diagnóstico. */
    get capture() {
      return VM.capture;
    },
    get node() {
      return VM.node;
    },
    get scan() {
      return VM.scan;
    },
    get game() {
      return VM.game;
    },
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
