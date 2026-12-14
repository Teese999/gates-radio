(() => {
'use strict';
const models=JSON.parse(document.getElementById('model').textContent), query=new URLSearchParams(location.search);
const layoutId=Object.hasOwn(models.variants,query.get('layout'))?query.get('layout'):models.default;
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
const colors={'+5V':'#f6a543','+3V3':'#e5c353',GND:'#aebbc4',UP:'#e88e65',DOWN:'#77aedb',LIGHT:'#73cf92',
 RF_CSN:'#5f9ae3',RF_GDO0:'#69cee5',RF_GDO2:'#57a994',RF_SCK:'#b4cf69',RF_MISO:'#877ed1',RF_MOSI:'#619eb4',
 ALLOW_UP:'#c78cbc',ALLOW_DOWN:'#aa8dde',FB_A:'#c194d7',FB_B:'#9a8ad3'};
function colorNet(n){return colors[n]||data.groups[data.nets[n].group][1]}
function material(color,metal=0.06,rough=.52){return new T.MeshStandardMaterial({color,metalness:metal,roughness:rough,envMapIntensity:metal>.5 ? .96 : .52})}
const mats={mask:material(0x174c43),pcb:material(0x19282b),gold:material(0xddad55,.69,.32),silver:material(0xc0c6c6,.7,.31),
 steel:material(0x889393,.68,.44),dark:material(0x20262b,.08,.54),ic:material(0x212428),green:material(0x177859,.08,.4),
 warm:material(0xe1dfd0,.03,.43),ceramic:material(0xc79865),lead:material(0xabb3b4,.65,.38),ins:material(0x334244)};
const boxGeo=new T.BoxGeometry(1,1,1),cylGeo=new T.CylinderGeometry(1,1,1,24),ballGeo=new T.SphereGeometry(1,10,7);
function mesh(g,geo,mat,x,y,z){const o=new T.Mesh(geo,mat);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;g.add(o);return o}
function box(g,x,y,z,w,h,d,m){const o=mesh(g,boxGeo,m,x,y,z);o.scale.set(w,h,d);return o}
function cylinder(g,x,y,z,r,h,m){const o=mesh(g,cylGeo,m,x,y,z);o.scale.set(r,h,r);return o}
function rod(g,a,b,r,m){const delta=b.clone().sub(a);if(delta.lengthSq()<1e-8)return;const o=cylinder(g,(a.x+b.x)/2,(a.y+b.y)/2,(a.z+b.z)/2,r,delta.length(),m);o.quaternion.setFromUnitVectors(V(0,1,0),delta.normalize());return o}
function roundedPath(w,d,r){const s=new T.Shape(),x=-w/2,y=-d/2;r=Math.min(w/2,d/2,r);s.moveTo(x+r,y);s.lineTo(-x-r,y);s.quadraticCurveTo(-x,y,-x,y+r);s.lineTo(-x,-y-r);s.quadraticCurveTo(-x,-y,-x-r,-y);s.lineTo(x+r,-y);s.quadraticCurveTo(x,-y,x,-y-r);s.lineTo(x,y+r);s.quadraticCurveTo(x,y,x+r,y);return s}
function hole(shape,x,z,r){const p=new T.Path();p.absarc(x,-z,r,0,Math.PI*2,true);shape.holes.push(p)}
function extrude(g,shape,m,x,y,z,h,bevel=0){const geom=new T.ExtrudeGeometry(shape,{depth:h,bevelEnabled:bevel>0,bevelSegments:2,bevelSize:bevel,bevelThickness:bevel,curveSegments:4});geom.rotateX(-Math.PI/2);return mesh(g,geom,m,x,y,z)}
function plate(g,x,y,z,w,d,h,m,r=.45){return extrude(g,roundedPath(w,d,r),m,x,y,z,h,.08)}
function tex(w,h,paint){const c=document.createElement('canvas');c.width=w;c.height=h;paint(c.getContext('2d'),w,h);const t=new T.CanvasTexture(c);t.encoding=T.sRGBEncoding;t.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());return t}
function graphic(g,x,y,z,w,d,texture){const m=new T.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,toneMapped:false});const o=new T.Mesh(new T.PlaneGeometry(w,d),m);o.rotation.x=-Math.PI/2;o.position.set(x,y,z);g.add(o);return o}
function inscription(g,x,y,z,w,d,lines,fg='#edf4ee'){return graphic(g,x,y,z,w,d,tex(512,Math.max(64,Math.round(512*d/w)),(ctx,W,H)=>{
 ctx.fillStyle=fg;ctx.textAlign='center';ctx.textBaseline='middle';const lineH=H/(lines.length+.35);
 lines.forEach((s,i)=>{ctx.font='600 '+Math.floor(lineH*.77)+'px monospace';ctx.fillText(s,W/2,H/2+(i-(lines.length-1)/2)*lineH,W*.96)});
}))}
function pinWorld(p){const [x,z]=mm(p.hole),[dx,dz]=p.drillOffset||[0,0];return [x+dx,z+dz]}
function pinLocal(c,p){const a=pinWorld(p),x=a[0]-c.center[0]+B.width/2,z=a[1]-c.center[1]+B.depth/2;return [[x,z],[z,-x],[-x,-z],[-z,x]][c.turn||0]}
function coords(c,id){return pinLocal(c,c.pins.find(p=>p.id===id))}
function addLegs(c,g,height=.28){for(const p of c.pins){const [x,z]=pinLocal(c,p);if(!c.populated)continue;const lead=c.kind==='esp'||c.kind==='radio'||c.kind==='header'?mats.gold:mats.lead;const contact=p.drillOffset&&!p.name.startsWith('COIL');box(g,x,(height-2.25)/2,z,contact ? .3 : p.drillOffset ? .55 : .49,height+2.25,contact ? 1 : p.drillOffset ? .55 : .49,lead)}}
function socket(g,x,z,w,d,h=4){plate(g,x,.08,z,w,d,h,mats.dark,.35)}
function tiny(g,x,y,z,w,d,mat){box(g,x,y+.16,z,w,.32,d,mat);for(const s of [-1,1])box(g,x+s*w*.42,y+.16,z,w*.17,.34,d+.04,mats.silver)}
function esp(c,g){
 const [w,d]=c.size,y=4.25;for(const row of ['A','B']){
  const [a,z]=coords(c,row+'1'),[b]=coords(c,row+'15');socket(g,(a+b)/2,z,Math.abs(b-a)+B.pitch,2.4,4);
 }
 const outline=roundedPath(w,d,1.3);for(const x of [-w/2+2.35,w/2-2.35])for(const z of [-d/2+2.35,d/2-2.35])hole(outline,x,z,1.3);
 extrude(g,outline,[mats.pcb,material(0x605940)],0,y,0,1.35);const top=y+1.35;
 // Гребёнки и металлизированные отверстия DevKit.
 for(const p of c.pins){const [x,z]=pinLocal(c,p);cylinder(g,x,top+.035,z,.8,.07,mats.gold);box(g,x,top+.15,z,.48,.30,.48,mats.silver)}
 plate(g,9,top+.05,0,28.5,17.4,.74,mats.mask);
 plate(g,5.6,top+.82,0,17.2,15.2,2.15,mats.silver,.8);
 plate(g,5.6,top+2.96,0,16.3,14.4,.14,mats.steel,.65);
 inscription(g,5.6,top+3.18,0,13,7.7,['ESPRESSIF','ESP32-WROOM','Wi-Fi  /  BT'],'#26383b');
 graphic(g,19.5,top+.96,0,7.1,14.6,tex(128,256,(ct,W,H)=>{
   ct.fillStyle='#28322c';ct.fillRect(0,0,W,H);ct.strokeStyle='#d2a449';ct.lineWidth=7;ct.beginPath();ct.moveTo(5,15);
   for(let z=18,i=0;z<H-14;z+=26,i++){ct.lineTo(i%2?20:95,z);ct.lineTo(i%2?20:95,z+20)}ct.stroke()}));
 // USB-C с симметричным металлическим устьем и центральным язычком. Выход налево.
 const face=-w/2-1.6,usbY=top+1.65;
 const shell=roundedPath(8.9,3.2,1.45),cutout=roundedPath(7.85,2.35,1.12);
 const inner=new T.Path();inner.curves=cutout.curves;shell.holes.push(inner);
 const shellGeo=new T.ExtrudeGeometry(shell,{depth:7.15,bevelEnabled:false,curveSegments:8});
 shellGeo.rotateY(Math.PI/2);mesh(g,shellGeo,mats.silver,face,usbY,0);
 box(g,face+6.9,usbY,0,.2,2.38,7.9,mats.ins);box(g,face+3.65,usbY,0,5.75,.52,6.1,mats.ic);
 for(let k=0;k<8;k++)box(g,face+1.5,usbY+.27,(k-3.5)*.62,1.1,.04,.22,mats.gold);
 for(const z of [-7.3,7.3]){plate(g,-w/2+4.4,top,z,4.05,3.55,.88,mats.silver);box(g,-w/2+4.4,top+1.2,z,2.3,.65,1.8,mats.ic)}
 plate(g,-11.1,top+.13,-2,5,5,.95,mats.ic);
 for(const side of [-1,1])for(let i=0;i<7;i++){box(g,-12.6+i*.50,top+.28,-2+side*2.52,.26,.26,.62,mats.silver);box(g,-11.1+side*2.52,top+.28,-3.5+i*.50,.62,.26,.26,mats.silver)}
 inscription(g,-11.1,top+1.28,-2,4,1.25,['CP2102']);
 for(let i=0;i<9;i++)tiny(g,-15+(i%5)*2.25,top,4.3+Math.floor(i/5)*2.3,1.5,.74,i%3===0?mats.ic:mats.ceramic);
 graphic(g,0,top+.10,0,w,d,tex(1100,540,(ct,W,H)=>{ct.fillStyle='#cbdbd7';ct.font='bold 14px monospace';ct.textAlign='center';for(const p of c.pins){const [x,z]=pinLocal(c,p);ct.fillText(p.mark||p.name,(x/w+.5)*W,(z>0?.89:.14)*H,46)}ct.font='bold 21px monospace';ct.fillText('DEVKIT V1  ·  30P',W*.45,H*.80)}));
}
function radio(c,g){
 const [w,d]=c.size, t=5.5; const [p0x,p0z]=coords(c,'GND'),[p1x,p1z]=coords(c,'GDO2');
 socket(g,(p0x+p1x)/2,(p0z+p1z)/2,4.95,10.05,4);
 plate(g,0,4.15,0,w,d,1.3,material(0x315e50),.45);
 for(const p of c.pins){const [x,z]=pinLocal(c,p);cylinder(g,x,t+.06,z,.74,.15,mats.gold);box(g,x,t+.24,z,.48,.40,.48,mats.silver)}
 plate(g,0,t+.05,-1.7,4.1,4.1,.95,mats.ic);plate(g,-1.1,t+.1,3.15,4,1.9,.85,mats.silver);
 inscription(g,-.1,t+1.12,-1.7,3.5,1.3,['TI 1101']);
 for(const [x,z] of [[4,-2.5],[5.3,-1],[6.5,1],[4.3,2],[5.8,3.1],[-4.8,.9],[-4,-3.3]])tiny(g,x,t,z,1.35,.72,mats.ceramic);
 inscription(g,2,t+.07,5.6,9,1.25,['CC1101   RF']);
 // Корпус SMA, шестигранная гайка, кольцевая резьба и центральный контакт.
 box(g,11.9,t+2.3,0,5.3,4.8,5.3,mats.gold);
 function sma(x,r,len,mat,n=24){const o=mesh(g,new T.CylinderGeometry(r,r,len,n),mat,x,t+2.4,0);o.rotation.z=-Math.PI/2;return o}
 sma(15.1,3.85,2,mats.gold,6);sma(18,2.72,5.5,mats.gold);
 for(let j=0;j<7;j++)sma(15.8+j*.66,3.12,.28,mats.gold);
 sma(20.8,2.42,.22,mats.warm);sma(20.99,.88,.25,mats.gold);sma(21.14,.42,.12,mats.dark);
}
function relay(c,g){
 const [w,d,h]=c.size;plate(g,0,.24,0,w-.35,d-.25,.8,mats.dark,.5);plate(g,0,1,0,w-.22,d-.22,h-1.25,material(0xe5dcd0,.025,.40),.7);
 inscription(g,0,h-.08,0,w-2.1,d-1.25,c.marking||['OMRON','G5V-2-H1','DC 5V'],'#39413e');
 const [x,z]=coords(c,c.anchorPin||'1');cylinder(g,x,h-.02,z,.47,.12,mats.dark);
}
function terminal(c,g){
 const [w,d,h]=c.size;plate(g,0,.1,0,w-.08,d-.08,h-.9,mats.green,.55);
 for(const p of c.pins){const [x]=pinLocal(c,p);box(g,x,h*.53,d/2-.01,3.4,3.3,.22,mats.ins);box(g,x,h*.51,d/2+.11,2.3,1.62,.08,mats.dark);
 cylinder(g,x,h-.72,-.55,1.74,.34,mats.dark);cylinder(g,x,h-.45,-.55,1.47,.36,mats.silver);
 const slot=box(g,x,h-.24,-.55,2.42,.09,.29,mats.dark);slot.rotation.y=.4;
 inscription(g,x,h-.65,2.49,4.1,1.43,[p.name.replace('LIGHT','LGT')],'#f4fff5')}
}
function header(c,g){const [w,d]=c.size;plate(g,0,.06,0,w,d,2.05,mats.dark);for(const p of c.pins){const [x,z]=pinLocal(c,p);box(g,x,3.92,z,.62,3.9,.62,mats.gold)}}
function npn(c,g){
 // Плоская грань обращена в +Z. Если смотреть на маркировку, C, B, E идут слева направо.
 const [w,d,h]=c.size,base=h-4.5,s=new T.Shape(),a=w/2-.06,b=d/2-.06;
 s.moveTo(-a*.81,-b);s.lineTo(a*.81,-b);s.quadraticCurveTo(a,-b*.89,a,-b*.22);
 s.bezierCurveTo(a,b*.49,a*.56,b,0,b);s.bezierCurveTo(-a*.56,b,-a,b*.49,-a,-b*.22);
 s.quadraticCurveTo(-a,-b*.89,-a*.81,-b);s.closePath();
 extrude(g,s,mats.ic,0,base,0,h-base-.06,.06);
 const mark=inscription(g,0,base+2.55,b+.07,3.65,1.2,[c.value]);mark.rotation.x=0;
 // Снизу прямые ножки входят через плату в площадки. Выше крайние сходятся к шагу корпуса 1,27 мм.
 for(const p of c.pins){
  const [x,z]=pinLocal(c,p), neck=(Number(p.id)-2)*1.27, mid=V(neck,2.35,z);
  rod(g,V(x,.54,z),V(x,1.05,z),.22,mats.lead);
  rod(g,V(x,1.05,z),mid,.22,mats.lead);rod(g,mid,V(neck,base+.10,z),.22,mats.lead);
 }
}
function mos(c,g){const [w,d]=c.size;plate(g,0,1.0,0,w,d,1,material(0x285678));
 for(const p of c.pins){const [x,z]=pinLocal(c,p);cylinder(g,x,2.05,z,.7,.15,mats.gold)}
 box(g,0,2.65,-.48,2.9,1.02,1.5,mats.ic);
 for(const [x,z] of [[-.95,.59],[.95,.59],[0,-1.52]])box(g,x,2.2,z,.44,.33,1.0,mats.silver);
 inscription(g,0,2.09,1.13,7.5,1.15,['G   S   D']);
}
function axial(c,g){
 const [a,z]=coords(c,'1'),[b]=coords(c,'2'),y=c.kind==='diode'?1.85:1.55;const middle=(a+b)/2;
 rod(g,V(a,-.08,z),V(a,y,z),.25,mats.lead);rod(g,V(b,-.08,z),V(b,y,z),.25,mats.lead);rod(g,V(a,y,z),V(b,y,z),.24,mats.lead);
 function tube(x,r,len,m){const obj=cylinder(g,x,y,z,r,len,m);obj.rotation.z=Math.PI/2}
 if(c.kind==='diode'){tube(middle,1.25,5.45,mats.dark);tube(middle-1.88,1.30,.72,mats.silver)}
 else {tube(middle,.99,5.1,material(0xc4a97b));const bands={'330 Ω':[0xdf8639,0xdf8639,0x714730,0xc3a24e],'47 kΩ':[0xe9c355,0x996caa,0xdf8639,0xc3a24e]}[c.value];bands.forEach((b,i)=>tube(middle-1.72+i*1.03,1.008,.34,material(b)))}
}
function cap(c,g){
 const [w,d,h]=c.size;
 if(c.kind==='electro'){
  cylinder(g,0,.32,0,w*.48,.6,mats.dark);
  cylinder(g,0,h/2+.3,0,w/2,h-.6,material(0x263e47));
  cylinder(g,0,h+.04,0,w*.46,.2,mats.silver);
  for(const a of [-.8,.8]){const cut=box(g,0,h+.15,0,3.5,.06,.12,mats.dark);cut.rotation.y=a}
  // Угол отсчитывается от +Z. Полоса должна быть над отрицательным выводом.
  const [x,z]=coords(c,'2'), angle=Math.atan2(x,z);
  const jacket=tex(1024,432,(ctx,W,H)=>{
   ctx.fillStyle='#213944';ctx.fillRect(0,0,W,H);
   ctx.fillStyle='#e2e8de';ctx.fillRect(W/2-70,0,140,H);
   ctx.fillStyle='#253a42';
   for(const y of [76,216,356])ctx.fillRect(W/2-37,y-7,74,14);
   ctx.fillStyle='#f3eee1';ctx.textAlign='center';ctx.textBaseline='middle';
   ctx.font='bold 54px monospace';
   for(const u of [W/2-225,W/2+225]){
    ctx.fillText('100 µF',u,173);ctx.fillText('10 V',u,247);
   }
  });
  const sleeve=new T.MeshStandardMaterial({map:jacket,roughness:.43});
  mesh(g,new T.CylinderGeometry(w/2+.025,w/2+.025,h-.8,64,1,true,angle-Math.PI),sleeve,0,h/2+.3,0);
 }else{
  plate(g,0,1.25,0,w,d,h-1.3,material(0xb78a58),.7);
  if(c.value==='100 nF')inscription(g,0,(1.25+h)/2,d/2+.09,2.95,1.85,['104'],'#392614').rotation.x=0;
  for(const p of c.pins){const [x,z]=pinLocal(c,p);rod(g,V(x,0,z),V(x,1.9,z),.19,mats.lead)}
 }
}
function buildPart(c){const g=group();g.userData.ref=c.ref;g.rotation.y=-(c.turn||0)*Math.PI/2;g.position.set(c.center[0]-B.width/2,0,c.center[1]-B.depth/2);partsRoot.add(g);partMesh.set(c.ref,g);
 if(c.populated){const fn={esp,radio,relay,terminal,header,npn,mos,diode:axial,res:axial,electro:cap,ceramic:cap}[c.kind];fn(c,g);addLegs(c,g,['esp','radio'].includes(c.kind)?5.5:c.kind==='mos'?2:.6)}
 else{for(const p of c.pins){const [x,z]=pinLocal(c,p);const o=mesh(g,new T.RingGeometry(.48,.96,20),mats.gold,x,.07,z);o.rotation.x=-Math.PI/2}
 const proxy=box(g,0,.15,0,c.size[0],.4,2.4,new T.MeshBasicMaterial({visible:false}));proxy.castShadow=false}
}
function substrate(){
 const shape=roundedPath(B.width,B.depth,2), perf=[];
 for(const [x,z] of B.mounts)hole(shape,x-B.width/2,z-B.depth/2,1.58);
 for(let c=1;c<=B.cols;c++)for(let r=1;r<=B.rows;r++){
  const [x,z]=mm([c,r]);if(B.mounts.some(([u,v])=>Math.hypot(u-x-B.width/2,v-z-B.depth/2)<2.78))continue;
  const p=drilled.get(c+','+r);const [px,pz]=p?pinWorld(p):[x,z],wide=p&&!p.name.startsWith('COIL');perf.push([px,pz,wide]);hole(shape,px,pz,wide ? .65 : .49);
 }
 boardFace=material(0x235c50,.08,.54);boardEdge=material(0x7d7248,.18,.61);
 pcb=extrude(scene,shape,[boardFace,boardEdge],0,-B.thickness,0,B.thickness);
 padRoot=group();scene.add(padRoot);
 const ink=material(0xbfa268,.57,.45),ring=new T.RingGeometry(.48,.84,12),trans=new T.Object3D();
 for(const wide of [false,true]){const rows=perf.filter(p=>Boolean(p[2])===wide);if(!rows.length)continue;
 const padMesh=new T.InstancedMesh(wide?new T.RingGeometry(.65,.97,16):ring,ink,rows.length*2);let i=0;
 for(const [x,z] of rows){for(const s of [-1,1]){trans.position.set(x,s<0?.035:-B.thickness-.035,z);trans.rotation.x=s*Math.PI/2;trans.updateMatrix();padMesh.setMatrixAt(i++,trans.matrix)}}
 padRoot.add(padMesh)}
 for(const [x,z] of B.mounts){for(const s of [-1,1]){const r=mesh(padRoot,new T.RingGeometry(1.59,2.38,30),ink,x-B.width/2,s<0?.045:-B.thickness-.045,z-B.depth/2);r.rotation.x=s*Math.PI/2;r.castShadow=false}}
 const fx=20, print=tex(B.width*fx,B.depth*fx,(ct)=>{
   ct.scale(fx,fx);ct.lineWidth=.15;ct.strokeStyle='#c8e5ce';ct.fillStyle='#e3f0d9';ct.font='bold 1.65px monospace';ct.textAlign='left';ct.textBaseline='middle';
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
 function addSegment(a,b){const ka=a.join(','),kb=b.join(',');if(ka===kb)return;const key=ka<kb?ka+';'+kb:kb+';'+ka;if(!joints.has(key)){joints.set(key,1);segments.push([vec(a),vec(b)])}balls.set(ka,a);balls.set(kb,b)}
 for(const p of n.paths){
  const line=p.points.map(([i,j,k])=>[(i-(B.cols-1))*B.pitch/2,depth(k),(j-(B.rows-1))*B.pitch/2]);
  const first=line[0],last=line[line.length-1];line.unshift([first[0],-B.thickness-.08,first[2]]);line.push([last[0],-B.thickness-.08,last[2]]);
  if(p.offsets){const [a,b]=p.offsets;line.unshift([first[0]+a[0],-B.thickness-.08,first[2]+a[1]]);line.push([last[0]+b[0],-B.thickness-.08,last[2]+b[1]])}
  for(let i=1;i<line.length;i++)addSegment(line[i-1],line[i]);
 }
 const g=group();g.userData.net=name;wireRoot.add(g);wireMesh.set(name,g);wireMaterials.set(name,m);
 const tube=new T.InstancedMesh(new T.CylinderGeometry(1,1,1,8),m,segments.length),o=new T.Object3D(),r=(n.group==='power'||n.group==='return') ? .34 : .27;
 segments.forEach(([a,b],i)=>{const d=b.clone().sub(a);o.position.copy(a).lerp(b,.5);o.scale.set(r,d.length(),r);o.quaternion.setFromUnitVectors(V(0,1,0),d.normalize());o.updateMatrix();tube.setMatrixAt(i,o.matrix)});g.add(tube);
 const caps=new T.InstancedMesh(ballGeo,m,balls.size);iReset();
 function iReset(){let i=0;o.quaternion.identity();o.scale.setScalar(r);for(const a of balls.values()){o.position.set(...a);o.updateMatrix();caps.setMatrixAt(i++,o.matrix)}}g.add(caps);
 // Капля припоя у каждого смонтированного вывода, пустые места R7/R8 остаются площадками.
 if(n.ends.length){const ends=n.ends.filter(([ref])=>parts.get(ref).populated);const solder=new T.InstancedMesh(ballGeo,mats.lead,ends.length);
 ends.forEach((e,i)=>{const [x,z]=pinWorld(pins.get(e.join('/')));o.position.set(x,-B.thickness-.17,z);o.scale.set(.76,.44,.76);o.updateMatrix();solder.setMatrixAt(i,o.matrix)});g.add(solder)}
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
const form={theta:.34,phi:.72,target:V(0,3.8,0),zoom:1};
function direction(){return V(Math.sin(form.phi)*Math.sin(form.theta),Math.cos(form.phi),Math.sin(form.phi)*Math.cos(form.theta))}
function setCamera(){
 const n=direction();camera.position.copy(form.target).addScaledVector(n,180);camera.lookAt(form.target);camera.updateMatrixWorld();
 const right=V().setFromMatrixColumn(camera.matrixWorld,0),up=V().setFromMatrixColumn(camera.matrixWorld,1),t=Math.tan(camera.fov*Math.PI/360);
 const front=compact?Math.max(B.depth/2,68-B.depth/2):B.depth/2;
 let fit=0;for(const x of [-B.width/2-2,B.width/2+(compact?1:5)])for(const y of [-6.5,layoutId==='afe'?20.5:13])for(const z of [-B.depth/2,front]){
 const v=V(x,y-3.8,z);fit=Math.max(fit,v.dot(n)+Math.max(Math.abs(v.dot(right))/(t*camera.aspect),Math.abs(v.dot(up))/t)*1.025)}
 camera.position.copy(form.target).addScaledVector(n,fit/form.zoom);camera.lookAt(form.target);camera.updateMatrixWorld();
}
function render(){frame=0;if(!renderer)return;if(fly){const k=Math.min(1,(performance.now()-fly.t0)/270),s=k*k*(3-2*k);
 form.theta=fly.from[0]+(fly.to[0]-fly.from[0])*s;form.phi=fly.from[1]+(fly.to[1]-fly.from[1])*s;form.zoom=fly.from[2]+(fly.to[2]-fly.from[2])*s;
 form.target.lerpVectors(fly.startTarget,V(0,3.8,0),s);if(k>=1)fly=null}
 setCamera();renderer.render(scene,camera);projectTags();if(fly)invalidate()}
function invalidate(){if(!frame&&renderer)frame=requestAnimationFrame(render)}
function leaveCloseup(){
 if(state.closeup){state.closeup=null;for(const g of partMesh.values())g.visible=state.layers.parts}
}
function view(name,animate=true){leaveCloseup();state.view=name;const preset={iso:[.34,.72],top:[0,.0001],bottom:[Math.PI,Math.PI-.0001]}[name];
 let delta=preset[0]-form.theta;delta=Math.atan2(Math.sin(delta),Math.cos(delta));const to=[form.theta+delta,preset[1],1];
 if(animate&&renderer&&!matchMedia('(prefers-reduced-motion: reduce)').matches)fly={from:[form.theta,form.phi,form.zoom],to,t0:performance.now(),startTarget:form.target.clone()};
 else{fly=null;[form.theta,form.phi,form.zoom]=to;form.target.set(0,3.8,0)}
 document.querySelectorAll('[data-view]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.view===name)));
 $('viewname').textContent=({iso:'Общий вид',top:'Сторона компонентов',bottom:'Сторона пайки · зеркально'})[name];invalidate()}
function manual(){leaveCloseup();fly=null;state.view='free';document.querySelectorAll('[data-view]').forEach(e=>e.setAttribute('aria-pressed','false'));$('viewname').textContent='Свободный вид'}
function focusPart(c){
 manual();form.target.set(c.center[0]-B.width/2,c.size[2]*.48,c.center[1]-B.depth/2);
 form.theta=(c.kind==='electro'?1.09:.2)-(c.turn||0)*Math.PI/2;
 form.phi=['npn','electro','ceramic'].includes(c.kind)?1.03:.7;
 form.zoom=Math.min(compact?3.7:5,Math.max(1.25,(compact?38:53)/Math.max(...c.size)));
 if(c.kind==='npn'){
  // В тесном ряду соседний TO-92 перекрывает выводы и маркировку выбранного корпуса.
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
 function pick(e){const rect=canvas.getBoundingClientRect(),ray=new T.Raycaster();ray.setFromCamera(new T.Vector2((e.clientX-rect.left)/rect.width*2-1,1-(e.clientY-rect.top)/rect.height*2),camera);
 const targets=[...partMesh.values(),...wireMesh.values()].filter(o=>o.visible);if(!state.xray)targets.push(pcb);
 const hit=ray.intersectObjects(targets,true)[0];if(!hit||hit.object===pcb)return;let o=hit.object;while(o){if(o.userData.ref){choose('parts',o.userData.ref);return}if(o.userData.net){choose('nets',o.userData.net);return}o=o.parent}}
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
  note('В скобках указаны столбец и ряд со стороны компонентов.');
  for(const p of c.pins){const label=fmtPin(p)+' ('+p.hole.join(', ')+')';if(p.net)item(label,()=>choose('nets',p.net),p.net);else item(label+' · свободен')}
 }else if(f.type==='nets'){
  const n=data.nets[f.id];heading.textContent=f.id;wrap.append(mk('small','',data.groups[n.group][0]));note('Выводов по схеме — '+n.ends.length+'. Перемычек в модели — '+n.paths.length+'.');
  for(const [ref,id] of n.ends){const p=pins.get(ref+'/'+id);item(ref+' · '+fmtPin(p),()=>choose('parts',ref),ref)}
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
function tag(text,at){const element=mk('span','model-tag',text);stage.append(element);tags.push({element,at})}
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
  const p=pins.get(end.join('/'));markPin(p);if(data.nets[f.id].ends.length<=5){const [x,z]=pinWorld(p);tag(end[0]+' · '+p.id,V(x,-B.thickness-.85,z))}
 }}
 for(const ref of refs){const c=parts.get(ref);if(state.layers.parts){outline(c);tag(ref,V(c.center[0]-B.width/2,c.size[2]+.55,c.center[1]-B.depth/2))}for(const p of c.pins)if(p.net)selected.add(p.net)}
 for(const [ref,g] of partMesh)g.visible=state.layers.parts&&(!state.closeup||state.closeup===ref);
 for(const [name,g] of wireMesh){
  const m=wireMaterials.get(name),dim=selected.size>0&&!selected.has(name);g.visible=state.layers[data.nets[name].group];
  if(m.transparent!==dim){m.transparent=dim;m.needsUpdate=true}m.color.set(dim?'#53716a':colorNet(name));m.opacity=dim ? .10 : 1;m.depthWrite=!dim;if(g.children[2])g.children[2].visible=!dim;m.emissive.setHex(0);
  if(selected.has(name)){m.emissive.set(colorNet(name));m.emissiveIntensity=.43}
 }
 for(const m of [boardFace,boardEdge]){if(m.transparent!==state.xray){m.transparent=state.xray;m.needsUpdate=true}m.opacity=state.xray ? .19 : 1;m.depthWrite=!state.xray}
 pcb.castShadow=!state.xray;padRoot.visible=!state.xray;silk.visible=state.layers.labels;invalidate();
}
function initUI(){
 const select=$('layout');for(const [id,m] of Object.entries(models.variants)){const op=new Option(m.title+(id==='afe'?' · своя сверловка':''),id);select.add(op)}select.value=layoutId;
 document.body.dataset.layout=layoutId;

 $('size-caption').textContent=B.width+' × '+B.depth+' мм';
 $('size-aside').textContent=B.cols+' × '+B.rows+' ОТВ.';
 $('sma-note').hidden=!compact;
 if(compact)$('sma-note').textContent=layoutId==='direct'?'SMA выступает примерно на 7 мм.':'Под SMA добавлены 4 ряда. Пайка та же.';
 $('hardware-type').textContent=compact?'Плата F3 · GPIO4 / 2 / 12':direct?'Архив F2 · GPIO4 / 2 / 12':'Архив · GPIO25 / 26 / 27';
 $('assembly').hidden=!compact;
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
})();
