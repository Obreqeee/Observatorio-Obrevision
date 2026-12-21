"use strict";
/* ObreVision 3.4 · ¿Qué ave viste?
 *
 * Para visitantes que ven: identifican un ave que observaron afuera respondiendo
 * preguntas con pocas opciones (color, lugar, rasgo llamativo, tamaño, momento).
 * Las aves que no calzan se descartan a la vista, así se aprende a observar por rasgos.
 * Cada vez se hace la pregunta que más aves descarta con pocas opciones. No hay que escribir ni hablar.
 *
 * Datos editables: contenido/assets/minijuegos/identificar/rasgos.json
 */
(() => {
  Object.assign(tr.es, {
    idGame: "¿Qué ave viste?",
    idGameDesc: "¿Viste un ave afuera? Cuéntanos cómo era y descubre cuál es.",
    idSubtitle: "Responde lo que recuerdes: las aves que no calzan se van descartando.",
    idStep: "PREGUNTA",
    idSkip: "No me acuerdo",
    idUndo: "Deshacer",
    idRestart: "Empezar de nuevo",
    idPossible: "Todavía pueden ser",
    idPossibleOne: "¡Solo queda una!",
    idBirds: "aves",
    idFoundKicker: "¡Creo que viste esta ave!",
    idSeeSheet: "Ver su ficha",
    idListen: "Escuchar su canto",
    idChooseTitle: "Puede ser alguna de estas",
    idChooseHelp: "Ya no hay preguntas que las separen. Toca la que más se parezca a la que viste.",
    idNoneTitle: "Ninguna ave del catálogo calza con todo eso",
    idNoneHelp: "Puede que haya sido otra especie, o que alguna respuesta no sea exacta. Prueba deshaciendo la última.",
    idLoadError: "No se pudo cargar la información de rasgos.",
    idWelcome: "¡Vamos a buscarla!", idCloser: "¡Te estás acercando!", idAlmost: "¡Ya casi la encontramos!", idKeep: "Sigamos mirando los detalles.", idGuide: "IDENTIFICACIÓN GUIADA",
  });
  Object.assign(tr.en, {
    idGame: "Which bird did you see?",
    idGameDesc: "Did you see a bird outside? Tell us what it looked like and find out which one it is.",
    idSubtitle: "Answer what you remember: birds that don't match are ruled out.",
    idStep: "QUESTION",
    idSkip: "I don't remember",
    idUndo: "Undo",
    idRestart: "Start again",
    idPossible: "It could still be",
    idPossibleOne: "Only one left!",
    idBirds: "birds",
    idFoundKicker: "I think you saw this bird!",
    idSeeSheet: "See its sheet",
    idListen: "Hear its call",
    idChooseTitle: "It could be one of these",
    idChooseHelp: "No question can tell them apart. Tap the one that looks most like the bird you saw.",
    idNoneTitle: "No bird in the catalogue matches all of that",
    idNoneHelp: "It may have been another species, or one answer may not be exact. Try undoing the last one.",
    idLoadError: "The trait information could not be loaded.",
    idWelcome: "Let's find it!", idCloser: "You're getting closer!", idAlmost: "We're nearly there!", idKeep: "Let's look at more details.", idGuide: "GUIDED IDENTIFICATION",
  });

  const S = { data: null, failed: false, answers: [], cands: [], q: null, recorded:false,startedAt:0 };
  let dataPromise = null;
  const en = () => state.lang === "en";
  const prompts={donde:['¿En qué lugar estaba el ave?','Where was the bird?'],color:['¿Qué color destacaba en su plumaje?','Which colour stood out in its feathers?'],marca:['¿Qué detalle recuerdas de su aspecto?','What detail do you remember about its appearance?'],tamano:['¿Qué tan grande era?','How big was it?'],momento:['¿A qué hora la observaste?','When did you see it?']};
  const qText = (q) => (state.lang==="pt"&&window.PT?.questions[q.id]?.[0]) || prompts[q.id]?.[en()?1:0] || (en() && q.texto_en) || q.texto;
  const qHelp = (q) => (state.lang==="pt"&&window.PT?.questions[q.id]?.[1]) || (en() && q.ayuda_en) || q.ayuda || "";
  const vText = (v) => (state.lang==="pt"&&window.PT?.traits[v.id]) || (en() && v.texto_en) || v.texto;

  /** Carga compartida con el modo por voz (búsqueda por canto). */
  function load() {
    if (!dataPromise)
      dataPromise = fetch("/api/game-content/identify/rasgos",{cache:"no-store"})
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null)
        .then((d) => (d && Array.isArray(d.preguntas) && d.especies ? d : null));
    return dataPromise;
  }
  const traitsOf = (id) => S.data?.especies?.[String(id)] || null;
  const has = (bird, qid, value) => (traitsOf(bird.id)?.[qid] || []).includes(value);

  function candidatesFor(answers) {
    return db.birds.filter((b) => birdInGame(b,'identify') && traitsOf(b.id) && answers.every((a) => a.value === null || has(b, a.q, a.value)));
  }
  /** La pregunta que, en promedio, deja menos aves posibles. */
  function nextQuestion(cands, answers) {
    const asked = new Set(answers.map((a) => a.q));
    let best = null;
    for (const q of S.data.preguntas) {
      if (asked.has(q.id)) continue;
      const values = q.valores.filter((v) => cands.some((b) => has(b, q.id, v.id)));
      if (values.length < 2) continue;
      const counts = values.map((v) => cands.filter((b) => has(b, q.id, v.id)).length);
      if (counts.every((c) => c === cands.length)) continue;
      // Fracción de aves que quedan en promedio, castigando las preguntas con muchas opciones:
      // para un niño, 4 botones claros valen más que 11.
      const score = counts.reduce((a, c) => a + c, 0) / counts.length / cands.length + 0.04 * Math.max(0, values.length - 4);
      if (!best || score < best.score - 1e-9) best = { q, values, score };
    }
    return best;
  }
  function compute() {
    S.cands = candidatesFor(S.answers);
    S.q = S.cands.length > 1 ? nextQuestion(S.cands, S.answers) : null;
    if(S.cands.length===1 && S.answers.length>0 && !S.recorded){
      S.recorded=true;logInteraction("juego_fin",{game:"identify",result:"finalizado",durationMs:Math.min(1000000,Date.now()-S.startedAt)});
    }
  }

  async function start() {
    stopSong();
    if (state.detailId !== null) closeDetail();
    if(!gameAvailable("identify"))return;
    S.answers = [];S.recorded=false;S.startedAt=Date.now();
    state.scene = "id";
    state.gameMode = "id";
    dataPromise=null; // contenido actualizado desde la BD
    S.data = await load();
    if(state.scene!=="id")return;
    S.failed = !S.data;
    if (S.data) compute();
    render();
    resetActivity();
    speakState();
  }
  function speakState() {
    if (!(state.reader && window.A11y)) return;
    if (S.q) A11y.announce(qText(S.q.q));
    else if (S.cands.length === 1) A11y.announce(`${T("idFoundKicker")} ${name(S.cands[0])}.`);
    else if (S.cands.length > 1) A11y.announce(T("idChooseTitle"));
    else A11y.announce(T("idNoneTitle"));
  }

  function card(b, big = false) {
    return `<button class="id-bird ${big ? "big" : ""}" data-action="detail" data-id="${b.id}" aria-label="${esc(name(b))}"><span class="id-bird-img"><img src="${b.image}" alt=""></span><b>${esc(name(b))}</b></button>`;
  }
  function progressMessage(){const n=S.cands.length;return T(!S.answers.length?'idWelcome':n<=3?'idAlmost':n<=6?'idCloser':'idKeep');}
  const optionIcons={nadando:'waves',orilla:'map-pin',bosque:'tree-pine',campo:'leaf',dia:'sun',noche:'moon',pequena:'bird',mediana:'bird',grande:'bird',nada_especial:'circle-help'};
  function controls(withSkip) {
    return `<div class="id-controls"><button class="secondary-btn" data-action="identSkip" ${withSkip?'':'disabled'}>${ico("circle-help")}${esc(T("idSkip"))}</button><button class="secondary-btn" data-action="identUndo" ${S.answers.length?'':'disabled'}>${ico("rotate-cw")}${esc(T("idUndo"))}</button><button class="secondary-btn" data-action="identRestart" ${S.answers.length?'':'disabled'}>${ico("arrow-left")}${esc(T("idRestart"))}</button></div>`;
  }
  function mainPanel() {
    const n = S.cands.length;
    if (!n)
      return `<div class="id-state"><h2>${esc(T("idNoneTitle"))}</h2><p class="mg-help">${esc(T("idNoneHelp"))}</p>${controls(false)}</div>`;
    if (n === 1) {
      const b = S.cands[0];
      return `<div class="id-state id-found"><div class="mg-reveal" role="status"><img src="${b.image}" alt=""><div><span class="mg-reveal-kicker">${esc(T("idFoundKicker"))}</span><h3>${esc(name(b))}</h3><i>${esc(b.scientific)}</i><p>${esc(detailText(b, "description"))}</p></div></div>
<div class="game-answers id-found-actions"><button class="primary-btn" data-action="detail" data-id="${b.id}">${ico("book-open")}${esc(T("idSeeSheet"))}</button>${audioFiles[b.id] ? `<button class="secondary-btn" data-action="birdSong" data-id="${b.id}">${ico("volume-2")}${esc(T("idListen"))}</button>` : ""}</div>${controls(false)}</div>`;
    }
    if (!S.q)
      return `<div class="id-state"><h2>${esc(T("idChooseTitle"))}</h2><p class="mg-help">${esc(T("idChooseHelp"))}</p><div class="id-choose">${S.cands.map((b) => card(b, true)).join("")}</div>${controls(false)}</div>`;
    const { q, values } = S.q;
    const isColor = q.id === "color";
    return `<div class="id-state question-state"><div class="id-question-head"><span class="game-step">${esc(T("idStep"))} ${S.answers.length + 1}</span><h2>${esc(qText(q))}</h2><p class="mg-help">${esc(qHelp(q))}</p></div>
<div class="id-options ${isColor ? "colors" : ""}">${values
      .map(
        (v) =>
          `<button class="id-option" data-action="identAnswer" data-value="${esc(v.id)}">${isColor && v.muestra ? `<span class="id-swatch" style="background:${esc(v.muestra)}" aria-hidden="true"></span>` : ico(optionIcons[v.id]||"eye")}<span>${esc(vText(v))}</span></button>`,
      )
      .join("")}</div>${controls(true)}</div>`;
  }
  function sidePanel() {
    const n = S.cands.length;
    if (n <= 1 || !S.q) return "";
    return `<aside class="id-side" aria-live="polite"><div class="id-progress"><img src="/quibar/quibar_saludando.webp" alt=""><div><strong>${esc(progressMessage())}</strong><h3>${esc(T("idPossible"))} <b>${n}</b> ${esc(T("idBirds"))}</h3></div></div><div class="id-grid">${S.cands.map((b) => card(b)).join("")}</div></aside>`;
  }
  function render() {
    setBackground("games");
    const scene = $("#scene");
    scene.className = "scene";
    const head = `<div class="scene-header">${sceneHeading(T("idGame"), T("idGameDesc"), T("idGuide"))}<button class="secondary-btn" data-action="home">${ico("arrow-left")}${esc(T("backHome"))}</button></div>`;
    if (S.failed) {
      scene.innerHTML = `${head}<div class="game-board mg-board"><p>${esc(T("idLoadError"))}</p></div>`;
      return;
    }
    if (!S.data) {
      scene.innerHTML = `${head}<div class="game-board mg-board mg-loading"><span class="mg-spinner" aria-hidden="true"></span></div>`;
      return;
    }
    const side = sidePanel();
    scene.innerHTML = `${head}<div class="game-board mg-board id-board ${side ? "" : "single"}"><div class="id-layout">${mainPanel()}${side}</div></div>`;
  }

  function act(action, el) {
    if (!S.data) return;
    if (action === "identAnswer" && S.q) {
      const value = el?.dataset.value;
      if (!S.q.values.some((v) => v.id === value)) return;
      S.answers.push({ q: S.q.q.id, value });
    } else if (action === "identSkip" && S.q) S.answers.push({ q: S.q.q.id, value: null });
    else if (action === "identUndo") S.answers.pop();
    else if (action === "identRestart") S.answers = [];
    else return;
    compute();
    render();
    resetActivity();
    speakState();
  }

  window.Identify = { start, render, act, load, candidatesFor, nextQuestion, state: S };
})();
