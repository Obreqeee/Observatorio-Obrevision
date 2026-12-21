/* Prueba de lógica JS con respuestas SIMULADAS. No conecta con MySQL ni requiere WebView2. */
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const BASE=path.join(__dirname,'..','static');
const storage=new Map();
class Element {
 constructor(){this.innerHTML='';this.textContent='';this.hidden=false;this.value='';this.dataset={};this.className='';this.disabled=false;this.style={setProperty(){},removeProperty(){}};const classes=new Set();this.classList={add:k=>classes.add(k),remove:k=>classes.delete(k),toggle(){},contains:k=>classes.has(k)};this.attributes={};this.clientWidth=1100;this.scrollLeft=0;this.inert=false;this.scrollTop=0;}
 contains(target){return target===this;}addEventListener(){}pause(){}play(){return Promise.resolve()}
 setAttribute(k,v){this.attributes[k]=v}getAttribute(k){return this.attributes[k]}focus(){}querySelector(sel){if(sel?.startsWith('.detail-backdrop')){if(!this.innerHTML.includes('detail-backdrop'))return null;const parent=this,child=new Element();child.isConnected=true;child.remove=()=>{child.isConnected=false;parent.innerHTML=''};return child;}return new Element()}querySelectorAll(){return []}
 scrollTo(opts){this.scrollLeft=opts.left;}
}
const elements=new Map();const doc={documentElement:new Element(),body:{appendChild(){}},readyState:'complete',getElementById(){return null},createElement(){return new Element()},createElementNS(){return new Element()},querySelector(sel){if(!elements.has(sel))elements.set(sel,new Element());return elements.get(sel)},querySelectorAll(){return []},addEventListener(){}};
class FakeImage {set src(v){this._src=v;setTimeout(()=>{this.naturalWidth=512;this.naturalHeight=512;this.onload?.()},1)}get src(){return this._src}}
const birds=Array.from({length:15},(_,i)=>({id:i+1,categoryId:i<8?1:2+(i%7),name:i===0?'Cisne de cuello negro':'Ave '+(i+1),nameEn:'Bird '+(i+1),scientific:'Species '+(i+1),description:'Ficha local',habitat:'Humedal',food:'Semillas',curiosity:'Dato educativo',image:'/assets/birds/'+(i+1)+'.webp'}));
const games=['where','zoom','song','identify','image','quiz'].map((code,i)=>({code,title:'Juego '+code,description:'Descripción configurada',difficulty:'media',timeLimitSeconds:35,active:true}));
const quiz=[1,2,3].map(id=>({id,birdId:id,question:'Pregunta '+id,choices:['A','B','C','D'],correct:0}));
const files={'/api/game-content/identify/rasgos':'/assets/minijuegos/identificar/rasgos.json','/api/game-content/where/escenas':'/assets/minijuegos/donde_esta/escenas.json','/api/game-content/zoom/fotos':'/assets/minijuegos/zoom/fotos.json'};
let simulatedRecents=[];
const fetchFake=async (url)=>{
 let obj;
 if(url==='/api/catalog')obj={birds,categories:Array.from({length:8},(_,i)=>({id:i+1,name:'Categoría '+(i+1)})),recentCount:0,quizCount:3,resources:[{id:1,type:"audio_especie",birdId:1,url:"/api/resources/1?v=1"}]};
 else if(url==='/api/quiz')obj={items:quiz,translationsEn:{}};
 else if(url==='/api/recent')obj={items:simulatedRecents};
 else if(url==='/api/games')obj={items:games};
 else if(url==='/api/event')obj={ok:true};
 else if(url.startsWith('/api/species/'))obj={id:Number(url.split('/').pop()),photos:[{id:1,sex:'hembra',url:'/assets/birds/1.webp'}],captures:simulatedRecents.filter(r=>r.id_especie===Number(url.split('/').pop()))};
 else if(url in files || url.startsWith('/assets/minijuegos/')){
   const local=files[url]||url;obj=JSON.parse(fs.readFileSync(path.join(BASE,'..','contenido')+local,'utf8'));
 } else obj={available:false,reason:'test'};
 return {ok:true,status:200,json:async()=>obj};
};
const context={setSimulatedRecents:rows=>{simulatedRecents=rows},AbortController,document:doc,window:{},localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},matchMedia:()=>({matches:false}),console,process,Date,Math,Set,Array,Number,String,encodeURIComponent,clearTimeout,setTimeout,clearInterval,setInterval:()=>null,requestAnimationFrame:fn=>fn(),Image:FakeImage,Promise,Object,RegExp,JSON,Error,fetch:fetchFake,performance:{now:()=>Date.now()}};
context.globalThis=context;Object.assign(context,{innerWidth:1600,innerHeight:900,addEventListener(){}});context.window=context;
const code=['app.js','habla.js','accesibilidad.js','minijuegos.js','identificar.js','modovoz.js'].map(f=>fs.readFileSync(path.join(BASE,f),'utf8')).join('\n;\n');
const checks=`(async()=>{
 await new Promise(r=>setTimeout(r,75));
 if(db.birds.length!==15||db.games.length!==6)throw Error('Catálogo/configuración no cargada');
 await openDetail(1);
 if(state.detailId!==1||!document.querySelector('#modalRoot').innerHTML.includes('detail-backdrop'))throw Error('Ficha no abrió');
 const root=document.querySelector('#modalRoot'),savedQuery=root.querySelector,region=document.querySelector('#catalogScroll'),overlay=document.createElement('div');
 root.querySelector=()=>overlay;region.getBoundingClientRect=()=>({left:104,top:210,width:1220,height:490});document.querySelector('#scene .scene-header').getBoundingClientRect=()=>({left:104,top:90,width:1220,height:95});positionDetail();
 if(overlay.style.left!=='104px'||overlay.style.top!=='90px'||overlay.style.width!=='1220px'||overlay.style.height!=='610px')throw Error('Ficha no incluye la cabecera del listado');
 if(document.querySelector('#main').inert||document.querySelector('#sidebar').inert||document.querySelector('.topbar').inert)throw Error('La ficha bloqueó la navegación exterior');
 root.querySelector=savedQuery;
 // Clicking inside the panel does not dismiss it; outside click starts an animated close.
 const panel=document.querySelector('#modalRoot .museum-detail');dismissDetailOutside({target:panel});if(state.detailId!==1)throw Error('Clic interno cerró ficha');
 const backdrop=root.querySelector('.detail-backdrop');root.querySelector=()=>backdrop;
 dismissDetailOutside({target:document.querySelector('#sidebar')});
 if(state.detailId!==null||!backdrop.classList.contains('is-closing')||!root.innerHTML)throw Error('Clic exterior no inició animación');
 setCategory(1);if(state.catId!==1||!root.innerHTML)throw Error('Categoría interrumpió cierre');
 await new Promise(r=>setTimeout(r,360));root.querySelector=savedQuery;if(root.innerHTML)throw Error('Ficha no se quitó tras animación');
 setCategory(0);await openDetail(1);closeDetail(true);if(state.detailId!==null||root.innerHTML)throw Error('Ficha no cerró');
 const cancelled=openDetail(2);closeDetail(true);await cancelled;if(state.detailId!==null)throw Error('Respuesta antigua reabrió ficha');
 const first=openDetail(2),second=openDetail(3);await Promise.all([first,second]);if(state.detailId!==3)throw Error('Respuesta antigua reemplazó selección');closeDetail(true);
 // Active detections and seen state (independent) with a synthetic clock expiry.
 const live=(id,bird,image=true)=>({id,id_especie:bird,nombre_comun:'Ave',time:'2026-11-24 03:00:00',origin:'camara',imageUrl:image?'/api/sightings/'+id+'/image':null,expiresAt:Date.now()+86400000});
 const a=live(100,1),b=live(101,1),c=live(102,2,false);
 setSimulatedRecents([b,a,c]);await loadRecents();
 if(unreadRecent()!==3||unreadSpecies(1)!==2||unreadSpecies(2)!==1)throw Error('Contador de detecciones nuevas');
 if(!speciesBadge(1).includes('NUEVO')||speciesBadge(1).includes(' hidden '))throw Error('Aviso de especie');
 await openDetail(1);
 if(state.galleryMode!=='original'||currentGallery(state.detail)[0].capture||!galleryMarkup(state.detail).includes('Imágenes tomadas recientemente'))throw Error('Prioridad de originales');
 if(unreadSpecies(1)!==0||unreadRecent()!==3)throw Error('Avisos independientes');
 toggleGallery();if(state.galleryMode!=='captures'||currentGallery(state.detail).length!==2)throw Error('Galería de capturas');
 state.detailPhoto=1;const selected=currentGallery(state.detail)[1].id;
 const d=live(103,1);setSimulatedRecents([d,b,a,c]);await loadRecents();
 if(currentGallery(state.detail)[state.detailPhoto].id!==selected||unreadSpecies(1)!==1)throw Error('Actualización en vivo cambia foto seleccionada');
 for(const r of [a,b,d])r.expiresAt=Date.now()-1;
 // Both UI snapshots share these records in the mock; check the local expiry timer independently of network.
 expireSightings();if(state.galleryMode!=='original'||galleryMarkup(state.detail).includes('toggleGallery')||unreadRecent()!==1)throw Error('Caducidad de capturas');
 closeDetail(true);changeRoute('recent');if(unreadRecent()!==0||unreadSpecies(2)!==1)throw Error('Leer recientes no limpia especies');
 await openDetail(2);if(galleryMarkup(state.detail).includes('toggleGallery'))throw Error('Detección sin imagen no habilita galería');closeDetail(true);
 const many=Array.from({length:63},(_,i)=>live(200+i,1));setSimulatedRecents(many);changeRoute('home');await loadRecents();if(unreadRecent()!==63)throw Error('Límite artificial de avistamientos');
 console.log('PASS JS mock: contador, avisos por especie, galería original/capturas, cambios en vivo, expiración, detección sin imagen');
 changeRoute('games');await new Promise(r=>setTimeout(r,75));
 if(!document.querySelector('#scene').innerHTML.includes('Juego where'))throw Error('No se aplica título MySQL');
 db.games.find(g=>g.code==='zoom').active=false;renderGames();
 if(document.querySelector('#scene').innerHTML.includes('data-kind="zoom"'))throw Error('Juego desactivado se ve');
 db.games.find(g=>g.code==='zoom').active=true;renderGames();
 if(birdInGame({gameEnabled:true,gameCodes:['zoom']},'quiz')||!birdInGame({gameEnabled:true,gameCodes:['zoom']},'zoom')||birdInGame({gameEnabled:false},'zoom'))throw Error('Filtro por juego');
 db.birds[0].gameCodes=['zoom'];startGame('quiz');if(state.gameSteps.some(s=>s.birdId===1))throw Error('Quiz no respeta especie excluida');db.birds[0].gameCodes=null;
 startGame('quiz');if(!document.querySelector('#scene').innerHTML.includes('Pregunta 1'))throw Error('Quiz falló');
 answerGame(0);if(!document.querySelector('#scene').innerHTML.includes('game-feedback'))throw Error('Respuesta no renderizada');
 await MiniGames.start('song');if(!document.querySelector('#scene').innerHTML.includes('mg-song-btn'))throw Error('Canto local falló');
 await MiniGames.start('where');if(MiniGames.state.rounds.length!==5)throw Error('Dificultad media no conserva 5 rondas');
 const traits=await Identify.load();if(Object.keys(traits.especies).length!==15)throw Error('Rasgos no disponibles');
 await Identify.start();if(!document.querySelector('#scene').innerHTML.includes('id-board'))throw Error('Identificación falló');
 MiniGames.stop();
 console.log('PASS JS mock: seis configuraciones, nombres BD, desactivación, quiz, canto local, cinco rondas e identificación');
})().catch(e=>{console.error(e.stack||e);process.exitCode=1})`;
vm.runInNewContext(code+checks,context,{timeout:10000});
