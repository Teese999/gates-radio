"""Поиск расстановки на макетной плате. python3 hardware/board/optimize.py [семян]"""
import json
import math
import random
import sys
from functools import lru_cache
from pathlib import Path
from footprints import PITCH, RELAYS, assemble, rot, templates
from layout import BOARD, mm, topology, measurements

HERE=Path(__file__).resolve().parent
FIXED={'U1','J1','J2','J3'}  # USB и передняя кромка остаются доступными во всех вариантах.

def search(variant, seeds):
    ts=templates(variant); rng=random.Random(); n=len(ts)
    # В F2 сохраняем ряд транзисторов и ставим по резистору над каждой базой.
    fixed={ref:0 for ref in FIXED}
    if variant=='direct':
        fixed.update(Q1=0,Q2=0,Q3=0,R1=1,R2=1,R3=1)
    idx={c['ref']:i for i,c in enumerate(ts)}; refs=list(idx); moving=[i for i in range(n) if refs[i] not in fixed]
    nets={}; roles={}; links=[]
    for i,c in enumerate(ts):
        for j,p in enumerate(c['pins']):
            roles[i,p['name']]=j
            if p['net']: nets.setdefault(p['net'],[]).append((i,j))
    def near(a,b,functions,limit):
        i,j=idx[a],idx[b]
        for fa,fb in functions: links.append((i,roles[i,fa],j,roles[j,fb],limit))
    if variant!='direct':
        for k in (1,2): near('D'+str(k),'K'+str(k),[('K','COIL+'),('A','COIL−')],6)
    for k in range(1,4):
        control = 'G' if k==3 and variant!='direct' else 'B'
        net = next(p['net'] for p in ts[idx[f'Q{k}']]['pins'] if p['name']==control)
        for r in ((k,) if variant=="direct" else (k,k+3)):
            i=idx['R'+str(r)]; pin=next(p['name'] for p in ts[i]['pins'] if p['net']==net)
            near('R'+str(r),'Q'+str(k),[(pin,control)],6)
    for ref,a in idx.items():
        if not ref.startswith('C'): continue
        inlet=ref in ('C1','C2')
        b=idx['J1' if inlet else 'U2']
        for j,p in enumerate(ts[a]['pins']):
            h=next(h for h,t in enumerate(ts[b]['pins']) if t['net']==p['net'])
            links.append((a,j,b,h,6 if inlet else (2 if variant=='direct' else 4.5)))
    physical={}
    for i,c in enumerate(ts):
        for q in range(4):
            pins=[rot(*p['offset'],q) for p in c['pins']]; cx,cy=rot(*c['centerOffset'],q)
            w,d=c['size'][:2]; w,d=(d,w) if q%2 else (w,d)
            # Запас 0,25 мм вокруг корпуса и площадок. Учитываем также выступающие ножки.
            xs,ys=zip(*pins); pad=.50/PITCH; margin=.25/PITCH
            box=(min(cx-w/(2*PITCH),min(xs)-pad)-margin,min(cy-d/(2*PITCH),min(ys)-pad)-margin,
                 max(cx+w/(2*PITCH),max(xs)+pad)+margin,max(cy+d/(2*PITCH),max(ys)+pad)+margin)
            physical[i,q]=(pins,box)
    @lru_cache(maxsize=None)
    def geometry(i,x,y,q):
        pins,bb=physical[i,q]; return ([(x+a,y+b) for a,b in pins],(x+bb[0],y+bb[1],x+bb[2],y+bb[3]))
    o=mm([1,1]); mounts=[((x-o[0])/PITCH+1,(y-o[1])/PITCH+1) for x,y in BOARD['mounts']]
    legal=[]; allowed=[]
    for i,c in enumerate(ts):
        options=[]
        for q in range(4):
            for x in range(1,38):
                for y in range(1,26):
                    if c['ref'] in fixed and (x,y,q)!=(*c['origin'],fixed[c['ref']]): continue
                    if variant=='direct' and c['ref']=='C1' and q: continue
                    if c['ref']=='U2' and (q!=0 or x!=26 or not 4<=y<=17): continue
                    ps,bb=geometry(i,x,y,q); l,t,r,b=bb
                    if l<1-(o[0]-.25)/PITCH or t<1-(o[1]-.25)/PITCH or r>37+(o[0]-.25)/PITCH or b>25+(o[1]-.25)/PITCH: continue
                    if min(min(a for a,_ in ps),min(b for _,b in ps))<1 or max(a for a,_ in ps)>37 or max(b for _,b in ps)>25:continue
                    if any(math.hypot(max(l-u,0,u-r),max(t-v,0,v-b)) < 3.2/PITCH for u,v in mounts):continue
                    options.append((x,y,q))
        legal.append(options); allowed.append(set(options)); assert options,c['ref']
    # Вынос вычисления остова за горячий цикл. Для многоточечных шин используем полупериметр
    # их охватывающего прямоугольника. Финалистов сравниваем по реальной трассировке.
    terms=[('net',ps) for ps in nets.values()]+[('near',v) for v in links]
    use=[[] for _ in ts]
    for k,(typ,e) in enumerate(terms):
        for i in ({i for i,j in e} if typ=='net' else {e[0],e[2]}):use[i].append(k)
    def term(k):
        typ,e=terms[k]
        if typ=='near':
            i,j,a,b,lim=e;x,y=geos[i][0][j];u,v=geos[a][0][b]; dist=math.hypot(x-u,y-v)
            return .35*dist+9*max(0,dist-lim)**2
        p=[geos[i][0][j] for i,j in e]
        if len(p)==2:return abs(p[0][0]-p[1][0])+abs(p[0][1]-p[1][1])
        xs,ys=zip(*p); val=max(xs)-min(xs)+max(ys)-min(ys)
        # Для шин с большим числом точек учитываем также расстояния до ближайших соседей.
        if len(p)>4: val+=.48*sum(min(abs(x-u)+abs(y-v) for h,(u,v) in enumerate(p) if h!=j) for j,(x,y) in enumerate(p))
        return val
    def conflicts(i,bb):
        l,t,r,b=bb; penalty=0
        for j,(_,other) in enumerate(geos):
            if i==j:continue
            L,T,R,B=other; w=min(r,R)-max(l,L); d=min(b,B)-max(t,T)
            if w>0 and d>0:penalty+=9+4*w*d
        return penalty
    def valid():
        return not any(conflicts(i,b) for i,(_,b) in enumerate(geos)) and all(math.dist(geos[i][0][j],geos[a][0][b])<=lim+.001 for i,j,a,b,lim in links)
    pool={}
    for seed in range(seeds):
        rng.seed(4103+seed); poses=[(*c['origin'],0) if (*c['origin'],0) in allowed[i] else rng.choice(legal[i]) for i,c in enumerate(ts)]
        if seed%3 and pool:
            poses=list(rng.choice(sorted(pool,key=pool.get)[:4]))
        geos=[geometry(i,*p) for i,p in enumerate(poses)]; values=[term(k) for k in range(len(terms))]
        keep=None; keepcost=float('inf'); steps=7000
        for it in range(steps):
            i=rng.choice(moving); x,y,q=poses[i]; f=it/steps; t=9*(.018**f); a=rng.random()
            if a<.16: new=rng.choice(legal[i])
            elif a<.43:
                h=rng.randrange(1,4); oldcx,oldcy=rot(*ts[i]['centerOffset'],q); nx,ny=rot(*ts[i]['centerOffset'],q+h)
                new=(round(x+oldcx-nx)+rng.randrange(-1,2),round(y+oldcy-ny)+rng.randrange(-1,2),(q+h)%4)
            else:
                d=rng.choice((1,1,1,2,4,8));new=(x+rng.randint(-d,d),y+rng.randint(-d,d),q)
            if new==poses[i] or new not in allowed[i]:continue
            old=geos[i]; pen=conflicts(i,old[1]); geos[i]=geometry(i,*new); cost=conflicts(i,geos[i][1])-pen
            vals=[term(k) for k in use[i]]; diff=sum(v-values[k] for k,v in zip(use[i],vals))+cost*(1+4*f)
            if diff<=0 or rng.random()<math.exp(-diff/t):
                poses[i]=new
                for k,v in zip(use[i],vals):values[k]=v
                score=sum(values)
                if f>.45 and score<keepcost and valid(): keepcost=score;keep=tuple(poses)
            else:geos[i]=old
        if keep:pool[keep]=keepcost
    best=None; routed=0
    for p in sorted(pool,key=pool.get):
        design={r:list(p[i]) for i,r in enumerate(refs) if r not in FIXED}
        try: total=measurements(topology(assemble(ts,design)))['total_mm']
        except ValueError:continue
        routed+=1
        if best is None or total<best[0]:best=(total,design)
    if best is None:raise RuntimeError('Нет допустимой трассировки для '+variant)
    print(f'{variant}: {routed}/{seeds}, {best[0]:.1f} mm',flush=True)
    return dict(seeds=seeds,routed=routed,poses=best[1])

if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    n=int(sys.argv[1]) if len(sys.argv)>1 else 90
    variants=('direct',*RELAYS)
    with ProcessPoolExecutor(max_workers=3) as pool: results=list(pool.map(search,variants,[n]*len(variants)))
    (HERE/'placements.json').write_text(json.dumps(dict(zip(variants,results)),indent=1)+'\n')
