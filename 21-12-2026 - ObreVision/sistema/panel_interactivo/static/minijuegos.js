"use strict";
/* ObreVision 3.4 · Minijuegos para niños
 *
 *  - ¿Dónde está el ave?  Observación: encontrar un ave escondida en su hábitat.
 *  - Zoom misterioso      Detalle: una foto muy ampliada se aleja; adivinar antes da más estrellas.
 *  - ¿Quién canta?        Escucha: asociar un canto con el ave que lo produce.
 *
 * Sesiones cortas (5 rondas), anónimas y sin estado entre visitantes. Nunca hay
 * "perdiste": un error descarta una opción y se sigue intentando.
 * Para personas ciegas, los juegos de sonido equivalentes viven en el modo por voz (modovoz.js).
 *
 * Contenido reemplazable sin programar, en contenido/assets/minijuegos/:
 *   donde_esta/escenas.json + fotos · zoom/fotos.json + fotos · canto/cantos.json + audios · sonidos/sonidos.json
 */
(() => {
  const ROUNDS = 5;
  // La dificultad seleccionada por el Guía afecta a la duración de la partida.
  function roundsFor(kind){
    const difficulty = gameConfig(kind)?.difficulty || 'media';
    return {facil:3,media:5,dificil:7}[difficulty] || ROUNDS;
  }
  function whereLimitMs(){
    const n=Number(gameConfig('where')?.timeLimitSeconds);
    return n>=10 && n<=180 ? Math.round(n*1000):35000;
  }
  const BASE = "/assets/minijuegos/";
  const ZOOM_LEVELS = [4.2, 3, 2.1, 1.45, 1];
  const ZOOM_POINTS = [5, 4, 3, 2, 1];
  const ZOOM_STEP_MS = 4500;
  const WHERE_HINT_MS = 12000;

  const GEN_SIZES = [16, 13.5, 11.5, 10, 8.5]; // ancho del ave en % de la escena, de fácil a difícil
  const GEN_COVER = [0, 0.18, 0.28, 0.36, 0.42]; // fracción inferior tapada por vegetación

  Object.assign(tr.es, {
    kidsGames: "PARA EXPLORADORES",
    kidsGamesHint: "Juegos cortos para mirar, escuchar y descubrir",
    challengeGames: "DESAFÍOS",
    challengeGamesHint: "Para quienes ya saben bastante de aves",
    whereGame: "¿Dónde está el ave?",
    whereGameDesc: "Busca al ave escondida en su hábitat antes de que se acabe el tiempo.",
    zoomGame: "Zoom misterioso",
    zoomGameDesc: "Una foto muy de cerca se va alejando. ¡Adivina antes y gana más estrellas!",
    songGame: "¿Quién canta?",
    songGameDesc: "Escucha el canto y toca al ave que lo hace.",
    visualOnly: "Juego visual: necesita ver la pantalla.",
    round: "RONDA",
    stars: "Estrellas",
    loadingGame: "Preparando el juego…",
    whereFind: "¡Encuentra al ave escondida!",
    whereFindHelp: "Toca la foto donde creas que está.",
    whereMiss: "¡Ahí no está! Sigue buscando.",
    whereHint: "Pista",
    whereHintText: "Pista: busca",
    whereTimeout: "¡Aquí estaba!",
    whereFound: "¡La encontraste!",
    zoneLeftShort: "izquierda",
    zoneCenterShort: "centro",
    zoneRightShort: "derecha",
    zoneTop: "arriba",
    zoneMiddle: "en el medio",
    zoneBottom: "abajo",
    zoomPrompt: "¿Qué ave se esconde aquí?",
    zoomWorth: "Vale",
    zoomHelp: "¡Adivina antes de que la foto se aleje del todo!",
    zoomOut: "Alejar más",
    zoomWrong: "No es",
    zoomRight: "¡Adivinaste!",
    songPrompt: "¿Quién canta?",
    songHelp: "Escucha y toca al ave que hace ese sonido.",
    songListen: "Escuchar el canto",
    songListening: "Sonando…",
    songWrongA: "Ese es el",
    songWrongB: "pero no es quien canta. ¡Intenta otra vez!",
    songRight: "¡Sí! Canta el",
    listenAgain: "Escuchar su canto",
    next: "Siguiente",
    seeResults: "Ver resultados",
    resultsTitle: "¡Aventura completada!",
    resultsGreat: "¡Eres un gran observador o una gran observadora!",
    resultsGood: "¡Muy bien! Tus ojos y oídos de pajarero están despertando.",
    resultsStart: "¡Buen comienzo! Cada visita aprendes algo nuevo.",
    resultsMet: "Hoy conociste a",
    playAgain: "Jugar otra vez",
    otherGame: "Otro juego",
    starsOf: "de",
    calibrateOn: "Calibración activa: toca la foto para obtener coordenadas.",
    calibrateOff: "Calibración desactivada.",
  });
  Object.assign(tr.en, {
    kidsGames: "FOR EXPLORERS",
    kidsGamesHint: "Short games to look, listen and discover",
    challengeGames: "CHALLENGES",
    challengeGamesHint: "For people who already know a lot about birds",
    whereGame: "Where is the bird?",
    whereGameDesc: "Find the bird hiding in its habitat before time runs out.",
    zoomGame: "Mystery zoom",
    zoomGameDesc: "A close-up photo slowly zooms out. Guess early to earn more stars!",
    songGame: "Who is singing?",
    songGameDesc: "Listen to the call and tap the bird that makes it.",
    visualOnly: "Visual game: requires seeing the screen.",
    round: "ROUND",
    stars: "Stars",
    loadingGame: "Getting the game ready…",
    whereFind: "Find the hidden bird!",
    whereFindHelp: "Tap the photo where you think it is.",
    whereMiss: "Not there! Keep looking.",
    whereHint: "Hint",
    whereHintText: "Hint: look",
    whereTimeout: "Here it was!",
    whereFound: "You found it!",
    zoneLeftShort: "left",
    zoneCenterShort: "centre",
    zoneRightShort: "right",
    zoneTop: "at the top",
    zoneMiddle: "in the middle",
    zoneBottom: "at the bottom",
    zoomPrompt: "Which bird is hiding here?",
    zoomWorth: "Worth",
    zoomHelp: "Guess before the photo zooms all the way out!",
    zoomOut: "Zoom out",
    zoomWrong: "It is not the",
    zoomRight: "You guessed it!",
    songPrompt: "Who is singing?",
    songHelp: "Listen and tap the bird that makes that sound.",
    songListen: "Play the call",
    songListening: "Playing…",
    songWrongA: "That is the",
    songWrongB: "but it is not the one singing. Try again!",
    songRight: "Yes! It is the",
    listenAgain: "Hear its call",
    next: "Next",
    seeResults: "See results",
    resultsTitle: "Adventure complete!",
    resultsGreat: "You are a great observer!",
    resultsGood: "Well done! Your birdwatching eyes and ears are waking up.",
    resultsStart: "Great start! Every visit you learn something new.",
    resultsMet: "Today you met",
    playAgain: "Play again",
    otherGame: "Another game",
    starsOf: "of",
    calibrateOn: "Calibration on: tap the photo to get coordinates.",
    calibrateOff: "Calibration off.",
  });

  const M = { token: 0, kind: null, phase: "idle", rounds: [], idx: 0, score: 0, max: 0, met: [], timers: [], calibrate: false };
  const announce = (text, opts) => window.A11y?.announce(text, opts);
  const earcon = (k) => window.A11y?.earcon(k);
  const birdById = (id) => db.birds.find((b) => b.id === Number(id));
  const pick = (arr, n) => shuffle(arr).slice(0, n);
  const json = (path) =>
    fetch(BASE + path)
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null);

  /* ---------------- Contenido configurable ---------------- */
  let configPromise = null;
  function loadConfig() {
    if (!configPromise)
      configPromise = Promise.all([fetch("/api/game-content/where/escenas",{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null), fetch("/api/game-content/zoom/fotos",{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null), json("canto/cantos.json")]).then(([e, z, c]) => {
        const cantos = (c && c.cantos) || {};
        // Los cantos nuevos también quedan disponibles en la ficha de cada especie.
        for (const [id, file] of Object.entries(cantos))
          if (file && String(file).trim() && !audioFiles[Number(id)]) { /* sonidos administrados por MySQL */ }
        return { escenas: Array.isArray(e?.escenas) ? e.escenas : [], zoom: (z && z.fotos) || {} };
      });
    return configPromise;
  }
  function preload(src) {
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve({ ok: true, w: img.naturalWidth, h: img.naturalHeight });
      img.onerror = () => resolve({ ok: false });
      img.src = src;
    });
  }
  function shortText(text, max = 190) {
    const t = String(text || "").replace(/\s+/g, " ").trim();
    if (t.length <= max) return t;
    const cut = t.slice(0, max);
    const dot = cut.lastIndexOf(". ");
    return (dot > 60 ? cut.slice(0, dot + 1) : cut.replace(/\s+\S*$/, "") + "…").trim();
  }
  function zoneWords(x, y) {
    const h = x < 0.34 ? T("zoneLeftShort") : x > 0.66 ? T("zoneRightShort") : T("zoneCenterShort");
    const v = y < 0.4 ? T("zoneTop") : y > 0.66 ? T("zoneBottom") : T("zoneMiddle");
    return `${v}, ${state.lang === "pt" ? (h === T("zoneCenterShort") ? "no " : "à ") : state.lang === "es" ? (h === T("zoneCenterShort") ? "al " : "a la ") : "on the "}${h}`;
  }

  /* ---------------- Construcción de rondas ---------------- */
  // Fondos donde cada grupo de aves puede esconderse. El de "raras u ocasionales" es un cielo,
  // por eso esas aves usan las lagunas. Se evita repetir el fondo de la ronda anterior.
  const WHERE_BACKGROUNDS = { 1: [1, 0, "recent"], 2: [2, "recent"], 3: [3], 4: [4], 5: [5], 6: [6], 7: [7, 0], 8: [0, "recent"] };
  function whereBackground(bird, previous) {
    const keys = WHERE_BACKGROUNDS[bird.categoryId] || [0];
    const files = keys.map(habitatUrl).filter(Boolean);
    const fresh = files.filter((f) => !String(previous || "").endsWith(f));
    const list = fresh.length ? fresh : files;
    return list[Math.floor(Math.random() * list.length)] || habitatUrl(0);
  }
  async function buildWhere(cfg) {
    const rounds = [];
    const used = new Set();
    for (const s of shuffle(cfg.escenas)) {
      if (rounds.length >= roundsFor(M.kind)) break;
      const bird = birdById(s.especie);
      if (!bird || !birdInGame(bird,'where') || (!s.imagen && !s.id_recurso) || !Number.isFinite(+s.x) || !Number.isFinite(+s.y)) continue;
      const src = managedResource(s.id_recurso) || (s.imagen ? BASE + "donde_esta/" + encodeURIComponent(s.imagen) : null);
      if (!src) continue;
      const info = await preload(src);
      if (!info.ok) continue;
      used.add(bird.id);
      rounds.push({
        type: "where",
        bird,
        src,
        custom: true,
        aspect: info.w / info.h,
        x: +s.x,
        y: +s.y,
        radius: Number(s.radio) > 0 ? +s.radio : 0.07,
        hintText: s.pista || "",
        maxPts: 3,
      });
    }
    const pool = shuffle(db.birds.filter((b) => birdInGame(b,'where')&&!used.has(b.id)));
    while (rounds.length < roundsFor(M.kind) && pool.length) {
      const bird = pool.shift();
      const level = rounds.length;
      const src = whereBackground(bird, rounds.at(-1)?.src);
      const [bg, art] = await Promise.all([preload(src), preload(bird.image)]);
      const aspect = bg.ok ? bg.w / bg.h : 4 / 3;
      const birdAspect = art.ok ? art.h / art.w : 1.1; // alto/ancho de la ilustración
      const w = GEN_SIZES[level] / 100;
      const h = w * birdAspect * aspect; // alto del ave como fracción del alto de la escena
      const x = w / 2 + 0.05 + Math.random() * (1 - w - 0.1);
      const y = Math.max(0.42 + h / 2, Math.min(0.9 - h / 2, 0.55 + Math.random() * 0.25));
      rounds.push({
        type: "where",
        bird,
        src,
        custom: false,
        aspect,
        x,
        y,
        w,
        h,
        radius: 0.55 * Math.max(w, w * birdAspect),
        cover: GEN_COVER[level],
        flip: Math.random() < 0.5 ? -1 : 1,
        maxPts: 3,
      });
    }
    return rounds;
  }
  async function buildZoom(cfg) {
    const birds = pick(db.birds.filter(b=>birdInGame(b,M.kind)), roundsFor(M.kind));
    const options = (bird) => shuffle([bird, ...pick(db.birds.filter((b) => birdInGame(b,M.kind)&&b.id !== bird.id), 3)]).map((b) => b.id);
    const rounds = await Promise.all(
      birds.map(async (bird) => {
        const custom=cfg.zoom[bird.id];
        let src = custom && typeof custom === "object" ? managedResource(custom.id_recurso) : (custom ? BASE + "zoom/" + encodeURIComponent(custom) : null);
        if (src && !(await preload(src)).ok) src = null;
        if (bird.gamePhotoId || !src) {
          try {
            const r = await fetch(`/api/species/${bird.id}`);
            const d = r.ok ? await r.json() : null;
            const chosen=d?.photos?.find(p=>Number(p.id)===Number(bird.gamePhotoId));
            src = chosen?.url || src || d?.photos?.[0]?.url || null;
          } catch {}
        }
        if (!src || !(await preload(src)).ok) src = bird.image;
        return {
          type: "zoom",
          bird,
          src,
          ox: 38 + Math.random() * 24,
          oy: 34 + Math.random() * 26,
          options: options(bird),
          maxPts: ZOOM_POINTS[0],
        };
      }),
    );
    return rounds;
  }
  async function buildSong() {
    // Never ask visitors to identify a missing recording.
    const candidates=db.birds.filter(b=>birdInGame(b,'song')&&audioFiles[b.id]);
    const available=await Promise.all(candidates.map(async b=>{try{const response=await fetch(songUrl(b.id),{method:'HEAD',cache:'no-store'});return response.ok?b:null;}catch{return null;}}));
    return pick(
      available.filter(Boolean),
      roundsFor(M.kind),
    ).map((bird) => ({
      type: "song",
      bird,
      options: shuffle([bird, ...pick(db.birds.filter((b) => birdInGame(b,M.kind)&&b.id !== bird.id), 2)]).map((b) => b.id),
      maxPts: 3,
    }));
  }

  /* ---------------- Ciclo de juego ---------------- */
  function later(fn, ms) {
    const token = M.token;
    const id = setTimeout(() => {
      if (token === M.token && state.scene === "mg") fn();
    }, ms);
    M.timers.push(id);
    return id;
  }
  function clearTimers() {
    M.timers.forEach(clearTimeout);
    M.timers = [];
  }
  async function start(kind) {
    if (!["where", "zoom", "song"].includes(kind) || !db.birds.length || !gameAvailable(kind)) return;
    stop();
    stopSong();
    if (state.roulette) closeRoulette();
    if (state.detailId !== null) closeDetail();
    const token = ++M.token;
    Object.assign(M, { kind, phase: "loading", rounds: [], idx: 0, score: 0, max: 0, met: [],startedAt:Date.now() });
    state.scene = "mg";
    state.gameMode = "mg-" + kind;
    render();
    resetActivity();
    configPromise = null; // recoger cambios nuevos publicados por ObreGestor
    const cfg = await loadConfig();
    if (token !== M.token) return;
    let rounds;
    if (kind === "where") rounds = await buildWhere(cfg);
    else if (kind === "zoom") rounds = await buildZoom(cfg);
    else rounds = await buildSong();
    if (token !== M.token) return;
    M.rounds = rounds;
    M.max = rounds.reduce((a, r) => a + r.maxPts, 0);
    if (!rounds.length) {
      M.phase = kind === "song" ? "unavailable" : "done";
      return render();
    }
    beginRound();
  }
  function stop() {
    M.token++;
    clearTimers();
    M.phase = "idle";
    M.calibrate = false;
  }
  function round() {
    return M.rounds[M.idx];
  }
  function beginRound() {
    clearTimers();
    const r = round();
    r.st = { level: 0, attempts: 0, misses: 0, done: false, won: false, pts: 0, disabled: [], hint: false, hintUsed: false, t0: Date.now() };
    M.phase = "play";
    render();
    resetActivity();
    if (r.type === "where") {
      later(() => showHint(false), WHERE_HINT_MS);
      later(() => finishRound(false), whereLimitMs());
      announce(`${T("whereFind")} ${T("whereFindHelp")}`);
    } else if (r.type === "zoom") {
      scheduleZoom();
      announce(T("zoomPrompt"));
    } else if (r.type === "song") {
      announce(T("songHelp"));
      later(() => playRoundSong(), 350);
    }
  }
  function scheduleZoom() {
    later(() => {
      const r = round();
      if (!r || r.st.done || r.st.level >= ZOOM_LEVELS.length - 1) return;
      setLevel(r.st.level + 1);
      scheduleZoom();
    }, ZOOM_STEP_MS);
  }
  function setLevel(level) {
    const r = round();
    r.st.level = Math.min(level, ZOOM_LEVELS.length - 1);
    const img = $(".mg-zoom-img");
    if (img) img.style.transform = `scale(${ZOOM_LEVELS[r.st.level]})`;
    const worth = $(".mg-worth b");
    if (worth) worth.textContent = "★ " + ZOOM_POINTS[r.st.level];
    const btn = $('[data-action="mgZoomOut"]');
    if (btn && r.st.level >= ZOOM_LEVELS.length - 1) btn.disabled = true;
  }
  function starsFor(r) {
    const st = r.st;
    if (r.type === "where") {
      const secs = (Date.now() - st.t0) / 1000;
      let base = secs <= 7 ? 3 : secs <= 16 ? 2 : 1;
      if (st.hintUsed) base = Math.min(base, 2);
      return Math.max(1, base - Math.floor(st.misses / 3));
    }
    if (r.type === "zoom") return Math.max(1, ZOOM_POINTS[st.level] || 1);
    return Math.max(1, 3 - st.attempts);
  }
  function finishRound(won) {
    const r = round();
    if (!r || r.st.done) return;
    logInteraction("juego_respuesta",{game:M.kind,bird:r.bird.id,result:won?"correcto":"incorrecto",durationMs:Math.min(1000000,Date.now()-r.st.t0)});
    clearTimers();
    r.st.done = true;
    r.st.won = won;
    r.st.pts = won ? starsFor(r) : 0;
    M.score += r.st.pts;
    if (!M.met.includes(r.bird.id)) M.met.push(r.bird.id);
    if (r.type === "zoom") r.st.level = ZOOM_LEVELS.length - 1;
    earcon(won ? "ok" : "hint");
    render();
    const n = name(r.bird);
    const msg =
      r.type === "where"
        ? `${won ? T("whereFound") : T("whereTimeout")} ${n}.`
        : r.type === "song"
          ? `${T("songRight")} ${n}.`
          : `${T("zoomRight")} ${n}.`;
    announce(`${msg} ${revealFact(r)} ${r.st.pts ? `${r.st.pts} ${T("stars").toLowerCase()}.` : ""}`);
  }
  function next() {
    if (!round()?.st?.done) return;
    stopSong();
    M.idx++;
    if (M.idx >= M.rounds.length) {
      M.phase = "done";
      logInteraction("juego_fin",{game:M.kind,result:"finalizado",durationMs:Math.min(1000000,Date.now()-M.startedAt)});
      clearTimers();
      earcon("win");
      render();
      announce(`${T("resultsTitle")} ${M.score} ${T("stars").toLowerCase()} ${T("starsOf")} ${M.max}. ${resultMessage()}`);
      return;
    }
    beginRound();
  }
  function resultMessage() {
    const ratio = M.max ? M.score / M.max : 0;
    return T(ratio >= 0.8 ? "resultsGreat" : ratio >= 0.5 ? "resultsGood" : "resultsStart");
  }
  function revealFact(r) {
    const b = r.bird;
    if (r.type === "where") return shortText(detailText(b, "habitat") || detailText(b, "curiosity"));
    return shortText(detailText(b, "curiosity") || detailText(b, "description"));
  }

  /* ---------------- Interacciones ---------------- */
  function showHint(manual) {
    const r = round();
    if (!r || r.type !== "where" || r.st.done || r.st.hint) return;
    r.st.hint = true;
    if (manual) r.st.hintUsed = true;
    const scene = $(".mg-scene");
    if (scene && !scene.querySelector(".mg-hint-ring")) scene.insertAdjacentHTML("beforeend", hintRing(r));
    const btn = $('[data-action="mgHint"]');
    if (btn) btn.disabled = true;
    const text = r.hintText || `${T("whereHintText")} ${zoneWords(r.x, r.y)}.`;
    const box = $(".mg-hint-text");
    if (box) box.textContent = text;
    earcon("hint");
    announce(text);
  }
  function hintRing(r) {
    const d = Math.min(0.42, r.radius * 2 * 3.2);
    return `<span class="mg-hint-ring" aria-hidden="true" style="left:${r.x * 100}%;top:${r.y * 100}%;width:${d * 100}%"></span>`;
  }
  function onSceneClick(e) {
    const r = round();
    if (!r || r.type !== "where" || r.st.done) return;
    const scene = e.currentTarget;
    const rect = scene.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / rect.width,
      ny = (e.clientY - rect.top) / rect.height;
    resetActivity();
    if (M.calibrate) {
      const txt = `"x": ${nx.toFixed(3)}, "y": ${ny.toFixed(3)}`;
      navigator.clipboard?.writeText(txt).catch(() => {});
      showToast(txt);
      return;
    }
    const dx = nx - r.x,
      dy = (ny - r.y) * (rect.height / rect.width);
    if (Math.hypot(dx, dy) <= r.radius) return finishRound(true);
    r.st.misses++;
    earcon("bad");
    const mark = document.createElement("span");
    mark.className = "mg-miss";
    mark.setAttribute("aria-hidden", "true");
    mark.style.left = nx * 100 + "%";
    mark.style.top = ny * 100 + "%";
    mark.textContent = "✕";
    scene.appendChild(mark);
    setTimeout(() => mark.remove(), 1300);
    const box = $(".mg-hint-text");
    if (box && !r.st.hint) box.textContent = T("whereMiss");
    if (r.st.misses >= 3) showHint(false);
  }
  function pickOption(choice) {
    const r = round();
    if (!r || r.st.done) return;
    const id = r.options[choice];
    if (id === undefined || r.st.disabled.includes(id)) return;
    resetActivity();
    if (id === r.bird.id) return finishRound(true);
    r.st.attempts++;
    r.st.disabled.push(id);
    earcon("bad");
    const wrong = birdById(id);
    if (r.type === "zoom") {
      announce(`${T("zoomWrong")} ${name(wrong)}.`);
      setLevel(r.st.level + 1);
      render();
    } else {
      render();
      announce(`${T("songWrongA")} ${name(wrong)}, ${T("songWrongB")}`);
    }
  }
  /* ---------------- Audio ---------------- */
  function songUrl(id) {
    const f = audioFiles[id];
    if (!f) return null;
    return f.startsWith("/") ? f : "/assets/audio/" + encodeURIComponent(f);
  }
  function playRoundSong(id = round()?.bird.id) {
    const src = songUrl(id);
    if (!src) return showToast(T("noSound"));
    const p = $("#songPlayer");
    p.pause();
    p.src = src;
    p.currentTime = 0;
    p.volume = state.voiceVolume;
    p.play().catch(() => showToast(T("noSound")));
  }
  // Barras animadas mientras suena el canto principal.
  const player = $("#songPlayer");
  if (player?.addEventListener) {
    const sync = () => document.querySelectorAll(".mg-song-btn").forEach((b) => b.classList.toggle("is-playing", !player.paused && !player.ended));
    for (const ev of ["play", "playing", "pause", "ended", "emptied"]) player.addEventListener(ev, sync);
  }

  /* ---------------- Render ---------------- */
  function title() {
    if (state.lang==='es' && gameConfig(M.kind)?.title) return gameConfig(M.kind).title;
    if (M.kind === "where") return T("whereGame");
    if (M.kind === "zoom") return T("zoomGame");
    return T("songGame");
  }
  function header(subtitle) {
    return `<div class="scene-header">${sceneHeading(title(), subtitle, T("kidsGames"))}<button class="secondary-btn" data-action="games">${ico("arrow-left")}${esc(T("exit"))}</button></div>`;
  }
  function starRow(n, max) {
    return Array.from({ length: max }, (_, i) => `<span class="${i < n ? "on" : ""}">★</span>`).join("");
  }
  function progress() {
    const done = M.idx + (round()?.st?.done ? 1 : 0);
    return `<div class="score-line"><span class="game-step">${esc(T("round"))} ${M.idx + 1} ${esc(T("of"))} ${M.rounds.length}</span><span class="mg-score" data-voice-label="${esc(T("stars"))}: ${M.score}">★ ${M.score}</span></div><div class="score-track"><span style="width:${(done / Math.max(1, M.rounds.length)) * 100}%"></span></div>`;
  }
  function revealCard(r) {
    const won = r.st.won;
    const kicker =
      r.type === "where" ? (won ? T("whereFound") : T("whereTimeout")) : r.type === "song" ? T("songRight") : T("zoomRight");
    return `<div class="mg-reveal" role="status"><img src="${r.bird.image}" alt=""><div><span class="mg-reveal-kicker">${esc(kicker)}</span><h3>${esc(name(r.bird))}</h3><i>${esc(r.bird.scientific)}</i><p>${esc(revealFact(r))}</p><div class="mg-earned" data-voice-label="${r.st.pts} ${esc(T("stars"))}">${starRow(r.st.pts, r.maxPts)}</div></div></div>`;
  }
  function revealActions(r) {
    const last = M.idx + 1 >= M.rounds.length;
    return `<div class="game-answers mg-answers">${audioFiles[r.bird.id] ? `<button class="secondary-btn" data-action="mgListen">${ico("volume-2")}${esc(T("listenAgain"))}</button>` : "<span></span>"}<button class="primary-btn" data-action="mgNext">${esc(last ? T("seeResults") : T("next"))} ${ico("arrow-right")}</button></div>`;
  }
  function revealBlock(r) {
    return revealCard(r) + revealActions(r);
  }
  function optionButtons(r, withImages) {
    return r.options
      .map((id, i) => {
        const b = birdById(id);
        const off = r.st.disabled.includes(id);
        const right = r.st.done && id === r.bird.id;
        const cls = right ? "correct" : off ? "wrong" : "";
        const mark = right ? `<span class="mg-mark ok" aria-hidden="true">✓</span>` : off ? `<span class="mg-mark bad" aria-hidden="true">✕</span>` : "";
        return withImages
          ? `<button class="mg-pic ${cls}" data-action="mgPick" data-choice="${i}" aria-label="${esc(name(b))}" ${off || r.st.done ? "disabled" : ""}><span class="mg-pic-img"><img src="${b.image}" alt=""></span><b>${esc(name(b))}</b>${mark}</button>`
          : `<button class="game-option ${cls}" data-action="mgPick" data-choice="${i}" aria-label="${esc(name(b))}" ${off || r.st.done ? "disabled" : ""}>${mark}${esc(name(b))}</button>`;
      })
      .join("");
  }
  function renderWhere(r) {
    const st = r.st;
    const elapsed = Date.now() - st.t0;
    const remain = Math.max(0, whereLimitMs() - elapsed);
    let bird = "";
    if (!r.custom) {
      bird = `<img class="mg-hidden-bird" src="${r.bird.image}" alt="" draggable="false" style="left:${r.x * 100}%;top:${r.y * 100}%;width:${r.w * 100}%;--flip:${r.flip}">`;
      if (r.cover) {
        // Vegetación delante del ave: un recorte del mismo fondo, alineado píxel a píxel, con borde difuminado.
        const left = r.x - r.w * 0.85,
          width = r.w * 1.7,
          top = r.y + r.h / 2 - r.cover * r.h,
          height = r.cover * r.h + 0.04;
        bird += `<span class="mg-cover" aria-hidden="true" style="left:${left * 100}%;top:${top * 100}%;width:${width * 100}%;height:${height * 100}%"><img src="${r.src}" alt="" draggable="false" style="width:${100 / width}%;height:${100 / height}%;left:${(-left / width) * 100}%;top:${(-top / height) * 100}%"></span>`;
      }
    }
    const ring = st.done ? `<span class="mg-found-ring ${st.won ? "won" : ""}" style="left:${r.x * 100}%;top:${r.y * 100}%;width:${Math.max(0.1, r.radius * 2.4) * 100}%"></span>` : st.hint ? hintRing(r) : "";
    const side = st.done
      ? revealBlock(r)
      : `<h2>${esc(T("whereFind"))}</h2><p class="mg-help">${esc(T("whereFindHelp"))}</p><div class="mg-timer" aria-hidden="true"><span style="--dur:${remain}ms"></span></div><p class="mg-hint-text" role="status">${st.hint ? esc(r.hintText || `${T("whereHintText")} ${zoneWords(r.x, r.y)}.`) : ""}</p><button class="secondary-btn mg-hint-btn" data-action="mgHint" ${st.hint ? "disabled" : ""}>${ico("lightbulb")}${esc(T("whereHint"))}</button>`;
    return `<div class="mg-layout mg-where-layout"><div class="mg-media"><div class="mg-scene ${st.done ? "done" : ""}" style="aspect-ratio:${r.aspect};--ar:${r.aspect}"><img class="mg-scene-bg" src="${r.src}" alt="" draggable="false">${bird}${ring}</div></div><div class="mg-side">${side}</div></div>`;
  }
  function renderZoom(r) {
    const st = r.st;
    const scale = ZOOM_LEVELS[st.done ? ZOOM_LEVELS.length - 1 : st.level];
    const side = st.done
      ? revealBlock(r)
      : `<h2>${esc(T("zoomPrompt"))}</h2><div class="mg-worth" data-voice-label="${esc(T("zoomWorth"))} ${ZOOM_POINTS[st.level]} ${esc(T("stars"))}">${esc(T("zoomWorth"))} <b>★ ${ZOOM_POINTS[st.level]}</b></div><div class="game-options mg-options">${optionButtons(r, false)}</div><button class="secondary-btn mg-zoom-btn" data-action="mgZoomOut" ${st.level >= ZOOM_LEVELS.length - 1 ? "disabled" : ""}>${ico("search")}${esc(T("zoomOut"))}</button>`;
    return `<div class="mg-layout mg-zoom-layout"><div class="mg-media"><div class="mg-zoom-frame ${st.done ? "done" : ""}"><img class="mg-zoom-img" src="${r.src}" alt="" draggable="false" style="transform-origin:${r.ox}% ${r.oy}%;transform:scale(${scale})"></div></div><div class="mg-side">${side}</div></div>`;
  }
  function renderSong(r) {
    const st = r.st;
    const stage = `<div class="mg-song-stage"><button class="mg-song-btn" data-action="mgReplay" aria-label="${esc(T("songListen"))}"><span class="mg-bars" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span><span>${esc(T("songListen"))}</span></button><h2>${esc(T("songPrompt"))}</h2><p class="mg-help">${esc(T("songHelp"))}</p></div>`;
    // Al acertar, la tarjeta del ave reemplaza al botón de escucha: todo cabe sin desplazarse.
    return `<div class="mg-song-layout ${st.done ? "done" : ""}">${st.done ? revealCard(r) : stage}<div class="mg-pics">${optionButtons(r, true)}</div>${st.done ? revealActions(r) : ""}</div>`;
  }
  function renderResults() {
    const met = M.met.map(birdById).filter(Boolean);
    return `<div class="scene-header">${sceneHeading(T("resultsTitle"), resultMessage(), title())}<button class="secondary-btn" data-action="games">${ico("arrow-left")}${esc(T("otherGame"))}</button></div>
<div class="game-board mg-board mg-results"><div class="mg-trophy" data-voice-label="${M.score} ${esc(T("stars"))} ${esc(T("starsOf"))} ${M.max}"><span class="mg-trophy-star" aria-hidden="true">★</span><b>${M.score}</b><small>/ ${M.max}</small></div><h2>${esc(resultMessage())}</h2>
${met.length ? `<h3 class="mg-met-title">${esc(T("resultsMet"))}</h3><div class="mg-met">${met.map((b) => `<button class="mg-met-bird" data-action="detail" data-id="${b.id}" aria-label="${esc(name(b))}"><img src="${b.image}" alt=""><b>${esc(name(b))}</b></button>`).join("")}</div>` : ""}
<div class="game-answers"><button class="secondary-btn" data-action="games">${ico("gamepad-2")}${esc(T("otherGame"))}</button><button class="primary-btn" data-action="mgRestart">${ico("rotate-cw")}${esc(T("playAgain"))}</button></div></div>`;
  }
  function render() {
    setBackground("games");
    const scene = $("#scene");
    scene.className = "scene mg-scene-root";
    if (M.phase === "loading" || M.phase === "idle") {
      scene.innerHTML = `${header(T("loadingGame"))}<div class="game-board mg-board mg-loading"><span class="mg-spinner" aria-hidden="true"></span><p>${esc(T("loadingGame"))}</p></div>`;
      return;
    }
    if (M.phase === "unavailable") {
      scene.innerHTML = `${header(T("noSound"))}<div class="game-board mg-board"><h2>${esc(T("noSound"))}</h2><p>${esc(state.lang==='pt'?'Não há gravações de cantos disponíveis. Escolha outro jogo.':state.lang==='es'?'No hay grabaciones de cantos disponibles. Puedes elegir otro juego.':'No bird call recordings are available. Please choose another game.')}</p><button class="primary-btn" data-action="games">${ico("arrow-left")}${esc(T("otherGame"))}</button></div>`;
      return;
    }
    if (M.phase === "done") {
      scene.innerHTML = renderResults();
      return;
    }
    const r = round();
    const body = { where: renderWhere, zoom: renderZoom, song: renderSong }[r.type](r);
    const sub = r.type === "where" ? T("whereFindHelp") : r.type === "song" ? T("songHelp") : T("zoomHelp");
    scene.innerHTML = `${header(sub)}<div class="game-board mg-board mg-${r.type}">${progress()}${body}</div>`;
    scene.querySelector(".mg-scene:not(.done)")?.addEventListener("click", onSceneClick);
  }

  function act(action, el) {
    switch (action) {
      case "mgPick":
        return pickOption(Number(el?.dataset.choice));
      case "mgNext":
        return next();
      case "mgRestart":
        return start(M.kind);
      case "mgHint":
        return showHint(true);
      case "mgZoomOut": {
        const r = round();
        if (!r || r.st.done) return;
        clearTimers();
        setLevel(r.st.level + 1);
        scheduleZoom();
        return;
      }
      case "mgReplay":
        return playRoundSong();
      case "mgListen":
        return playRoundSong(round()?.bird.id);
    }
  }

  // Herramienta para el administrador: Ctrl+Shift+C en "¿Dónde está?" muestra coordenadas al tocar la foto,
  // para completar escenas.json con fotos propias.
  document.addEventListener("keydown", (e) => {
    if (state.scene !== "mg" || M.kind !== "where" || !e.ctrlKey || !e.shiftKey || e.key.toLowerCase() !== "c") return;
    e.preventDefault();
    M.calibrate = !M.calibrate;
    showToast(T(M.calibrate ? "calibrateOn" : "calibrateOff"));
  });

  window.MiniGames = { start, stop, render, act, loadConfig, state: M };
})();
