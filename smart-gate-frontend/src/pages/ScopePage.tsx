import React, { useCallback, useEffect, useRef, useState } from 'react';
import { BASE_URL, useApp } from '../App';
import { IconActivity } from '../Icons';
import { asCsv, decode, Sample, Status, Trace, volts, milliamps } from './scopeData';
import './scope.css';

const modes = ['Вручную', 'Ток · Δ 2 мА', 'Напряжение · Δ 0,25 В', 'Скачок тока или напряжения'];
const states = {
  idle: 'Готов к записи', starting: 'Запуск АЦП', recording: 'Идёт запись',
  armed: 'Ожидание скачка', ready: 'Запись завершена', failed: 'Сбой записи'
};
const fmt = (n: number, digits = 2) => n.toFixed(digits).replace('.', ',');
const active = (s?: Status) => s && ['starting','recording','armed'].includes(s.state);
const scale = (idx: number, length: number) => 1000*idx/Math.max(1,length-1);

function Track({points,channel,cursor,trigger,overview,move}: {
  points: Sample[]; channel: 'u'|'i'; cursor: number; trigger: number; overview: boolean; move: (idx:number)=>void
}) {
  const voltage = channel === 'u', unit = voltage ? ' В' : ' мА', key = voltage ? 'uMax' : 'iMax';
  const low = Math.min(...points.map(p => p[channel])), high = Math.max(...points.map(p => p[key]));
  const span = Math.max(high-low,voltage ? 0.1 : 1);
  const x = (n: number) => scale(n, points.length);
  const y = (v: number) => 60-(v-(low+high)/2)*98/span;
  const path = points.map((p,n) => (n ? 'L' : 'M') + x(n) + ',' + y(p[channel])).join('');
  const ranges = points.map((p,n) => 'M'+x(n)+','+y(p[channel])+'V'+y(p[key])).join('');
  const p = points[cursor];
  return <section className={'trace trace-'+channel}>
    <header><b>{voltage ? 'Напряжение · GPIO32' : 'Ток · GPIO33'}</b>
      <strong>{fmt(p[channel])}{overview && ' … '+fmt(p[key])}{unit}</strong></header>
    <div className="scope-plot">
      <svg viewBox="0 0 1000 120" preserveAspectRatio="none" role="img"
        aria-label={(voltage?'Напряжение':'Ток')+' от '+fmt(low)+' до '+fmt(high)+unit}
        onPointerMove={e=>{
          const rect = e.currentTarget.getBoundingClientRect();
          move(Math.round(Math.min(1,Math.max(0,(e.clientX-rect.left)/rect.width))*(points.length-1)));
        }}>
        {trigger>=0 && trigger<points.length && <line x1={x(trigger)} x2={x(trigger)} y1="0" y2="120" stroke="#fbbf24" strokeDasharray="5 4" vectorEffect="non-scaling-stroke" />}
        <path d={path} fill="none" stroke="currentColor" vectorEffect="non-scaling-stroke" strokeWidth="1.5" />
        {overview && <path d={ranges} stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />}
        <line x1={x(cursor)} x2={x(cursor)} y1="0" y2="120" stroke="#ffffff99" vectorEffect="non-scaling-stroke" />
        <circle cx={x(cursor)} cy={y(p[channel])} r="4" fill="white" />
      </svg>
    </div>
    <small>Мин. {fmt(low)}{unit}　Макс. {fmt(high)}{unit}</small>
  </section>;
}

function Result({s,trace}: {s: Status; trace: Trace}) {
  const [zoom,setZoom] = useState(1);
  const [overview,setOverview] = useState(false);
  const event = s.trigger ? s.trigger - s.total + s.size : -1;
  const [index,setIndex] = useState(event>=0 ? event : s.size-1);
  const data = overview ? trace.overview : trace.detail;
  const length = Math.ceil(data.length / (overview ? 1 : zoom));
  const [start,setStart] = useState(0);
  const left = overview ? 0 : start;
  const cursor = Math.min(length-1,Math.max(index-left,0));
  const points = data.slice(left,left+length);
  const shared = { points, cursor, overview, move:(i:number)=>setIndex(i+left),
    trigger: !s.trigger ? -1 : overview ? Math.floor(s.trigger/s.bin) : event-left };
  const time = (p:Sample) => fmt(p.time/(overview?1000:1))+(overview?' с':' мс');
  function download() {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([asCsv(trace)], { type:'text/csv' }));
    link.download = 'scope-'+s.id+'.csv';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  }
  function changeZoom(z:number) {
    const width = Math.ceil(trace.detail.length/z);
    setStart(Math.max(0,Math.min(index-Math.floor(width/2),trace.detail.length-width)));
    setZoom(z);
  }
  return <div className="scope-box">
    <div className="scope-row">
      <div className="scope-switch">{['Фрагмент','Вся запись'].map((name,k)=>
        <button key={name} aria-pressed={overview===!!k} onClick={()=>{
          setOverview(!!k); setZoom(1); setStart(0);
          setIndex(k ? (s.trigger? Math.floor(s.trigger/s.bin):trace.overview.length-1) : event>=0?event:s.size-1);
        }}>{name}</button>)}</div>
      <button className="btn btn--ghost" onClick={download}>Скачать CSV</button>
    </div>
    {s.clipped && <p className="scope-warning">Часть отсчётов вне рабочего диапазона АЦП. Проверьте уровни и подключение.</p>}
    <p>{s.trigger ? 'Скачок '+(s.event===1?'тока':'напряжения')+' на '+fmt(s.trigger*1000/s.rate)+' мс. Это может быть и снятие команды.' :
      'Без срабатывания. В подробном виде сохранён конец записи.'}</p>
    <Track channel="u" {...shared}/><Track channel="i" {...shared}/>
    <div className="scope-axis"><span>{time(points[0])}</span><b>{time(points[cursor])}</b><span>{time(points[length-1])}</span></div>
    <input type="range" min={0} max={data.length-1} aria-label="Время от начала записи" value={index}
      onChange={e=>{
        const i = Number(e.target.value);
        setIndex(i);
        if (!overview) setStart(Math.max(i-length+1,Math.min(left,i)));
      }}/>
    {overview ? <p>Каждый столбец показывает минимум и максимум за интервал до 100 мс. На оси отмечено начало интервала.</p> :
      <div className="scope-row"><span>Масштаб</span><div className="scope-switch">
        {[1,4,16,64].map(z=><button key={z} disabled={z>data.length} aria-pressed={z===zoom} onClick={()=>changeZoom(z)}>×{z}</button>)}
      </div></div>}
  </div>;
}

