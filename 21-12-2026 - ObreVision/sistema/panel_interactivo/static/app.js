'use strict';
/* ObreVision 3.2: one data flow, event delegation, CSS transitions, no Canvas redraw loops. */
const $ = s => document.querySelector(s);
const esc = x => String(x??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const thumbnailUrl = url => /^\/api\/images\/\d+\?/.test(url||'') ? url+'&thumb=1' : url;
// Tarjetas: utilizar siempre el icono vigente del catálogo; no redirigir a copias estáticas antiguas.
const cardImageUrl = thumbnailUrl;
const ico = (name,cls='') => `<span class="ico ${cls}" style="--icon:url('/assets/lucide/${name}.svg')" aria-hidden="true"></span>`;
const db = {birds:[],categories:[],quiz:[],quizEn:{},recent:[],games:[]};
// Todas las métricas son eventos reales y anónimos; las aves y audios siguen locales.
const visitorSession = (globalThis.crypto?.randomUUID?.() ||
  'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g,c=>{
    const v=Math.floor(Math.random()*16);return (c==='x'?v:(v&3|8)).toString(16);
  }));
function logInteraction(type, opts={}) {
  const body={type,session:visitorSession};
  for(const k of ['game','bird','category','result','durationMs'])if(opts[k]!==undefined)body[k]=opts[k];
  fetch('/api/event',{method:'POST',headers:{'Content-Type':'application/json','X-ObreVision-Event':'1'},
    body:JSON.stringify(body),cache:'no-store'}).catch(()=>{}); // La telemetría nunca interrumpe al visitante.
}
function gameConfig(code){return db.games.find(g=>g.code===code)}
function birdInGame(b,code){return b.gameEnabled!==false&&(!Array.isArray(b.gameCodes)||b.gameCodes.includes(code))}
function gameAvailable(code){return Boolean(gameConfig(code)?.active)}
async function refreshGames(){
  try{const resp=await fetch('/api/games',{cache:'no-store'});
    if(resp.ok){db.games=(await resp.json()).items||[];if(state.scene==='games')renderGames()}
  }catch(e){console.warn('No se pudo actualizar la configuración de juegos',e)}
}

