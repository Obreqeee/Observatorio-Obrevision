/* Two idle stages. No requests, external packages or changes to the catalog DOM. */
(() => {
  'use strict';
  const overlay = document.querySelector('#idleScreen');
  const app = document.querySelector('#app');
  const flock = overlay.querySelector('.idle-flock');
  const stage = overlay.querySelector('.refugio-stage');
  const refuge = stage.querySelector('.refugio');
  const background = refuge.querySelector('.refugio-fondo');
  const button = refuge.querySelector('.refugio-libro');
  const portal = stage.querySelector('.refugio-portal');
  const audioControls = refuge.querySelector('.refugio-audio');
  const muteButton = audioControls.querySelector('.refugio-mute');
  const volumeInput = audioControls.querySelector('.refugio-volume');
  let hintTimer = 0, portalTimer = 0, portalAnimations = [], quietPortal = false;
  const portalBusy = () => phase === 'opening' || phase === 'revealing';
  const preferSimplePortal = () => reduced() || app.classList.contains('idle-static') ||
    document.documentElement.classList.contains('ov-liviano') || matchMedia('(prefers-reduced-motion: reduce)').matches;
  function clearBookHint() {
    clearTimeout(hintTimer); hintTimer=0;
    button.classList.remove('is-hinting');
  }
  function hintBook() {
    if(hintTimer) return; // ignore rapid repeated taps during the same hint
    button.classList.add('is-hinting');
    hintTimer=setTimeout(clearBookHint,650);
  }
  const scenes = ['sentado','observando'];
  const chooseScene = (date = new Date(), random = Math.random) => {
    const pool = date.getMonth() === 11 ? [...scenes,'navidad'] : scenes;
    return pool[Math.floor(random()*pool.length)];
  };
  function showRefuge() {
    const selected = chooseScene();
    refuge.dataset.variant = selected;
    background.src = `/assets/refugio/${selected}.webp?v=15`;
    stage.hidden = false;
    refuge.hidden = false;
    button.focus({preventScroll:true});
  }
  const shell = [app.querySelector('.topbar'), app.querySelector('.workspace')];
  const scene = app.querySelector('#scene');
  const TAU = Math.PI * 2;
  const rand = (a,b) => a + Math.random() * (b-a);
  const clamp = (x,a,b) => Math.min(b, Math.max(a,x));
  const mix = (a,b,t) => a+(b-a)*t;
  const ease = t => { t=clamp(t,0,1); return t*t*(3-2*t); };
  const leap = t => t>0 && t<1 ? Math.sin(Math.PI*t) : 0;
  let phase='active', birds=[], frame=0, last=0, start=0, event=null, nextEvent=0;
  let previousEvent='', savedFocus=null, inertValues=[], viewW=0, viewH=0, area;
  let x0=-1000, y0=-1000;
  const reduced = () => state.reduced || state.reader || state.voice;
  const setPhase = p => { phase=p; overlay.dataset.phase=p; };
  const setMood = (b,m='') => {
    if (b.mood===m) return;
    b.mood=m;
    b.badge.hidden=!m;
    b.badge.dataset.mood=m;
    b.badge.textContent={happy:'♪',sad:'…',angry:'!',talk:'•••'}[m]||'';
  };
  function draw(b,x,y,hop=0,tilt=0,face=b.face) {
    b.x=x; b.y=y; b.face=face;
    b.node.style.transform=`translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`;
    b.img.style.transform=`translate3d(0,${(-hop).toFixed(1)}px,0) rotate(${tilt.toFixed(1)}deg) scaleX(${face})`;
  }
  function takeBirds() {
    const bounds=app.querySelector('.main').getBoundingClientRect();
    viewW=window.innerWidth; viewH=window.innerHeight;
    area={l:Math.max(8,bounds.left+10),t:Math.max(15,bounds.top+24),r:Math.min(viewW-10,bounds.right-12),b:Math.min(viewH-12,bounds.bottom-12)};
    const originals=[...scene.querySelectorAll('.bird-grid[data-current] .bird-card .bird-art img')].map(img=>[img,img.getBoundingClientRect()]);
    birds=originals.filter(([img,r])=>img.complete&&img.naturalWidth&&r.width>0&&r.height>0&&r.right>0&&r.bottom>0&&r.top<viewH&&r.left<viewW).map(([source,r])=>{
      const node=document.createElement('div'); node.className='idle-bird';
      const img=document.createElement('img'); img.alt=''; img.src=source.currentSrc||source.src;
      const badge=document.createElement('span'); badge.className='idle-emote'; badge.hidden=true;
      node.append(img,badge); node.style.width=`${r.width}px`; node.style.height=`${r.height}px`;
      flock.append(node); source.classList.add('idle-source');
      const b={node,img,badge,source,ox:r.left,oy:r.top,w:r.width,h:r.height,face:1,offset:rand(0,TAU),walkUntil:0};
      draw(b,r.left,r.top); return b;
    });
  }
  function dropBirds() {
    for(const b of birds) b.source.classList.remove('idle-source');
    birds=[]; flock.replaceChildren();
  }
  function begin() {
    savedFocus=document.activeElement;
    inertValues=shell.map(el=>el.inert);
    for(const el of shell) el.inert=true;
    overlay.hidden=false;
    app.classList.add('idle-shell');
    app.classList.toggle('idle-static',reduced());
    scene.classList.toggle('idle-no-grid',!scene.querySelector('.bird-grid'));
    if(!reduced()) takeBirds();
  }
  const ambientAudio=new Audio('/ambiente.ogg?v=12');
  ambientAudio.loop=true; ambientAudio.preload='auto';
  const audioKey='obrevision.refugio.audio.v12';
  let audioPrefs={volume:.60,muted:false};
  try {const saved=JSON.parse(localStorage.getItem(audioKey)||'null');if(saved&&Number.isFinite(saved.volume))audioPrefs={volume:clamp(saved.volume,0,1),muted:!!saved.muted};}catch(_error){}
  function updateAudio(save=false) {
    ambientAudio.volume=audioPrefs.volume;ambientAudio.muted=audioPrefs.muted;
    const silent=audioPrefs.muted||audioPrefs.volume===0;
    volumeInput.value=String(Math.round(audioPrefs.volume*100));
    muteButton.setAttribute('aria-pressed',String(silent));
    muteButton.setAttribute('aria-label',silent?'Activar sonido ambiental':'Silenciar ambiente');
    muteButton.title=silent?'Activar sonido':'Silenciar ambiente';
    muteButton.querySelector('.ico').style.setProperty('--icon',`url('/assets/lucide/${silent?'volume-x':'volume-2'}.svg')`);
    audioControls.dataset.muted=String(silent);
    if(save)try{localStorage.setItem(audioKey,JSON.stringify(audioPrefs));}catch(_error){}
  }
  function tryAmbient(){if(phase==='asleep'&&!document.hidden&&!audioPrefs.muted&&audioPrefs.volume>0&&ambientAudio.paused)ambientAudio.play().catch(()=>{});}
  updateAudio();
  muteButton.addEventListener('click',()=>{if(phase!=='asleep')return;const silent=audioPrefs.muted||audioPrefs.volume===0;audioPrefs.muted=!silent;if(silent&&audioPrefs.volume===0)audioPrefs.volume=.60;updateAudio(true);if(audioPrefs.muted)ambientAudio.pause();else tryAmbient();});
  volumeInput.addEventListener('input',()=>{if(phase!=='asleep')return;audioPrefs.volume=Number(volumeInput.value)/100;audioPrefs.muted=false;updateAudio();if(audioPrefs.volume===0)ambientAudio.pause();else tryAmbient();});
  volumeInput.addEventListener('change',()=>updateAudio(true));
  // Retry on a visitor gesture if the native webview blocks automatic playback.
  overlay.addEventListener('pointerdown',e=>{if(!e.target.closest('.refugio-audio,.refugio-libro'))tryAmbient();},{passive:true});
  function clearPortal() {
    clearTimeout(portalTimer); portalTimer=0;
    for(const animation of portalAnimations) animation.cancel();
    portalAnimations=[]; portal.hidden=true;
    refuge.style.removeProperty('transform-origin'); portal.style.removeProperty('opacity');
    button.removeAttribute('aria-disabled');
  }
  function clearAttraction(){clearBookHint();clearPortal();ambientAudio.pause();ambientAudio.currentTime=0;refuge.hidden=true; stage.hidden=true;}
  function prepareCatalogue() {
    // The new visitor's catalogue was rendered by endSession on entering standby.
    // Unpark it under the opaque portal while keeping the shell inert.
    dropBirds();
    app.classList.remove('idle-bars','idle-labels','idle-parked');
    scene.classList.remove('idle-no-grid');
  }
  function animatePortal(el, keyframes, duration, easing='ease-in-out') {
    const animation=el.animate(keyframes,{duration,easing,fill:'both'});
    portalAnimations.push(animation);
    return animation;
  }
  function openBookPortal() {
    if(phase!=='asleep')return;
    clearBookHint();
    button.setAttribute('aria-disabled','true');
    ambientAudio.pause();
    const simple=quietPortal || preferSimplePortal();
    const r=stage.getBoundingClientRect(), b=button.getBoundingClientRect();
    setPhase('opening'); // lock taps, F9 and normal catalogue actions until reset
    if(typeof refuge.animate!=='function'||!r.width||!b.width){reset();return;}
    try {
      if(simple) {
        prepareCatalogue();
        setPhase('revealing');
        animatePortal(overlay,[{opacity:1},{opacity:0}],200,'ease-out');
        portalTimer=setTimeout(reset,200);
        return;
      }
      const x=clamp(b.left+b.width*.5-r.left,0,r.width), y=clamp(b.top+b.height*.62-r.top,0,r.height);
      const zoom=3.35, duration=1150, reveal=600;
      refuge.style.transformOrigin='0 0';
      portal.style.background=`radial-gradient(ellipse at ${x/r.width*100}% ${y/r.height*100}%,#fff8e7 0%,#fff1cf 55%,#fce2a7 100%)`;
      portal.hidden=false;
      // Interpolate only between legal camera frames. For every scale s,
      // W*(1-s)<=tx<=0 and H*(1-s)<=ty<=0: the stage is always covered.
      // Keep the book on the right instead of forcing a hard pan to the centre.
      const camera=(s)=>{
        const progress=(s-1)/(zoom-1);
        const tx=clamp(-(s-1)*x+(r.width*.5-x)*progress*.35,r.width*(1-s),0);
        const ty=clamp(-(s-1)*y+(r.height*.5-y)*progress*.35,r.height*(1-s),0);
        return {transform:`translate3d(${tx}px,${ty}px,0) scale(${s})`};
      };
      animatePortal(refuge,[camera(1),camera(zoom)],duration,'cubic-bezier(.42,0,.38,1)');
      const light=animatePortal(portal,[{opacity:0},{opacity:0,offset:.18},{opacity:.22,offset:.48},{opacity:.82,offset:.80},{opacity:1}],duration,'ease-in-out');
      const finishOpening=()=>{
        if(phase!=='opening')return;
        clearTimeout(portalTimer);portalTimer=0;
        // Pin the fully opaque veil before canceling its animation. Reveal
        // the full overlay together, including any 16:9 letterbox margins.
        portal.style.opacity='1';prepareCatalogue();refuge.hidden=true;setPhase('revealing');
        for(const animation of portalAnimations)animation.cancel();portalAnimations=[];
        try {
          const fade=animatePortal(overlay,[{opacity:1},{opacity:0}],reveal,'ease-in-out');
          fade.finished.then(()=>{if(phase==='revealing')reset();}).catch(()=>{});
          portalTimer=setTimeout(()=>{if(phase==='revealing')reset();},reveal+180);
        } catch(_error){reset();}
      };
      light.finished.then(finishOpening).catch(()=>{});
      portalTimer=setTimeout(finishOpening,duration+180);
    }catch(_error){reset();}
  }
  function reset() {
    const fromPortal=portalBusy();
    clearAttraction();
    cancelAnimationFrame(frame); frame=0; event=null; last=0;
    dropBirds(); overlay.hidden=true;
    app.classList.remove('idle-shell','idle-bars','idle-labels','idle-static','idle-parked');
    scene.classList.remove('idle-no-grid');
    shell.forEach((el,i)=>{ if(inertValues.length) el.inert=inertValues[i]; });
    delete overlay.dataset.event; setPhase('active'); resetActivity();
    if(fromPortal) app.querySelector('.bird-grid[data-current] .bird-card')?.focus({preventScroll:true});
    else if(savedFocus?.isConnected && savedFocus!==document.body) savedFocus.focus({preventScroll:true});
    savedFocus=null; inertValues=[];
  }
  function loop() { if(!frame) frame=requestAnimationFrame(tick); }
  function ambient(now) {
    begin();
    if(!birds.length) { reset(); return; }
    setPhase('ambient'); previousEvent=''; event=null;
    nextEvent=now+rand(6300,9300); loop();
  }
  function sleep(now) {
    if(phase==='active') begin();
    delete overlay.dataset.event; event=null; setPhase('leaving'); start=now;
    for(const b of birds) { b.sx=b.x; b.sy=b.y; setMood(b); }
    app.classList.add('idle-bars','idle-labels');
    if(reduced()) sleeping(); else loop();
  }
  function sleeping() {
    quietPortal=preferSimplePortal();
    // ObreVision 3.3: al entrar en reposo, el próximo visitante parte con la configuración inicial.
    if (typeof endSession === 'function') endSession();
    cancelAnimationFrame(frame); frame=0; setPhase('asleep');
    app.classList.add('idle-parked');
    // Release temporary animation nodes and show one local static illustration.
    flock.replaceChildren();
    showRefuge();
    tryAmbient();
  }
  function wake() {
    if(phase==='active'||phase==='returning'||phase==='arriving') return;
    // A book activation starts a clean visitor session, without reviving old birds.
    if(phase==='asleep') {openBookPortal();return;}
    if(portalBusy())return;
    if(reduced()) { reset(); return; }
    clearAttraction();
    const deep=phase!=='ambient';
    start=performance.now(); delete overlay.dataset.event; event=null;
    setPhase(deep?'arriving':'returning');
    if(deep) {
      // Re-read the grid on wake, also after a resize during standby.
      dropBirds(); takeBirds();
      app.classList.remove('idle-bars','idle-parked');
    }
    birds.forEach((b,i)=>{
      setMood(b); b.sx=deep?viewW+28+i*23:b.x; b.sy=deep?b.oy:b.y;
      b.delay=deep?Math.min(i*26,290):0;
      draw(b,b.sx,b.sy,0,0,deep?-1:b.face);
    });
    loop();
  }
  function walk(b,t,dt) {
    if(t>=b.walkUntil){
      b.tx=rand(area.l,Math.max(area.l,area.r-b.w));
      b.ty=rand(area.t,Math.max(area.t,area.b-b.h));
      b.speed=rand(30,59); b.walkUntil=t+rand(3000,7200);
    }
    const dx=b.tx-b.x, dy=b.ty-b.y, d=Math.hypot(dx,dy);
    if(d<3){ draw(b,b.x,b.y); return; }
    const step=Math.min(d,b.speed*dt);
    draw(b,b.x+dx/d*step,b.y+dy/d*step,Math.abs(Math.sin(t/121+b.offset))*4,Math.sin(t/121+b.offset)*2,Math.abs(dx)>9?(dx>0?1:-1):b.face);
  }
  function chooseEvent(t) {
    if(birds.length<2) {nextEvent=t+10000; return;}
    const kind=previousEvent?(previousEvent==='conga'?'social':'conga'):(Math.random()<.5?'conga':'social');
    previousEvent=kind;
    const available=[...birds];
    const group=kind==='conga'?available:[];
    if(kind==='social') {
      const count=Math.min(available.length,Math.floor(rand(2,5)));
      while(group.length<count) group.push(available.splice(Math.floor(Math.random()*available.length),1)[0]);
    }
    const cx=(area.l+area.r)/2, cy=(area.t+area.b)/2;
    const rx=Math.max(25,(area.r-area.l)*.38), ry=Math.max(18,(area.b-area.t)*.34);
    const radius=Math.min(rx*.48,150);
    group.forEach((b,i)=>{
      b.sx=b.x; b.sy=b.y;
      b.moodPick=['happy','angry','sad'][Math.floor(Math.random()*3)];
      b.meetX=clamp(cx+(i-(group.length-1)/2)*radius*.78-b.w/2,area.l,Math.max(area.l,area.r-b.w));
      b.meetY=clamp(cy+(i%2?18:-18)-b.h/2,area.t,Math.max(area.t,area.b-b.h));
    });
    overlay.dataset.event=kind;
    event={kind,group,started:t,join:kind==='conga'?2500:1900,show:kind==='conga'?12000:5700,cx,cy,rx,ry,direction:Math.random()<.5?-1:1};
  }
  function eventStep(t,dt) {
    if(!event && t>=nextEvent) chooseEvent(t);
    if(!event){ birds.forEach(b=>walk(b,t,dt)); return; }
    const e=event, age=t-e.started, u=Math.max(0,age-e.join);
    if(u>=e.show) {
      e.group.forEach(b=>{setMood(b);b.walkUntil=0;});
      delete overlay.dataset.event; event=null; nextEvent=t+rand(6300,11700); return;
    }
    const join=ease(age/e.join);
    birds.forEach(b=>{if(!e.group.includes(b))walk(b,t,dt);});
    e.group.forEach((b,i)=>{
      if(e.kind==='conga') {
        const a=e.direction*(TAU*u/e.show-i*Math.min(.39,TAU/(e.group.length+3)));
        const x=clamp(e.cx+e.rx*Math.cos(a)-b.w/2,area.l,Math.max(area.l,area.r-b.w));
        const y=clamp(e.cy+e.ry*Math.sin(a)-b.h/2,area.t,Math.max(area.t,area.b-b.h));
        const jump=(u%1950-1120)/620, hop=leap(jump);
        const forward=-Math.sin(a)*e.direction>=0?1:-1;
        draw(b,mix(b.sx,x,join),mix(b.sy,y,join),hop*28+Math.abs(Math.sin(u/103))*4,hop*15,forward*Math.cos(TAU*ease(jump)));
      } else {
        const beat=Math.floor(u/1250), talking=age>e.join&&beat%e.group.length===i;
        const mood=talking?b.moodPick:'';
        const local=(u%1250)/1250;
        setMood(b,age>e.join?(mood||'talk'):'');
        const zig=mood==='sad'?Math.sin(u/83)*5:mood==='angry'?Math.sin(u/51)*4:0;
        const hop=mood==='happy'?leap(local)*38:mood==='angry'?Math.abs(Math.sin(local*Math.PI*4))*17:mood==='sad'?Math.abs(Math.sin(u/88))*3:0;
        const face=i<(e.group.length-1)/2?1:-1;
        draw(b,mix(b.sx,b.meetX,join)+zig,mix(b.sy,b.meetY,join),hop,mood==='happy'?Math.sin(local*TAU)*23:mood==='angry'?Math.sin(u/53)*9:zig,mood==='happy'?face*Math.cos(TAU*ease(local)):face);
      }
    });
  }
  function tick(t) {
    frame=0;
    const dt=last?Math.min(.065,Math.max(0,(t-last)/1000)):0;
    last=t;
    if(phase==='ambient') eventStep(t,dt);
    else if(phase==='leaving') {
      const age=t-start;
      birds.forEach((b,i)=>{
        const f=clamp((age-900-i*29)/1050,0,1);
        draw(b,mix(b.sx,viewW+45,f*f),b.sy,leap((age-470)/430)*36+Math.abs(Math.sin(f*40))*7,leap((age-470)/430)*-13,1);
      });
      if(age>(birds.length?2020+(birds.length-1)*29:570)){sleeping();return;}
    } else if(phase==='returning'||phase==='arriving') {
      const deep=phase==='arriving', age=t-start, travel=deep?1060:720;
      if(deep&&age>=520) app.classList.remove('idle-labels');
      birds.forEach(b=>{
        const f=clamp((age-(deep?520:300)-b.delay)/travel,0,1);
        const move=deep?1-Math.pow(1-f,2):ease(f);
        const face=b.ox<b.sx?-1:1;
        const facing=f===1?1:face;
        draw(b,mix(b.sx,b.ox,move),mix(b.sy,b.oy,move),(!deep?leap(age/300)*33:0)+(f>0&&f<1?Math.abs(Math.sin(f*39))*8:0),!deep?leap(age/300)*-12:0,facing);
      });
      if(age>(deep?1900:1040)) {reset();return;}
    } else return;
    loop();
  }
  window.OVIdle={force(){if(!db.birds.length||state.exitOpen||phase==='asleep'||phase==='leaving'||portalBusy())return;if(state.voice)window.VoiceMode?.exit({silent:true});if(state.accessOpen)openAccess();if(state.sidebar)setSidebar(false);if(state.roulette)closeRoulette();if(state.detailId!==null||detailPending)closeDetail(true);if(state.scene!=='home')changeRoute('home');if(phase!=='active'&&phase!=='ambient')reset();sleep(performance.now());},phase:()=>phase};
  function canIdle() {
    return db.birds.length>0&&!state.exitOpen&&!state.accessOpen&&state.detailId===null&&!state.roulette&&
      !state.gameMode&&!window.OVRefugio?.abierto;
  }
  setInterval(()=>{
    if(document.hidden || (phase!=='active'&&phase!=='ambient')) return;
    if(!canIdle()){ if(phase==='active')resetActivity(); return; }
    const elapsed=Date.now()-state.lastActivity;
    if(elapsed>=120000) sleep(performance.now());
    else if(elapsed>=40000&&phase==='active'&&!reduced()&&scene.querySelector('.bird-grid[data-current] .bird-card .bird-art img')) ambient(performance.now());
  },250);
  document.addEventListener('pointermove',e=>{
    if(phase==='active'&&Math.abs(e.clientX-x0)+Math.abs(e.clientY-y0)>8){x0=e.clientX;y0=e.clientY;resetActivity();}
  },{passive:true});
  overlay.addEventListener('click',e=>{
    if(phase==='asleep'&&e.target.closest('.refugio-audio')){e.stopPropagation();return;}
    e.preventDefault();e.stopPropagation();
    // Modo suspensión: cualquier toque en la pantalla (salvo los controles de sonido) hace el zoom al libro.
    if(phase==='asleep'){wake();return;}
    // The short pre-standby bird animation retains its original tap-to-return behavior.
    if(phase==='ambient')wake();
  });
  document.addEventListener('keydown',e=>{
    if(e.key==='F8'||e.key==='F9')return;
    if(phase==='active') return;
    if(portalBusy()){e.preventDefault();e.stopImmediatePropagation();return;}
    if(phase==='asleep'){
      // Focus stays within the refuge. Sound controls never trigger wake.
      if(e.key==='Tab'){e.preventDefault();e.stopImmediatePropagation();const order=[button,muteButton,volumeInput];const idx=order.indexOf(document.activeElement);order[(idx+(e.shiftKey?2:1)+3)%3].focus({preventScroll:true});return;}
      if(e.target===button&&(e.key==='Enter'||e.key===' '))return;
      if(e.target===muteButton&&(e.key==='Enter'||e.key===' '))return;
      if(e.target===volumeInput&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End','PageUp','PageDown'].includes(e.key))return;
      e.preventDefault();e.stopImmediatePropagation();
      if(e.key==='Enter'||e.key===' ')wake();   // con teclado, Enter o espacio en cualquier parte también entra
      return;
    }
    if(e.ctrlKey||e.metaKey||e.altKey) return;
    e.preventDefault(); e.stopImmediatePropagation(); if(phase==='ambient')wake();
  },true);
  document.addEventListener('visibilitychange',()=>{
    if(phase==='active')resetActivity();
    else if(phase==='asleep'){if(document.hidden)ambientAudio.pause();else tryAmbient();}
    else reset();
  });
  window.addEventListener('resize',()=>{
    if(phase!=='active'&&phase!=='asleep') reset();
  });
})();
