import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { expect, jest, test } from '@jest/globals';
import { AppContext } from '../App';
import ScopePage from './ScopePage';
import { asCsv, decode, Status } from './scopeData';

const ready:Status = {
  state:'ready',id:19,mode:3,total:102,rate:20000,size:2,bin:2000,
  trigger:101,event:1,clipped:false
};
const bytes = new Uint16Array([270,300,2131,550,270,300,2131,550]).buffer;

test('формат двух каналов, шкала времени и контроль неполной передачи',()=>{
  const trace = decode(ready,bytes);
  expect(trace.detail[0].u).toBeCloseTo(0,2);
  expect(trace.detail[0].i).toBe(0);
  expect(trace.detail[1].u).toBeCloseTo(5,2);
  expect(trace.detail[1].i).toBe(5);
  expect(trace.overview[0].iMax).toBe(5);
  expect(trace.detail[1].time).toBe(5.05);
  expect(asCsv(trace)).toContain('detail,5.050');
  expect(asCsv(trace)).toContain('overview,0.000');
  expect(()=>decode(ready,bytes.slice(0,8))).toThrow('не полностью');
});

test('запись, остановка, возврат к графику без обращения к управлению воротами', async()=>{
  const calls:string[] = [];
  const original=window.fetch;
  const oldFlag=(globalThis as any).IS_REACT_ACT_ENVIRONMENT;
  (globalThis as any).IS_REACT_ACT_ENVIRONMENT=true;
  const host=document.createElement('div');
  const root=createRoot(host);
  const apiCall=async (path:string,method='GET')=>{
    calls.push(method+' '+path);
    if(path.endsWith('status')) return {...ready,state:'idle',total:0};
    if(path.includes('start')) return {...ready,state:'recording'};
    return ready;
  };
  window.fetch=jest.fn(async (url:any)=>{
    calls.push('GET '+new URL(url).pathname+new URL(url).search);
    return {ok:true,arrayBuffer:async()=>bytes} as Response;
  }) as typeof fetch;
  const click=async (text:string)=>act(async()=>{
    Array.from(host.querySelectorAll('button')).find(b=>b.textContent===text)!.click();
  });
  const Wrapper=()=>{
    const context=React.useContext(AppContext);
    return <AppContext.Provider value={{...context,apiCall}}><ScopePage/></AppContext.Provider>;
  };
  try {
    await act(async()=>root.render(<Wrapper/>));
    await click('Начать запись');
    await click('Остановить запись');
    expect(host.querySelectorAll('.scope-plot svg')).toHaveLength(2);
    expect(host.textContent).toContain('5,05 мс');
    await click('Вся запись');
    expect(host.textContent).toContain('0,00 … 5,00 мА');
    expect(calls).toEqual(['GET /api/scope/status','POST /api/scope/start?mode=3','POST /api/scope/stop','GET /api/scope/data?id=19']);
  } finally {
    await act(async()=>root.unmount());
    window.fetch=original;
    (globalThis as any).IS_REACT_ACT_ENVIRONMENT=oldFlag;
  }
});