const langCat = {1:'Waterbirds',2:'Riverbank and shore birds',3:'Migratory and shorebirds',4:'Nocturnal and crepuscular birds',5:'Daytime birds of prey',6:'Forest and scrubland birds',7:'Common and generalist birds',8:'Rare and occasional birds'};
const habitatFiles = {0:'todas_las_especies_background.webp',1:'aves_acuaticas_background.webp',2:'Aves_de_ribera_y_orilla.webp',3:'aves_migratorias_o_playeras.webp',4:'aves_nocturnas_y_crepusculares.webp',5:'rapaces_diurnas.webp',6:'aves_de_bosque_y_matorral.webp',7:'aves_comunes_o_generalistas.webp',8:'aves_raras_u_ocasionales.webp',recent:'avistamientos_recientes_background.webp',games:'todas_las_especies_background.webp'};
const palette=['#15b4bc','#22bb9d','#5d89e1','#ab80e7','#f5a13d','#78c44b','#f2b527','#ed7287'];
const habitatIcons=['waves','tree-pine','bird','moon','sun','tree-pine','map-pin','sparkles'];
const audioFiles={};
const narrationFiles={};
const managedBackgrounds={};
const managedCategoryIcons={};
const categoryIcon=(id,fallback)=>managedCategoryIcons[id]?`<img class="managed-category-icon" src="${esc(managedCategoryIcons[id])}" alt="">`:ico(fallback||'bird');
const managedResources={};
function managedResource(id){return managedResources[Number(id)]||null;}
function habitatUrl(which){return managedBackgrounds[which]||'/assets/habitats/'+(habitatFiles[which]||habitatFiles[0]);}
function applyResources(items){
  for(const k of Object.keys(managedResources))delete managedResources[k];
  for(const k of Object.keys(audioFiles))delete audioFiles[k];
  for(const k of Object.keys(narrationFiles))delete narrationFiles[k];
  for(const k of Object.keys(managedBackgrounds))delete managedBackgrounds[k];
  for(const k of Object.keys(managedCategoryIcons))delete managedCategoryIcons[k];
  for(const r of (items||[])){
    if(!/^\/api\/resources\/\d+\?v=\d+(?:&h=[a-f0-9]{64})?$/.test(r.url))continue;
    managedResources[r.id]=r.url;
    if(r.type==='audio_especie'&&r.birdId!=null){const files=String(r.key||'').startsWith('audio_voz:')?narrationFiles:audioFiles;if(!files[r.birdId])files[r.birdId]=r.url;}
    if(r.type==='icono_categoria'&&r.categoryId!=null&&!managedCategoryIcons[r.categoryId])managedCategoryIcons[r.categoryId]=r.url;
    if(r.type==='fondo_categoria'&&r.categoryId!=null&&!managedBackgrounds[r.categoryId])managedBackgrounds[r.categoryId]=r.url;
    if(r.type==='fondo_general'&&['fondo_general','fondo_recientes'].includes(r.key)){const k=r.key==='fondo_general'?0:'recent';if(!managedBackgrounds[k])managedBackgrounds[k]=r.url;}
  }
}
// Si el archivo todavía no se recibió, no mostrar una imagen rota.
document.addEventListener('error',e=>{const img=e.target;if(img instanceof HTMLImageElement && /\/api\/(images|sightings)\//.test(img.src) && !img.src.endsWith('/assets/bird-placeholder.svg'))img.src='/assets/bird-placeholder.svg';},true);

const tr={
 es:{captures:'Avistamientos captados por cámara',noCaptures:'Aún no hay capturas de cámara para esta especie. Esta es su ilustración de referencia.',reference:'Ilustración de referencia · sin avistamientos',captured:'Captura real',demoCapture:'Captura de prueba',reelPhase:'Abriendo colección de aves…',categoryPhase:'Eligiendo hábitat…',selectedHabitat:'Hábitat seleccionado',selectedBird:'¡Ave descubierta!',startDraw:'Girar ruleta',exitTitle:'¿Quieres cerrar ObreVision?',exitHelp:'Confirma el cierre con la clave de administración.',exitPin:'Clave de salida',exitConfirm:'Cerrar aplicación',exitCancel:'Seguir explorando',exitWrong:'Clave incorrecta. Inténtalo otra vez.',exitFailed:'No pudimos cerrar automáticamente. Usa Alt + F4 para cerrar la ventana.',exitClosed:'ObreVision ha terminado. Ya puedes cerrar esta ventana.',rouletteAwait:'Pulsa Girar ruleta para comenzar',rouletteCategoryHold:'Preparando las aves del hábitat…',revealing:'Descubriendo especie…',fullscreen:'Pantalla completa',categoryRail:'Explorar hábitats', esExtra:'',accessibility:'Accesibilidad',categories:'CATEGORÍAS',search:'¿Qué ave quieres descubrir?',explorers:'GUÍA DE EXPLORADORES',discover:'Descubre dónde viven',habitats:'HÁBITATS',exploreEcosystem:'EXPLORA UN ECOSISTEMA',allBirds:'Todas las especies',recents:'Avistamientos recientes',play:'¡A JUGAR!',surprise:'¡AVE SORPRESA!',surpriseHint:'Gira y descubre un ave',explore:'',birdCounter:'especies para descubrir',birdCounterOne:'especie para descubrir',noResults:'No encontramos aves con ese nombre',emptySearch:'Prueba otro nombre o vuelve a todas las especies.',backHome:'Volver al catálogo',refresh:'Actualizar avistamientos',refreshing:'Avistamientos actualizados',noRecent:'Todavía no hay avistamientos registrados',recentHint:'Cuando se registren nuevas observaciones, aparecerán aquí.',recentCount:'avistamientos recientes registrados',gallery:'Galería de la especie',illustration:'Ilustración original de la especie',photo:'Fotografía de la especie',features:'Características',food:'Alimentación',where:'Dónde encontrarla',curiosity:'Dato curioso',song:'Escuchar canto',stopSong:'Detener canto',prev:'Imagen anterior',next:'Imagen siguiente',close:'Cerrar',gameHub:'LABORATORIO DE JUEGOS',gameIntro:'Aprende jugando con las aves de Chile',gamesHint:'Escoge una aventura para comenzar',imageGame:'¿Qué ave es?',imageGameDesc:'¿Quién se esconde tras la silueta?',songGame:'¿Quién canta?',songGameDesc:'Escucha un canto y descubre el ave misteriosa.',quizGame:'Desafío de preguntas',quizGameDesc:'Pon a prueba lo que aprendiste de la naturaleza.',start:'Comenzar',question:'PREGUNTA',of:'de',choose:'Escoge una alternativa',correct:'¡Muy bien! Respuesta correcta.',wrong:'¡Buen intento!',answerWas:'La respuesta era',continue:'Siguiente',finish:'Ver resultados',score:'Puntaje',results:'¡Aventura completada!',retry:'Volver a jugar',playSong:'Reproducir sonido',songReady:'Escucha el canto y elige una especie.',noSound:'Este canto todavía no está disponible.',rouletteTitle:'La ruleta de las aves',rouletteHelp:'¡Deja que el azar elija tu próximo descubrimiento!',rouletteReady:'¿Qué ave te tocará?',rouletteSpin:'Girar ruleta',rouletteSpinning:'Girando…',rouletteSelected:'¡Vamos a conocer esta ave!',exit:'Salir',rouletteCancel:'Puedes salir en cualquier momento',accessTitle:'Explora a tu manera',accessSubtitle:'Ajusta la experiencia para aprender con comodidad.',screenReader:'Modo narración por dos toques',screenReaderInfo:'Primer toque: escucha la opción. Segundo toque: selecciónala. También puedes navegar con Tab.',fontSize:'Tamaño de letras',voiceVolume:'Volumen de la voz',reduceMotion:'Reducir animaciones',highContrast:'Alto contraste',settingsInfo:'La narración utiliza las voces instaladas en el computador.',idleKicker:'OBREVISION · COLBÚN',idleTitle:'La naturaleza está viva.',idleSubtitle:'¿Qué ave descubriremos hoy?',idleTap:'Toca para seguir explorando',ambienceOn:'Sonido ambiental activado',ambienceOff:'Activar sonido ambiental',soundMuted:'Sonido desactivado',noQuiz:'Todavía no hay preguntas disponibles',loading:'Preparando la exploración…',connectionError:'No hay conexión con la base de datos y este equipo aún no tiene el catálogo guardado. Conecta MySQL una vez para guardarlo.',offlineBanner:'Sin conexión con la base de datos · mostrando la información guardada en este equipo',offlineSince:'actualizada',return:'Regresar',all:'Todas',birds:'aves',from:'de',page:'Página',touchExplore:'Desliza o usa la flecha para descubrir más aves',language:'Idioma',mute:'Silenciar',galleryPhotos:'Fotografías originales',catalog:'Catálogo',kind:'Especie'},
 en:{captures:'Camera sighting evidence',noCaptures:'No camera sightings have been recorded for this species yet. This is its reference illustration.',reference:'Reference illustration · no sightings',captured:'Real sighting',demoCapture:'Test capture',reelPhase:'Opening the bird collection…',categoryPhase:'Choosing habitat…',selectedHabitat:'Habitat selected',selectedBird:'Bird discovered!',startDraw:'Spin roulette',exitTitle:'Close ObreVision?',exitHelp:'Confirm with the administrator PIN.',exitPin:'Exit PIN',exitConfirm:'Close application',exitCancel:'Keep exploring',exitWrong:'Incorrect PIN. Try again.',exitFailed:'Could not close automatically. Use Alt + F4 to close this window.',exitClosed:'ObreVision has closed. You can close this window.',rouletteAwait:'Press Spin roulette to begin',rouletteCategoryHold:'Preparing birds from this habitat…',revealing:'Discovering a species…',fullscreen:'Full screen',categoryRail:'Explore habitats',accessibility:'Accessibility',categories:'CATEGORIES',search:'Which bird would you like to discover?',explorers:'EXPLORER’S GUIDE',discover:'Discover where they live',habitats:'HABITATS',exploreEcosystem:'EXPLORE AN ECOSYSTEM',allBirds:'All species',recents:'Recent sightings',play:'LET’S PLAY!',surprise:'SURPRISE BIRD!',surpriseHint:'Spin and discover a bird',explore:'',birdCounter:'species to discover',birdCounterOne:'species to discover',noResults:'No birds found with that name',emptySearch:'Try another name or return to all species.',backHome:'Back to catalogue',refresh:'Refresh sightings',refreshing:'Sightings updated',noRecent:'No sightings have been recorded yet',recentHint:'New observations will appear here when available.',recentCount:'recent sightings recorded',gallery:'Species gallery',illustration:'Original bird illustration',photo:'Species photo',features:'Characteristics',food:'Diet',where:'Where to find it',curiosity:'Did you know?',song:'Listen to its call',stopSong:'Stop sound',prev:'Previous image',next:'Next image',close:'Close',gameHub:'DISCOVERY LAB',gameIntro:'Learn about Chilean birds through play',gamesHint:'Choose your adventure',imageGame:'Which bird is it?',imageGameDesc:'Who is hiding behind the silhouette?',songGame:'Who is singing?',songGameDesc:'Listen to a bird call and identify the mystery bird.',quizGame:'Bird knowledge challenge',quizGameDesc:'Test what you know about nature.',start:'Start',question:'QUESTION',of:'of',choose:'Choose an answer',correct:'Excellent! Correct answer.',wrong:'Good try!',answerWas:'The answer was',continue:'Next',finish:'See results',score:'Score',results:'Adventure complete!',retry:'Play again',playSong:'Play bird call',songReady:'Listen to the sound and choose a bird.',noSound:'This call is not available yet.',rouletteTitle:'The bird roulette',rouletteHelp:'Let chance choose your next discovery!',rouletteReady:'Which bird will you discover?',rouletteSpin:'Spin wheel',rouletteSpinning:'Spinning…',rouletteSelected:'Let’s discover this bird!',exit:'Exit',rouletteCancel:'You can leave at any time',accessTitle:'Explore your way',accessSubtitle:'Adjust the experience to learn comfortably.',screenReader:'Two-tap narration mode',screenReaderInfo:'First tap: hear the option. Second tap: activate it. Tab navigation also works.',fontSize:'Text size',voiceVolume:'Speech volume',reduceMotion:'Reduce animation',highContrast:'High contrast',settingsInfo:'Narration uses the voices available on this computer.',idleKicker:'OBREVISION · COLBÚN',idleTitle:'Nature is alive.',idleSubtitle:'Which bird will we discover today?',idleTap:'Tap to keep exploring',ambienceOn:'Ambient sound on',ambienceOff:'Turn on ambient sound',soundMuted:'Sound muted',noQuiz:'No questions available yet',loading:'Preparing your exploration…',connectionError:'No database connection and no catalogue saved on this device yet. Connect MySQL once to save it.',offlineBanner:'No database connection · showing information saved on this device',offlineSince:'updated',return:'Return',all:'All',birds:'birds',from:'of',page:'Page',touchExplore:'Swipe or use the arrow to see more birds',language:'Language',mute:'Mute',galleryPhotos:'Original photos',catalog:'Catalogue',kind:'Species'}
};
Object.assign(tr.es,{newSighting:'Nuevo avistamiento',newSightings:'Nuevos avistamientos',newBadge:'NUEVO',recentPhotos:'Imágenes tomadas recientemente',originalPhotos:'Imágenes de la especie',originalHint:'Ilustraciones y fotografías de referencia',captureExpiry:'Capturas disponibles hasta su vencimiento (24 h).',viewOriginal:'Volver a imágenes originales',viewCaptures:'Imágenes tomadas recientemente',liveVideo:'Captura de video local',noSightingImage:'Registro sin fotografía'});
Object.assign(tr.en,{newSighting:'New sighting',newSightings:'New sightings',newBadge:'NEW',recentPhotos:'Recently captured images',originalPhotos:'Species images',originalHint:'Reference illustrations and photographs',captureExpiry:'Captures available until expiry (24 h).',viewOriginal:'Back to original images',viewCaptures:'Recently captured images',liveVideo:'Local video capture',noSightingImage:'Record without a photo'});
Object.assign(tr.es,{refugioIA:'Entrar al Refugio de Quibar, el asistente'});Object.assign(tr.en,{refugioIA:'Enter Quibar\'s Refuge, the assistant'});
Object.assign(tr.es,{featuredGame:'Juego destacado',gridMode:'Distribución del catálogo',swipeDiscover:'Desliza para descubrir más',identifyCTA:'¿Qué ave viste?',identifyHint:'Identifica una especie',voiceHint:'Para personas ciegas o con baja visión. También se activa manteniendo el dedo 5 segundos sobre la pantalla.',voiceShort:'Modo por voz',guideOne:'¡Hola! Soy Quibar.',guideTwo:'¿Viste un ave? Te ayudo a identificarla.',guideThree:'¡Escucha sus cantos y descubre sus secretos!',guideFour:'Desliza para seguir explorando.'});
Object.assign(tr.en,{featuredGame:'Featured game',gridMode:'Catalogue layout',swipeDiscover:'Swipe to discover more',identifyCTA:'Which bird did you see?',identifyHint:'Identify a species',voiceHint:'For blind and low-vision visitors. Also activated by holding a finger on the screen for 5 seconds.',voiceShort:'Voice mode',guideOne:'Hi! I am Quibar.',guideTwo:'Seen a bird? I can help identify it.',guideThree:'Listen to their calls and discover their secrets!',guideFour:'Swipe to keep exploring.'});
const state={catalogLayout:0,galleryMode:'original',lang:['es','en','pt'].includes(localStorage.getItem('ob-lang'))?localStorage.getItem('ob-lang'):'es',scene:'home',catId:0,page:0,search:'',sidebar:false,detailId:null,detail:null,detailPhoto:0,accessOpen:false,reader:false,highContrast:false,reduced:matchMedia('(prefers-reduced-motion: reduce)').matches,font:1,voiceVolume:.65,lastActivity:Date.now(),roulette:null,exitOpen:false,exitBusy:false,gameMode:null,gameSteps:[],gameIdx:0,answer:null,score:0,gameFinished:false};
const T = k => tr[state.lang]?.[k] || tr.es[k] || k;
const name = b => state.lang==='pt'?(window.PT?.birds[b.id]?.name||b.name):state.lang==='en'?(b.nameEn||b.name):b.name;
const detailText=(b,key)=>state.lang==='pt'?(window.PT?.birds[b.id]?.[key]??b[key]):state.lang==='en'?(b[key+'En']||b[key]):b[key];
const catName=id=>id===0?T('allBirds'):(state.lang==='pt'?window.PT?.categories[id]:state.lang==='en'?langCat[id]:db.categories.find(c=>c.id===id)?.name)||T('habitats');
// V4: cross-fade decoded local backgrounds without exposing a blank frame.
let landscapeRequest=0,landscapeWanted=null,landscapeAnimation=null;
function motionAllowed(){return !state.reduced&&!matchMedia('(prefers-reduced-motion: reduce)').matches&&!document.documentElement.classList.contains('ov-liviano');}
function setBackground(which){
 const file=habitatUrl(which);if(file===landscapeWanted)return;
 landscapeWanted=file;const token=++landscapeRequest;
 const image=new Image();
 image.onload=async()=>{
   try{await image.decode?.();}catch{}
   if(token!==landscapeRequest)return;
   const layer=$('.landscape'),app=$('#app');if(!layer||!app)return;
   const next=`url('${file}')`;
   // Finish an interrupted fade to its destination before starting another.
   if(landscapeAnimation){const old=layer.querySelector('.landscape-next');if(old){app.style.setProperty('--landscape',old.style.getPropertyValue('--next-landscape'));old.remove();}landscapeAnimation.cancel();landscapeAnimation=null;}
   layer.querySelector('.landscape-next')?.remove();
   if(!motionAllowed()||!layer.animate){app.style.setProperty('--landscape',next);return;}
   const incoming=document.createElement('div');incoming.className='landscape-next';
   incoming.style.setProperty('--next-landscape',next);layer.append(incoming);
   const fade=incoming.animate([{opacity:0},{opacity:1}],{duration:420,easing:'ease-in-out',fill:'forwards'});
   landscapeAnimation=fade;
   const commit=()=>{if(incoming.isConnected){app.style.setProperty('--landscape',next);incoming.remove();}if(landscapeAnimation===fade)landscapeAnimation=null;};
   fade.onfinish=commit;
   fade.finished.then(commit,()=>incoming.remove());
 };
 image.onerror=()=>{if(token===landscapeRequest)landscapeWanted=null;};image.src=file;
}
function animateCatalogChange(){
 if(!motionAllowed())return;
 const region=$('#catalogScroll')||$('.recent-items')||$('#scene .recent-empty');
 if(region?.animate)region.animate([{opacity:.68},{opacity:1}],{duration:300,easing:'ease-out'});
}
function showToast(msg){let el=$('#toast');el.textContent=msg;el.classList.add('show');clearTimeout(showToast.timer);showToast.timer=setTimeout(()=>el.classList.remove('show'),2600)}
const catalogLayouts=[[3,2],[3,3],[4,3]];
function catalogGrid(){return catalogLayouts[state.catalogLayout]||catalogLayouts[0]}
function updateGridButton(){const [cols,rows]=window.A11y?.gridLayout()||catalogGrid();const el=$('#fullscreenBtn');const label=`${rows}×${cols}`;$('#gridModeText').textContent=label;el.title=state.font>=1.25?(state.lang==='en'?'Layout adapts automatically to text size':'La distribución se adapta al tamaño del texto'):`${T('gridMode')}: ${label}`;el.setAttribute('aria-label',el.title);el.disabled=state.scene!=='home'||state.font>=1.25;}
function cycleCatalogLayout(){if(state.scene!=='home')return;const old=window.A11y?.gridLayout()||catalogGrid();const first=state.page*old[0]*old[1];state.catalogLayout=(state.catalogLayout+1)%catalogLayouts.length;const next=window.A11y?.gridLayout()||catalogGrid();state.page=Math.floor(first/(next[0]*next[1]));updateGridButton();renderHome();resetActivity();}
// Esquina inferior derecha del catálogo: la casita del Refugio de Quibar (asistente IA) reemplaza a Quibar hablando.
function guideMarkup(){const t=esc(T('refugioIA'));return `<div class="catalog-guide refugio-guia"><button class="refugio-entrada" type="button" data-action="openRefugio" aria-label="${t}" title="${t}"><img src="/assets/brands/refugio-quibar.webp?v=2" alt="" width="150" height="150" draggable="false" decoding="async"><span class="refugio-humo" aria-hidden="true"></span></button></div>`;}
function rotateGuide(){}
function updateAppLanguage(){document.documentElement.lang=state.lang;$('#searchInput').placeholder=T('search');$('#searchInput').setAttribute('aria-label',T('search'));$('#languageText').textContent=({es:'Español',en:'English',pt:'Português'})[state.lang];$('#langBtn').setAttribute('aria-label',T('language'));$('#languageMenu').setAttribute('aria-label',T('language'));document.querySelectorAll('[data-lang]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.lang===state.lang)));updateGridButton();const grid=$('#fullscreenBtn');grid.disabled=state.scene!=='home'||state.font>=1.25;$('#voiceBtn').setAttribute('aria-label',T('voiceShort'));$('#voiceBtn').title=T('voiceHint');$('#voiceHint').textContent=T('voiceHint');const accessLabel=state.voice?(state.lang==='en'?'Exit voice mode':'Salir del modo por voz'):T('accessibility');document.querySelector('[data-i18n="accessibility"]').textContent=accessLabel;$('#accessBtn').setAttribute('aria-label',accessLabel);$('#accessBtn').title=accessLabel;if($('.rail-caption'))$('.rail-caption').textContent=T('categories');$('#sidebarToggle').setAttribute('aria-label',state.sidebar?T('close')+' '+T('categories'):T('categories'));setOffline();}
// Etapa 3: si solo cambió el hábitat elegido, se mueve la marca 'active' en vez de rehacer la barra
// (rehacerla repetía unos 25 íconos y 12 miniaturas en cada toque).
let sidebarKey='';
function syncSidebarActive(){
 document.querySelectorAll('#sidebarContent [data-action],#sidebarRailNav [data-action]').forEach(b=>{
   const on=(b.dataset.action==='category'&&state.scene==='home'&&state.catId===Number(b.dataset.id))||(b.dataset.action==='recent'&&state.scene==='recent');
   b.classList.toggle('active',on);
 });
}
function renderSidebar(){
 const content=$('#sidebarContent');
 const rail=$('#sidebarRailNav');
 const contentY=content.scrollTop||0,railY=rail?.scrollTop||0;
 const contentHTML=`<div class="side-head"><div class="eyebrow">${esc(T('explorers'))}</div><h2>${esc(T('habitats'))}</h2><p>${esc(T('discover'))}</p></div>
 <div class="side-list"><button class="side-link ${state.scene==='home'&&state.catId===0?'active':''}" data-action="category" data-id="0">${ico('list-filter')}<span>${esc(T('allBirds'))}</span></button>
 <button class="side-link recent ${state.scene==='recent'?'active':''}" data-action="recent">${ico('clock')}<span>${esc(T('recents'))}</span>${recentBadge()}</button></div>
 <div class="side-divider">${esc(T('exploreEcosystem'))}</div>
 <div class="habitat-list">${db.categories.map((c,i)=>`<button class="habitat-item ${state.scene==='home'&&state.catId===c.id?'active':''}" style="--accent:${palette[i]};--cover:url('${habitatUrl(c.id)}')" data-action="category" data-id="${c.id}">
 <span class="habitat-visual"><img src="${esc(thumbnailUrl(habitatUrl(c.id)))}" alt="" loading="lazy" decoding="async"></span><span class="habitat-label">${esc(catName(c.id))}</span></button>`).join('')}</div>`;
 const railHTML=rail?`<button class="rail-category ${state.scene==='home'&&state.catId===0?'active':''}" data-action="category" data-id="0" aria-label="${esc(T('allBirds'))}" title="${esc(T('allBirds'))}">${ico('list-filter')}</button>
 <button class="rail-category ${state.scene==='recent'?'active':''}" data-action="recent" aria-label="${esc(T('recents'))}" title="${esc(T('recents'))}">${ico('clock')}${recentBadge()}</button>
 <span class="rail-separator"></span>${db.categories.map((c,i)=>`<button class="rail-category ${state.scene==='home'&&state.catId===c.id?'active':''}" data-action="category" data-id="${c.id}" style="--accent:${palette[i]}" aria-label="${esc(catName(c.id))}" title="${esc(catName(c.id))}">${categoryIcon(c.id,habitatIcons[(c.id-1)%habitatIcons.length])}</button>`).join('')}`:'';
 const key=(contentHTML+'|'+railHTML).replace(/\bactive\b/g,'').replace(/\s+"/g,'"');
 if(key===sidebarKey&&content.firstElementChild){syncSidebarActive();updateSightingsBadges();return;}
 sidebarKey=key;content.innerHTML=contentHTML;if(rail)rail.innerHTML=railHTML;
 updateSightingsBadges();
 content.scrollTop=contentY;
 if(rail)rail.scrollTop=railY;
}
function getVisible(){const s=state.search.toLocaleLowerCase().trim();return db.birds.filter(b=>(!state.catId||b.categoryId===state.catId)&&(!s||[b.name,b.nameEn,b.scientific,name(b)].some(v=>(v||'').toLocaleLowerCase().includes(s))))}
function actionButtons(wrap=true){return `${wrap?'<div class="scene-buttons">':''}<button class="big-action play-action" data-action="games" aria-label="${esc(T('play'))}"><span class="play-glyph">${ico('joystick','sz-lg')}</span><span>${esc(T('play'))}</span></button>${gameAvailable('identify')?`<button class="big-action identify-action" data-action="startIdentify" aria-label="${esc(T('identifyCTA'))}">${ico('binoculars')}<span>${esc(T('identifyCTA'))}</span></button>`:''}<button class="big-action surprise-action" data-action="roulette" aria-label="${esc(T('surprise'))}"><span class="wheel-mini" aria-hidden="true"></span><span><strong>${esc(T('surprise'))}</strong><small>${esc(T('surpriseHint'))}</small></span></button>${wrap?'</div>':''}`}
function sceneHeading(title,subtitle,eyebrow=T('explorers')){const showGuide=state.scene==='home'||state.scene==='recent';return `<div class="scene-heading">${showGuide&&eyebrow?`<span class="eyebrow">${esc(eyebrow)}</span>`:''}<h1>${esc(title)}</h1>${subtitle?`<p>${esc(subtitle)}</p>`:''}</div>`}
function renderHome(){
 updateGridButton();
 setBackground(state.catId);
 const filtered=getVisible().sort((a,b)=>Number(a.id)-Number(b.id)),[cols,rows]=window.A11y?A11y.gridLayout():catalogGrid(),size=cols*rows;
 const pages=Math.max(1,Math.ceil(filtered.length/size));
 state.page=Math.max(0,Math.min(state.page,pages-1));
 const scene=$('#scene');scene.className='scene';
 const pageMarkup=Array.from({length:pages},(_,page)=>`<div class="bird-grid" style="--cols:${cols};--rows:${rows}" ${page===state.page?'data-current="true"':'aria-hidden="true"'}>${filtered.slice(page*size,(page+1)*size).map((b,i)=>`<button class="bird-card" style="--accent:${palette[(b.categoryId-1)%palette.length]};--float:${(5.2+(i%4)*.72).toFixed(2)}s" data-action="detail" data-id="${b.id}" tabindex="${page===state.page?0:-1}" aria-label="${esc(birdBadgeLabel(b))}">${speciesBadge(b.id)}<span class="bird-art"><img src="${esc(cardImageUrl(b.image))}" alt="" loading="${page===state.page?'eager':'lazy'}" decoding="async" draggable="false"></span><span class="bird-nameplate"><b>${esc(name(b))}</b><i>${esc(b.scientific)}</i></span></button>`).join('')}</div>`).join('');
 scene.innerHTML=`<div class="scene-header">${sceneHeading(catName(state.catId),'')}${actionButtons()}</div><div class="content-info"><span class="group-title">${esc(catName(state.catId))}</span><span class="group-count" ${pages>1?'':'hidden'}>${ico('hand')} ${esc(T('swipeDiscover'))}</span></div>${filtered.length?`<div id="catalogScroll" class="catalog-scroll" data-pages="${pages}" role="region" aria-label="${esc(catName(state.catId))}">${pageMarkup}</div><div class="catalog-footer"><div class="page-markers">${Array.from({length:pages},(_,i)=>`<button class="page-dot ${i===state.page?'active':''}" ${i===state.page?'aria-current="page"':''} data-action="page" data-id="${i}" aria-label="${esc(T('page'))} ${i+1}"></button>`).join('')}</div><button class="catalog-nav back" data-action="prevPage" aria-label="${esc(T('prev'))}" ${state.page===0?'hidden':''}>${ico('arrow-left')}</button>${guideMarkup()}</div>`:`<div class="recent-empty">${ico('search')}<h2>${esc(T('noResults'))}</h2><p>${esc(T('emptySearch'))}</p><button class="primary-btn" data-action="clearSearch">${esc(T('allBirds'))}</button></div>`}`;
 const strip=$('#catalogScroll');
 if(!strip?.clientWidth)return;
 strip.scrollLeft=state.page*strip.clientWidth;
 let settle,lastSynced=-1;
 const sync=()=>{
   clearTimeout(settle);
   if(!strip.isConnected||!strip.clientWidth||strip.classList.contains('is-dragging'))return;
   const page=Math.max(0,Math.min(pages-1,Math.round(strip.scrollLeft/strip.clientWidth)));
   state.page=page;
   if(page===lastSynced)return;lastSynced=page;
   [...strip.children].forEach((grid,i)=>{
     const current=i===page;
     grid.toggleAttribute('data-current',current);
     grid.inert=false;
     if(current)grid.removeAttribute("aria-hidden");else grid.setAttribute("aria-hidden","true");
     grid.querySelectorAll(".bird-card").forEach(card=>card.tabIndex=current?0:-1);
   });
   scene.querySelectorAll('.page-dot').forEach((dot,i)=>{
     dot.classList.toggle('active',i===page);
     if(i===page)dot.setAttribute('aria-current','page');else dot.removeAttribute('aria-current');
   });
   scene.querySelector('[data-action="prevPage"]').hidden=page===0;

 };
 strip.addEventListener('scroll',()=>{resetActivity();clearTimeout(settle);settle=setTimeout(sync,110);},{passive:true});
 strip.addEventListener('scrollend',sync,{passive:true});
 strip.syncPage=sync; sync();
}
function goCatalogPage(page){
 if(detailPending||state.detailId!==null)closeDetail(false,false);
 const strip=$('#catalogScroll');if(!strip?.clientWidth)return;
 page=Math.max(0,Math.min(Number(strip.dataset.pages)-1,page));
 strip.scrollTo({left:page*strip.clientWidth,behavior:state.reduced?'auto':'smooth'});
 resetActivity();
}
function renderRecent(){if(state.detailId===null&&!detailPending&&!state.exitOpen){acknowledgeRecent();updateSightingsBadges();}const previousScroll=$('.recent-items')?.scrollTop||0;setBackground('recent');$('#scene').className='scene';$('#scene').innerHTML=`<div class="scene-header">${sceneHeading(T('recents'),`${db.recent.length} ${T('recentCount')}`)}<div class="scene-buttons"><button class="refresh-btn" data-action="refresh">${ico('rotate-cw')} ${esc(T('refresh'))}</button>${actionButtons(false)}</div></div>${db.recent.length?`<div class="recent-items">${db.recent.map(r=>`<button class="recent-item" data-action="recentDetail" data-id="${Number(r.id_especie)}" data-capture="${Number(r.id||r.id_reciente||0)}"><img alt="" loading="lazy" decoding="async" src="${esc(r.imageUrl||db.birds.find(b=>b.id===Number(r.id_especie))?.image||'/assets/bird-placeholder.svg')}"><div><b>${esc(name(db.birds.find(b=>b.id===Number(r.id_especie))||{name:r.nombre_comun}))}</b><p>${esc(r.time||r.expira_en||'')} · ${esc(!r.imageUrl?T('noSightingImage'):r.origin==='video_pregrabado'?T('liveVideo'):T('captured'))}</p></div></button>`).join('')}</div>`:`<div class="recent-empty">${ico('binoculars')}<h2>${esc(T('noRecent'))}</h2><p>${esc(T('recentHint'))}</p><button data-action="category" data-id="0" class="primary-btn">${ico('book-open')} ${esc(T('backHome'))}</button></div>`}`;const list=$('.recent-items');if(list)list.scrollTop=previousScroll;}
function renderGames(){
 const prev=$('.games-groups')?.scrollTop||0;setBackground('games');const scene=$('#scene');scene.className='scene';
 const games=[['where','whereGame','whereGameDesc','binoculars','#087fa2','#e0f5f9'],['zoom','zoomGame','zoomGameDesc','search','#8051b6','#f0e9fa'],['song','songGame','songGameDesc','headphones','#407d25','#edf6e5'],['image','imageGame','imageGameDesc','bird','#b16914','#fff0d7'],['quiz','quizGame','quizGameDesc','lightbulb','#b94d39','#fce9e2']].filter(([k])=>gameAvailable(k));
 const tile=([kind,title,desc,icon,accent,soft],hero=false)=>`<button class="game-tile adventure-tile exhibition-tile ${hero?'featured':''}" data-action="startGame" data-kind="${kind}" style="--accent:${accent};--soft:${soft}" aria-label="${esc(T(title))}"><span class="exhibition-art"><img src="/game-art/${kind}.webp" alt="" draggable="false"></span><span class="exhibition-copy"><span class="adventure-icon">${ico(icon)}</span><span class="adventure-copy"><strong>${esc(T(title))}</strong>${hero?`<small>${esc(T(desc))}</small>`:''}</span><span class="adventure-play">${ico('play')}</span></span>${hero?`<span class="feature-tag">${ico('sparkles')} ${esc(T('featuredGame'))}</span>`:''}</button>`;
 scene.innerHTML=`<div class="scene-header exhibition-head">${sceneHeading(T('gameHub'),T('gameIntro'))}<button class="secondary-btn" data-action="home">${ico('arrow-left')} ${esc(T('backHome'))}</button></div><div class="games-groups exhibition-hub">${games.length?tile(games[0],true):''}<div class="exhibition-grid">${games.slice(1).map(g=>tile(g)).join('')}</div></div>`;$('.games-groups').scrollTop=prev;
}
function shuffle(arr){let a=[...arr];for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a}
function startGame(kind){if(!gameAvailable(kind))return;if(detailPending)closeDetail(true);logInteraction('juego_inicio',{game:kind});state.gameStartedAt=Date.now();if(kind==='identify'&&window.Identify){Identify.start();return}if(['where','zoom','song'].includes(kind)&&window.MiniGames){MiniGames.start(kind);return}if(!['image','song','quiz'].includes(kind))return;stopSong();state.gameMode=kind;state.gameIdx=0;state.answer=null;state.score=0;state.gameFinished=false;const birds=db.birds.filter(b=>birdInGame(b,kind));if(kind==='quiz'){state.gameSteps=db.quiz.filter(q=>q.birdId==null||birds.some(b=>b.id===Number(q.birdId))).map(q=>({id:q.id,question:q.question,questionEn:db.quizEn[q.id]?.question,choices:q.choices,choicesEn:db.quizEn[q.id]?.choices,correct:q.correct,birdId:q.birdId}));}else{const pool=kind==='song'?birds.filter(b=>audioFiles[b.id]):birds;state.gameSteps=shuffle(pool).slice(0,Math.min(5,pool.length)).map(b=>{const opts=shuffle([b,...shuffle(birds.filter(c=>c.id!==b.id)).slice(0,3)]);return {birdId:b.id,choices:opts.map(x=>x.id),correct:opts.findIndex(x=>x.id===b.id)}})}state.scene='game';render();}
function currentStep(){return state.gameSteps[state.gameIdx]}
function renderGame(){setBackground('games');const s=currentStep();$('#scene').className='scene';const isQuiz=state.gameMode==='quiz';const title=state.lang==='es'?(gameConfig(state.gameMode)?.title||T(state.gameMode==='image'?'imageGame':state.gameMode==='song'?'songGame':'quizGame')):T(state.gameMode==='image'?'imageGame':state.gameMode==='song'?'songGame':'quizGame');if(!s||state.gameFinished){const total=state.gameSteps.length;$('#scene').innerHTML=`<div class="scene-header">${sceneHeading(T('results'),T('gameIntro'))}<button class="secondary-btn" data-action="games">${ico('arrow-left')}${esc(T('return'))}</button></div><div class="game-board"><div class="game-step">${esc(T('score'))}</div><h2 style="font-size:3rem;text-align:center">${state.score} / ${total}</h2><p style="text-align:center;color:var(--muted)">${esc(T('results'))}</p><div class="game-answers"><button class="secondary-btn" data-action="games">${ico('arrow-left')}${esc(T('return'))}</button><button class="primary-btn" data-action="startGame" data-kind="${state.gameMode}">${ico('rotate-cw')}${esc(T('retry'))}</button></div></div>`;return;}
const selected=state.answer;let correctText='';let answers;let prompt;const bird=db.birds.find(b=>b.id===s.birdId);if(isQuiz){const pt=state.lang==='pt'&&window.PT?.quiz[s.id];answers=pt?.choices||(state.lang==='en'&&s.choicesEn)||s.choices;prompt=pt?.question||(state.lang==='en'&&s.questionEn)||s.question;}else{answers=s.choices.map(id=>name(db.birds.find(b=>b.id===id)));prompt=T(state.gameMode==='image'?'imageGameDesc':'songReady');}const selectedName=answers[s.correct]??'';
$('#scene').innerHTML=`<div class="scene-header">${sceneHeading(title,T('choose'))}<button class="secondary-btn" data-action="games">${ico('arrow-left')}${esc(T('exit'))}</button></div><div class="game-board"><div class="score-line"><span class="game-step">${esc(T('question'))} ${state.gameIdx+1} ${esc(T('of'))} ${state.gameSteps.length}</span><span style="color:var(--blue);font-weight:850">${esc(T('score'))}: ${state.score}</span></div><div class="score-track"><span style="width:${((state.gameIdx+(selected!==null?1:0))/Math.max(1,state.gameSteps.length))*100}%"></span></div><h2>${esc(prompt)}</h2>${state.gameMode==='image'?`<div class="mystery-stage"><img class="question-image mystery-image ${selected!==null?'revealed':''}" src="${bird.image}" alt="${esc(T('imageGame'))}"><span class="mystery-badge">${selected!==null?esc(name(bird)):'???'}</span></div>`:''}${state.gameMode==='song'?`<button class="song-play" data-action="playGameSong">${ico('headphones')} ${esc(T('playSong'))}</button>`:''}<div class="game-options">${answers.map((a,i)=>`<button class="game-option ${selected!==null?(i===s.correct?'correct':i===selected?'wrong':''):''}" data-action="answer" data-choice="${i}" ${selected!==null?'disabled':''}>${selected!==null&&i===s.correct?'<span class="mg-mark ok" aria-hidden="true">✓</span>':selected!==null&&i===selected?'<span class="mg-mark bad" aria-hidden="true">✕</span>':''}<b>${'ABCD'[i]}.</b> ${esc(a)}</button>`).join('')}</div>${selected!==null?`<div class="game-feedback ${selected===s.correct?'':'wrong'}">${esc(T(selected===s.correct?'correct':'wrong'))}${selected===s.correct?'':` ${esc(T('answerWas'))}: ${esc(selectedName)}.`}</div>`:''}<div class="game-answers"><button class="secondary-btn" data-action="games">${ico('arrow-left')}${esc(T('return'))}</button>${selected!==null?`<button class="primary-btn" data-action="nextGame">${esc(state.gameIdx+1===state.gameSteps.length?T('finish'):T('continue'))} ${ico('arrow-right')}</button>`:''}</div></div>`;}
function answerGame(choice){
 if(state.answer!==null)return;
 const s=currentStep();state.answer=choice;if(s.correct===choice)state.score++;logInteraction('juego_respuesta',{game:state.gameMode,bird:s.birdId,result:s.correct===choice?'correcto':'incorrecto'});stopSong();
 if(state.gameMode==='image'&&!state.reduced){
   const mystery=$('.mystery-image');mystery?.classList.add('revealed');
   const badge=$('.mystery-badge');const bird=db.birds.find(b=>b.id===s.birdId);
   if(badge&&bird)badge.textContent=name(bird);
   const buttons=$('.game-options');if(buttons)buttons.style.pointerEvents='none';
   setTimeout(()=>{if(state.scene==='game'&&currentStep()===s)renderGame()},690);
 }else renderGame();
}
function playSong(birdId, narration=false){const player=$('#songPlayer');const files=narration?narrationFiles:audioFiles;if(!files[birdId]){showToast(T('noSound'));return}const src=files[birdId].startsWith('/')?files[birdId]:'/assets/audio/'+encodeURIComponent(files[birdId]);if(player.src.endsWith(src)&&!player.paused){player.pause();return}player.pause();player.src=src;player.currentTime=0;player.volume=state.voiceVolume;player.play().catch(()=>showToast(T('noSound')));}
function stopSong(){const player=$('#songPlayer');player.pause();player.currentTime=0;}
function render(){updateAppLanguage();renderSidebar();if(state.scene==='home')renderHome();else if(state.scene==='recent')renderRecent();else if(state.scene==='games')renderGames();else if(state.scene==='mg'&&window.MiniGames)MiniGames.render();else if(state.scene==='id'&&window.Identify)Identify.render();else renderGame();if(state.accessOpen)renderAccess();if(state.detailId!==null)detailBackgroundInert(true);}
function changeRoute(route){if(detailPending||state.detailId!==null)closeDetail(false,false);stopSong();window.MiniGames?.stop();state.scene=route;state.page=0;state.gameMode=null;render();if(route==='games')refreshGames();else if(route==='home'||route==='recent')animateCatalogChange();resetActivity()}
function setSidebar(next){state.sidebar=Boolean(next);const s=$('#sidebar');s.classList.toggle('open',state.sidebar);$('#sidebarContent').inert=!state.sidebar;$('#sidebarToggle').setAttribute('aria-expanded',String(state.sidebar));$('#sidebarToggle').setAttribute('aria-label',state.sidebar?T('close'):T('categories'));resetActivity()}
function setCategory(id){const changed=state.scene!=='home'||state.catId!==(Number(id)||0);if(detailPending||state.detailId!==null)closeDetail(false,false);logInteraction('categoria_abierta',{category:Number(id)||0});state.catId=Number(id)||0;state.page=0;state.scene='home';state.search='';$('#searchInput').value='';render();if(changed)animateCatalogChange();resetActivity()}
// Seen states are independent: opening Recent clears the navigation counter, opening a
// species clears its own NEW badge. Both are local to this panel, not MySQL writes.
const sightingKey='ob-sightings-seen-v1';
function loadSeen(){try{const o=JSON.parse(localStorage.getItem(sightingKey)||'{}');return {recent:new Set(Array.isArray(o.recent)?o.recent.map(Number):[]),species:new Set(Array.isArray(o.species)?o.species.map(Number):[])};}catch{return {recent:new Set(),species:new Set()};}}
const seenSightings=loadSeen();
const sightingId=r=>Number(r.id||r.id_reciente);
const liveSighting=r=>Number.isSafeInteger(sightingId(r))&&sightingId(r)>0&&Number(r.expiresAt)>Date.now();
function activeCaptures(rows){return (rows||[]).filter(r=>liveSighting(r)&&r.imageUrl);}
function persistSeen(){try{localStorage.setItem(sightingKey,JSON.stringify({recent:[...seenSightings.recent],species:[...seenSightings.species]}));}catch{}}
function pruneSeen(){const ids=new Set(db.recent.map(sightingId));for(const set of Object.values(seenSightings))for(const id of set)if(!ids.has(id))set.delete(id);persistSeen();}
function acknowledgeRecent(){for(const r of db.recent)if(liveSighting(r))seenSightings.recent.add(sightingId(r));persistSeen();}
function acknowledgeSpecies(id,rows=db.recent){for(const r of rows)if(Number(r.id_especie)===Number(id)&&liveSighting(r))seenSightings.species.add(sightingId(r));persistSeen();updateSightingsBadges();}
function unreadRecent(){return db.recent.filter(r=>liveSighting(r)&&!seenSightings.recent.has(sightingId(r))).length;}
function unreadSpecies(id){return db.recent.filter(r=>liveSighting(r)&&Number(r.id_especie)===Number(id)&&!seenSightings.species.has(sightingId(r))).length;}
function birdBadgeLabel(b){const n=unreadSpecies(b.id);return name(b)+(n?` · ${n} ${T(n===1?'newSighting':'newSightings')}`:'');}
function recentBadge(){const n=unreadRecent();return `<span class="sighting-count" data-sighting-count ${n?'':'hidden'} aria-hidden="true">${n>99?'99+':n}</span>`;}
function speciesBadge(id){const n=unreadSpecies(id);return `<span class="sighting-new" data-sighting-new ${n?'':'hidden'} aria-hidden="true">${esc(T('newBadge'))}</span>`;}
function updateSightingsBadges(){
 const n=unreadRecent();document.querySelectorAll('[data-action="recent"]').forEach(el=>{const badge=el.querySelector('[data-sighting-count]');if(badge){badge.hidden=!n;badge.textContent=n>99?'99+':String(n);}el.setAttribute('aria-label',T('recents')+(n?` · ${n} ${T(n===1?'newSighting':'newSightings')}`:''));});
 document.querySelectorAll('.bird-card[data-action="detail"]').forEach(el=>{const b=db.birds.find(b=>b.id===Number(el.dataset.id));if(!b)return;const badge=el.querySelector('[data-sighting-new]');if(badge){badge.hidden=!unreadSpecies(b.id);badge.textContent=T('newBadge');}el.setAttribute('aria-label',birdBadgeLabel(b));});
}
const feedSignature=rows=>JSON.stringify(rows);
let recentFlight=null,feedReady=false;
function applyRecentFeed(rows){
 const next=(Array.isArray(rows)?rows:[]).filter(liveSighting);const changed=feedSignature(next)!==feedSignature(db.recent);db.recent=next;if(changed||!feedReady)pruneSeen();feedReady=true;
 if(changed&&state.scene==='recent'){renderRecent();}else updateSightingsBadges();
 if(state.detailId!==null&&state.detail)refreshDetailCaptures(next.filter(r=>Number(r.id_especie)===state.detailId));
}
async function loadRecents(){
 if(recentFlight)return recentFlight;
 recentFlight=(async()=>{const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),4500);try{const response=await fetch('/api/recent',{cache:'no-store',signal:controller.signal});if(!response.ok)throw new Error('recent');applyRecentFeed((await response.json()).items);}finally{clearTimeout(timer);}})();
 try{return await recentFlight;}finally{recentFlight=null;}
}
function expireSightings(){const next=db.recent.filter(liveSighting);if(next.length!==db.recent.length)applyRecentFeed(next);else if(state.detailId!==null&&state.detail){const rows=state.detail.captures||[];if(rows.some(r=>!liveSighting(r)))refreshDetailCaptures(rows.filter(liveSighting));}}
// Fetch once before opening. A request token prevents stale responses reopening a closed card.
let detailRequest=0,detailController=null,detailPending=false,detailReturnFocus=null;
function detailRegion(){return $('#catalogScroll')||$('.recent-items')||$('#scene .recent-empty')||$('#scene');}
function positionDetail(){
 const overlay=$('#modalRoot')?.querySelector('.detail-backdrop');const region=detailRegion();
 if(!overlay||!region?.getBoundingClientRect)return;
 if(overlay.classList.contains('is-closing'))return;
 const r=region.getBoundingClientRect();
 if(r.width<=0||r.height<=0)return;
 // Fill the content area from the scene heading to the end of the bird list.
 // Keep the global top bar, sidebar and page navigation outside the drawer.
 const heading=$('#scene .scene-header');
 const h=heading?.getBoundingClientRect?.();
 const top=h&&h.height>0?Math.min(h.top,r.top):r.top;
 // Sin navegación de páginas debajo (p. ej. avistamientos recientes, donde la lista mide lo que
 // sus elementos), la ficha llega al final de la escena; si no, con 1 o 2 avistamientos quedaba cortada.
 const scene=$('#scene');let bottom=r.top+r.height;
 // La ficha llega hasta el final de la escena (también tapa los puntos de página, que no se usan con la ficha
 // abierta): así gana altura y los botones de canto no quedan cortados.
 if(scene){const s=scene.getBoundingClientRect();bottom=Math.max(bottom,s.bottom-(parseFloat(getComputedStyle(scene).paddingBottom)||0));}
 for(const [key,val] of Object.entries({left:r.left,top,width:r.width,height:bottom-top}))overlay.style[key]=`${val}px`;
}
let detailResize=null,detailInertRegions=[];
function detailBackgroundInert(value){
 $('#app').classList.toggle('detail-open',Boolean(value));
 for(const node of detailInertRegions)node.inert=false;detailInertRegions=[];
 if(detailResize){detailResize.disconnect();detailResize=null;}
 if(!value)return;
 const region=detailRegion();
 // Disable only the elements covered by the expanded drawer.
 detailInertRegions=[...new Set([region,$('#scene .scene-header'),$('#scene .content-info')].filter(node=>node&&node!==$('#scene')))];
 for(const node of detailInertRegions)node.inert=true;
 if(region&&typeof ResizeObserver!=='undefined'){
   detailResize=new ResizeObserver(positionDetail);detailResize.observe(region);
   const heading=$('#scene .scene-header');if(heading)detailResize.observe(heading);
 }
 positionDetail();
}
window.addEventListener('resize',positionDetail);
function cancelDetailRequest(){detailRequest++;detailController?.abort();detailController=null;detailPending=false;}
// Etapa 3 · fluidez. La primera ficha de la sesión tardaba el doble: el navegador procesa sus estilos
// la primera vez que los usa. Se hace una vez, oculto, cuando el panel está quieto.
let detailWarmed=false;
function warmDetail(){
 if(detailWarmed)return;
 if(state.detailId!==null||detailPending||state.exitOpen||!db?.birds?.length){setTimeout(()=>idleRun(warmDetail),4000);return;}
 detailWarmed=true;
 const mode=state.galleryMode,photo=state.detailPhoto;
 try{
   const box=document.createElement('div');box.setAttribute('aria-hidden','true');box.inert=true;
   box.style.cssText='position:fixed;inset:0;visibility:hidden;pointer-events:none;z-index:-1;contain:strict';
   box.innerHTML=`<div class="modal-backdrop detail-backdrop" style="animation:none"><section class="detail-dialog museum-detail" style="animation:none">${detailContent({...db.birds[0],captures:[]})}</section></div>`;
   document.body.appendChild(box);void box.offsetHeight;box.remove();
 }catch{}finally{state.galleryMode=mode;state.detailPhoto=photo;}
}
function idleRun(fn){(window.requestIdleCallback||((f)=>setTimeout(f,200)))(fn,{timeout:3000});}
// Al tocar una tarjeta se pide la ficha y se decodifica su primera foto mientras el dedo sigue abajo
// (unos 100 ms antes del clic). La respuesta se reutiliza durante 20 s.
const detailCache=new Map(),DETAIL_CACHE_MS=20000;
function prefetchDetail(id){
 const bird=db?.birds?.find(b=>b.id===Number(id));if(!bird)return null;
 const hit=detailCache.get(bird.id);if(hit&&Date.now()-hit.t<DETAIL_CACHE_MS)return hit.promise;
 const promise=fetch(`/api/species/${bird.id}`,{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('detail');return r.json()}).then(data=>{
   const first=currentGallery({...bird,...data,captures:[]},'original')[0];
   if(first?.url){const im=new Image();im.decoding='async';im.src=first.url;im.decode?.().catch(()=>{});}
   return data;
 });
 promise.catch(()=>detailCache.delete(bird.id));
 detailCache.set(bird.id,{t:Date.now(),promise});
 if(detailCache.size>24)detailCache.delete(detailCache.keys().next().value);
 return promise;
}
document.addEventListener('pointerdown',e=>{const card=e.target.closest?.('[data-action="detail"]');if(card)prefetchDetail(card.dataset.id);},{passive:true,capture:true});
// El borde amarillo de foco es para quien usa teclado. En la pantalla táctil aparecía de vez en cuando
// (al cerrar una ficha el foco vuelve a la tarjeta) y parecía un error. Solo se muestra después de usar teclado.
const TECLAS_NAVEGACION=new Set(['Tab','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Enter',' ','Home','End','PageUp','PageDown','Escape']);
document.addEventListener('keydown',e=>{if(TECLAS_NAVEGACION.has(e.key)&&!e.ctrlKey&&!e.metaKey&&!e.altKey)document.documentElement.classList.add('ov-teclado');},true);
document.addEventListener('pointerdown',()=>document.documentElement.classList.remove('ov-teclado'),{passive:true,capture:true});
async function openDetail(id,captureId=null){
 const bird=db.birds.find(b=>b.id===Number(id));if(!bird||state.exitOpen)return;
 cancelDetailRequest();const request=detailRequest;detailPending=true;const controller=new AbortController();detailController=controller;
 detailReturnFocus=document.activeElement;stopSong();resetActivity();
 let data=bird,detailLoaded=false;const timer=setTimeout(()=>controller.abort(),2500);
 try{const pending=prefetchDetail(bird.id);if(!pending)throw Error('detail');
   const json=await Promise.race([pending,new Promise((_,rej)=>controller.signal.addEventListener('abort',()=>rej(Object.assign(Error('abort'),{name:'AbortError'})),{once:true}))]);
   data={...bird,...json};detailLoaded=true;}
 catch(err){if(err.name!=='AbortError')console.warn('Detail data',err);}
 finally{clearTimeout(timer);}
 if(request!==detailRequest||state.exitOpen)return;
 detailController=null;const selectedPhoto=0;
 data.captures=(data.captures||[]).filter(liveSighting);
 if(!detailLoaded&&feedReady)data.captures=db.recent.filter(r=>Number(r.id_especie)===bird.id&&liveSighting(r));
 // Decode the first visible image while the drawer is still off-screen (bounded wait).
 const first=currentGallery(data,'original')[selectedPhoto];
 if(first?.url){const image=new Image();image.src=first.url;if(image.decode){let timeout;try{await Promise.race([image.decode(),new Promise(resolve=>timeout=setTimeout(resolve,350))]);}catch{}finally{clearTimeout(timeout);}}}
 if(request!==detailRequest||state.exitOpen)return;
 detailPending=false;state.detailId=bird.id;state.detail=data;state.galleryMode='original';state.preferredCapture=captureId;state.detailPhoto=selectedPhoto;acknowledgeSpecies(bird.id,[...db.recent,...data.captures]);logInteraction('ficha_abierta',{bird:bird.id});renderDetail(data);resetActivity();if(state.reader)say(name(data)+'. '+detailText(data,'description'));
}
function currentGallery(b,mode=state.galleryMode){
 const captures=activeCaptures(b.captures).map(c=>({id:sightingId(c),url:c.imageUrl,label:(c.origin==='video_pregrabado'?T('liveVideo'):T('captured'))+(c.time?' · '+c.time:'')+(c.confidence!=null?' · '+Math.round(Number(c.confidence)*100)+'%':''),illustration:false,capture:true}));
 if(mode==='captures'&&captures.length)return captures;
 const originals=(b.photos||[]).filter(p=>p.url).map(p=>({url:p.url,label:T('photo')+(p.sex?' · '+p.sex:''),illustration:false}));
 return originals.length?[...originals,{url:b.image,label:T('illustration'),illustration:true}]:[{url:b.image,label:T('illustration'),illustration:true}];
}
function galleryMarkup(bird){
 const captures=activeCaptures(bird.captures);if(!captures.length)state.galleryMode='original';
 const showing=state.galleryMode==='captures',gallery=currentGallery(bird);state.detailPhoto=Math.max(0,Math.min(state.detailPhoto,gallery.length-1));const item=gallery[state.detailPhoto];
 return `<div class="gallery-heading"><span>${ico(showing?'camera':'image')} ${esc(T(showing?'recentPhotos':'originalPhotos'))}</span><small>${gallery.length} ${esc(gallery.length===1?(state.lang==='es'?'imagen':state.lang==='pt'?'imagem':'image'):(state.lang==='es'?'imágenes':state.lang==='pt'?'imagens':'images'))}</small></div>
 ${captures.length?`<button class="gallery-switch ${showing?'is-captures':''}" data-action="toggleGallery" aria-pressed="${showing}">${ico(showing?'image':'camera')}<span>${esc(T(showing?'viewOriginal':'viewCaptures'))}</span>${showing?'':`<b>${captures.length}</b>`}${ico('arrow-right')}</button>`:''}
 <div class="detail-photo"><img id="detailImage" class="${item.illustration?'hero-illustration':''}" src="${esc(item.url)}" alt="${esc(item.label)}" decoding="async">
 ${gallery.length>1?`<button class="photo-arrow left" data-action="photoPrev" aria-label="${esc(T('prev'))}">${ico('chevron-left')}</button><button class="photo-arrow right" data-action="photoNext" aria-label="${esc(T('next'))}">${ico('chevron-right')}</button>`:''}
 <span id="photoCount" class="photo-count">${state.detailPhoto+1} / ${gallery.length}</span></div>
 <div class="detail-caption" id="detailCaption">${esc(item.label)}</div>
 ${gallery.length>1?`<div class="detail-thumbs">${gallery.map((p,i)=>`<button class="thumb ${i===state.detailPhoto?'active':''}" data-action="photoSelect" data-id="${i}" aria-label="${esc(p.label)}" aria-pressed="${i===state.detailPhoto}"><img src="${esc(thumbnailUrl(p.url))}" loading="lazy" decoding="async" alt=""></button>`).join('')}</div>`:''}
 <div class="gallery-note">${esc(T(showing?'captureExpiry':'originalHint'))}</div>`;
}
function updateDetailGallery(){
 const section=$('#modalRoot .detail-gallery');if(!section||!state.detail)return;
 const focused=document.activeElement?.dataset?.action==='toggleGallery';const y=section.scrollTop;section.innerHTML=galleryMarkup(state.detail);section.scrollTop=y;
 section.setAttribute('aria-label',T(state.galleryMode==='captures'?'recentPhotos':'originalPhotos'));
 if(focused){const control=section.querySelector('[data-action="toggleGallery"]')||$('#modalRoot .close-btn');control?.focus({preventScroll:true});}
}
function refreshDetailCaptures(rows){
 if(!state.detail)return;const old=state.detail.captures||[],next=rows.filter(liveSighting);
 if(feedSignature(old)===feedSignature(next))return;
 const wasCaptures=state.galleryMode==='captures',oldId=wasCaptures?old.filter(c=>c.imageUrl)[state.detailPhoto]?.id:null;
 state.detail.captures=next;
 if(wasCaptures){const available=activeCaptures(next);if(!available.length){state.galleryMode='original';state.detailPhoto=0;}else{const index=available.findIndex(c=>sightingId(c)===Number(oldId));state.detailPhoto=index>=0?index:0;}}
 updateDetailGallery();
}
function toggleGallery(){
 if(!state.detail)return;const captures=activeCaptures(state.detail.captures);
 if(state.galleryMode==='original'&&captures.length){state.galleryMode='captures';const index=captures.findIndex(c=>sightingId(c)===Number(state.preferredCapture));state.detailPhoto=index>=0?index:0;state.preferredCapture=null;acknowledgeSpecies(state.detailId,state.detail.captures);}else{state.galleryMode='original';state.detailPhoto=0;}
 updateDetailGallery();resetActivity();
}
function detailContent(bird){
 const info=[['features',detailText(bird,'description'),'feather','#51b755','#eff9ee'],['food',detailText(bird,'food'),'utensils','#f58a3a','#fff5ec'],['where',detailText(bird,'habitat'),'map-pin','#188fbf','#eaf7fc'],['curiosity',detailText(bird,'curiosity'),'lightbulb','#e5a90c','#fff9e7']];
 return `
 <div class="detail-head"><span class="detail-habitat-icon" aria-hidden="true">${categoryIcon(bird.categoryId,habitatIcons[(bird.categoryId-1)%habitatIcons.length])}</span><div class="detail-titles"><span class="eyebrow">${esc(T('gallery'))} · ${esc(catName(bird.categoryId))}</span><h2 id="detailTitle" class="detail-title">${esc(name(bird))}</h2><p class="detail-sub">${esc(bird.scientific)}</p></div><button class="close-btn" data-action="closeDetail" aria-label="${esc(T('close'))}">${ico('x')}</button></div>
 <div class="detail-body"><section class="detail-gallery" aria-label="${esc(T(state.galleryMode==='captures'?'recentPhotos':'originalPhotos'))}">${galleryMarkup(bird)}</section>
 <div class="detail-info">${info.map(([title,txt,icon,accent,soft])=>`<article class="fact-card" data-fact="${title}" style="--accent:${accent};--soft:${soft}"><div class="fact-title"><span class="fact-icon">${ico(icon)}</span>${esc(T(title))}</div><p>${esc(txt||'—')}</p></article>`).join('')}</div></div>
 <div class="detail-actions">${narrationFiles[bird.id]?`<button class="secondary-btn" data-action="birdNarration" data-id="${bird.id}">${ico('volume-2')}${state.lang==='en'?'Listen to narration':'Escuchar narración'}</button>`:''}<button class="secondary-btn" data-action="stopSong">${ico('volume-x')}${esc(T('stopSong'))}</button><button class="primary-btn" data-action="birdSong" data-id="${bird.id}">${ico('volume-2')}${esc(T('song'))}</button></div>`;
}
function renderDetail(bird){
 const root=$('#modalRoot');const existing=root.querySelector('.detail-backdrop:not(.is-closing) .museum-detail');
 const content=detailContent(bird);
 if(existing){detailBackgroundInert(true);const y=existing.scrollTop,infoY=existing.querySelector('.detail-info')?.scrollTop||0;existing.innerHTML=content;existing.scrollTop=y;const info=existing.querySelector('.detail-info');if(info)info.scrollTop=infoY;return;}
 root.innerHTML=`<div class="modal-backdrop detail-backdrop" data-action="dismissDetailBackdrop"><section class="detail-dialog museum-detail" role="dialog" aria-labelledby="detailTitle">${content}</section></div>`;
 detailBackgroundInert(true);$('#modalRoot .close-btn')?.focus({preventScroll:true});
}
function galleryChange(delta,absolute=false){if(state.detailId===null)return;expireSightings();const b=state.detail||db.birds.find(x=>x.id===state.detailId);const gallery=currentGallery(b);state.detailPhoto=absolute?Math.max(0,Math.min(gallery.length-1,delta)):(state.detailPhoto+delta+gallery.length)%gallery.length;const p=gallery[state.detailPhoto];const photo=$('#detailImage');if(!photo)return;photo.src=p.url;photo.alt=p.label;photo.classList.toggle('hero-illustration',p.illustration);$('#photoCount').textContent=`${state.detailPhoto+1} / ${gallery.length}`;$('#detailCaption').textContent=p.label;document.querySelectorAll('.thumb').forEach((t,i)=>{t.classList.toggle('active',i===state.detailPhoto);t.setAttribute('aria-pressed',String(i===state.detailPhoto));});const thumbs=$('.detail-thumbs'),active=thumbs?.querySelector('.thumb.active');if(active){const r=active.getBoundingClientRect(),v=thumbs.getBoundingClientRect();if(r.left<v.left||r.right>v.right)thumbs.scrollTo({left:thumbs.scrollLeft+r.left-v.left-(v.width-r.width)/2,behavior:motionAllowed()?'smooth':'auto'});}}
function closeDetail(immediate=false,restoreFocus=true){
 cancelDetailRequest();state.detailId=null;state.detail=null;state.galleryMode='original';stopSong();resetActivity();if(state.scene==='recent'){acknowledgeRecent();updateSightingsBadges();}
 const root=$('#modalRoot'),backdrop=root.querySelector('.detail-backdrop');
 const focus=restoreFocus?detailReturnFocus:null;detailReturnFocus=null;
 // Release the catalogue immediately so a category click can render the new list
 // behind the exiting drawer. Keep the old rectangle fixed during the animation.
 detailBackgroundInert(false);
 const restore=()=>{if(!state.exitOpen&&!state.roulette&&state.detailId===null&&!detailPending&&focus?.isConnected)focus.focus({preventScroll:true});};
 if(!backdrop){restore();return;}
 const remove=()=>{if(!backdrop.isConnected)return;backdrop.remove();restore();};
 if(immediate||state.reduced||matchMedia('(prefers-reduced-motion: reduce)').matches){remove();return;}
 if(backdrop.classList.contains('is-closing'))return;
 backdrop.classList.add('is-closing');backdrop.inert=true;
 const panel=backdrop.querySelector('.museum-detail');panel.addEventListener('animationend',e=>{if(e.target===panel&&e.animationName==='detailSlideOut')remove();});setTimeout(remove,330);
}
function dismissDetailOutside(event){
 if(state.exitOpen||(state.detailId===null&&!detailPending))return;
 const panel=$('#modalRoot .museum-detail');
 if(panel?.contains(event.target))return;
 // A pending request must not reopen a card after navigating away. A click
 // selecting another bird is allowed to replace it through openDetail().
 if(detailPending&&event.target.closest('[data-action="detail"],[data-action="recentDetail"]'))return;
 closeDetail(false,false);
}
const rouletteColors=['#ffcf27','#82c136','#5bbcd0','#3e67bb','#f48f4b','#e8786c'];
// The raffle stays still until a visitor explicitly presses Spin.
// One timed sequence controls both phases and can be cancelled at any time.
function startRoulette(){
 if(state.exitOpen||state.roulette||!db.birds.length)return;
 if(detailPending||state.detailId!==null)closeDetail(false,false);
 if($('#modalRoot').querySelector('.detail-backdrop.is-closing')){setTimeout(()=>{if(!state.exitOpen&&state.detailId===null&&!detailPending)startRoulette();},350);return;}
 stopSong();resetActivity();
 const groups=db.categories.map(c=>({category:c,birds:db.birds.filter(b=>b.categoryId===c.id)})).filter(g=>g.birds.length);
 if(!groups.length)return;
 const sector=360/groups.length;
 state.roulette={groups,timers:[],spinning:false,finished:false,phase:'ready'};
 $('#modalRoot').innerHTML=`<div class="modal-backdrop" data-action="rouletteBackdrop"><section class="roulette-dialog museum-roulette" role="dialog" aria-modal="true" aria-labelledby="rouletteHeading">
 <div class="roulette-head"><div><span class="roulette-kicker">OBREVISION · COLBÚN</span><h2 id="rouletteHeading">${esc(T('rouletteTitle'))}</h2><p>${esc(T('rouletteHelp'))}</p></div><button class="close-btn" data-action="closeRoulette" aria-label="${esc(T('close'))}">${ico('x')}</button></div>
 <div class="roulette-stage" id="rouletteStage"><div class="roulette-stage-kicker" id="rouletteStageLabel">${esc(T('rouletteAwait'))}</div>
 <div class="roulette-wrap"><div class="roulette-wheel" id="rouletteWheel" style="--sector:${sector}deg;--sectors:${groups.length};background:conic-gradient(${groups.map((g,i)=>`${palette[(g.category.id-1)%palette.length]} ${i*sector}deg ${(i+1)*sector}deg`).join(',')})">${groups.map((g,i)=>{const a=(i*sector+sector/2-90)*Math.PI/180;const icon=habitatIcons[(g.category.id-1)%habitatIcons.length];return `<span class="wheel-option wheel-category-icon" aria-label="${esc(catName(g.category.id))}" title="${esc(catName(g.category.id))}" style="left:${50+32*Math.cos(a)}%;top:${50+32*Math.sin(a)}%;transform:translate(-50%,-50%)">${ico(icon)}</span>`}).join('')}</div><span class="wheel-arrow" aria-hidden="true"></span></div>
 <div class="roulette-result" id="rouletteResult" role="status" aria-live="polite">${esc(T('rouletteReady'))}</div></div>
 <div class="roulette-actions"><button class="secondary-btn" data-action="closeRoulette">${ico('x')}${esc(T('exit'))}</button><button class="primary-btn" id="rouletteSpinButton" data-action="spin">${ico('rotate-cw')}${esc(T('startDraw'))}</button></div>
 <p class="roulette-hint">${esc(T('rouletteCancel'))}</p></section></div>`;
 $('#rouletteSpinButton')?.focus({preventScroll:true});
}
function spinRoulette(){
 const r=state.roulette;if(!r||r.spinning||r.finished)return;
 r.spinning=true;r.phase='category';
 const groupIndex=Math.floor(Math.random()*r.groups.length);r.group=r.groups[groupIndex];
 const spinBtn=$('#rouletteSpinButton');if(spinBtn){spinBtn.disabled=true;spinBtn.innerHTML=ico('rotate-cw')+esc(T('rouletteSpinning'))}
 const n=r.groups.length,sector=360/n;
 const angle=360*5+(360-(groupIndex+.5)*sector)%360;
 const wheel=$('#rouletteWheel');
 $('#rouletteStageLabel').textContent=T('categoryPhase');
 $('#rouletteResult').textContent=T('rouletteSpinning');
 const WHEEL_MS=state.reduced?0:3600;
 const HOLD_MS=state.reduced?120:1100;
 const REEL_MS=state.reduced?0:5300;
 const RESULT_MS=state.reduced?150:2300;
 if(wheel&&!state.reduced){wheel.style.transition=`transform ${WHEEL_MS}ms cubic-bezier(.11,.72,.17,1)`;requestAnimationFrame(()=>requestAnimationFrame(()=>{if(state.roulette===r)wheel.style.transform=`rotate(${angle}deg)`}));}
 const later=(fn,ms)=>{const tid=setTimeout(()=>{if(state.roulette===r)fn()},ms);r.timers.push(tid)};
 later(()=>{if(state.roulette===r){$('#rouletteStageLabel').textContent=T('selectedHabitat')+' · '+catName(r.group.category.id);$('#rouletteResult').textContent=T('rouletteCategoryHold')}},WHEEL_MS);
 later(()=>{
  r.phase='reel';
  const birds=r.group.birds;const winner=birds[Math.floor(Math.random()*birds.length)];r.winner=winner;
  const count=40,winIndex=32;
  const items=Array.from({length:count},(_,i)=>i===winIndex?winner:birds[Math.floor(Math.random()*birds.length)]);
  $('#rouletteStage').innerHTML=`<div class="roulette-stage-kicker">${esc(T('selectedHabitat'))} <strong>${esc(catName(r.group.category.id))}</strong></div>
  <div class="reel-viewport" id="reelViewport"><div class="reel-track" id="reelTrack">${items.map((b,i)=>`<div class="reel-card ${i===winIndex?'winning-card':''}" style="--accent:${palette[(b.categoryId-1)%palette.length]}"><img src="${b.image}" alt=""><b>${esc(name(b))}</b></div>`).join('')}</div><span class="reel-marker"></span></div>
  <div class="roulette-result" id="rouletteResult" role="status" aria-live="polite">${esc(T('reelPhase'))}</div>`;
  const viewport=$('#reelViewport'),track=$('#reelTrack');
  const card=track.querySelector('.reel-card');
  const trackStyles=getComputedStyle(track);const gap=parseFloat(trackStyles.columnGap)||14;
  const step=card.getBoundingClientRect().width+gap;
  const final=winIndex*step+card.getBoundingClientRect().width/2-viewport.clientWidth/2;
  track.style.transform='translate3d(0,0,0)';
  if(!state.reduced){requestAnimationFrame(()=>requestAnimationFrame(()=>{if(state.roulette!==r)return;track.style.transition=`transform ${REEL_MS}ms cubic-bezier(.09,.67,.13,1)`;track.style.transform=`translate3d(${-final}px,0,0)`;}));}
  else track.style.transform=`translate3d(${-final}px,0,0)`;
  later(()=>{
    r.phase='done';r.finished=true;r.spinning=false;
    $('#rouletteResult').innerHTML=`<strong>${esc(T('selectedBird'))}</strong> ${esc(name(winner))}`;
    const actions=$('#modalRoot .roulette-actions');if(actions)actions.innerHTML=`<button class="secondary-btn" data-action="closeRoulette">${ico('x')}${esc(T('exit'))}</button><button class="primary-btn" data-action="rouletteReveal" data-id="${winner.id}">${ico('book-open')}${esc(name(winner))}</button>`;
    $('#reelTrack .winning-card')?.classList.add('revealed');
    later(()=>{if(state.roulette!==r)return;closeRoulette();openDetail(winner.id)},RESULT_MS);
  },REEL_MS+130);
 },WHEEL_MS+HOLD_MS);
}
function closeRoulette(){
 if(state.roulette){(state.roulette.timers||[]).forEach(clearTimeout);if(state.roulette.timer)clearTimeout(state.roulette.timer)}
 state.roulette=null;$('#modalRoot').innerHTML='';resetActivity();
}
// Administrative close. Never store the PIN in client-side JavaScript.
// The localhost server validates it before shutting down.
const localFreeExit = false; // La salida del kiosco siempre exige el PIN institucional.
function requestExit(){
 if(state.exitOpen)return;
 if(state.detailId!==null||detailPending||$('#modalRoot').querySelector('.detail-backdrop'))closeDetail(true);
 state.exitOpen=true;state.exitBusy=false;
 $('#modalRoot').innerHTML=`<div class="modal-backdrop exit-backdrop"><section class="exit-dialog" role="dialog" aria-modal="true" aria-labelledby="exitHeading" aria-describedby="exitHelp">
 <div class="exit-symbol">${ico('lock-keyhole')}</div><h2 id="exitHeading">${esc(T('exitTitle'))}</h2><p id="exitHelp">${esc(localFreeExit ? (state.lang==='pt'?'Fechar o painel de desenvolvimento?':state.lang==='en'?'Close the development panel?':'¿Cerrar el panel de desarrollo?') : T('exitHelp'))}</p>
 <form id="exitForm" autocomplete="off">${localFreeExit ? '' : `<label for="exitPin">${esc(T('exitPin'))}</label><input id="exitPin" type="password" inputmode="numeric" maxlength="32" required autocomplete="off" aria-describedby="exitError" placeholder="••••••">`}<p id="exitError" class="exit-error" role="alert" aria-live="assertive"></p>
 <div class="exit-actions"><button type="button" class="secondary-btn" data-action="exitCancel">${ico('arrow-left')}${esc(T('exitCancel'))}</button><button type="submit" id="exitConfirmButton" class="primary-btn">${ico('power')}${esc(T('exitConfirm'))}</button></div></form>
 </section></div>`;
 $('#main').inert=true;$('#sidebar').inert=true;$('.topbar').inert=true;
 ($('#exitPin') || $('#exitConfirmButton')).focus({preventScroll:true});
}
function cancelExit(){if(!state.exitOpen||state.exitBusy)return;state.exitOpen=false;$('#modalRoot').innerHTML='';$('#main').inert=false;$('#sidebar').inert=false;$('.topbar').inert=false;resetActivity()}
async function confirmExit(){
 if(!state.exitOpen||state.exitBusy)return;
 const pin=$('#exitPin')?.value||'';
 if(!localFreeExit&&!pin){$('#exitError').textContent=T('exitWrong');return}
 state.exitBusy=true;$('#exitConfirmButton').disabled=true;
 try{
  const resp=await fetch('/api/exit',{method:'POST',headers:{'Content-Type':'application/json','X-ObreVision-Exit':'1'},body:JSON.stringify({pin})});
  if(!resp.ok){$('#exitError').textContent=resp.status===403?T('exitWrong'):T('exitFailed');if($('#exitPin')){$('#exitPin').value='';$('#exitPin').focus();}return}
  $('#modalRoot').innerHTML=`<div class="modal-backdrop exit-backdrop"><section class="exit-dialog" role="status"><div class="exit-symbol">${ico('check')}</div><h2>${esc(T('exitClosed'))}</h2></section></div>`;
  // El servidor local autoriza el cierre; Python destruye la ventana. Si existe el puente pywebview se usa también.
  if(window.pywebview?.api?.close_window){await window.pywebview.api.close_window()}
  else setTimeout(()=>{try{window.close()}catch(e){}},250);
 }catch(e){if($('#exitError'))$('#exitError').textContent=T('exitFailed');console.error('Exit unavailable',e)}
 finally{state.exitBusy=false;const button=$('#exitConfirmButton');if(button)button.disabled=false;}
}
function openAccess(){state.accessOpen=!state.accessOpen;$('#accessBtn').setAttribute('aria-expanded',String(state.accessOpen));$('#accessPanel').hidden=!state.accessOpen;if(state.accessOpen)renderAccess();resetActivity()}
function renderAccess(){if(window.A11y)return A11y.renderPanel();const panel=$('#accessPanel');panel.innerHTML=`<div class="access-header"><h2>${esc(T('accessTitle'))}</h2><button class="close-btn" data-action="closeAccess" aria-label="${esc(T('close'))}">${ico('x')}</button></div><p>${esc(T('accessSubtitle'))}</p>${[['reader',T('screenReader'),state.reader],['motion',T('reduceMotion'),state.reduced],['contrast',T('highContrast'),state.highContrast]].map(([kind,label,on])=>`<div class="access-row"><label for="setting-${kind}">${esc(label)}</label><button id="setting-${kind}" class="switch ${on?'on':''}" data-action="toggleSetting" data-kind="${kind}" role="switch" aria-checked="${on}" aria-label="${esc(label)}"></button></div>`).join('')}<div class="access-row"><label>${esc(T('fontSize'))}</label><div class="scale-actions"><button data-action="fontDown" aria-label="A menos">A−</button><b>${Math.round(state.font*100)}%</b><button data-action="fontUp" aria-label="A más">A+</button></div></div><div class="access-row" style="display:block"><label for="voiceSlider">${esc(T('voiceVolume'))}</label><input id="voiceSlider" class="volume-range" type="range" min="0" max="1" step="0.05" value="${state.voiceVolume}" aria-label="${esc(T('voiceVolume'))}"></div><p class="access-note">${esc(T('screenReaderInfo'))}<br>${esc(T('settingsInfo'))}</p>`;}
function applySettings(){document.documentElement.style.setProperty('--font-scale',state.font);document.documentElement.classList.toggle('high-contrast',state.highContrast);document.documentElement.classList.toggle('reduce-motion',state.reduced);$('#songPlayer').volume=state.voiceVolume;window.A11y?.apply();}
function toggleSetting(kind){if(kind==='reader'){state.reader=!state.reader;if(!state.reader){speechSynthesis.cancel();delete state.armed}}else if(kind==='motion')state.reduced=!state.reduced;else if(kind==='contrast')state.highContrast=!state.highContrast;applySettings();renderAccess();}
function say(text){if(!(state.reader||state.voice))return;if(window.A11y)return A11y.speak(text);if(!('speechSynthesis' in window))return;try{speechSynthesis.cancel();const utter=new SpeechSynthesisUtterance(text);utter.lang=state.lang==='es'?'es-CL':'en-US';const localVoice=speechSynthesis.getVoices().find(v=>v.localService===true&&v.lang.toLowerCase().startsWith(state.lang));if(!localVoice)return;utter.voice=localVoice;utter.volume=state.voiceVolume;utter.rate=.93;speechSynthesis.speak(utter)}catch(e){console.warn('Speech unavailable',e)}}
function resetActivity(){state.lastActivity=Date.now()}
function act(action,element){const id=element?.dataset.id;switch(action){case'exitCancel':cancelExit();break;case'exitConfirm':confirmExit();break;case'category':setCategory(id);break;case'home':changeRoute('home');break;case'recent':changeRoute('recent');break;case'games':changeRoute('games');break;case'startIdentify':startGame('identify');break;case'openRefugio':window.OVRefugio?.abrir();break;case'clearSearch':$('#searchInput').value='';state.search='';setCategory(0);break;case'page':goCatalogPage(Number(id));break;case'nextPage':goCatalogPage(state.page+1);break;case'prevPage':goCatalogPage(state.page-1);break;case'detail':openDetail(id);break;case'recentDetail':openDetail(id,Number(element.dataset.capture)||null);break;case'closeDetail':closeDetail();break;case'toggleGallery':toggleGallery();break;case'photoPrev':galleryChange(-1);break;case'photoNext':galleryChange(1);break;case'photoSelect':galleryChange(Number(id),true);break;case'birdNarration':playSong(Number(id),true);break;case'birdSong':playSong(Number(id));break;case'stopSong':stopSong();break;case'refresh':loadRecents().then(()=>{if(state.scene==='recent'&&state.detailId===null)renderRecent();showToast(T('refreshing'))}).catch(()=>showToast(T('connectionError')));break;case'roulette':startRoulette();break;case'spin':spinRoulette();break;case'closeRoulette':closeRoulette();break;case'rouletteReveal':{const b=Number(id);closeRoulette();openDetail(b);break;}case'startGame':startGame(element.dataset.kind);break;case'answer':answerGame(Number(element.dataset.choice));break;case'nextGame':state.gameIdx++;state.answer=null;state.gameFinished=state.gameIdx>=state.gameSteps.length;if(state.gameFinished)logInteraction('juego_fin',{game:state.gameMode,result:'finalizado',durationMs:Math.min(1000000,Date.now()-state.gameStartedAt)});renderGame();break;case'playGameSong':{let s=currentStep();if(s)playSong(s.birdId);break;}case'closeAccess':openAccess();break;case'toggleSetting':toggleSetting(element.dataset.kind);break;case'fontUp':window.A11y?A11y.act('a11yTextUp'):(state.font=Math.min(2,state.font+.25),applySettings(),renderAccess());break;case'fontDown':window.A11y?A11y.act('a11yTextDown'):(state.font=Math.max(1,state.font-.25),applySettings(),renderAccess());break;case'fullscreen':{const d=document.documentElement;if(document.fullscreenElement){document.exitFullscreen?.()}else{d.requestFullscreen?.().catch(()=>showToast('F11'))}break;}default:if(action.startsWith('mg'))window.MiniGames?.act(action,element);else if(action.startsWith('ident'))window.Identify?.act(action,element);else if(action.startsWith('a11y'))window.A11y?.act(action,element);}}
let lastPanelInput=Date.now();
function panelInput(e){lastPanelInput=Date.now();if(e.type==='pointerdown'){if(state.accessOpen&&!e.target.closest('#accessPanel,#accessBtn'))openAccess();if(state.sidebar&&!e.target.closest('#sidebar'))setSidebar(false);}}
function bindLanguages(){const menu=$('#languageMenu'),btn=$('#langBtn');const close=()=>{menu.hidden=true;btn.setAttribute('aria-expanded','false')};btn.addEventListener('click',()=>{menu.hidden=!menu.hidden;btn.setAttribute('aria-expanded',String(!menu.hidden));if(!menu.hidden)menu.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true})});menu.addEventListener('click',e=>{const choice=e.target.closest('[data-lang]');if(!choice)return;state.lang=choice.dataset.lang;localStorage.setItem('ob-lang',state.lang);close();render();if(state.detailId!==null)renderDetail(state.detail||db.birds.find(b=>b.id===state.detailId));if(state.roulette)closeRoulette();resetActivity();btn.focus({preventScroll:true})});document.addEventListener('pointerdown',e=>{if(!e.target.closest('#languageWrap'))close()},true);document.addEventListener('keydown',e=>{if(!menu.hidden&&e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();close();btn.focus()}},true);}
function bind(){for(const ev of ['pointerdown','pointermove','keydown','wheel','touchstart'])document.addEventListener(ev,panelInput,{capture:true,passive:true});setInterval(()=>{if(Date.now()-lastPanelInput<10000||state.exitOpen||state.voice)return;if(state.accessOpen)openAccess();if(state.sidebar)setSidebar(false);},250);setInterval(rotateGuide,8000);document.addEventListener('click',dismissDetailOutside,true);document.addEventListener('submit',e=>{if(e.target?.id==='exitForm'){e.preventDefault();confirmExit()}});for(let kind of ['keydown','wheel','touchstart','pointerdown'])document.addEventListener(kind,resetActivity,{passive:true});$('#sidebarToggle').addEventListener('click',()=>setSidebar(!state.sidebar));$('#accessBtn').addEventListener('click',openAccess);$('#fullscreenBtn').addEventListener('click',cycleCatalogLayout);$('#voiceBtn').addEventListener('click',()=>window.A11y?.setVoice(true));bindLanguages();$('#searchInput').addEventListener('input',e=>{if(detailPending||state.detailId!==null)closeDetail(false,false);state.search=e.target.value;state.scene='home';state.page=0;renderHome();});$('#searchInput').addEventListener('focus',()=>{if(state.scene!=='home'){if(detailPending||state.detailId!==null)closeDetail(false,false);state.scene='home';render()}});
document.addEventListener('click',e=>{if(state.exitOpen&&!e.target.closest('.exit-dialog'))return;const btn=e.target.closest('[data-action]');if(!btn){if(e.target.matches('.modal-backdrop')){if(state.roulette)closeRoulette();else if(state.detailId!==null)closeDetail();}return}if(btn.disabled)return;const action=btn.dataset.action;if(action==='dismissDetailBackdrop'){if(e.target===btn)closeDetail();return;}if(action==='rouletteBackdrop'){if(e.target===btn)closeRoulette();return;}act(action,btn);});
document.addEventListener('keydown',e=>{if(!state.exitOpen&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();$('#searchInput').focus();return}if(e.key==='Escape'){e.preventDefault();if(state.exitOpen){cancelExit();return}if(state.roulette){closeRoulette();return}if(state.detailId!==null||detailPending){closeDetail();return}if(state.accessOpen){openAccess();return}requestExit();return}if(e.key==='Tab'&&state.detailId!==null){const panel=$('.detail-backdrop .museum-detail');const items=panel?[...panel.querySelectorAll('button:not([disabled]),[tabindex="0"]')]:[];if(items.length){const first=items[0],last=items[items.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}return;}if(e.key==='ArrowRight'&&state.detailId!==null){galleryChange(1)}else if(e.key==='ArrowLeft'&&state.detailId!==null){galleryChange(-1)}});
$('#voiceSlider')?.addEventListener('input',e=>state.voiceVolume=Number(e.target.value));document.addEventListener('input',e=>{if(e.target.id==='voiceSlider'){state.voiceVolume=Number(e.target.value);$('#songPlayer').volume=state.voiceVolume}});
// Explicit swipe for touch, pen and kiosk drivers that emit mouse events.
let drag=null, blockDragClick=false;
const clampDrag=(n,min,max)=>Math.max(min,Math.min(max,n));
document.addEventListener('pointerdown',e=>{
 if(e.isPrimary===false||e.button!==0)return;
 blockDragClick=false;
 drag=null;
 if(state.exitOpen||state.detailId!==null||state.roulette||e.target.closest('#idleScreen,#accessPanel'))return;
 const strip=e.target.closest('#catalogScroll'),side=e.target.closest('#sidebar');
 strip?.syncPage?.();
 if(!strip&&!side)return;
 if(strip&&e.pointerType==='touch')return; // native horizontal momentum + snap
 const vertical=side&&e.target.closest('.rail-nav,.sidebar-content');
 drag={id:e.pointerId,strip,side,el:strip||side,x:e.clientX,y:e.clientY,at:performance.now(),
   open:state.sidebar,axis:null,vertical,top:vertical?.scrollTop};
},true);
document.addEventListener('pointermove',e=>{
 const d=drag;if(!d||e.pointerId!==d.id)return;
 if(!d.el.isConnected){drag=null;return;}
 const dx=e.clientX-d.x,dy=e.clientY-d.y;
 if(!d.axis){
   if(Math.max(Math.abs(dx),Math.abs(dy))<8)return;
   d.axis=Math.abs(dx)>Math.abs(dy)*1.15?'x':'y';
   blockDragClick=true;
   clearTimeout(holdTimer);
   if(d.axis==='x'||(d.vertical&&e.pointerType==='mouse')){
     try{d.el.setPointerCapture(e.pointerId);}catch{}
   }
   if(d.axis==='x'&&d.strip){
     d.strip.classList.add('is-dragging');
     d.start=d.strip.scrollLeft;
     d.page=Math.round(d.start/Math.max(1,d.strip.clientWidth));
   }
 }
 resetActivity();
 if(d.axis==='y'){
   if(d.vertical&&e.pointerType==='mouse')d.vertical.scrollTop=d.top-dy;
   return;
 }
 if(d.strip){
   const w=d.strip.clientWidth;
   d.strip.scrollLeft=clampDrag(d.start-dx,(d.page-1)*w,(d.page+1)*w);
 }else{
   const w=$('#sidebarContent').offsetWidth;
   const progress=clampDrag((d.open?w:0)+dx,0,w);
   d.side.style.setProperty('--drawer-offset',`${progress-w}px`);
   d.side.classList.add('drawer-dragging');
 }
 if(e.cancelable)e.preventDefault();
},true);
function finishDrag(e){
 const d=drag;if(!d||d.id!==e.pointerId)return;
 // The original touched button may lose implicit capture to the strip.
 if(e.type==='lostpointercapture'&&e.target!==d.el)return;
 drag=null;
 if(d.axis!=='x')return;
 const dx=e.clientX-d.x,cancel=e.type!=='pointerup';
 if(d.strip){
   if(!d.strip.isConnected)return;
   const quick=performance.now()-d.at<320;
   const enough=Math.abs(dx)>=(quick?30:Math.min(100,d.strip.clientWidth*.15));
   const next=d.page+(!cancel&&enough?(dx<0?1:-1):0);
   d.strip.classList.remove('is-dragging');
   goCatalogPage(next);
 }else{
   $('#sidebarContent').getBoundingClientRect();
   d.side.classList.remove('drawer-dragging');
   d.side.style.removeProperty('--drawer-offset');
   setSidebar(cancel||Math.abs(dx)<42?d.open:dx>0);
 }
}
for(const type of ['pointerup','pointercancel','lostpointercapture'])document.addEventListener(type,finishDrag,true);
document.addEventListener('click',e=>{
 if(blockDragClick&&e.detail>0){e.preventDefault();e.stopImmediatePropagation();blockDragClick=false;}
},true);
// Native touch scrolling retains momentum. Mouse dragging emulates a touch swipe on other scroll areas.
let scrollDrag=null, suppressScrollClick=false;
const scrollSelector='.detail-dialog,.detail-body,.detail-info,.detail-gallery,.detail-thumbs,.games-groups,.games-landing,.recent-items,.game-board,.access-panel,.roulette-dialog,.mg-board,.id-board,.scene,.vm-content,.voice-panel';
document.addEventListener('pointerdown',e=>{
 if(!e.isPrimary||e.button!==0)return;
 suppressScrollClick=false;if(e.pointerType!=='mouse')return;if(e.target.closest('#sidebar,#catalogScroll,input,textarea,select,[contenteditable]'))return;
 const candidates=[];for(let el=e.target.closest(scrollSelector);el;el=el.parentElement?.closest(scrollSelector)){
  const css=getComputedStyle(el);if((/auto|scroll/.test(css.overflowY)&&el.scrollHeight>el.clientHeight+2)||(/auto|scroll/.test(css.overflowX)&&el.scrollWidth>el.clientWidth+2))candidates.push(el);
 }
 if(candidates.length)scrollDrag={id:e.pointerId,x:e.clientX,y:e.clientY,candidates,el:null};
},true);
document.addEventListener('pointermove',e=>{
 const d=scrollDrag;if(!d||d.id!==e.pointerId)return;const dx=e.clientX-d.x,dy=e.clientY-d.y;
 if(!d.el){if(Math.max(Math.abs(dx),Math.abs(dy))<8)return;d.axis=Math.abs(dx)>Math.abs(dy)?'x':'y';d.el=d.candidates.find(el=>{const css=getComputedStyle(el);return d.axis==='x'?/auto|scroll/.test(css.overflowX)&&el.scrollWidth>el.clientWidth+2:/auto|scroll/.test(css.overflowY)&&el.scrollHeight>el.clientHeight+2;});if(!d.el){scrollDrag=null;return;}d.start=d.axis==='x'?d.el.scrollLeft:d.el.scrollTop;d.el.classList.add('mouse-scrolling');try{d.el.setPointerCapture(e.pointerId);}catch{}suppressScrollClick=true;clearTimeout(holdTimer);}
 if(d.axis==='x')d.el.scrollLeft=d.start-dx;else d.el.scrollTop=d.start-dy;resetActivity();if(e.cancelable)e.preventDefault();
},true);
for(const type of ['pointerup','pointercancel','lostpointercapture'])document.addEventListener(type,e=>{if(scrollDrag?.id!==e.pointerId)return;scrollDrag.el?.classList.remove('mouse-scrolling');scrollDrag=null;},true);
document.addEventListener('click',e=>{if(suppressScrollClick&&e.detail>0){suppressScrollClick=false;e.preventDefault();e.stopImmediatePropagation();}},true);
// Preserve the original touchscreen narration convention: tap once to hear, twice to activate.
document.addEventListener('click',e=>{if(!state.reader||state.exitOpen||e.detail===0||holdTriggered)return;const target=e.target.closest('[data-action]');if(!target||target.closest('#accessPanel'))return;const key=[target.dataset.action,target.dataset.id,target.dataset.kind,target.dataset.choice].join(':');if(state.armed?.key===key&&Date.now()-state.armed.at<6500){delete state.armed;target.classList.remove('reader-armed');return}e.preventDefault();e.stopImmediatePropagation();document.querySelectorAll('.reader-armed').forEach(x=>x.classList.remove('reader-armed'));target.classList.add('reader-armed');state.armed={key,at:Date.now()};say(target.dataset.voiceLabel||target.getAttribute('aria-label')||(target.innerText||target.textContent).trim().replace(/\s+/g,' '));},true);
// Touch convention: a 5 s long press anywhere enters voice mode (the braille sign explains it).
// From 1.5 s the panel speaks and ticks, so a blind visitor knows the gesture is working.
// In two-tap narration mode the same press returns to the catalogue instead.
let holdTimer=null,holdHintTimer=null,holdTriggered=false,holdStart=null;
const cancelHold=()=>{clearTimeout(holdTimer);if(holdHintTimer!==null){clearTimeout(holdHintTimer);holdHintTimer=null;window.VoiceMode?.holdHint(false)}};
document.addEventListener('pointerdown',e=>{
 if(state.exitOpen||state.voice||window.OVRefugio?.abierto||e.target.closest('#accessPanel,#languageWrap,.vm-settings,#refugioIA')||e.target.closest('#idleScreen'))return;
 holdTriggered=false;holdStart=[e.clientX,e.clientY];
 cancelHold();
 if(!state.reader&&window.VoiceMode)holdHintTimer=setTimeout(()=>window.VoiceMode.holdHint(true),1500);
 holdTimer=setTimeout(()=>{
   holdTriggered=true;holdHintTimer=null;
   if(state.reader){if(state.detailId!==null)closeDetail();if(state.roulette)closeRoulette();setCategory(0);say(state.lang==='es'?'Catálogo principal de aves.':'Main bird catalogue.');}
   else if(window.A11y)A11y.setVoice(true);else{state.reader=true;state.accessOpen=true;$('#accessPanel').hidden=false;$('#accessBtn').setAttribute('aria-expanded','true');renderAccess();say(T('screenReaderInfo'));}
 },5000);
},true);
document.addEventListener('pointermove',e=>{if(holdStart&&(Math.abs(e.clientX-holdStart[0])+Math.abs(e.clientY-holdStart[1])>55))cancelHold()},true);
for(const ev of ['pointerup','pointercancel'])document.addEventListener(ev,()=>{cancelHold();holdStart=null},true);
document.addEventListener('click',e=>{if(holdTriggered){e.preventDefault();e.stopImmediatePropagation();holdTriggered=false}},true);
window.addEventListener('resize',()=>{clearTimeout(bind.resize);bind.resize=setTimeout(()=>{if(state.scene==='home')renderHome()},190)});applySettings();}
function setOffline(cat){
 db.offline=cat||db.offline||null;const info=db.offline;let el=document.getElementById('offline-banner');
 if(!info||!info.offline){if(el)el.remove();return;}
 if(!el){el=document.createElement('div');el.id='offline-banner';el.setAttribute('role','status');el.setAttribute('aria-live','polite');document.body.appendChild(el);}
 const fecha=(info.snapshotDate||'').replace('T',' ').slice(0,16);
 el.textContent=(info.offlineReason==='error_consulta'?(state.lang==='en'?'MySQL connected · catalogue query failed, using local copy':'MySQL conectado · error al consultar el catálogo, usando copia local'):T('offlineBanner'))+(fecha?` (${T('offlineSince')} ${fecha})`:'');
}
function mediaSignature(cat){return JSON.stringify([cat.birds||[],cat.categories||[],cat.resources||[],cat.mediaRevision||'']);}
let mediaFlight=false, pendingCatalog=null, gamesDirty=false;
function safeMediaRender(){return !detailPending&&!state.exitOpen&&!state.roulette&&!state.accessOpen&&!state.voice&&!window.OVRefugio?.abierto&&['home','recent','games'].includes(state.scene);}
async function fetchFresh(path){const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),7000);try{const r=await fetch(path,{cache:'no-store',signal:controller.signal});if(!r.ok){const err=Error(path+' '+r.status);err.status=r.status;throw err;}return await r.json();}finally{clearTimeout(timer);}}
async function applyPendingCatalog(){
 if(!safeMediaRender())return;
 if(pendingCatalog){const {cat,sig}=pendingCatalog;const id=state.detailId;let detail=null;
   if(id!==null){try{detail=await fetchFresh('/api/species/'+id);}catch(e){if(e.status!==404)throw e;}}
   if(!safeMediaRender()||state.detailId!==id||pendingCatalog?.sig!==sig)return;
   if(id!==null){if(!detail)closeDetail(true);else state.detail=detail;}
   const oldAudio=JSON.stringify([audioFiles,narrationFiles]);
   db.birds=cat.birds||[];db.categories=cat.categories||[];db.mediaSignature=sig;applyResources(cat.resources);pendingCatalog=null;
   if(oldAudio!==JSON.stringify([audioFiles,narrationFiles]))stopSong();
   detailCache.clear();
   if(state.catId&&!db.categories.some(c=>c.id===state.catId)){state.catId=0;state.page=0;}
   render();if(state.detailId!==null&&state.detail)renderDetail(state.detail);gamesDirty=false;
 }else if(gamesDirty&&state.scene==='games'&&state.detailId===null){renderGames();gamesDirty=false;}
}
async function refreshMedia(){
 if(mediaFlight||!db.mediaSignature)return;
 mediaFlight=true;
 try{
   const results=await Promise.allSettled([fetchFresh('/api/catalog'),fetchFresh('/api/quiz'),fetchFresh('/api/games')]);
   const [c,q,g]=results;
   if(c.status==='fulfilled'){const cat=c.value,sig=mediaSignature(cat);setOffline({offline:!!cat.offline,offlineReason:cat.offlineReason||'',snapshotDate:cat.snapshotDate||''});
     if(sig!==db.mediaSignature){if(pendingCatalog?.sig!==sig)detailCache.clear();pendingCatalog={cat,sig};}else pendingCatalog=null;
   }
   if(q.status==='fulfilled'){db.quiz=q.value.items||[];db.quizEn=q.value.translationsEn||{};}
   if(g.status==='fulfilled'){const games=g.value.items||[];if(JSON.stringify(db.games)!==JSON.stringify(games))gamesDirty=true;db.games=games;}
   for(const result of results)if(result.status==='rejected')console.warn('[ObreVision] Actualización de contenido:',result.reason?.message);
   await applyPendingCatalog();
 }catch(e){console.warn('[ObreVision] Actualización de contenido:',e.message);}finally{mediaFlight=false;}
}
setInterval(refreshMedia,5000);
window.addEventListener('focus',refreshMedia);
/* Botón «Actualizar el sistema» (actualizar.js): vuelve a leer todo lo que muestra el panel. */
window.OVRecargarContenido=async function(){
 const [c,q,r,g]=await Promise.all([fetchFresh('/api/catalog'),fetchFresh('/api/quiz'),fetchFresh('/api/recent'),fetchFresh('/api/games')]);
 stopSong();if(detailPending||state.detailId!==null)closeDetail(true,false);
 db.birds=c.birds||[];db.categories=c.categories||[];db.mediaSignature=mediaSignature(c);pendingCatalog=null;
 setOffline({offline:!!c.offline,offlineReason:c.offlineReason||'',snapshotDate:c.snapshotDate||''});applyResources(c.resources);
 db.quiz=q.items||[];db.quizEn=q.translationsEn||{};db.games=g.items||[];gamesDirty=false;applyRecentFeed(r.items);detailCache.clear();
 if(state.catId&&!db.categories.some(x=>x.id===state.catId)){state.catId=0;state.page=0;}
 render();resetActivity();
 return {especies:db.birds.length,offline:!!c.offline};
};
let healthFlight=false;
async function refreshConnection(){if(healthFlight)return;healthFlight=true;try{const res=await fetch('/api/health',{cache:'no-store'});if(res.ok){const health=await res.json();setOffline({offline:!!health.offline,offlineReason:health.offlineReason||'',snapshotDate:health.snapshotDate||''});}}catch{}finally{healthFlight=false;}}
setInterval(refreshConnection,5000);
async function initialize(){bind();const began=performance.now();try{const [c,q,r,g]=await Promise.all([fetch('/api/catalog'),fetch('/api/quiz'),fetch('/api/recent'),fetch('/api/games')]);if(!c.ok||!q.ok||!r.ok||!g.ok)throw Error('backend unavailable');const cat=await c.json(),quiz=await q.json(),recent=await r.json(),games=await g.json();db.birds=cat.birds||[];db.categories=cat.categories||[];db.mediaSignature=mediaSignature(cat);setOffline({offline:!!cat.offline,offlineReason:cat.offlineReason||'',snapshotDate:cat.snapshotDate||''});applyResources(cat.resources);db.quiz=quiz.items||[];db.quizEn=quiz.translationsEn||{};db.games=games.items||[];applyRecentFeed(recent.items);render();resetActivity();logInteraction('catalogo_cargado',{durationMs:Math.round(performance.now()-began)});setTimeout(()=>idleRun(warmDetail),1500);}catch(err){console.error(err);$('#scene').innerHTML=`<div class="startup">${ico('info')}<h1>ObreVision</h1><p>${esc(T('connectionError'))}</p><button class="primary-btn" onclick="location.reload()">${esc(T('refresh'))}</button></div>`}}
initialize();
setInterval(()=>{expireSightings();loadRecents().catch(()=>{});},5000);
setInterval(expireSightings,1000);
// ObreVision 3.3 · Kiosk session. A game left alone for 90 s returns to the catalogue, and when the
// screen goes to standby the next visitor starts with default language and accessibility settings.
function endSession(){window.MiniGames?.stop();stopSong();if(state.roulette)closeRoulette();if(state.detailId!==null||detailPending)closeDetail(true);window.A11y?.reset({silent:true});if(state.lang!=='es'){state.lang='es';localStorage.setItem('ob-lang','es')}state.search='';$('#searchInput').value='';state.catId=0;state.page=0;state.scene='home';state.gameMode=null;render()}
// Real visitor input only (the idle module keeps lastActivity fresh during games, so it cannot be used here).
let lastVisitorInput=Date.now();for(const ev of ['pointerdown','keydown','wheel','touchstart'])window.addEventListener(ev,()=>{lastVisitorInput=Date.now()},{capture:true,passive:true});
setInterval(()=>{if((state.scene==='mg'||state.scene==='game'||state.scene==='id')&&!state.exitOpen&&Date.now()-lastVisitorInput>90000){changeRoute('home');lastVisitorInput=Date.now()}},5000);

function syncVisibilityV5(){document.documentElement.classList.toggle('ov-hidden',document.hidden)}
document.addEventListener('visibilitychange',syncVisibilityV5);syncVisibilityV5();
