(() => {
'use strict';
const models=JSON.parse(document.getElementById('model').textContent), query=new URLSearchParams(location.search);
const layoutId=Object.hasOwn(models.variants,query.get('layout'))?query.get('layout'):models.default;
const perf80=layoutId==='perf80';
const compact=['direct','inset'].includes(layoutId), direct=compact||layoutId==='f2', reserve=query.get('reserve')==='1';
const data=direct&&!reserve?(models.alternates[layoutId]||models.working):models.variants[layoutId], B=data.board, T=THREE;
const drilled=new Map(data.components.flatMap(c=>c.pins.filter(p=>p.drillOffset).map(p=>[p.hole.join(','),p])));
T.ColorManagement.legacyMode=false;
const $=id=>document.getElementById(id), stage=$('stage'), parts=new Map(data.components.map(c=>[c.ref,c]));
const state={view:'iso',tab:'parts',focus:null,layers:{parts:true,labels:true,...Object.fromEntries(Object.keys(data.groups).map(k=>[k,true]))},xray:false};
const mm=h=>[(h[0]-(B.cols+1)/2)*B.pitch,(h[1]-(B.rows+1)/2)*B.pitch];
const V=(x,y,z)=>new T.Vector3(x,y,z), vec=a=>V(...a), group=()=>new T.Group();
let renderer,scene,camera,pcb,silk,wireRoot,partsRoot,padRoot,marks,boardFace,boardEdge,fly,frame=0;
const partMesh=new Map(),wireMesh=new Map(),wireMaterials=new Map(),pins=new Map();
for(const c of data.components)for(const p of c.pins)pins.set(c.ref+'/'+p.id,{...p,ref:c.ref});
const cells=[],pinAt=new Map([...pins.values()].map(p=>[p.hole.join(','),p]));
const railPads=new Set((data.nets.GND.solderPads||[]).map(h=>h.join(',')));
let refreshHover;
const colors={'+5V':'#f6a543','+3V3':'#e5c353',GND:'#aebbc4',UP:'#e88e65',DOWN:'#77aedb',LIGHT:'#73cf92',
 RF_CSN:'#5f9ae3',RF_GDO0:'#69cee5',RF_GDO2:'#57a994',RF_SCK:'#b4cf69',RF_MISO:'#877ed1',RF_MOSI:'#619eb4',
 ALLOW_UP:'#c78cbc',ALLOW_DOWN:'#aa8dde',FB_A:'#c194d7',FB_B:'#9a8ad3'};
function colorNet(n){return colors[n]||data.groups[data.nets[n].group][1]}
/* @COMPONENTS@ */
function buildPart(c){const g=group();g.userData.ref=c.ref;g.rotation.y=-(c.turn||0)*Math.PI/2;g.position.set(c.center[0]-B.width/2,0,c.center[1]-B.depth/2);partsRoot.add(g);partMesh.set(c.ref,g);
 if(c.populated){const fn={esp,radio,relay,terminal,header,npn,mos,diode:axial,res:axial,electro:cap,ceramic:cap}[c.kind];fn(c,g);addLegs(c,g,['esp','radio'].includes(c.kind)?5.5:c.kind==='mos'?2:.6)}
 else{for(const p of c.pins){const [x,z]=pinLocal(c,p);const o=mesh(g,new T.RingGeometry(.48,.96,20),mats.gold,x,.07,z);o.rotation.x=-Math.PI/2}
 const proxy=box(g,0,.15,0,c.size[0],.4,2.4,new T.MeshBasicMaterial({visible:false}));proxy.castShadow=false}
}
function substrate(){
 const shape=roundedPath(B.width,B.depth,perf80 ? .45 : 2), perf=[];
 for(const [x,z] of B.mounts)hole(shape,x-B.width/2,z-B.depth/2,B.mountRadius||1.58);
 for(let c=1;c<=B.cols;c++)for(let r=1;r<=B.rows;r++){
  const [x,z]=mm([c,r]);if(B.mounts.some(([u,v])=>Math.hypot(u-x-B.width/2,v-z-B.depth/2)<2.78))continue;
  const p=drilled.get(c+','+r);const [px,pz]=p?pinWorld(p):[x,z],wide=p&&!p.name.startsWith('COIL');perf.push([px,pz,wide]);hole(shape,px,pz,wide ? .65 : .49);
  // Тот же список, что у сверловки. Под крепежом ячеек нет.
  const key=c+','+r;
  cells.push({x:px,z:pz,address:B.letters?B.letters[c-1]+r:c+', '+r,pin:pinAt.get(key),rail:railPads.has(key)});
 }
 boardFace=material(0x235c50,.08,.54);boardEdge=material(0x7d7248,.18,.61);
 pcb=extrude(scene,shape,[boardFace,boardEdge],0,-B.thickness,0,B.thickness);
 padRoot=group();scene.add(padRoot);
 const ink=material(perf80?0xc0c6c6:0xbfa268,.57,.45),ring=new T.RingGeometry(.48,perf80 ? .96 : .84,16),trans=new T.Object3D();
 for(const wide of [false,true]){const rows=perf.filter(p=>Boolean(p[2])===wide);if(!rows.length)continue;
 const padMesh=new T.InstancedMesh(wide?new T.RingGeometry(.65,.97,16):ring,ink,rows.length*2);let i=0;
 for(const [x,z] of rows){for(const s of [-1,1]){trans.position.set(x,s<0?.035:-B.thickness-.035,z);trans.rotation.x=s*Math.PI/2;trans.updateMatrix();padMesh.setMatrixAt(i++,trans.matrix)}}
 padRoot.add(padMesh)}
 if(perf80){
  for(let i=0;i<B.edgePads;i++)for(const side of [-1,1]){
   plate(padRoot,(i-(B.edgePads-1)/2)*B.pitch,.02,side*(B.depth/2-2.2),1.85,3.06,.04,ink,.88);
  }
 }else for(const [x,z] of B.mounts){for(const s of [-1,1]){const r=mesh(padRoot,new T.RingGeometry(1.59,2.38,30),ink,x-B.width/2,s<0?.045:-B.thickness-.045,z-B.depth/2);r.rotation.x=s*Math.PI/2;r.castShadow=false}}
 const fx=20, print=tex(B.width*fx,B.depth*fx,(ct)=>{
   ct.scale(fx,fx);ct.lineWidth=.15;ct.strokeStyle='#c8e5ce';ct.fillStyle='#e3f0d9';ct.font='bold 1.65px monospace';ct.textAlign='left';ct.textBaseline='middle';
   if(perf80){
    ct.textAlign='center';ct.font='bold 1.32px monospace';
    for(let i=0;i<B.cols;i++)ct.fillText(B.letters[i],mm([i+1,1])[0]+B.width/2,4.87);
    for(let j=1;j<=B.rows;j++)ct.fillText(j,1.15,mm([1,j])[1]+B.depth/2);
    ct.save();ct.translate(B.width-1.1,35);ct.rotate(Math.PI/2);ct.fillText('60×80MM',0,0);ct.restore();
    return;
   }
   const titleZ=compact ? .89 : 2.28;
   ct.fillText(compact?'GATE  /  5V  F3':direct?'GATE  /  5V  F2':'GATE  /  5V',9,titleZ);ct.font='1.38px monospace';ct.fillText('DEVKIT 30   ·   RX',32,titleZ);
   for(const c of data.components){const [x,z]=c.center,[w,d]=c.bounds||c.size;
    ct.setLineDash(c.populated?[]:[.7,.45]);ct.lineWidth=.12;ct.strokeRect(x-w/2-.25,z-d/2-.25,w+.5,d+.5);
    ct.setLineDash([]);ct.font='bold 1.55px monospace';ct.textAlign='center';
    let where=z-d/2-1.10;if(c.kind==='diode')where=z+.10;if(c.kind==='res'||c.kind==='empty')where=z-.02;
    let lx=x;if(['diode','res','empty'].includes(c.kind)){lx=x-w/2-1.90}
    if(direct && (c.ref==='C1'||c.ref==='C3')){
      // Печатаем обозначение между рядами отверстий.
      where=z-1.5*B.pitch;
    }else if(c.ref==='C1')lx=x-3.1;
    else if(c.ref==='C2')where=z-2;
    if(compact){
     if(c.ref==='C3')where=z+4.9;
     if(c.ref==='U2'||c.ref==='U1')continue;
     if(c.kind==='terminal')where=z+d/2+1.25;
     if(c.kind==='npn')where=z-1.5*B.pitch;
     if(c.kind==='res')lx=x-3.8;
    }
    const label=({J1:'J1  5V IN',J2:'J2  UP / DOWN / LIGHT',J3:'J3  GND / A / B',U1:'U1',U2:'U2  CC1101',K1:'K1   UP',K2:'K2   DOWN'})[c.ref]||c.ref;
    if(compact&&c.kind==='terminal')ct.fillText(label,lx,where,w-.2);
    else ct.fillText(label,lx,where);
   }
 });
 silk=graphic(scene,0,.065,0,B.width,B.depth,print);
}
const depth=k=>-B.thickness-1.0-k*1.35;
function wireGroup(name,n){
 const color=colorNet(name),m=material(color,.12,.43),segments=[],joints=new Map(),balls=new Map();
 const insulated=new Set(),insulatedPoints=new Set();
 function addSegment(a,b){const ka=a.join(','),kb=b.join(',');if(ka===kb)return;const key=ka<kb?ka+';'+kb:kb+';'+ka;if(!joints.has(key)){joints.set(key,1);segments.push([vec(a),vec(b)])}balls.set(ka,a);balls.set(kb,b)}
 for(const p of n.paths){
  const line=p.points.map(([i,j,k])=>[(i-(B.cols-1))*B.pitch/2,depth(k),(j-(B.rows-1))*B.pitch/2]);
  const first=line[0],last=line[line.length-1];
  if(!p.bare&&!p.sleeved){line.unshift([first[0],-B.thickness-.08,first[2]]);line.push([last[0],-B.thickness-.08,last[2]])}
  if(p.offsets){const [a,b]=p.offsets;line.unshift([first[0]+a[0],-B.thickness-.08,first[2]+a[1]]);line.push([last[0]+b[0],-B.thickness-.08,last[2]+b[1]])}
  const start=segments.length;
  for(let i=1;i<line.length;i++)addSegment(line[i-1],line[i]);
  if(n.solderPads&&!p.bare&&p.length_mm>10){
   for(let i=start;i<segments.length;i++)insulated.add(i);
   for(const a of line)insulatedPoints.add(a.join(','));
  }
 }
 const g=group();g.userData.net=name;wireRoot.add(g);wireMesh.set(name,g);wireMaterials.set(name,m);
 const tube=new T.InstancedMesh(new T.CylinderGeometry(1,1,1,8),m,segments.length),o=new T.Object3D(),r=(n.group==='power'||n.group==='return') ? .34 : .27;
 segments.forEach(([a,b],i)=>{const d=b.clone().sub(a);o.position.copy(a).lerp(b,.5);o.scale.set(r,d.length(),r);o.quaternion.setFromUnitVectors(V(0,1,0),d.normalize());o.updateMatrix();tube.setMatrixAt(i,o.matrix)});g.add(tube);
 const caps=new T.InstancedMesh(ballGeo,m,balls.size);iReset();
 function iReset(){let i=0;o.quaternion.identity();o.scale.setScalar(r);for(const a of balls.values()){o.position.set(...a);o.updateMatrix();caps.setMatrixAt(i++,o.matrix)}}g.add(caps);
 // Обратный провод радио в синей изоляции, шина и короткие отводы серебристые.
 if(insulated.size){
  const jacket=new T.Color('#459dff'),tin=new T.Color('#ffffff');
  for(let i=0;i<segments.length;i++)tube.setColorAt(i,insulated.has(i)?jacket:tin);
  [...balls.keys()].forEach((key,i)=>caps.setColorAt(i,insulatedPoints.has(key)?jacket:tin));
 }
 // Капля припоя у каждого смонтированного вывода, пустые места R7/R8 остаются площадками.
 if(n.ends.length){
  const pads=new Map((n.solderPads||[]).map(hole=>[hole.join(','),mm(hole)]));
  for(const [ref,id] of n.ends)if(parts.get(ref).populated){
   const pin=pins.get(ref+'/'+id);pads.set(pin.hole.join(','),pinWorld(pin));
  }
  const solder=new T.InstancedMesh(ballGeo,mats.lead,pads.size);
  [...pads.values()].forEach(([x,z],i)=>{o.position.set(x,-B.thickness-.17,z);o.scale.set(.76,.44,.76);o.updateMatrix();solder.setMatrixAt(i,o.matrix)});
  g.add(solder);
 }
}
function lighting(){
 const studio=new T.Scene();studio.background=new T.Color(0x87929b);
 for(const [x,y,z,w,h,d] of [[-14,24,10,26,2,9],[18,10,-16,3,14,30],[0,30,0,10,1,24]]){
  box(studio,x,y,z,w,h,d,new T.MeshBasicMaterial({color:0xffffff}));}
 const pm=new T.PMREMGenerator(renderer);const env=pm.fromScene(studio,.04,.5,90);scene.environment=env.texture;pm.dispose();
 const hemi=new T.HemisphereLight(0xfff8eb,0x829fae,.88);scene.add(hemi);
 const key=new T.DirectionalLight(0xfff1d7,2.1);key.position.set(-45,95,32);key.castShadow=true;
 Object.assign(key.shadow.camera,{left:-67,right:67,top:60,bottom:-60,near:1,far:190});key.shadow.mapSize.set(2048,2048);key.shadow.normalBias=.06;key.shadow.bias=-.00015;scene.add(key);
 const fill=new T.DirectionalLight(0xc7e3ff,.68);fill.position.set(45,28,-52);scene.add(fill);
 const bottom=new T.DirectionalLight(0xe4f6ff,1.1);bottom.position.set(20,-70,0);scene.add(bottom);
}
const home=perf80?V(4,3.8,0):V(0,3.8,0);
// Вне платы находятся только разъёмы и конец радио. Не добавляем пустоту
// над всей сборкой из-за одного высокого электролита.
const corners=[];
function extent(x,z,w,d,bottom,top){
 for(const a of [-1,1])for(const b of [-1,1])for(const y of [bottom,top])
  corners.push(V(x+a*w/2,y,z+b*d/2).sub(home));
}
if(perf80){
 extent(0,0,B.width,B.depth,-6,0);
 for(const c of data.components){
  const [w,d,h]=c.bounds,x=c.center[0]-B.width/2,z=c.center[1]-B.depth/2;
  extent(x,z,w,d,0,h);
  if(c.kind==='radio')extent(x+17,z,8.4,8,4,12);
  if(c.kind==='esp')extent(x-w/2,z,4,9,4,10);
 }
}else{
 const front=compact?Math.max(B.depth/2,68-B.depth/2):B.depth/2,extra=compact?1:5;
 extent((extra-2)/2,(front-B.depth/2)/2,B.width+extra+2,front+B.depth/2,-6.5,layoutId==='afe'?20.5:13);
}
const form={theta:.34,phi:.72,target:home.clone(),zoom:1};
function direction(){return V(Math.sin(form.phi)*Math.sin(form.theta),Math.cos(form.phi),Math.sin(form.phi)*Math.cos(form.theta))}
function setCamera(){
 const n=direction();camera.position.copy(form.target).addScaledVector(n,180);camera.lookAt(form.target);camera.updateMatrixWorld();
 const right=V().setFromMatrixColumn(camera.matrixWorld,0),up=V().setFromMatrixColumn(camera.matrixWorld,1),t=Math.tan(camera.fov*Math.PI/360);
 let fit=0;for(const v of corners)fit=Math.max(fit,v.dot(n)+Math.max(Math.abs(v.dot(right))/(t*camera.aspect),Math.abs(v.dot(up))/t)*(perf80?1.12:1.025));
 camera.position.copy(form.target).addScaledVector(n,fit/form.zoom);camera.lookAt(form.target);camera.updateMatrixWorld();
}
function render(){frame=0;if(!renderer)return;if(fly){const k=Math.min(1,(performance.now()-fly.t0)/270),s=k*k*(3-2*k);
 form.theta=fly.from[0]+(fly.to[0]-fly.from[0])*s;form.phi=fly.from[1]+(fly.to[1]-fly.from[1])*s;form.zoom=fly.from[2]+(fly.to[2]-fly.from[2])*s;
 form.target.lerpVectors(fly.startTarget,home,s);if(k>=1)fly=null}
 setCamera();renderer.render(scene,camera);projectTags();refreshHover?.();if(fly)invalidate()}
function invalidate(){if(!frame&&renderer)frame=requestAnimationFrame(render)}
function leaveCloseup(){
 if(state.closeup){state.closeup=null;for(const g of partMesh.values())g.visible=state.layers.parts}
}
function view(name,animate=true){leaveCloseup();state.view=name;const preset={iso:[.34,.72],top:[0,.0001],bottom:[Math.PI,Math.PI-.0001]}[name];
 let delta=preset[0]-form.theta;delta=Math.atan2(Math.sin(delta),Math.cos(delta));const to=[form.theta+delta,preset[1],1];
 if(animate&&renderer&&!matchMedia('(prefers-reduced-motion: reduce)').matches)fly={from:[form.theta,form.phi,form.zoom],to,t0:performance.now(),startTarget:form.target.clone()};
 else{fly=null;[form.theta,form.phi,form.zoom]=to;form.target.copy(home)}
 document.querySelectorAll('[data-view]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.view===name)));
 $('viewname').textContent=({iso:'Общий вид',top:'Сторона компонентов',bottom:'Сторона пайки · зеркально'})[name];invalidate()}
function manual(){leaveCloseup();fly=null;state.view='free';document.querySelectorAll('[data-view]').forEach(e=>e.setAttribute('aria-pressed','false'));$('viewname').textContent='Свободный вид'}
function focusPart(c){
 manual();form.target.set(c.center[0]-B.width/2,c.size[2]*.48,c.center[1]-B.depth/2);
 form.theta=(c.kind==='electro'?1.09:.2)-(c.turn||0)*Math.PI/2;
 form.phi=['npn','electro','ceramic'].includes(c.kind)?1.03:.7;
 form.zoom=Math.min(compact?3.7:5,Math.max(1.25,(compact?38:53)/Math.max(...c.size)));
 if(c.kind==='npn'||(perf80&&c.kind==='ceramic')){
  // В тесном ряду соседние детали перекрывают ножки TO-92 и маркировку 104.
  state.closeup=c.ref;refreshScene();
 }
 $('viewname').textContent=c.ref+' · крупный план'+(state.closeup?' · отдельно':'');invalidate();
}
function zoom(f){fly=null;form.zoom=Math.min(5,Math.max(.5,form.zoom*f));invalidate()}
function size(){if(!renderer)return;const w=Math.max(1,stage.clientWidth),h=Math.max(1,stage.clientHeight);renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();invalidate()}
function init3d(){
 try{renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:false,powerPreference:'high-performance'})}
 catch(e){$('no-webgl').hidden=false;document.body.dataset.ready='fallback';return}
 renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));renderer.physicallyCorrectLights=true;renderer.outputEncoding=T.sRGBEncoding;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05;renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
 stage.prepend(renderer.domElement);scene=new T.Scene();camera=new T.PerspectiveCamera(33,1,.3,800);lighting();
 partsRoot=group();wireRoot=group();marks=group();scene.add(partsRoot,wireRoot,marks);
 substrate();data.components.forEach(buildPart);Object.entries(data.nets).forEach(([n,v])=>wireGroup(n,v));size();bindPointer();new ResizeObserver(size).observe(stage);
 renderer.domElement.addEventListener('webglcontextlost',e=>{e.preventDefault();$('no-webgl').hidden=false;document.body.dataset.ready='fallback'});
 renderer.domElement.addEventListener('webglcontextrestored',()=>location.reload());
 document.body.dataset.ready='3d';
}
function bindPointer(){
 const canvas=renderer.domElement,live=new Map();let start=null,moved=false,prevGap=0;
 canvas.addEventListener('pointerdown',e=>{if(e.button!==0&&e.button!==1&&e.button!==2)return;stage.focus({preventScroll:true});canvas.setPointerCapture(e.pointerId);live.set(e.pointerId,[e.clientX,e.clientY]);if(live.size===1){start=[e.clientX,e.clientY];moved=false}if(live.size===2){moved=true;prevGap=gap()}});
 function gap(){const a=[...live.values()];return a.length===2?Math.hypot(a[1][0]-a[0][0],a[1][1]-a[0][1]):0}
 canvas.addEventListener('pointermove',e=>{const prev=live.get(e.pointerId);if(!prev)return;live.set(e.pointerId,[e.clientX,e.clientY]);
 if(live.size===2){const g=gap();if(g>0&&prevGap>0)zoom(g/prevGap);prevGap=g;return}
 if(!moved&&Math.hypot(e.clientX-start[0],e.clientY-start[1])<4)return;moved=true;manual();
 const dx=e.clientX-prev[0],dy=e.clientY-prev[1];if(e.buttons===2||e.buttons===4||e.shiftKey){const u=V().setFromMatrixColumn(camera.matrixWorld,0),v=V().setFromMatrixColumn(camera.matrixWorld,1);form.target.addScaledVector(u,-dx*.12/form.zoom).addScaledVector(v,dy*.12/form.zoom);form.target.clamp(V(-65,-45,-45),V(65,45,45))}
 else{form.theta-=dx*.009;form.phi=Math.min(Math.PI-.003,Math.max(.003,form.phi-dy*.009))}invalidate()});
 canvas.addEventListener('pointerup',e=>{if(live.has(e.pointerId)&&!moved&&e.button===0)pick(e);live.delete(e.pointerId);if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId)});
 canvas.addEventListener('pointercancel',e=>{live.delete(e.pointerId);moved=true});
 canvas.addEventListener('contextmenu',e=>e.preventDefault());canvas.addEventListener('wheel',e=>{e.preventDefault();zoom(Math.exp(-Math.max(-120,Math.min(120,e.deltaY))*.0028))},{passive:false});
 stage.addEventListener('keydown',e=>{if(['1','2','3'].includes(e.key))view(['top','bottom','iso'][Number(e.key)-1]);else if(e.key==='+'||e.key==='=')zoom(1.2);else if(e.key==='-')zoom(1/1.2);
 else if(e.key.startsWith('Arrow')){manual();if(e.key==='ArrowLeft')form.theta-=.12;if(e.key==='ArrowRight')form.theta+=.12;if(e.key==='ArrowUp')form.phi=Math.max(.003,form.phi-.12);if(e.key==='ArrowDown')form.phi=Math.min(Math.PI-.003,form.phi+.12);invalidate()}else return;e.preventDefault()});
 function pointerRay(e,rect){
  const ray=new T.Raycaster();
  ray.setFromCamera(new T.Vector2((e.clientX-rect.left)/rect.width*2-1,1-(e.clientY-rect.top)/rect.height*2),camera);
  return ray;
 }
 function hitAt(ray,cell){
  const targets=[...partMesh.values(),...wireMesh.values()].filter(o=>o.visible);
  // В центре отверстия луч может задеть корпус с обратной стороны.
  if(cell)ray.far=cell.distance+.05;
  else if(!state.xray)targets.push(pcb);
  const hit=ray.intersectObjects(targets,true)[0];
  if(!hit||hit.object===pcb)return;
  for(let o=hit.object;o;o=o.parent)if(o.userData.ref||o.userData.net)return o.userData;
 }
 function pick(e){const hit=hitAt(pointerRay(e,canvas.getBoundingClientRect()));if(hit?.ref)choose('parts',hit.ref);else if(hit?.net)choose('nets',hit.net)}
 // Луч проходит сквозь пустые отверстия. Пересекаем плоскость колец на
 // видимой стороне и ищем центр в координатах самой платы, без зеркалирования.
 function cellAt(ray){
  const {origin,direction}=ray.ray;
  if(Math.abs(direction.y)<1e-5)return;
  const y=direction.y<0 ? .035 : -B.thickness-.035;
  const distance=(y-origin.y)/direction.y;
  if(distance<0)return;
  const point=ray.ray.at(distance,V());
  let cell,best=Infinity;
  for(const h of cells){
   const dx=h.x-point.x,dz=h.z-point.z,d=dx*dx+dz*dz;
   if(Math.max(Math.abs(dx),Math.abs(dz))<=B.pitch/2&&d<best){cell=h;best=d}
  }
  if(!cell)return;
  return {...cell,distance,center:point.set(cell.x,y,cell.z)};
 }
 const tip=$('hover'),marker=$('cell-marker'),address=tip.querySelector('b'),info=tip.querySelector('span');
 let pointer,pending=0;
 function hide(){pointer=null;tip.hidden=marker.hidden=true}
 function showHover(){
  pending=0;
  if(!pointer||live.size||fly){tip.hidden=marker.hidden=true;return}
  const rect=canvas.getBoundingClientRect(),ray=pointerRay(pointer,rect),cell=cellAt(ray),hit=hitAt(ray,cell);
  const pin=cell?.pin,part=hit?.ref;
  // При наведении на корпус не подписываем случайное отверстие за ним.
  const showCell=cell&&(!part||pin?.ref===part);
  marker.hidden=!showCell;
  if(!showCell&&!hit){tip.hidden=true;return}
  const label=showCell?cell.address:'';
  let detail=part?part+' · '+parts.get(part).title:hit?.net||'';
  if(showCell&&pin){
   const name=pin.mark||pin.name;
   detail=[pin.ref,name,pin.net===name?'':pin.net].filter(Boolean).join(' · ');
   if(!pin.net)detail+=' · без перемычки';
  }else if(showCell&&cell.rail)detail='Шина GND';
  else if(showCell&&hit?.net)detail='Над ячейкой · '+hit.net;
  if(address.textContent!==label)address.textContent=label;
  if(info.textContent!==detail)info.textContent=detail;
  tip.hidden=false;
  let x=pointer.clientX-rect.left,y=pointer.clientY-rect.top,gap=15;
  if(showCell){
   const p=cell.center.applyMatrix4(camera.matrixWorldInverse);
   const size=Math.max(12,2.2*camera.projectionMatrix.elements[5]*rect.height/(-2*p.z));
   p.applyMatrix4(camera.projectionMatrix);
   x=(1+p.x)*rect.width/2;y=(1-p.y)*rect.height/2;
   marker.style.left=x+'px';marker.style.top=y+'px';
   marker.style.width=marker.style.height=size+'px';gap+=size/2;
  }
  const w=tip.offsetWidth,h=tip.offsetHeight;
  tip.style.left=T.MathUtils.clamp(x+gap+w+6<rect.width?x+gap:x-gap-w,6,rect.width-w-6)+'px';
  tip.style.top=T.MathUtils.clamp(y-h/2,6,rect.height-h-6)+'px';
 }
 refreshHover=()=>{if(pointer&&!pending)pending=requestAnimationFrame(showHover)};
 for(const event of ['pointerdown','pointerleave','pointercancel','webglcontextlost'])canvas.addEventListener(event,hide);
 window.addEventListener('blur',hide);
 canvas.addEventListener('pointermove',e=>{
  if(live.size||e.pointerType==='touch')return;
  pointer=e;refreshHover();
 });
}
const mk=(tag,cls,txt)=>{const a=document.createElement(tag);if(cls)a.className=cls;if(txt!=null)a.textContent=txt;return a};
const button=(txt,fn,cls)=>{const e=mk('button',cls,txt);e.type='button';e.addEventListener('click',fn);return e};
const swatch=color=>{const e=mk('span','dot');e.style.setProperty('--swatch',color);return e};
const fmtPin=p=>p.id===p.name?p.id:p.id+' · '+(p.mark||p.name)+(p.mark&&p.mark!==p.name?' / '+p.name:'');
const numeric=(v,n)=>v.toLocaleString('ru-RU',{minimumFractionDigits:n,maximumFractionDigits:n});
const layerNames={parts:'Детали',labels:'Надписи на плате',...Object.fromEntries(Object.entries(data.groups).map(([k,v])=>[k,v[0]]))};
function tab(t){
 state.tab=t;document.querySelectorAll('[data-tab]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.tab===t)));
 const target=$('choices');target.replaceChildren();const section=t=>target.append(mk('h3','headnote',t));
 function row(id,ref,title,note,color){
  const b=button(null,()=>choose(t,id),'listrow');b.dataset.item=id;
  b.setAttribute('aria-pressed',String(state.focus?.type===t&&state.focus.id===id));
  if(color)b.append(swatch(color));if(ref)b.append(mk('span','ref',ref));b.append(mk('span','name',title));if(note)b.append(mk('em','',note));target.append(b);
 }
 if(t==='parts')for(const [title,refs] of data.stages){section(title);for(const ref of refs){const c=parts.get(ref);row(ref,ref,c.title,c.populated?'':'пусто')}}
 if(t==='nets')for(const [group,[name]] of Object.entries(data.groups)){
  section(name);for(const [id,n] of Object.entries(data.nets).sort(([a],[b])=>a.localeCompare(b)))if(n.group===group)row(id,'',id,String(n.ends.length)+' выв.',colorNet(id));
 }
 if(t==='steps')data.stages.forEach(([title,refs],i)=>row(String(i),String(i+1).padStart(2,'0'),title,refs.length+' поз.'));
 showCard();
}
function showCard(){
 const wrap=$('selection'),f=state.focus;wrap.replaceChildren();wrap.hidden=!f||f.type!==state.tab;if(wrap.hidden)return;
 const lead=mk('div','lead'),heading=mk('h3'),clear=button('Снять',()=>choose(null),'back');lead.append(heading,clear);wrap.append(lead);
 const note=s=>wrap.append(mk('p','note',s));const list=mk('ul','pin-list');
 function item(txt,action,label){const li=mk('li');li.append(mk('span','',txt));if(action)li.append(button(label,action));list.append(li)}
 if(f.type==='parts'){
  const c=parts.get(f.id);heading.textContent=c.ref+' · '+c.title;wrap.append(mk('small','',c.populated?c.value:'НЕ УСТАНАВЛИВАТЬ · '+c.value));note(c.about);
  if(c.populated&&document.body.dataset.ready==='3d')wrap.append(button('Приблизить деталь',()=>focusPart(c),'part-closeup'));
  note(perf80?'В скобках адрес на плате. A1 сверху слева при USB слева.'+(c.ref==='U1'?' Адрес D13 означает столбец D и ряд 13.':''):'В скобках указаны столбец и ряд со стороны компонентов.');
  for(const p of c.pins){const label=fmtPin(p)+' ('+(p.address||p.hole.join(', '))+')';if(p.net)item(label,()=>choose('nets',p.net),p.net);else item(label+' · свободен')}
 }else if(f.type==='nets'){
  const n=data.nets[f.id];heading.textContent=f.id;wrap.append(mk('small','',data.groups[n.group][0]));
  if(n.solderPads)note('Лужёная жила D13 → D21 → O21. Начните с GND рядом с 3V3. D13 — адрес отверстия. GPIO13 в E3 оставьте свободным. Пропаяйте все '+n.solderPads.length+' площадок. Подведите C1 к D19, J5 к F21 и эмиттеры к I21, L21, O21. Синим показан отдельный провод D13 → Q17 к радио.');
  else if(n.paths[0].sleeved)note('Загните ножку резистора в изоляции'+(n.paths[0].via?' через '+n.paths[0].via:' по прямой')+'. Припаяйте только концы.');
  else if(n.paths[0].via)note('Провод в изоляции. Изгибы у '+n.paths[0].via.split(' ').join(' → ')+'. Пайка только на концах.');
  else note('Выводов по схеме — '+n.ends.length+'. Перемычек в модели — '+n.paths.length+'.');
  for(const [ref,id] of n.ends){const p=pins.get(ref+'/'+id);item(ref+' · '+fmtPin(p)+(p.address?' ('+p.address+')':''),()=>choose('parts',ref),ref)}
 }else{
  const [name,refs,desc]=data.stages[Number(f.id)];heading.textContent=(Number(f.id)+1)+'. '+name;note(desc);
  for(const ref of refs)item(parts.get(ref).title,()=>choose('parts',ref),ref);
 }
 wrap.append(list);
 if(f.type==='nets'){const n=data.nets[f.id],detail=mk('details','wire-detail');detail.append(mk('summary','','Длины перемычек · мм'));
 for(const w of n.paths)detail.append(mk('p','',w.ends.map(e=>e.join('.')).join(' → ')+' · '+numeric(w.length_mm,1)+(w.optional?' · резерв':'')));wrap.append(detail)}
}
function choose(type,id){
 if(state.closeup)view('iso',false);
 state.focus=type?{type,id}:null;
 if(type==='parts'||type==='steps'){state.layers.parts=true;if(state.view==='bottom')view('iso')}
 if(type==='nets'){state.layers[data.nets[id].group]=true;if(state.view!=='bottom')view('bottom')}
 document.body.dataset.focus=type?type+'/'+id:'';
 tab(type||state.tab);$('inspector').scrollTop=0;refreshScene();
}
const tags=[];
function tag(text,at,below=false){const element=mk('span','model-tag',text);if(below)element.classList.add('below');stage.append(element);tags.push({element,at})}
function projectTags(){
 for(const {element,at} of tags){const p=at.clone().project(camera),x=(p.x+1)*stage.clientWidth/2,y=(1-p.y)*stage.clientHeight/2;
  element.hidden=p.z>1||p.z< -1||x<4||x>stage.clientWidth-4||y<17||y>stage.clientHeight-4;
  element.style.left=x+'px';element.style.top=y+'px';
 }
}
const lineMat=new T.LineBasicMaterial({color:0xafffe1,depthTest:false,depthWrite:false,toneMapped:false});
const pinRing=new T.RingGeometry(.89,1.21,22);
const ringMat=new T.MeshBasicMaterial({color:0xc9ffdb,side:T.DoubleSide,depthTest:false,depthWrite:false,toneMapped:false});
function clearMarks(){if(!marks)return;for(const m of [...marks.children]){if(m.isLine)m.geometry.dispose();marks.remove(m)}}
function outline(c){
 const [x,z]=[c.center[0]-B.width/2,c.center[1]-B.depth/2],[w,d,h]=c.bounds||c.size;
 const o=new T.LineLoop(new T.BufferGeometry().setFromPoints([[-1,-1],[1,-1],[1,1],[-1,1]].map(([u,v])=>V(x+u*(w/2+.5),h+.25,z+v*(d/2+.5)))),lineMat);o.renderOrder=10;marks.add(o);
}
function markPin(p){const [x,z]=pinWorld(p),o=new T.Mesh(pinRing,ringMat);o.position.set(x,-B.thickness-.5,z);o.rotation.x=Math.PI/2;o.renderOrder=11;marks.add(o)}
function refreshScene(){
 document.querySelectorAll('[data-layer]').forEach(x=>x.checked=state.layers[x.dataset.layer]);$('xray').checked=state.xray;
 if(!pcb)return;clearMarks();for(const t of tags)t.element.remove();tags.length=0;
 const f=state.focus,refs=f?.type==='parts'?[f.id]:f?.type==='steps'?data.stages[Number(f.id)][1]:[],selected=new Set();
 if(f?.type==='nets'){selected.add(f.id);if(state.layers[data.nets[f.id].group])for(const end of data.nets[f.id].ends){
  const p=pins.get(end.join('/'));markPin(p);
  if(perf80){
   const [x,z]=pinWorld(p);tag(p.address,V(x,-B.thickness-.85,z));
  }else if(data.nets[f.id].ends.length<=5){const [x,z]=pinWorld(p);tag(end[0]+' · '+p.id,V(x,-B.thickness-.85,z))}
 }}
 if(perf80&&selected.has('GND')&&state.layers[data.nets.GND.group]){
  for(const col of [4,9,12,15]){
   const [x,z]=mm([col,21]);tag(B.letters[col-1]+'21',V(x,-B.thickness-.85,z),true);
  }
 }
 for(const ref of refs){const c=parts.get(ref);if(state.layers.parts){outline(c);tag(ref,V(c.center[0]-B.width/2,c.size[2]+.55,c.center[1]-B.depth/2))}for(const p of c.pins)if(p.net)selected.add(p.net)}
 for(const [ref,g] of partMesh)g.visible=state.layers.parts&&(!state.closeup||state.closeup===ref);
 for(const [name,g] of wireMesh){
  const m=wireMaterials.get(name),dim=selected.size>0&&!selected.has(name);g.visible=state.layers[data.nets[name].group];
  if(m.transparent!==dim){m.transparent=dim;m.needsUpdate=true}m.color.set(dim?'#53716a':colorNet(name));m.opacity=dim ? .10 : 1;m.depthWrite=!dim;if(g.children[2])g.children[2].visible=!dim;m.emissive.setHex(0);
  if(selected.has(name)){m.emissive.set(colorNet(name));m.emissiveIntensity=data.nets[name].solderPads ? .24 : .43}
 }
 for(const m of [boardFace,boardEdge]){if(m.transparent!==state.xray){m.transparent=state.xray;m.needsUpdate=true}m.opacity=state.xray ? .19 : 1;m.depthWrite=!state.xray}
 pcb.castShadow=!state.xray;padRoot.visible=!state.xray;silk.visible=state.layers.labels;invalidate();
}
function initUI(){
 const select=$('layout');for(const [id,m] of Object.entries(models.variants)){const op=new Option(m.title+(id==='afe'?' · своя сверловка':''),id);select.add(op)}select.value=layoutId;
 document.body.dataset.layout=layoutId;

 $('size-caption').textContent=B.width+' × '+B.depth+' мм';
 $('size-aside').textContent=B.cols+' × '+B.rows+' ОТВ.';
 $('sma-note').hidden=!(compact||perf80);
 if(perf80)$('sma-note').textContent='Справа за краем платы около '+numeric(data.overhang.module,1)+' мм CC1101. До торца SMA '+numeric(data.overhang.sma,1)+' мм. Чип сверху.';
 if(compact)$('sma-note').textContent=layoutId==='direct'?'SMA выступает примерно на 7 мм.':'Под SMA добавлены 4 ряда. Пайка та же.';
 $('hardware-type').textContent=perf80?'Прошивка P80 · GPIO2 / 4 / 12':compact?'Плата F3 · GPIO4 / 2 / 12':direct?'Архив F2 · GPIO4 / 2 / 12':'Архив · GPIO25 / 26 / 27';
 $('assembly').hidden=!(compact||perf80);
 if(perf80)$('assembly').href='perfboard.html';
 if(perf80){
  const ground=button('Показать шину GND',()=>choose('nets','GND'));
  ground.id='show-ground';$('assembly').after(ground);
 }
 $('reserve-option').hidden=!direct;
 $('reserve').checked=reserve;
 select.onchange=$('reserve').onchange=()=>{
  const url=new URL(location.href);
  url.searchParams.set('layout',select.value);
  url.searchParams.set('view',state.view==='free'?'iso':state.view);
  if($('reserve').checked)url.searchParams.set('reserve','1');else url.searchParams.delete('reserve');
  location.assign(url.href);
 };
 const m=data.metrics;
 $('wire-total').textContent=numeric(m.total_mm/1000,2)+' м';$('wire-max').textContent=numeric(m.max_mm/10,1)+' см';
 const spare=Object.values(data.nets).flatMap(n=>n.paths).filter(w=>w.optional).length;
 $('wire-note').textContent='Перемычки · '+(spare?(m.count-spare)+' + '+spare+' для резерва':m.count)+' · длиннее 5 см — '+m.over50+'. Без запаса на пайку.';$('fit-note').hidden=layoutId!=='afe';
 document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{if(state.focus&&state.focus.type!==b.dataset.tab){if(state.closeup)view('iso',false);state.focus=null;document.body.dataset.focus='';refreshScene()}tab(b.dataset.tab);$('inspector').scrollTop=0});
 document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>view(b.dataset.view));
 $('plus').onclick=()=>zoom(1.22);$('minus').onclick=()=>zoom(1/1.22);
 $('reset').onclick=()=>{state.xray=false;for(const k in state.layers)state.layers[k]=true;state.focus=null;document.body.dataset.focus='';tab('parts');$('inspector').scrollTop=0;closeLayers();view('iso');refreshScene()};
 $('theme').onclick=()=>{const html=document.documentElement;const light=html.dataset.theme!=='light';html.dataset.theme=light?'light':'dark';$('theme').textContent=light?'Тёмная тема':'Светлая тема'};
 $('layers').onclick=()=>{const panel=$('layer-panel');panel.hidden=!panel.hidden;$('layers').setAttribute('aria-expanded',String(!panel.hidden))};
 function closeLayers(){$('layer-panel').hidden=true;$('layers').setAttribute('aria-expanded','false')}
 for(const [k,name] of Object.entries(layerNames)){const label=mk('label'),input=mk('input');input.type='checkbox';input.dataset.layer=k;input.checked=state.layers[k];input.onchange=()=>{state.layers[k]=input.checked;refreshScene()};label.append(input,document.createTextNode(name));$('toggles').append(label)}
 $('xray').onchange=e=>{state.xray=e.target.checked;refreshScene()};
 document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(!$('layer-panel').hidden)closeLayers();else if(state.focus)choose(null)}});
 tab('parts');view(['iso','top','bottom'].includes(query.get('view'))?query.get('view'):'iso',false);
}
initUI();init3d();refreshScene();
if(perf80&&Object.hasOwn(data.nets,query.get('net')))choose('nets',query.get('net'));
})();
