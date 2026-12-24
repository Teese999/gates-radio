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
 inscription(g,5.6,top+3.24,0,13,7.7,['ESPRESSIF','ESP32-WROOM','Wi-Fi  /  BT'],'#26383b');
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
 if(c.mounts){
  const mask=roundedPath(w,d,.45);
  for(const [x,z,r] of c.mounts){
   hole(mask,x,z,r);
   const rim=new T.Shape();rim.absarc(0,0,r+.39,0,2*Math.PI,false);hole(rim,0,0,r);
   for(const y of [4.1,5.45])extrude(g,rim,mats.gold,x,y,z,.05);
  }
  extrude(g,mask,material(0x184477),0,4.15,0,1.3);
 }else plate(g,0,4.15,0,w,d,1.3,material(0x315e50),.45);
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
   ctx.fillStyle=c.sleeve||'#213944';ctx.fillRect(0,0,W,H);
   ctx.fillStyle='#e2e8de';ctx.fillRect(W/2-70,0,140,H);
   ctx.fillStyle='#253a42';
   for(const y of [76,216,356])ctx.fillRect(W/2-37,y-7,74,14);
   ctx.fillStyle='#f3eee1';ctx.textAlign='center';ctx.textBaseline='middle';
   ctx.font='bold 54px monospace';
   const [capacity,voltage]=c.value.split(' / ');
   for(const u of [W/2-225,W/2+225]){
    ctx.fillText(capacity,u,173);ctx.fillText(voltage,u,247);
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
