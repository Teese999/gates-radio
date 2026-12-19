(() => {
'use strict';
const $=id=>document.getElementById(id);
const scope=new URLSearchParams(location.search).has('scope');
if(scope){
 $('version').href='breadboard-3d.html';$('version').textContent='Базовая схема';
 document.title='Осциллограф · Две макетки в 3D';
 document.querySelector('h1').textContent='Осциллограф · UP';
 for(const a of document.querySelectorAll('a[href="breadboard.html"]'))a.href='breadboard-scope.html';
 document.querySelector('a.pdf').href='breadboard-scope.pdf';
}
const data=JSON.parse($('model').textContent)[scope?'scope':'base'], B=data.board, T=THREE;
T.ColorManagement.legacyMode=false;
const stage=$('stage'), items=new Map([...data.parts,...data.wires].map(c=>[c.ref,c]));
const V=(x,y,z)=>new T.Vector3(x,y,z), group=()=>new T.Group();
const mm=([col,row])=>[(col-(B.cols+1)/2)*B.pitch,(row-(B.rows-1)/2)*B.pitch];
const at=([x,z],height=0)=>V(x,height,z);
const center=c=>[c.center[0]-B.width/2,c.center[1]-B.depth/2];
const meshes=new Map(), anchors=new Map();
let renderer, scene, camera, marks, frame=0, flight;
let tab='parts', selected=null, holes=false;
const form={theta:.15,phi:.57,zoom:1,target:V(0,2,0),view:'iso'};
const tint=c=>({res:'#ffcd7a',npn:'#a3ddff',electro:'#edb6ff',ceramic:'#edb6ff'}[c.kind]||'#98efca');
const titles={res:'330 Ом',npn:'BC337',esp:'ESP32',radio:'CC1101',electro:'100 мкФ',ceramic:'100 нФ'};
/* @COMPONENTS@ */

// Два изолированных поля по 65 столбцов, каждое с пазом в три шага.
function breadboards(){
 const base=group(), ivory=material(0xecebe0,.01,.68), edge=material(0xc5ccc6);
 const groove=material(0xb7c1bc), inside=material(0x303a39), p=B.pitch;
 scene.add(base);
 const rows=['j','i','h','g','f','','','e','d','c','b','a'];
 const width=B.width, depth=15*p;
 for(const start of [0,18]){
  const z=mm([1,start+5.5])[1];
  plate(base,0,-8.25,z,width-.7,depth-.5,1.15,groove,.9);
  plate(base,0,-7.2,z,width-.35,depth-.22,5.75,edge,.8);
  plate(base,0,-1.55,z,width-1.6,4.7,.72,groove,.5);
  for(let col=1;col<=65;col+=5)box(base,mm([col,start])[0],-.78,z,.32,.25,3,edge);
 }
 plate(base,0,-7.75,0,width-1,3*p-.25,6.45,groove,.7);
 // Настоящие проёмы с фасками и тёмным дном. Одна геометрия на четыре половины.
 function strip(offsets,rail){
  const half=rail?1.42:3.26, mid=rail ? .5 : 2, wells=roundedPath(width-.32,half*p*2,.52);
  const columns=Array.from({length:65},(_,i)=>i+1).filter(i=>!rail||i%6!==0);
  for(const col of columns)for(let row=0;row<=(rail?1:4);row++){
   const x=mm([col,0])[0], z=(row-mid)*p, r=rail?.47:.58;
   const h=new T.Path();
   h.moveTo(x-r,-z-r);h.lineTo(x-r,-z+r);h.lineTo(x+r,-z+r);h.lineTo(x+r,-z-r);h.closePath();
   wells.holes.push(h);
  }
  const geo=new T.ExtrudeGeometry(wells,{depth:1.04,bevelEnabled:true,bevelSize:.13,bevelThickness:.14,bevelSegments:1,curveSegments:2});
  geo.rotateX(-Math.PI/2);
  for(const row of offsets){
   const z=mm([1,row+mid])[1];
   mesh(base,geo,ivory,0,-1.18,z);
   box(base,0,-1.39,z,width-2,.14,(rail?2:5)*p,inside);
  }
 }
 // Из-за разметки вдоль внешнего края половинки шире сетки отверстий.
 strip([0,7,18,25],false);
 strip([14],true);
 for(const start of [0,18]){
  const z=mm([1,start+5.5])[1];
  graphic(base,0,.035,z,width,depth,tex(3840,832,(ct,W,H)=>{
   ct.translate(W/2,H/2);ct.scale(W/width,H/depth);
   ct.textAlign='center';ct.textBaseline='middle';
   for(let i=1;i<=65;i++){
    const [x]=mm([i,0]);
    ct.fillStyle=i%5?'#596560':'#154b48';
    ct.font=(i%5?'500 1.15':'bold 1.45')+'px monospace';
    for(const side of [-1,1])ct.fillText(String(i),x,side*6.65*p,2.4);
   }
   for(const side of [-1,1]){
    ct.fillStyle='#243e42';ct.font='bold 1.65px monospace';
    rows.forEach((s,i)=>ct.fillText(s,side*84.2,(i-5.5)*p));
   }
  }));
  for(const x of [-76,76])inscription(base,x,-.53,z,14,2.7,[start?'НИЖНЯЯ · Н':'ВЕРХНЯЯ · В'],'#23443f');
 }
 for(const s of [-1,1]){
  const color=s<0?'#3775b3':'#c35542';
  box(base,0,.04,s*2.7,width-12,.05,.22,material(color));
  for(const x of [-84,84])inscription(base,x,.08,s*p/2,2.5,2.5,[s<0?'−':'+'],color);
 }
}

function component(c){
 const g=group(), [x,z]=center(c);
 g.position.set(x,0,z);g.userData.ref=c.ref;
 scene.add(g);meshes.set(c.ref,g);
 anchors.set(c.ref,V(x,c.size[2],z));
 if(c.kind==='res'){
  // R1 и R2 наклонены в разные стороны. Ось корпуса проходит по обеим точкам.
  const [a,b]=c.pins.map(p=>pinLocal(c,p)), len=Math.hypot(b[0]-a[0],b[1]-a[1]);
  const body=group();g.add(body);body.rotation.y=-Math.atan2(b[1]-a[1],b[0]-a[0]);
  const local={...c,pins:c.pins.map((pin,i)=>({...pin,hole:[(B.cols+1)/2+(x+(i-.5)*len)/B.pitch,(B.rows-1)/2+z/B.pitch]}))};
  if(c.bands){
   const l=len/2;
   for(const a of [-l,l])rod(body,V(a,-.08,0),V(a,1.55,0),.24,mats.lead);
   rod(body,V(-l,1.55,0),V(l,1.55,0),.24,mats.lead);
   rod(body,V(-2.6,1.55,0),V(2.6,1.55,0),.99,material(0xd5b98d));
   c.bands.forEach((color,i)=>{const a=-1.85+1.12*i;rod(body,V(a,1.55,0),V(a+.39,1.55,0),1.01,material(color))});
  }else axial(local,body);
  addLegs(c,g,.1);
 }else if(c.kind==='amp'){
  plate(g,0,2.4,0,7.5,10,1,material(0x1d7165),.38);
  for(const p of c.pins){
   const [u,v]=pinLocal(c,p),side=Math.sign(v);
   box(g,u,1.24,v,2.45,2.35,2.44,mats.dark);
   box(g,u,.68,v,.5,6.35,.5,mats.gold);
   cylinder(g,u,3.55,v,.83,.19,mats.gold);
   const dx=u*.95/2.54;
   box(g,dx,3.64,side*1.35,.5,.21,1.24,mats.silver);
   rod(g,V(dx,3.64,side*1.5),V(u,3.54,side*3.48),.09,mats.gold);
  }
  box(g,0,4.14,0,3.0,1.14,1.7,mats.ic);
  cylinder(g,-1.03,4.75,.47,.16,.08,mats.warm);
  cylinder(g,-3.18,3.56,2.66,.35,.13,mats.warm);
  inscription(g,0,4.77,0,2.48,1.01,['A2']);
  inscription(g,0,3.63,-2.36,5.5,.92,['INA181']);
 }else if(c.scope && c.kind==='ceramic'){
  cap(c,g);addLegs(c,g,.6);
  inscription(g,0,c.size[2]+.08,0,3.7,1.55,[c.ref==='C7'?'102':'104'],'#392614');
 }else if(c.kind==='electro'){
  const can=group();can.position.set(0,1.9,3.8);g.add(can);cap(c,can);
  anchors.set(c.ref,V(x,can.position.y+c.size[2],z+can.position.z));
  for(const p of c.pins){
   const [u,v]=pinLocal(c,p);
   rod(g,V(u,-2,v),V(u,1.2,v),.22,mats.lead);
   rod(g,V(u,1.2,v),V(u,2.15,3.8),.22,mats.lead);
  }
 }else if(c.kind==='radio'){
  // Верхний доступ к гребёнке показан условно. Штыри не входят в макетку.
  plate(g,0,.14,0,c.size[0]+1.5,c.size[1]+1.6,1.05,material(0x456470),.9);
  const unit=group();g.add(unit);unit.position.y=1.2;radio(c,unit);
  for(const p of c.pins){
   const [u,v]=pinLocal(c,p);
   box(g,u,8.35,v,.58,3.25,.58,mats.gold);
  }
 }else{
  ({npn,esp,ceramic:cap}[c.kind])(c,g);
  addLegs(c,g,c.kind==='esp'?5.5:.6);
 }
}

function jumper(c){
 const g=group(), jacket=material(c.color,.02,.4);
 g.userData.ref=c.ref;scene.add(g);meshes.set(c.ref,g);
 const ends=c.pins.map(p=>{
  const module=p.address.startsWith('U2.'), [x,z]=pinWorld(p);
  const y=module?6.95:.18;
  box(g,x,y+3.45,z,2.18,6.9,2.18,mats.dark);
  box(g,x,y+6.6,z,2.22,.65,2.22,jacket);
  if(!module)box(g,x,-.8,z,.47,2.3,.47,mats.silver);
  return V(x,y+6.9,z);
 });
 const [a,b]=ends;
 let curve;
 if(b){
  const span=a.distanceTo(b), mid=a.clone().lerp(b,.5);
  const height=Math.max(a.y,b.y)+Math.min(18,4+span*.22);
  const rise=(point,t)=>point.clone().lerp(mid,t).setY(height-2.2);
  const points=[a,a.clone().add(V(0,2,0)),rise(a,.27),mid.setY(height),rise(b,.27),b.clone().add(V(0,2,0)),b];
  // Две длинные перемычки общего минуса огибают разъём USB слева.
  if(c.ref==='03'||c.ref==='07'){
   const x=mm([c.ref==='03'?10:9,0])[0];
   points[2].x=x;points[3].x=x-2;points[4].x=x;
  }
  curve=new T.CatmullRomCurve3(points);
 }else{
  const side=a.z<0?-1:1;
  const dx={'J1.1':-11,'J1.2':-6,'J2.1':6,'J2.2':-7,'J2.3':7}[c.ref];
  const end=V(a.x+dx,11,side*48);
  curve=new T.CubicBezierCurve3(a,a.clone().add(V(0,11,0)),end.clone().add(V(0,1,-side*5)),end);
 }
 mesh(g,new T.TubeGeometry(curve,48,.53,10,false),jacket,0,0,0);
 anchors.set(c.ref,curve.getPoint(.5));
}

function init(){
 try{renderer=new T.WebGLRenderer({antialias:true,alpha:true})}
 catch{document.body.dataset.ready='fallback';$('no-webgl').hidden=false;return}
 renderer.setPixelRatio(Math.min(2,window.devicePixelRatio||1));
 renderer.outputEncoding=T.sRGBEncoding;renderer.physicallyCorrectLights=true;
 renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=.98;
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
 stage.prepend(renderer.domElement);
 scene=new T.Scene();camera=new T.OrthographicCamera(-1,1,1,-1,.1,600);
 const studio=new T.Scene();studio.background=new T.Color(0x87999e);
 for(const [x,y,z] of [[-15,25,10],[22,9,-12],[4,25,-20]]){
  box(studio,x,y,z,20,3,12,new T.MeshBasicMaterial({color:0xffffff}));
 }
 const pm=new T.PMREMGenerator(renderer);
 scene.environment=pm.fromScene(studio,.04,.5,90).texture;pm.dispose();
 const key=new T.DirectionalLight(0xffefd7,1.95);key.position.set(-55,125,65);
 key.castShadow=true;key.shadow.mapSize.set(2048,2048);
 Object.assign(key.shadow.camera,{left:-105,right:105,top:84,bottom:-84,near:1,far:300});
 key.shadow.normalBias=.05;key.shadow.bias=-.00015;
 const fill=new T.DirectionalLight(0xe6f4ff,.64);fill.position.set(35,40,-45);
 scene.add(key,fill,new T.HemisphereLight(0xfff9f2,0x899aa5,.95));
 breadboards();data.parts.forEach(component);data.wires.forEach(jumper);
 marks=group();scene.add(marks);
 renderer.shadowMap.autoUpdate=false;
 renderer.domElement.addEventListener('webglcontextlost',e=>{
  e.preventDefault();document.body.dataset.ready='fallback';$('no-webgl').hidden=false;
 });
 renderer.domElement.addEventListener('webglcontextrestored',()=>location.reload());
 controls();
 new ResizeObserver(resize).observe(stage);resize();
 document.body.dataset.ready='3d';
}

function el(tag,cls,text){
 const node=document.createElement(tag);if(cls)node.className=cls;
 if(text!=null)node.textContent=text;return node;
}
function button(text,cls,fn){
 const b=el('button',cls,text);b.type='button';b.onclick=fn;return b;
}
const isWire=c=>c?.kind==='jumper'||c?.kind==='external';
const point=p=>at(pinWorld(p),p.address.startsWith('U2.')?10:.18);
function showList(){
 const list=$('choices');list.replaceChildren();
 const sections={U3:'Осциллограф · UP','17':'Измерение','22':'Опора','26':'Питание измерителя',R1:'Резисторы',Q1:'Транзисторы',C1:'Конденсаторы',U1:'Модули',
                 '01':'Питание','06':'Общий минус','09':'Радио','J1.1':'Внешние провода'};
 for(const c of data[tab]){
  if(sections[c.ref])list.append(el('h3','headnote',sections[c.ref]));
  const b=button(null,'listrow',()=>choose(c));
  b.dataset.item=c.ref;b.style.setProperty('--tint',tint(c));
  const copy=el('span','name',c.title);
  if(isWire(c)){
   const dot=el('span','dot');dot.style.setProperty('--swatch',c.color);b.append(dot);
   copy.append(el('em','',c.pins.map(p=>p.address).join(' → ')));
  }
  b.append(el('span','ref',c.ref),copy);
  if(c.kind!=='jumper')b.append(el('em','',c.caption));
  list.append(b);
 }
 for(const b of document.querySelectorAll('[data-tab]'))b.setAttribute('aria-pressed',String(b.dataset.tab===tab));
 $('tip').textContent=scope&&tab==='parts'?'UP перенесён с Н·a26 на В·a49. Провод 19 возвращается к Q1. Выберите деталь для просмотра ножек.':tab==='parts'?'Нажмите на подпись или деталь в списке. Модель приблизится и покажет, куда вставить ножки.':
  'Выберите провод, чтобы увидеть оба конца. Номера совпадают со схемой 2D. Изгиб и длина условные.';
}
function card(){
 const root=$('selection'), c=selected;
 root.replaceChildren();root.hidden=!c;$('tip').hidden=!!c;$('all').hidden=!c;
 $('focus-name').hidden=!c;document.body.dataset.focus=c?.ref||'';
 for(const b of $('choices').children)if(b.dataset.item)b.setAttribute('aria-pressed',String(b.dataset.item===c?.ref));
 if(!c)return;
 const title=c.ref+' · '+c.title+(c.kind==='jumper'?'':' · '+c.caption);
 $('focus-name').textContent=title;
 const top=el('div','lead');top.append(el('h3','',title),button('Снять','back',()=>choose(null)));root.append(top);
 const address=c.pins[0].address;
 const location=address.startsWith('В')?'Верхняя макетка':address.startsWith('Н')?'Нижняя макетка':'На подложке';
 const where=c.kind==='esp'?'Между макетками':c.kind==='jumper'?c.pins.map(p=>p.address).join(' → '):location;
 root.append(el('small','',where),el('p','note',c.about));
 if(!isWire(c)&&c.kind!=='radio'){
  const toggle=button(holes?'Вернуть деталь':'Показать гнёзда','locate',()=>{
   holes=!holes;toggle.textContent=holes?'Вернуть деталь':'Показать гнёзда';
   toggle.setAttribute('aria-pressed',String(holes));sync();view(holes?'top':'iso');
  });
  toggle.setAttribute('aria-pressed',String(holes));root.append(toggle);
 }
 const ul=el('ul','pin-list');
 for(const p of c.pins){
  const li=el('li');
  const label=c.kind==='esp'?p.id+' · '+p.mark:p.label;
  const wire=c.kind==='radio'&&data.wires.find(w=>w.pins[1]?.address===p.address);
  li.append(el('span','',label),el('b','',wire?'провод '+wire.ref:p.address));ul.append(li);
 }
 root.append(ul);
 if(c.pins[1]?.address.startsWith('U2.'))root.append(el('small','',c.caption));
}
function choose(c){
 selected=c;holes=false;
 const next=c?(isWire(c)?'wires':'parts'):tab;
 if(next!==tab){tab=next;showList()}
 if(c)$('wires').checked=isWire(c);
 $('inspector').scrollTop=0;card();
 if(renderer){sync();view('iso')}
 if(c&&stage.getBoundingClientRect().top<0)document.querySelector('.tools').scrollIntoView({block:'start'});
}
function switchTab(name){
 tab=name;$('wires').checked=tab==='wires';showList();choose(null);
}
const guides=[];
function guide(text,anchor,side,color,c){
 const tag=c?button(null,'',()=>choose(c)):el('span','',text);
 if(c){
  tag.dataset.ref=c.ref;tag.title=c.ref+' · '+c.title+' · '+c.caption;
  tag.setAttribute('aria-label',tag.title);tag.append(el('b','',c.ref),el('i','',text));
 }
 tag.style.setProperty('--tint',color);$('labels').append(tag);
 function svg(kind,attrs){
  const node=document.createElementNS('http://www.w3.org/2000/svg',kind);
  for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
  $('leaders').append(node);return node;
 }
 const line=svg('path',{stroke:'#18303b','stroke-width':3.3,fill:'none',opacity:.8});
 const inner=svg('path',{stroke:color,'stroke-width':1.5,fill:'none'});
 const dot=svg('circle',{r:c?3.7:5.5,fill:color,stroke:'#13232e','stroke-width':1.8});
 guides.push({tag,line,inner,dot,anchor,side});
}
function sync(){
 $('hover').hidden=true;guides.length=0;$('labels').replaceChildren();$('leaders').replaceChildren();
 for(const child of [...marks.children])marks.remove(child);
 for(const [ref,g] of meshes){
  const c=items.get(ref);
  g.visible=isWire(c)?$('wires').checked&&(!isWire(selected)||selected===c):!(holes&&selected===c);
 }
 if(!selected){
  for(const c of data.parts){
   if(tab==='wires'&&$('wires').checked&&!c.ref.startsWith('U'))continue;
   if(scope&&!c.scope&&!['U1','Q1'].includes(c.ref))continue;
   const side=scope?(['U1','U3','R13','C5','C6','R11'].includes(c.ref)?-1:1):
              ['Q3','C1','U1','R3'].includes(c.ref)?-1:1;
   guide(c.scope?c.value:titles[c.kind],anchors.get(c.ref),side,tint(c),c);
  }
  if(tab==='wires'&&$('wires').checked){
   for(const c of data.wires.filter(w=>w.kind==='external')){
    guide(c.title,anchors.get(c.ref),anchors.get(c.ref).z<0?-1:1,'#ffffff');
   }
  }
 }else{
  const c=selected, pins=c.pins;
  for(let i=0;i<pins.length;i++){
   const p=pins[i],pos=point(p), color=i%2?'#8ff5e7':'#ffc95c';
   if(c.kind==='amp'&&!holes)pos.y=3.78;
   const ring=new T.Mesh(ringGeo,ringMats[i%2]);
   ring.rotation.x=-Math.PI/2;ring.position.copy(pos);ring.renderOrder=40;marks.add(ring);
   if(c.kind==='esp'&&![0,14,15,29].includes(i))continue;
   const side=c.kind==='esp'?(i<15?-1:1):c.kind==='radio'?(i%2?2:-2):
              c.kind==='amp'?(i<3?1:-1):c.kind==='res'?(pos.z<center(c)[1]?-1:1):c.kind==='npn'?1:c.kind==='electro'?-1:i===0?-1:1;
   let name=p.address;
   if(c.kind==='npn'||c.kind==='electro')name=p.name+' · '+name;
   if(c.kind==='amp')name=p.name+' · '+name;
   if(c.kind==='esp')name=p.mark+' · '+name;
   if(c.kind==='radio')name=p.label;
   if(p.address.startsWith('U2.')&&isWire(c))name=c.caption;
   guide(name,pos,side,color);
  }
 }
 renderer.shadowMap.needsUpdate=true;invalidate();
}
const ringGeo=new T.RingGeometry(.77,1.08,36);
const ringMats=[0xffb534,0x10c3ac].map(color=>new T.MeshBasicMaterial({color,toneMapped:false,depthTest:false,depthWrite:false,side:T.DoubleSide}));
function layoutLabels(w,h){
 const show=$('names').checked&&!flight;
 $('labels').hidden=!show;$('leaders').style.display=show?'':'none';
 if(!show)return;
 for(const a of guides){
  const p=a.anchor.clone().project(camera);
  a.x=(p.x+1)*w/2;a.y=(1-p.y)*h/2;
  const off=a.x<0||a.x>w||a.y<0||a.y>h;
  a.tag.hidden=off;
  for(const v of [a.line,a.inner,a.dot])v.style.display=off?'none':'';
 }
 function drawLeader(a,x,y,endX,endY){
  a.tag.style.left=x+'px';a.tag.style.top=y+'px';
  const d='M'+x+' '+y+' L'+endX+' '+endY+' L'+a.x+' '+a.y;
  a.line.setAttribute('d',d);a.inner.setAttribute('d',d);
  a.dot.setAttribute('cx',a.x);a.dot.setAttribute('cy',a.y);
 }
 for(const side of [-2,2]){
  const row=guides.filter(a=>a.side===side&&!a.tag.hidden).sort((a,b)=>a.y-b.y);
  row.forEach((a,i)=>{
   const x=side<0?10+a.tag.offsetWidth/2:w-10-a.tag.offsetWidth/2;
   const y=55+(i+.5)*(h-70)/row.length;
   drawLeader(a,x,y,x-side*a.tag.offsetWidth/4,y);
  });
 }
 for(const side of [-1,1]){
  const row=guides.filter(a=>a.side===side&&!a.tag.hidden).sort((a,b)=>a.x-b.x);
  const y=side>0?h-26:selected?69:26;
  const gap=Math.min(13,Math.max(3,(w-16-row.reduce((n,a)=>n+a.tag.offsetWidth,0))/Math.max(1,row.length-1)));
  // Распределяем тесные группы подписей в обе стороны от деталей.
  const total=row.reduce((n,a)=>n+a.tag.offsetWidth+gap,0)-gap;
  const middle=row.reduce((n,a)=>n+a.x,0)/Math.max(row.length,1);
  let min=Math.max(8,Math.min(w-8-total,middle-total/2));
  for(const a of row){
   a.half=a.tag.offsetWidth/2;
   a.left=min+a.half;
   min=a.left+a.half+gap;
   drawLeader(a,a.left,y,a.left,y-side*18);
  }
 }
}
function resize(){
 const w=stage.clientWidth,h=stage.clientHeight;
 if(w&&h)renderer.setSize(w,h,false);invalidate();
}
function invalidate(){if(!frame&&renderer)frame=requestAnimationFrame(draw)}
function draw(time){
 frame=0;
 if(flight){
  const k=Math.min(1,(time-flight.start)/310), t=k*k*(3-2*k);
  for(const f of ['theta','phi','zoom'])form[f]=T.MathUtils.lerp(flight.a[f],flight.b[f],t);
  form.target.lerpVectors(flight.a.target,flight.b.target,t);
  if(k<1)invalidate();else flight=null;
 }
 const w=stage.clientWidth,h=stage.clientHeight;
 if(!w||!h)return;
 const {theta,phi,target,zoom}=form;
 const dir=V(Math.sin(theta)*Math.sin(phi),Math.cos(phi),Math.cos(theta)*Math.sin(phi));
 camera.position.copy(target).addScaledVector(dir,300);camera.lookAt(target);
 const scale=overviewScale(w,h)*zoom;
 const shift=selected?16:0;
 Object.assign(camera,{left:-w/2/scale,right:w/2/scale,top:(h/2+shift)/scale,bottom:(-h/2+shift)/scale});
 camera.updateProjectionMatrix();camera.updateMatrixWorld();
 renderer.render(scene,camera);layoutLabels(w,h);
}
function overviewScale(w,h){return Math.min(w/201,Math.max(1,h-100)/111)}
function view(mode){
 if(!renderer)return;
 form.view=mode;
 const top=mode==='top',c=selected;
 let target=V(0,2,0),zoom=1;
 if(c){
  const bounds=new T.Box3().setFromObject(meshes.get(c.ref));
  target=bounds.getCenter(V());
  const size=bounds.getSize(V()), aspect=stage.clientWidth/Math.max(100,stage.clientHeight-130);
  const spanX=Math.max(22,size.x+13),spanY=Math.max(holes?29:21,size.z+size.y*.65+11);
  const scale=overviewScale(stage.clientWidth,stage.clientHeight);
  zoom=stage.clientWidth/Math.max(spanX,spanY*aspect)/scale;
  if(holes)target=at(center(c));
 }
 const angles={npn:[-.25,1.04],res:[.10,.19],electro:[.24,.11],ceramic:[.12,.24],radio:[0,.48]};
 const [theta,phi]=top?[0,.0001]:angles[c?.kind]||[.15,.57];
 const b={theta,phi,zoom,target};
 const a={...form,target:form.target.clone()};
 a.theta=b.theta+Math.atan2(Math.sin(a.theta-b.theta),Math.cos(a.theta-b.theta));
 if(matchMedia('(prefers-reduced-motion: reduce)').matches){flight=null;Object.assign(form,b)}
 else flight={a,b,start:performance.now()};
 for(const btn of document.querySelectorAll('[data-view]'))btn.setAttribute('aria-pressed',String(btn.dataset.view===mode));
 invalidate();
}
function zoom(f){
 flight=null;form.zoom=Math.min(19,Math.max(.5,form.zoom*f));invalidate();
}
function controls(){
 const canvas=renderer.domElement, pointers=new Map(), ray=new T.Raycaster();
 let start,drag=false,prevGap;
 const distance=()=>{const [a,b]=[...pointers.values()];return a.distanceTo(b)};
 function hit(e){
  const r=canvas.getBoundingClientRect();
  ray.setFromCamera(new T.Vector2((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2),camera);
  const hits=ray.intersectObjects([...meshes.values()].filter(g=>g.visible),true);
  let o=hits.find(v=>!v.object.material.map?.isCanvasTexture)?.object;
  while(o&&!o.userData.ref)o=o.parent;
  return items.get(o?.userData.ref);
 }
 function rotate(dx,dy){
  flight=null;form.theta-=dx;form.phi=T.MathUtils.clamp(form.phi-dy,.0001,1.51);
  for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-pressed','false');
  invalidate();
 }
 canvas.onpointerdown=e=>{
  stage.focus({preventScroll:true});$('hover').hidden=true;
  const p=new T.Vector2(e.clientX,e.clientY);
  canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,p);
  if(pointers.size===1){start=p;drag=false}
  if(pointers.size===2){prevGap=distance();drag=true}
 };
 canvas.onpointermove=e=>{
  const prev=pointers.get(e.pointerId);
  if(!prev){
   if(e.pointerType==='touch'||flight)return;
   const c=hit(e), tip=$('hover');tip.hidden=!c;canvas.style.cursor=c?'pointer':'grab';
   if(!c)return;
   tip.textContent=[c.ref,c.title,c.caption].join(' · ');
   const r=canvas.getBoundingClientRect();
   tip.style.left=Math.max(4,Math.min(r.width-tip.offsetWidth-5,e.clientX-r.left+14))+'px';
   tip.style.top=Math.max(5,e.clientY-r.top-tip.offsetHeight-12)+'px';
   return;
  }
  const p=new T.Vector2(e.clientX,e.clientY);pointers.set(e.pointerId,p);
  if(pointers.size===2){
   const d=distance();if(d&&prevGap)zoom(d/prevGap);prevGap=d;return;
  }
  if(!drag&&p.distanceTo(start)<4)return;
  drag=true;stage.classList.add('moving');
  const dx=p.x-prev.x,dy=p.y-prev.y;
  if(e.shiftKey||e.buttons===2||e.buttons===4){
   flight=null;const scale=(camera.right-camera.left)/stage.clientWidth;
   form.target.addScaledVector(V().setFromMatrixColumn(camera.matrixWorld,0),-dx*scale);
   form.target.addScaledVector(V().setFromMatrixColumn(camera.matrixWorld,1),dy*scale);
   form.target.clamp(V(-92,-12,-50),V(92,30,50));invalidate();
  }else rotate(dx*.009,dy*.009);
 };
 canvas.onpointerleave=()=>{$('hover').hidden=true};
 canvas.onpointerup=e=>{
  if(pointers.has(e.pointerId)&&!drag&&e.button===0){
   const c=hit(e);if(c)choose(c);
  }
  pointers.delete(e.pointerId);stage.classList.remove('moving');
 };
 canvas.onpointercancel=e=>{pointers.delete(e.pointerId);drag=true;stage.classList.remove('moving')};
 canvas.oncontextmenu=e=>e.preventDefault();
 canvas.addEventListener('wheel',e=>{
  e.preventDefault();$('hover').hidden=true;zoom(Math.exp(-T.MathUtils.clamp(e.deltaY,-120,120)*.0028));
 },{passive:false});
 stage.onkeydown=e=>{
  const actions={ArrowLeft:()=>rotate(.12,0),ArrowRight:()=>rotate(-.12,0),ArrowUp:()=>rotate(0,.12),
   ArrowDown:()=>rotate(0,-.12),'+':()=>zoom(1.2),'=':()=>zoom(1.2),'-':()=>zoom(1/1.2),Escape:()=>choose(null)};
  if(Object.hasOwn(actions,e.key)){e.preventDefault();actions[e.key]()}
 };
}
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>view(b.dataset.view);
for(const b of document.querySelectorAll('[data-tab]'))b.onclick=()=>switchTab(b.dataset.tab);
$('names').onchange=invalidate;
$('wires').onchange=()=>{
 if(isWire(selected)&&!$('wires').checked)choose(null);
 else if(renderer)sync();
};
$('minus').onclick=()=>zoom(1/1.25);$('plus').onclick=()=>zoom(1.25);
$('all').onclick=()=>choose(null);
$('reset').onclick=()=>{$('names').checked=true;switchTab('parts')};
showList();init();if(renderer)sync();
})();