export default function ScopePage() {
  const {apiCall} = useApp();
  const [status,setStatus] = useState<Status>();
  const [mode,setMode] = useState(3);
  const [trace,setTrace] = useState<Trace>();
  const [issue,setIssue] = useState('');
  const [pending,setPending] = useState(false);
  const request = useRef(0);
  const timer = useRef<number | undefined>(undefined);
  const update = useCallback(async (action='status')=>{
    window.clearTimeout(timer.current);
    const id = ++request.current;
    if (action!=='status') setPending(true);
    try {
      const s:Status = await apiCall('/api/scope/'+action,action==='status'?'GET':'POST');
      if (id!==request.current) return;
      if (!s || !states[s.state]) throw Error('Проверьте версию прошивки ESP32.');
      setStatus(s); setIssue(''); setTrace(undefined);
      if (active(s)) {
        setMode(s.mode);
        timer.current = window.setTimeout(()=>update(),500);
      } else if (s.state==='ready') {
        const response = await fetch(BASE_URL+'/api/scope/data?id='+s.id,{cache:'no-store'});
        if (!response.ok) throw Error('Запись недоступна. Обновите данные.');
        const bytes = await response.arrayBuffer();
        if (id===request.current) setTrace(decode(s,bytes));
      }
    } catch (e) {
      if (id===request.current) setIssue(e instanceof Error?e.message:'Нет связи с ESP32');
    } finally {
      if (id===request.current) setPending(false);
    }
  },[apiCall]);
  useEffect(()=>{
    update();
    return ()=>{++request.current; window.clearTimeout(timer.current);};
  },[update]);
  const recording = active(status);
  return <div className="scope">
    <h2 className="page-title"><IconActivity size={24}/>Осциллограф</h2>
    <div className="scope-box">
      <div className="scope-row">
        <b className={recording?'scope-live':''}>{status ? states[status.state] : 'Подключение к ESP32'}</b>
        <span>{status ? fmt(status.total/status.rate,1)+' / 120 с' : 'ADC1'}</span>
      </div>
      <div className="scope-controls">
        <label>Когда завершить запись<select value={mode} disabled={recording||pending} onChange={e=>setMode(Number(e.target.value))}>
          {modes.map((v,i)=><option key={v} value={i}>{v}</option>)}
        </select></label>
        {recording ? <button className="btn btn--danger" disabled={pending} onClick={()=>update('stop')}>Остановить запись</button> :
          <button className="btn btn--primary" disabled={!status||pending||!!issue} onClick={()=>update('start?mode='+mode)}>
            {trace?'Новая запись':'Начать запись'}</button>}
      </div>
      {recording && status?.uMv !== undefined && status.iMv !== undefined &&
        <div className="scope-row">
          <b className="trace-u">{fmt(volts(status.uMv))} В</b>
          <b className="trace-i">{fmt(milliamps(status.iMv))} мА</b>
          <span>На экране последнее измерение каждые 0,5 с</span>
        </div>}
      {(issue||status?.error) && <div role="alert" className="scope-warning">{issue||status?.error} <button className="btn btn--ghost" onClick={()=>update()}>Обновить</button></div>}
      <p>{mode ? 'После 100 мс ниже 0,7 В ищем изменение за 1 мс. В кадре примерно 77 мс перед скачком и 26 мс после него.' :
        'Остановите запись вручную. Подробно сохраняются последние 102 мс.'} Обзор за весь сеанс остаётся до новой записи или перезапуска.</p>
    </div>
    {status && trace && <Result key={status.id} s={status} trace={trace}/>}
    <div className="scope-box scope-help">
      <b>Стенд · одна линия UP или DOWN</b>
      <p>GPIO32 через делитель, GPIO33 через INA181A2 с шунтом 1 Ом. Не подавайте 5 В на GPIO. Оба канала опрашиваются поочерёдно, примерно 20 тыс. отсчётов в секунду на каждый. Значения ориентировочные.</p>
      <p>Запись не управляет воротами. Можно перейти на главную и вернуться. Проверяйте на имитаторе с отключённым приводом.</p>
    </div>
  </div>;
}
