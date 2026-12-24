// Проверка реального WebGL в отдельном временном профиле Chromium через DevTools pipe.
import {spawn} from 'node:child_process';
import {mkdtemp, mkdir, writeFile, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const url=pathToFileURL(fileURLToPath(new URL('../hardware/board/index.html',import.meta.url))).href;
const out=process.argv[2]&&resolve(process.argv[2]);
if(out)await mkdir(out,{recursive:true});
const profile=await mkdtemp(join(tmpdir(),'gate5v-chrome-'));
const chrome=process.env.BROWSER_PATH||(process.platform==='darwin'?'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome':'chromium');
const child=spawn(chrome,['--remote-debugging-pipe','--headless=new','--use-angle=swiftshader','--enable-unsafe-swiftshader',
 '--disable-background-networking','--disable-extensions','--disable-sync','--no-default-browser-check','--no-first-run','--user-data-dir='+profile,'about:blank'],{stdio:['ignore','ignore','pipe','pipe','pipe']});
const pending=new Map(),errors=[],loads=[];
let id=0,raw=Buffer.alloc(0),session,logs='';
child.stderr.on('data',chunk=>{logs=(logs+chunk).slice(-1800)});
child.stdio[4].on('data',chunk=>{
 raw=Buffer.concat([raw,chunk]);let idx;
 while((idx=raw.indexOf(0))>=0){
  const msg=JSON.parse(raw.subarray(0,idx).toString());raw=raw.subarray(idx+1);
  if(pending.has(msg.id)){const {ok,fail,t}=pending.get(msg.id);pending.delete(msg.id);clearTimeout(t);if(msg.error)fail(Error(JSON.stringify(msg.error)));else ok(msg.result)}
  if(msg.method==='Runtime.exceptionThrown')errors.push(msg.params.exceptionDetails.exception?.description||msg.params.exceptionDetails.text);
  if(msg.method==='Network.requestWillBeSent'&&msg.sessionId===session)loads.push(msg.params.request.url);
 }
});
function broken(e){for(const {fail,t} of pending.values()){clearTimeout(t);fail(e)}pending.clear()}
child.on('error',broken);child.on('exit',code=>broken(Error('Chrome exit '+code+' '+logs)));
function send(method,params={},sessionId){
 return new Promise((ok,fail)=>{const seq=++id,t=setTimeout(()=>{pending.delete(seq);fail(Error('Timeout '+method+' '+logs))},60000);
 pending.set(seq,{ok,fail,t});child.stdio[3].write(JSON.stringify({id:seq,method,params,sessionId})+'\0')});
}
const cmd=(name,p={})=>send(name,p,session);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function js(expression){const r=await cmd('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value}
async function until(expr){for(let i=0;i<80;i++){if(await js(expr))return;if(errors.length)throw Error(errors.join('\n'));await sleep(125)}throw Error('Не выполнено условие '+expr)}
async function click(selector){await js('document.querySelector('+JSON.stringify(selector)+').click()')}
async function metrics(width,height){await cmd('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false})}
async function settle(){await js('new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true))))')}
async function shot(name,clip,captureBeyondViewport=true){
 // Положение подписей пересчитывается в кадре и при прогоне без сохранения снимков.
 await settle();
 if(!out)return;
 const p={format:'png',fromSurface:true,captureBeyondViewport};
 if(clip)p.clip={...clip,scale:1};
 const r=await cmd('Page.captureScreenshot',p);
 await writeFile(join(out,name+'.png'),Buffer.from(r.data,'base64'));
}
async function rect(sel){return js('(()=>{const {x,y,width,height}=document.querySelector('+JSON.stringify(sel)+').getBoundingClientRect();return {x,y,width,height}})()')}
async function mouse(type,x,y,extra={}){await cmd('Input.dispatchMouseEvent',{type,x,y,...extra})}
try{
 const {targetId}=await send('Target.createTarget',{url:'about:blank'});
 session=(await send('Target.attachToTarget',{targetId,flatten:true})).sessionId;
 await Promise.all(['Page.enable','Runtime.enable','Network.enable'].map(m=>cmd(m)));
 await metrics(1360,850);await cmd('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
 if(!process.argv.includes('--breadboard-only')&&!process.argv.includes('--assembly-only')&&!process.argv.includes('--breadboard-3d-only'))await checkPerfboard();
 if(!process.argv.includes('--perfboard-only')){
 const only3d=process.argv.includes('--breadboard-3d-only');
 if(!process.argv.includes('--assembly-only')){
  if(!only3d)await checkBreadboard();
  await checkBreadboard3d();
 }
 if(!process.argv.includes('--breadboard-only')&&!only3d){
 const assemblyUrl=new URL('assembly.html',url).href;
 await metrics(1120,830);await cmd('Page.navigate',{url:assemblyUrl});
 await until("document.getElementById('done')?.textContent.includes('из 27')");
 assert.deepEqual(errors,[]);
 assert.equal(await js("document.querySelectorAll('section.sheet').length"),10);
 assert.equal(await js("document.querySelectorAll('#page02 .tables tr').length>0"),true);
 for (const [mark,pin] of [['D4','B5'],['D2','B4'],['D12','A4']]) {
   assert.equal(await js(`[...document.querySelectorAll('#page02 tr')].some(row=>row.cells[1]?.textContent==='${mark}'&&row.cells[2].textContent.startsWith('${pin} '))`),true);
 }
 assert.equal(await js("[...document.querySelectorAll('#page02 tr')].some(row=>row.innerText.includes('GND 17·14')&&row.innerText.includes('VCC 17·15'))"),true);
 assert.doesNotMatch(await js("document.querySelector('main').textContent"),/47 кОм|GPIO2[567]|R[456]\b/);
 for (const selector of ['#page01 .comp b','#page02 tr td:first-child','#page01 svg text']) {
   const caps=await js(`Array.from(document.querySelectorAll('${selector}'),el=>el.textContent).filter(s=>/^C[0-9]+$/.test(s)).sort()`);
   assert.deepEqual(caps,['C1','C3']);
 }
 assert.equal(await js("document.querySelectorAll('.route').length"),34);
 assert.equal(await js("document.querySelectorAll('.pick').length"),34);
 for(const id of [1,2,3,4,5,6,7,8,9,10]){
   const rectPage=await rect('#page'+String(id).padStart(2,'0'));
   await shot('assembly-'+id,rectPage);
 }
 assert.deepEqual(await js("Array.from(document.querySelectorAll('section.sheet')).filter(s=>s.querySelector('footer').getBoundingClientRect().top < Math.max(...[...s.children].filter(e=>e.tagName!=='FOOTER').map(e=>e.getBoundingClientRect().bottom))).map(s=>[s.id,...[...s.children].map(c=>Math.round(c.getBoundingClientRect().bottom-s.querySelector('footer').getBoundingClientRect().top))])"),[]);
 await click('.pick[data-wire="3"] button');assert.equal(await js("document.querySelector('.route.selected').dataset.wire"),'3');
 await click('.pick[data-wire="3"] input');assert.match(await js("document.querySelector('#done').textContent"),/1 из 27/);
 await cmd('Page.reload',{ignoreCache:true});await until("document.getElementById('done')?.textContent.includes('1 из 27')");
 await click('.pick[data-wire="3"] input');assert.equal(await js("document.querySelectorAll('.pick input:checked').length"),0);
 if(process.argv.includes('--pdf')){
   const pdf=await cmd('Page.printToPDF',{printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false,landscape:true,marginTop:0,marginRight:0,marginBottom:0,marginLeft:0});
   await writeFile(fileURLToPath(new URL('assembly.pdf',url)),Buffer.from(pdf.data,'base64'));
 }
 assert.deepEqual(errors,[]);assert.ok(loads.every(u=>u===assemblyUrl||u.startsWith('data:')));
 console.log('OK · монтажный лист, 10 страниц, 27 основных и 7 резервных перемычек, подсветка и отметки пайки.');
 loads.length=0;
 if(!process.argv.includes('--assembly-only')){
 await metrics(1360,850);
 await cmd('Page.navigate',{url:url+'?layout=direct'});await until('document.body?.dataset.ready==="3d"');await settle();
 assert.equal(await js("document.querySelectorAll('#choices [data-item]').length"),12);assert.equal(await js('document.body.dataset.layout'),'direct');await shot('desktop');
 const stage=await rect('#stage');await js("document.querySelector('.caption').hidden=true");await shot('preview',{x:Math.round(stage.x+stage.width*.1),y:Math.round(stage.y+stage.height*.17),width:Math.round(stage.width*.77),height:Math.round(stage.height*.82)});await js("document.querySelector('.caption').hidden=false");
 await click('[data-view=top]');await settle();await shot('top');
 // Щелчок по объёмной детали. Точки в левой верхней области платы попадают на DevKit.
 let hit=false;for(const [u,v] of [[.35,.35],[.32,.42],[.4,.4],[.44,.38]]){
  const x=stage.x+stage.width*u,y=stage.y+stage.height*v;await mouse('mousePressed',x,y,{button:'left',clickCount:1});await mouse('mouseReleased',x,y,{button:'left',clickCount:1});
  if(await js('document.body.dataset.focus==="parts/U1"')){hit=true;break}
 }
 assert.ok(hit,'Попадание мышью в U1');assert.equal(await js("document.querySelectorAll('#selection .pin-list li').length"),30);
 for(const [a,net] of [['A1 · VIN','+5V'],['B1 · 3V3','+3V3'],['A2 · GND','GND'],['B2 · GND','GND'],['B5 · D4 / IO4','UP_EN'],['B4 · D2 / IO2','DOWN_EN'],['A4 · D12 / IO12','LIGHT_EN']]){assert.ok(await js(`Array.from(document.querySelectorAll('#selection li')).some(el=>el.textContent.startsWith(${JSON.stringify(a+' (')})&&el.querySelector('button')?.textContent===${JSON.stringify(net)})`))}
 await shot('devkit30');await click('#reset');await click('[data-view=bottom]');await settle();await shot('bottom');
 await mouse('mouseMoved',stage.x+stage.width/2,stage.y+stage.height/2);await settle();
 assert.equal(await js("document.querySelector('#hover:not([hidden]) b')?.textContent"),'12, 12');
 await mouse('mouseMoved',0,0);
 await click('[data-tab=nets]');assert.equal(await js("document.querySelectorAll('#choices [data-item]').length"),18);
 await click('[data-item=LIGHT]');assert.equal(await js("document.querySelectorAll('.model-tag').length"),2);assert.match(await js("document.querySelector('#selection').innerText"),/Q3/);
 assert.equal(await js("document.querySelector('[data-view=bottom]').getAttribute('aria-pressed')"),'true');await shot('light');
 await click('#layers');await click('[data-layer=drive]');assert.equal(await js("document.querySelector('[data-layer=drive]').checked"),false);await click('#layers');
 await click('#xray');await shot('xray');assert.equal(await js("document.querySelector('#xray').checked"),true);
 await click('[data-tab=parts]');
 assert.equal(await js("document.querySelectorAll('[data-item=R7],[data-item=J3],[data-item=Q4],[data-item=Q5]').length"),0);
 await click('[data-tab=steps]');await click('[data-item="2"]');assert.match(await js("document.querySelector('#selection').innerText"),/только прошивка/);
 await click('#reset');await click('#plus');await click('#minus');await click('#theme');assert.equal(await js('document.documentElement.dataset.theme'),'light');
 const x=stage.x+stage.width*.55,y=stage.y+stage.height*.58;
 await mouse('mousePressed',x,y,{button:'left',buttons:1,clickCount:1});await mouse('mouseMoved',x+55,y+20,{buttons:1});await mouse('mouseReleased',x+55,y+20,{button:'left',clickCount:1});
 assert.match(await js("document.querySelector('#viewname').textContent"),/Свободный/);
 await mouse('mouseWheel',x,y,{deltaX:0,deltaY:-80});await click('#reset');await metrics(390,844);await settle();
 assert.ok(await js('document.documentElement.scrollWidth <= innerWidth'));await shot('mobile');
 for(const [w,h] of [[375,812],[768,900],[1440,900]]){
  await metrics(w,h);await settle();assert.ok(await js('document.documentElement.scrollWidth <= innerWidth'));await shot('screen-'+w);
 }
 assert.deepEqual(errors,[]);assert.ok(loads.every(u=>u===url+'?layout=direct'||u.startsWith('data:')),'Внешний ресурс '+loads.join(', '));
 await metrics(1360,850);await click('[data-view=bottom]');
 const layouts=await js("Array.from(document.querySelector('#layout').options,o=>o.value)");assert.equal(layouts.length,8);
 for(const id of ['omron','afe','original','hongfa','f2','inset','direct']){
  await js(`(()=>{const s=document.querySelector('#layout');s.value=${JSON.stringify(id)};s.dispatchEvent(new Event('change'));return true})()`);
  await until(`document.body?.dataset.ready==='3d' && document.body.dataset.layout===${JSON.stringify(id)} && location.search.includes('layout=${id}')`);await settle();
  assert.equal(await js("document.querySelector('[data-view=bottom]').getAttribute('aria-pressed')"),'true');
  assert.match(await js("document.querySelector('#wire-note').textContent"),['direct','inset','f2'].includes(id)?/Перемычки · 27/:/56/);assert.equal(await js("document.querySelector('#fit-note').hidden"),id!=='afe');
  await click('[data-tab=parts]');
  const size=({direct:'60 × 60', inset:'60 × 70'})[id]||'100 × 70';
  assert.equal(await js("document.querySelector('#size-caption').textContent"),size+' мм');
  assert.equal(await js("document.querySelector('#assembly').hidden"),!['direct','inset'].includes(id));
  if(id==='inset'||id==='f2'){
   await click('[data-view=top]');await settle();await shot('top-'+id);
   await click('[data-view=bottom]');continue;
  }
  if(id==='direct'){
   assert.equal(await js("document.querySelector('[data-item=K1]')"),null);
   assert.deepEqual(await js("Array.from(document.querySelectorAll('#choices [data-item^=C]'),b=>b.dataset.item).sort()"),['C1','C3']);
   for(const [ref,value,rail] of [['C1','100 µF / 10 V','+5V'],['C3','100 nF','+3V3']]){
    await click('[data-item='+ref+']');
    assert.equal(await js("document.querySelector('#selection small').textContent"),value);
    await click('.part-closeup');await settle();await shot('capacitor-'+ref);
    assert.deepEqual(await js("Array.from(document.querySelectorAll('#selection li button'),b=>b.textContent)"),[rail,'GND']);
   }
   for(const [i,nets] of [['UP','B_UP'],['DOWN','B_DOWN'],['LIGHT','B_LIGHT']].entries()){
    await click('[data-item=Q'+(i+1)+']');
    assert.equal(await js("document.querySelector('#selection small').textContent"),'BC337-40');
    assert.deepEqual(await js("Array.from(document.querySelectorAll('#selection li button'),b=>b.textContent)"),[...nets,'GND']);
    if(!i){await click('.part-closeup');await settle();await shot('bc337-closeup')}
   }
   await click('[data-item=Q1]');await click('#selection li:nth-child(2) button');
   assert.deepEqual(await js("Array.from(document.querySelectorAll('#selection li button'),b=>b.textContent).sort()"),['Q1','R1']);
   await click('#reset');await click('[data-view=bottom]');await shot('direct-wires');
   await click('#reserve');await until("document.body?.dataset.ready==='3d' && location.search.includes('reserve=1')");
   assert.equal(await js("document.querySelectorAll('#choices [data-item]').length"),15);
   assert.match(await js("document.querySelector('#wire-note').textContent"),/27.*7/);
   await click('[data-item=R7]');assert.match(await js("document.querySelector('#selection').innerText"),/НЕ УСТАНАВЛИВАТЬ/);
   await click('#reserve');await until("document.body?.dataset.ready==='3d' && !location.search.includes('reserve=1')");
   assert.equal(await js("document.querySelectorAll('#choices [data-item]').length"),12);
   continue;
  }
  await click('[data-item=K1]');assert.match(await js("document.querySelector('#selection').innerText"),id==='hongfa'?/HFD3\/5/:id==='afe'?/BPM2-SS-205L/:/G5V-2-H1/);
  for(const [ref,part,marks,nets] of [
   ['Q1','BC337','CBE',['COIL_UP','B_UP','GND']],['Q2','BC337','CBE',['COIL_DOWN','B_DOWN','GND']],['Q3','AO3400A','GSD',['G_LIGHT','GND','LIGHT']]]){
   await click('[data-item='+ref+']');assert.equal(await js("document.querySelector('#selection small').textContent"),part);
   assert.deepEqual(await js("Array.from(document.querySelectorAll('#selection li'),li=>[li.querySelector('span').textContent.split(' (')[0],li.querySelector('button').textContent])"),nets.map((n,j)=>[(j+1)+' · '+marks[j],n]));
   if(ref==='Q1'&&id==='hongfa'){await click('.part-closeup');await settle();assert.match(await js("document.querySelector('#viewname').textContent"),/Q1/);await shot('hongfa-closeup')}
  }
  await click('[data-item=Q2]');await click('#selection li:nth-child(2) button');
  assert.equal(await js('document.body.dataset.focus'),'nets/B_DOWN');
  assert.deepEqual(await js("Array.from(document.querySelectorAll('#selection li button'),b=>b.textContent).sort()"),['Q2','R2','R5']);
  await click('[data-tab=nets]');await click('[data-item=ALLOW_UP]');await click('details summary');assert.ok(await js("document.querySelector('details').innerText.includes('→')"));
  await click('#reset');await click('[data-view=top]');await shot(id+'-top');await click('[data-view=bottom]');await shot(id+'-wires');
 }
 assert.deepEqual(errors,[]);assert.ok(loads.every(u=>u.split('?')[0]===url||u.startsWith('data:')),'Внешний ресурс '+loads.join(', '));
 await cmd('Page.addScriptToEvaluateOnNewDocument',{source:"const orig=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){return type.includes('webgl')?null:orig.call(this,type,...args)}"});
 await cmd('Page.reload',{ignoreCache:true});await until('document.body?.dataset.ready==="fallback"');await click('[data-item=J2]');assert.match(await js("document.querySelector('#selection').innerText"),/LIGHT/);
 assert.deepEqual(errors,[]);
 await click('header a');await until("document.querySelector('.view3d img')?.naturalWidth>0");await shot('entry');
 assert.equal(await js("document.querySelector('img[src*=direct-drivers]').naturalWidth"),1080);
 assert.ok(await js("document.querySelector('img[src*=direct-drivers]').src.endsWith('perf80-direct-drivers.svg')"));
 assert.ok(await js("document.querySelector('footer a[download]').href.endsWith('perf80.bin')"));
 for(let direction=0;direction<4;direction++)for(let lamp=0;lamp<2;lamp++){
  await click('[name=command][value="'+direction+'"]');
  if(await js("document.querySelector('#light').checked")!==!!lamp)await click('#light');
  assert.deepEqual(await js("['up','down','lamp'].map(id=>document.getElementById(id).classList.contains('active'))"),[!!(direction&1),!!(direction&2),!!lamp]);
 }
 await click('.view3d');await until('document.body?.dataset.ready==="fallback"');assert.equal(await js('location.href'),url);
 await metrics(1080,998);await cmd('Page.navigate',{url:new URL('comparison.svg',url).href});
 await until("document.documentElement.localName==='svg' && document.querySelectorAll('polyline').length===2*27+4*56");
 await shot('comparison');assert.deepEqual(errors,[]);
 await metrics(1060,394);await cmd('Page.navigate',{url:new URL('esp32-30pin.svg',url).href});
 await until("document.documentElement.localName==='svg' && document.querySelectorAll('text.pin').length===30");await shot('pinout');
 await cmd('Page.navigate',{url:new URL('esp32-perf80.svg',url).href});
 await until("document.documentElement.localName==='svg' && document.querySelectorAll('text.pin').length===30 && document.querySelector('title').textContent.includes('P80')");await shot('p80-pinout');
 await metrics(800,312);await cmd('Page.navigate',{url:new URL('../relay-drivers.svg',url).href});
 await until("document.documentElement.localName==='svg' && document.querySelectorAll('use').length===2");await shot('relay-drivers');
 await metrics(1080,574);await cmd('Page.navigate',{url:new URL('../direct-drivers.svg',url).href});
 await until("document.documentElement.localName==='svg' && document.querySelectorAll('use').length===3");await shot('direct-drivers');
 console.log('OK · сводный чертёж, переход со схемы, локальный WebGL, выбор мышью, 12 позиций, 18 цепей, 8 раскладок, длины проводов, обе стороны, слои, сборка, мобильный экран и режим без WebGL.');
 }
 }
 }
}finally{
 const exit=new Promise(r=>{if(child.exitCode!==null||child.signalCode!==null)r();else child.once('close',r)});
 if(child.pid&&child.exitCode===null&&child.signalCode===null){try{await send('Browser.close')}catch{child.kill()}}
 await Promise.race([exit,sleep(800)]);if(child.pid&&child.exitCode===null&&child.signalCode===null){child.kill();await exit}
 await rm(profile,{recursive:true,force:true,maxRetries:3});
}

async function checkHoleHover(){
 // Центры на контрольных видах площадки 1020 × 632. Проверяем настоящие
 // события мыши в отверстии, в том числе в пустом центре кольца.
 const box=await rect('#stage canvas');
 async function hover(x,y,label,description){
  await mouse('mouseMoved',box.x+x,box.y+y);await settle();
  const tip=await js("document.querySelector('#hover:not([hidden]) b')?.textContent");
  assert.equal(tip,label,'Адрес у курсора '+x+', '+y);
  if(description)assert.match(await js("document.querySelector('#hover span').textContent"),description);
  assert.equal(await js("document.querySelector('#cell-marker').hidden"),!label);
  if(!label)return;
  const m=await rect('#cell-marker'),t=await rect('#hover');
  assert.ok(Math.hypot(m.x+m.width/2-box.x-x,m.y+m.height/2-box.y-y)<m.width*.7);
  assert.ok(t.x>=box.x&&t.y>=box.y&&t.x+t.width<=box.x+box.width&&t.y+t.height<=box.y+box.height);
 }
 await hover(634,316,'T14');
 await hover(652,316,'U14');
 await hover(670,549,'V27');
 await hover(481,213,'',/U1 · ESP32/);
 await hover(286,49,undefined);
 await click('[data-view=bottom]');await settle();
 await hover(389,316,'T14');
 await hover(459,369,'P17',/Над ячейкой · GND/);
 await click('#xray');await settle();
 await hover(668,299,'D13',/U1 · GND/);
 await click('#xray');await settle();
 await hover(668,299,'D13',/U1 · GND/);
 await hover(668,124,'D3',/без перемычки/);
 await hover(546,438,'K21',/Шина GND/);
 await hover(476,403,'O19',/Q3 · E · GND/);
 await shot('perf-hover',box);
 const x=box.x+476,y=box.y+403;
 await mouse('mousePressed',x,y,{button:'left',buttons:1,clickCount:1});
 await mouse('mouseMoved',x+55,y+34,{buttons:1});
 assert.equal(await js("document.querySelector('#hover').hidden"),true);
 await mouse('mouseReleased',x+55,y+34,{button:'left',clickCount:1});
 await mouse('mouseWheel',x,y,{deltaX:0,deltaY:-90});await settle();
 const anchor=await js("(()=>{const t=[...document.querySelectorAll('.model-tag')].find(t=>t.textContent==='O19');return [parseFloat(t.style.left),parseFloat(t.style.top)]})()");
 await hover(...anchor,'O19',/Q3 · E · GND/);
 await shot('perf-hover-angled',box);
 await mouse('mouseMoved',0,0);await settle();
 assert.ok(await js("document.querySelector('#hover').hidden&&document.querySelector('#cell-marker').hidden"));
 await click('#reset');await settle();
}

async function checkPerfboard(){
 const page=new URL('perfboard.html',url).href;
 await cmd('Page.navigate',{url});await until("document.body?.dataset.ready==='3d'");await settle();
 assert.equal(await js("document.body.dataset.layout"),'perf80');
 assert.equal(await js("document.querySelector('#size-caption').innerText"),'60 × 80 мм');
 assert.ok(await js("document.querySelector('#reserve-option').hidden"));
 assert.match(await js("document.querySelector('#hardware-type').innerText"),/P80.*GPIO2 \/ 4 \/ 12/);
 await shot('perf-iso');
 await js("document.querySelectorAll('.caption,.badge').forEach(e=>e.hidden=true)");
 await shot('perf-preview',await rect('#stage'));
 await click('[data-view=top]');await shot('perf-top',await rect('#stage'));
 for(const [id,pattern] of [['C1',/1000 µF.*25 V/s],['C3',/S15.*Q15/s],['U2',/GND.*Q17.*VCC.*R17/s],
                            ['Q1',/G19.*H19.*I19/s],['Q2',/J19.*K19.*L19/s],['Q3',/M19.*N19.*O19/s],
                            ['J5',/D26.*F26.*H26.*J26.*L26/s]]){
  await click('[data-item='+id+']');assert.match(await js("document.querySelector('#selection').innerText"),pattern);
  await click('.part-closeup');await shot('perf-'+id);await click('#reset');
 }
 await click('[data-view=bottom]');await shot('perf-bottom',await rect('#stage'));
 await click('[data-tab=nets]');
 for(const [net,from,to] of [['RF_CSN','J3','R18'],['RF_MOSI','I3','R19'],['RF_GDO2','H3','R20'],
                            ['UP_EN','H15','F13'],['DOWN_EN','K15','G13'],['LIGHT_EN','N15','F3']]){
  await click('[data-item='+net+']');
  assert.deepEqual(await js("Array.from(document.querySelectorAll('.model-tag'),el=>el.textContent)"),[from,to]);
  if(net==='RF_CSN')await shot('perf-csn');
 }
 await click('#show-ground');await settle();
 assert.equal(await js('document.body.dataset.focus'),'nets/GND');
 assert.match(await js("document.querySelector('#selection').innerText"),/D13 → D21 → O21.*20 площадок/s);
 assert.deepEqual(await js("Array.from(document.querySelectorAll('.model-tag'),el=>el.textContent).filter(t=>t==='D3'||t==='D13')"),['D13']);
 await shot('perf-ground',await rect('#stage'));
 await click('[data-view=top]');await settle();
 await checkHoleHover();
 await metrics(390,844);await settle();
 assert.ok(await js("document.documentElement.scrollWidth <= innerWidth"));
 await metrics(1360,850);await settle();
 await click('#assembly');await until("document.querySelector('#done')?.innerText==='0 из 27'");
 assert.equal(await js("document.querySelectorAll('.sheet').length"),8);
 assert.ok(await js("Array.from(document.querySelectorAll('.sheet header small')).every(e=>e.innerText.toLowerCase().includes('ряд 19'))"));
 assert.equal(await js("document.querySelectorAll('#page03 .bus').length"),1);
 assert.equal(await js("document.querySelectorAll('#page03 g[data-key=\"5\"] circle').length"),40);
 assert.match(await js("document.querySelector('#page03 aside').innerText"),/48,26 мм.*D13 → D21 → O21 · 20 площадок.*20,32 мм.*27,94 мм/s);
 await click('#page03 .row button');assert.equal(await js("document.querySelectorAll('#page03 .active .bus').length"),1);
 await click('#page03 .row button');
 assert.equal(await js("document.querySelectorAll('#page03 .active').length"),0);
 assert.match(await js("document.querySelector('#page05 aside').innerText"),/J3 → J4 → T4 → T18 → R18.*I3 → I2 → U2 → U19 → R19.*H3 → H1 → V1 → V20 → R20/s);
 assert.match(await js("document.querySelector('#page06 aside').innerText"),/H15 → F13.*K15 → G13/);
 for(let i=1;i<=8;i++)await shot('perf-page'+i,await rect('#page0'+i));
 assert.deepEqual(await js("Array.from(document.querySelectorAll('article')).filter(e=>[...e.children].some(el=>el.getBoundingClientRect().bottom>e.nextElementSibling.getBoundingClientRect().top+1)).map(e=>e.parentNode.id)"),[]);
 await click('.row button');assert.equal(await js("document.querySelectorAll('.active.trace,.active .trace').length"),1);
 await click('.row button');await click('.row input');assert.equal(await js("document.querySelector('#done').textContent"),'1 из 27');await click('.row input');
 // Имитируем старые листы до шины GND с раздельными клеммами и с J5.
 const moved=[13,15,18,19,20],rail=[5,6,7,8,9,10,...moved];
 const oldKey=await js("key.replace('U1.A8,10,3','U1.B11,13,13').replace('U1.A7,9,3','U1.B14,16,13').replace('U1.A6,8,3','U1.B15,17,13').replace('R1.1,8,15,U1.B4,6,13','R1.1,8,15,U1.B5,7,13').replace('R2.1,11,15,U1.B5,7,13','R2.1,11,15,U1.B4,6,13')");
 for(const [row,changed] of [[20,[1,...rail,22,23,24,25,26,27]],[19,[1,...rail]],[0,rail]]){
  await js(`(()=>{
   const from=${JSON.stringify(oldKey)}.split('|');
   from.splice(4,6,'C1.2,5,19,Q1.3,9,19','Q1.3,9,19,Q2.3,12,19','Q2.3,12,19,Q3.3,15,19',
    'C1.2,5,19,J5.2,6,26','C1.2,5,19,U1.B2,4,13','U1.B2,4,13,U1.A2,4,3');
   const old=!${row}?from.join('|'):from.join('|').replace('J5.1,4,26','J1.1,3,26').replace('J5.2,6,26','J1.2,5,26')
    .replace('J5.3','J2.1').replace('J5.4','J2.2').replace('J5.5','J2.3')
    .replace(/(Q[123]\\.[123],\\d+,)19/g,(_,prefix)=>prefix+'${row}');
   localStorage.removeItem(key);localStorage.setItem(old,'1'.repeat(27));
  })()`);
  await cmd('Page.reload');await until(`document.getElementById('done')?.innerText==='${27-changed.length} из 27'`);
  assert.deepEqual(await js("Array.from(document.querySelectorAll('.row input:not(:checked)'),e=>Number(e.previousElementSibling.dataset.key))"),changed);
 }
 // От предыдущего листа переносим только совпадающие пары отверстий.
 for(const [prior,changed] of [[oldKey.replace('U1.B2,4,13,BUS.O21','U1.A2,4,3,BUS.O21'),[5,...moved]],[oldKey,moved]]){
  await js(`localStorage.removeItem(key);localStorage.setItem(${JSON.stringify(prior)},'1'.repeat(27))`);
  await cmd('Page.reload');await until(`document.getElementById('done')?.innerText==='${27-changed.length} из 27'`);
  assert.deepEqual(await js("Array.from(document.querySelectorAll('.row input:not(:checked)'),e=>Number(e.previousElementSibling.dataset.key))"),changed);
 }
 await js("document.querySelectorAll('.row input:checked').forEach(e=>e.click())");
 await metrics(390,844);await shot('perf-mobile');
 assert.ok(await js("document.documentElement.scrollWidth <= innerWidth"));
 await metrics(1360,850);
 if(process.argv.includes('--pdf')){
  const pdf=await cmd('Page.printToPDF',{printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false,landscape:true,marginTop:0,marginRight:0,marginBottom:0,marginLeft:0});
  await writeFile(fileURLToPath(new URL('perfboard.pdf',url)),Buffer.from(pdf.data,'base64'));
 }
 assert.deepEqual(errors,[]);assert.ok(loads.every(u=>u===page||u===url||u.startsWith('data:')));
 loads.length=0;
 await cmd('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
 console.log('OK · плата 60 × 80, 3D, верх и низ, монтаж на 8 листах, выбор перемычки, проверка на телефоне.');
}

async function checkBreadboard(){
 const demo=new URL('breadboard.html',url).href;
 await cmd('Page.navigate',{url:demo});
 await until("document.querySelector('section.active')?.id==='step1'");
 for(const [w,h] of [[1440,1000],[768,950],[375,812]]){
  await metrics(w,h);
  for(let i=1;i<=4;i++){
   await click('[data-page="'+i+'"]');await settle();
   assert.equal(await js("document.querySelector('section.active').id"),'step'+i);
   assert.ok(await js("document.documentElement.scrollWidth<=innerWidth"));
   if(i===1){
    const box=await rect('#step1 svg');
    const hover=async sel=>{
     const r=await rect('#step1 '+sel);
     await mouse('mouseMoved',r.x+r.width/2,r.y+r.height/2);
     return js("document.querySelector('.tip:not([hidden])')?.innerText");
    };
    assert.equal(await js("document.querySelectorAll('.combined .route').length"),16);
    assert.equal(await js("getComputedStyle(document.querySelector('.all')).display"),'inline');
    await mouse('mouseMoved',box.x+box.width*(76+24*22)/1560,box.y+box.height*(88+10*22)/790);
    assert.match(await js("document.querySelector('#step1 .spring text').textContent"),/В·b25.*a–e/);
    assert.match(await js("document.querySelector('.tip:not([hidden])').innerText"),/ESP32[\s\S]*U1\.A4 · D12 · В·b25/);
    assert.match(await hover('[data-part="R3"] > g rect'),/R3 · Резистор 330 Ом[\s\S]*В·e25.*В·f25/);
    assert.match(await hover('[data-part="Q3"] > path'),/Q3 · Транзистор BC337-40/);
    if(w===1440){
     await shot('transistor',null,false);
     assert.ok(await js("document.querySelector('.tip').getBoundingClientRect().width>100"));
     assert.match(await hover('[data-part="C1"] > circle'),/1000 мкФ · 25 В[\s\S]*В·f14.*В·f16/);
     assert.match(await hover('[data-part="C3"] > rect'),/100 нФ · 104[\s\S]*Н·h40.*Н·h42/);
     assert.match(await hover('[data-part="U2"] > rect'),/Радиомодуль CC1101/);
     assert.match(await hover('[data-part="J2.2"] > circle'),/DOWN[\s\S]*Н·a23/);
     assert.match(await hover('.ends[data-id="11"] circle:last-of-type'),/Провод 11[\s\S]*контакт 3[\s\S]*Н·g31 → U2.GDO0/);
    }
    await mouse('mouseMoved',0,0);
    assert.ok(await js("document.querySelector('.tip').hidden"));
    if(w===1440){
     await js("document.querySelector('.overview').focus()");
     for(const key of ['Tab','Escape']){
      for(const type of ['keyDown','keyUp'])await cmd('Input.dispatchKeyEvent',{type,key,code:key,windowsVirtualKeyCode:key==='Tab'?9:27});
      await settle();
      if(key==='Tab'){
       assert.equal(await js("document.activeElement.dataset.part"),'U1');
       assert.match(await js("document.querySelector('.tip:not([hidden]) b')?.textContent"),/ESP32/);
      }
      else assert.ok(await js("document.querySelector('.tip').hidden"));
     }
    }
    if(w===375){
     await cmd('Emulation.setTouchEmulationEnabled',{enabled:true});
     for(const ref of ['R3','Q3']){
      const {x,y,width,height}=await rect('#step1 [data-part="'+ref+'"] text:last-of-type');
      await cmd('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:x+width/2,y:y+height/2}]});
      await cmd('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
      await settle();
      assert.ok(await js("document.querySelector('.tip:not([hidden]) b')?.textContent.startsWith('"+ref+"')"),ref);
      assert.ok(await js("(()=>{const r=document.querySelector('.tip').getBoundingClientRect();return r.left>=0&&r.right<=document.documentElement.clientWidth&&r.top>=0&&r.bottom<=innerHeight})()"));
     }
     await shot('tap',null,false);
     await cmd('Emulation.setTouchEmulationEnabled',{enabled:false});
    }
    await click('#step1 .wire[data-id="1"]');
    await click('.overview');
    assert.equal(await js("getComputedStyle(document.querySelector('.all')).display"),'none');
    assert.equal(await js("document.querySelectorAll('#step1 .selected,#step1 .wire[aria-pressed=true]').length"),0);
    if(w===1440)await shot('bare',await rect('section.active .plot'));
    await click('.overview');
   }
   const count=await js("document.querySelectorAll('section.active svg > .route').length");
   assert.equal(count,[0,0,5,3,8][i]);
   await shot('bread-'+w+'-'+i,await rect('section.active'));
   if(i===1&&w===1440)await shot('placement',await rect('section.active .plot'));
   for(const id of await js("Array.from(document.querySelectorAll('section.active .wire'),e=>e.dataset.id)")){
    const pick='section.active .wire[data-id="'+id+'"]';
    await click(pick);
    assert.deepEqual(await js("Array.from(document.querySelectorAll('section.active .route.selected'),e=>e.dataset.id)"),[id]);
    await js("document.querySelector('section.active .ends.selected').dispatchEvent(new MouseEvent('click',{bubbles:true}))");
    assert.equal(await js("document.querySelectorAll('.route.selected').length"),0);
   }
  }
 }
 assert.deepEqual(errors,[]);assert.ok(loads.every(u=>u===demo||u.startsWith('data:')));
 await metrics(1120,830);
 await click('[data-page="1"]');await click('.overview');
 await cmd('Emulation.setEmulatedMedia',{media:'print'});await settle();
 assert.equal(await js("getComputedStyle(document.querySelector('.all')).display"),'inline');
 assert.equal(await js("getComputedStyle(document.querySelector('.jumpers')).display"),'none');
 const limits=await js("Array.from(document.querySelectorAll('section'),e=>[e.id,e.getBoundingClientRect().bottom-e.querySelector('footer').getBoundingClientRect().bottom])");
 console.log('Поля до конца листа',limits);assert.ok(limits.every(([,v])=>v>=6));
 if(process.argv.includes('--pdf')&&!process.argv.includes('--assembly-only')){
  const pdf=await cmd('Page.printToPDF',{printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false,landscape:true,marginTop:0,marginRight:0,marginBottom:0,marginLeft:0});
  await writeFile(fileURLToPath(new URL('breadboard.pdf',url)),Buffer.from(pdf.data,'base64'));
 }
 await cmd('Emulation.setEmulatedMedia',{media:'screen',features:[{name:'prefers-reduced-motion',value:'reduce'}]});loads.length=0;
 console.log('OK · две макетки, четыре листа, три размера экрана, подсветка 16 проводов, печать.');
}

async function checkBreadboard3d(){
 const demo=new URL('breadboard-3d.html',url).href;
 const labelsFit=async()=>assert.deepEqual(await js(`(()=>{
  const stage=document.querySelector('#stage').getBoundingClientRect();
  const tags=Array.from(document.querySelectorAll('#labels > :not([hidden])'),el=>el.getBoundingClientRect());
  return tags.filter((a,i)=>a.left<stage.left||a.right>stage.right||a.top<stage.top||a.bottom>stage.bottom||
   tags.slice(i+1).some(b=>a.right>b.left&&a.left<b.right&&a.bottom>b.top&&a.top<b.bottom)).map(r=>[r.x,r.y,r.width,r.height,stage.width,stage.height]);
 })()`),[],'Подписи в пределах модели без перекрытий');
 await metrics(1440,940);
 await cmd('Page.navigate',{url:demo});
 await until("document.body?.dataset.ready==='3d'");
 await settle();
 assert.equal(await js("document.querySelectorAll('#labels button').length"),10);
 await labelsFit();
 await shot('overview');
 await shot('bb3d-preview',await rect('#stage'));
 const pin=await rect('#leaders circle');
 await mouse('mouseMoved',pin.x+pin.width/2,pin.y+pin.height/2);
 assert.match(await js("document.querySelector('#hover:not([hidden])')?.textContent"),/R1 · Резистор/);
 for(const type of ['mousePressed','mouseReleased'])await mouse(type,pin.x+pin.width/2,pin.y+pin.height/2,{button:'left',clickCount:1});
 await settle();
 assert.equal(await js('document.body.dataset.focus'),'R1');
 assert.match(await js("document.querySelector('#selection').innerText"),/330 Ом[\s\S]*Н·f26[\s\S]*Н·e27/);
 await shot('resistor');
 await click('.locate');await shot('holes');await labelsFit();
 assert.equal(await js("document.querySelector('[data-view=top]').getAttribute('aria-pressed')"),'true');
 assert.equal(await js("document.querySelectorAll('#leaders circle').length"),2);
 await click('.locate');await click('#all');await click('[data-ref=R2]');
 assert.match(await js("document.querySelector('#selection').innerText"),/Н·f25[\s\S]*Н·e24/);
 await click('[data-item=Q1]');await shot('npn');
 await click('[data-item=C1]');await shot('cap');await labelsFit();
 assert.match(await js("document.querySelector('#selection').innerText"),/1000 мкФ · 25 В[\s\S]*В·f14[\s\S]*В·f16/);
 await click('.locate');await shot('cap-holes');await labelsFit();
 await click('[data-item=C3]');await shot('ceramic');await labelsFit();
 assert.match(await js("document.querySelector('#selection').innerText"),/104 · 100 нФ[\s\S]*Н·h42[\s\S]*Н·h40/);
 await click('.locate');await shot('ceramic-holes');await labelsFit();
 await js("location.hash='U2'");
 await until("document.querySelectorAll('#selection li').length===8");
 await settle();await shot('radio');await labelsFit();
 assert.deepEqual(await js("Array.from(document.querySelectorAll('#selection li span'),el=>el.textContent)"),
  ['7 · MISO','8 · GDO2','5 · SCK','6 · MOSI','3 · GDO0','4 · CSN','1 · GND','2 · VCC']);
 await click('[data-tab=wires]');await shot('wired');
 assert.equal(await js("document.querySelectorAll('#choices button').length"),21);
 await click('[data-item="11"]');await shot('jumper');
 assert.match(await js("document.querySelector('#selection').innerText"),/Н·g31 → U2.GDO0/);
 await click('#reset');await click('[data-view=top]');await shot('bb-top');
 await metrics(375,812);await settle();await shot('bb-mobile',null,false);await labelsFit();
 assert.ok(await js("document.documentElement.scrollWidth<=innerWidth"));
 for(const ref of ['C1','C3','R2']){
  await click('[data-item='+ref+']');await shot('bb-mobile-'+ref.toLowerCase(),null,false);await labelsFit();
 }
 await click('[data-item=U2]');await shot('bb-mobile-radio',null,false);await labelsFit();
 await click('[data-tab=wires]');await settle();await labelsFit();
 await click('#names');await settle();assert.ok(await js("document.querySelector('#labels').hidden"));
 await click('#reset');await settle();
 assert.equal(await js("document.querySelectorAll('#labels button').length"),10);
 await metrics(1024,760);await settle();
 const surface=await rect('#stage canvas'),x=surface.x+120,y=surface.y+150;
 const first=await rect('#leaders circle');
 await mouse('mousePressed',x,y,{button:'left',clickCount:1});
 await mouse('mouseMoved',x+76,y+20,{buttons:1});
 await mouse('mouseReleased',x+76,y+20,{button:'left',clickCount:1});
 await settle();
 assert.ok(Math.abs((await rect('#leaders circle')).x-first.x)>5);
 assert.equal(await js('document.body.dataset.focus'),'');
 await click('#reset');await settle();
 await cmd('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'no-preference'}]});
 await click('[data-item=R3]');
 await until("!document.querySelector('#labels').hidden && document.querySelectorAll('#labels span').length===2");
 assert.match(await js("document.querySelector('#selection').innerText"),/В·e25[\s\S]*В·f25/);
 await cmd('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
 assert.deepEqual(errors,[]);assert.ok(loads.every(u=>u===demo||u.startsWith('data:')));
 loads.length=0;
 console.log('OK · две макетки в 3D, выбор деталей, гнёзда и провода.');
}
