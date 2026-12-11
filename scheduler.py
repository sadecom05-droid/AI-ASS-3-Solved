"""Small, dependency-free university timetabling model and metaheuristics."""
from __future__ import annotations
import csv, json, random, time
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent

def load_data(path=BASE / 'data.json'):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return validate_data(data)

def validate_data(data):
    if not isinstance(data,dict): raise ValueError('Dataset root must be a JSON object')
    ids = [x['id'] for x in data['sections']]
    if len(ids) != len(set(ids)): raise ValueError('Section IDs must be unique')
    tids=[x['id'] for x in data['teachers']]
    if len(tids)!=len(set(tids)): raise ValueError('Teacher IDs must be unique')
    room_ids = [x['id'] for x in data['rooms']]
    if len(room_ids) != len(set(room_ids)): raise ValueError('Room IDs must be unique')
    course_ids=[x['id'] for x in data['courses']]
    if len(course_ids)!=len(set(course_ids)): raise ValueError('Course IDs must be unique')
    teachers = {x['id'] for x in data['teachers']}
    sections=set(ids)
    for c in data['courses']:
        if c['teacher'] not in teachers: raise ValueError(f"Unknown teacher in {c['id']}")
        if c['kind'] not in ('lecture','lab'): raise ValueError(f"Invalid kind in {c['id']}")
        if not isinstance(c.get('credits'),int) or c['credits']<1: raise ValueError(f"Invalid credits in {c['id']}")
        unknown=set(c.get('sections',[]))-sections
        if unknown: raise ValueError(f"Unknown section(s) in {c['id']}: {sorted(unknown)}")
    for room in data['rooms']:
        if room.get('kind') not in ('lecture','lab') or int(room.get('capacity',0))<1:
            raise ValueError(f"Invalid room record: {room.get('id')}")
    data['warnings'] = []
    for t in data['teachers']:
        bad = [x for x in t.get('unavailable', []) if not 0 <= x < 30]
        if bad: data['warnings'].append(f"Ignored invalid unavailable slots for {t['id']}: {bad}")
        t['unavailable'] = [x for x in t.get('unavailable', []) if 0 <= x < 30]
    return data

def make_events(data, section_limit=None):
    sections = data['sections'][:section_limit] if section_limit is not None else data['sections'][:]
    if section_limit and section_limit>len(sections):
        for i in range(len(sections),section_limit): sections.append({'id':f'SCALE-{i+1:02d}','size':25 if i%2 else 50})
    courses = data['courses']
    assignments=defaultdict(list)
    section_ids={s['id'] for s in sections}
    for c in courses:
        for sid in c.get('sections',[]):
            if sid in section_ids: assignments[sid].append(c)
    lectures=[c for c in courses if c['kind']=='lecture']; labs=[c for c in courses if c['kind']=='lab']
    for i,sec in enumerate(sections):
        if sec['id'].startswith('SCALE-'):
            assignments[sec['id']]=[lectures[i%len(lectures)],labs[i%len(labs)]]
    events=[]
    # Explicit course-to-section offerings are honored; scaling adds synthetic offerings.
    for si, sec in enumerate(sections):
        chosen=assignments[sec['id']]
        if not chosen: raise ValueError(f"No course offerings for section {sec['id']}")
        for c in chosen:
            count = 3 if c['kind']=='lecture' else 1
            for k in range(count):
                events.append({'id':f"{sec['id']}:{c['id']}:{k+1}",'section':sec['id'],'size':sec['size'],
                    'course':c['id'],'name':c['name'],'teacher':c['teacher'],'kind':c['kind'],'duration':1 if c['kind']=='lecture' else 3})
    return events

def valid_starts(data, duration):
    out=[]
    for s in range(30):
        d,p=divmod(s,6)
        if p+duration>6: continue
        if d==4 and any(x in range(p,p+duration) for x in data.get('friday_blocked_periods',[])): continue
        out.append(s)
    return out

def evaluate(events, genes, data, weights=None, incumbent=None):
    w={'hard':10000,'preference':4,'gap':2,'load':1,'late':1,'spread':1}
    if weights: w.update(weights)
    teachers={t['id']:t for t in data['teachers']}; rooms=data['rooms']; sect={s['id']:s for s in data['sections']}
    # Clamp malformed genes into each event's legal start domain.
    starts=[valid_starts(data,e['duration']) for e in events]
    assigned=[]; hard=0; pref=0; late=0; room_use=defaultdict(set); teacher_use=defaultdict(set); section_use=defaultdict(set)
    for i,e in enumerate(events):
        domain=starts[i]; slot=domain[genes[i] % len(domain)] if domain else 0
        day,period=divmod(slot,6); teacher=teachers[e['teacher']]
        if any(slot+j in teacher.get('unavailable',[]) for j in range(e['duration'])): hard+=1
        compatible=[r for r in rooms if r['kind']==e['kind'] and r['capacity']>=e['size']]
        # Deterministic first-fit to keep the chromosome compact; resource conflicts are counted below.
        compatible.sort(key=lambda r:(r['capacity']-e['size'],r['id']))
        occupied=set(range(slot,slot+e['duration']))
        room=next((r for r in compatible if not (occupied & room_use[r['id']])),None)
        if room is None:
            hard+=1; room=compatible[0] if compatible else {'id':'NO_ROOM','capacity':0,'kind':e['kind']}
        if room['id']!='NO_ROOM': room_use[room['id']].update(occupied)
        if occupied & teacher_use[e['teacher']]: hard+=1
        if occupied & section_use[e['section']]: hard+=1
        teacher_use[e['teacher']].update(occupied); section_use[e['section']].update(occupied)
        if period in teacher.get('avoid',[]): pref+=1
        if e['kind']=='lecture' and period==5: late+=1
        assigned.append({**e,'slot':slot,'day':day,'period':period,'room':room['id']})
    # Teacher and section overlap were counted incrementally above; room conflicts use first-fit.
    gaps=0; overloaded=0; spread=0
    sec_day=defaultdict(list); teacher_day=defaultdict(list); course_days=defaultdict(set)
    for a in assigned:
        sec_day[(a['section'],a['day'])].extend(range(a['period'],a['period']+a['duration']))
        teacher_day[(a['teacher'],a['day'])].extend(range(a['period'],a['period']+a['duration']))
        course_days[(a['section'],a['course'])].add(a['day'])
    for vals in sec_day.values():
        vals=sorted(set(vals)); gaps += max(0,vals[-1]-vals[0]+1-len(vals))
    for vals in teacher_day.values():
        counts=defaultdict(int)
        for p in vals: counts[p]+=1
        if max(counts.values(), default=0)>3: overloaded += max(counts.values())-3
    # Encourage different days for repeated meetings of the same course.
    for ev in events:
        if ev['kind']=='lecture':
            ds=course_days[(ev['section'],ev['course'])]
            # count duplicate same-day placements via course grouping below
    groups=defaultdict(list)
    for a in assigned: groups[(a['section'],a['course'])].append(a['day'])
    spread=sum(max(0,len(v)-len(set(v))) for v in groups.values())
    changes=0
    if incumbent is not None: changes=sum(a['slot']!=(b.get('slot',-99) if isinstance(b,dict) else b) for a,b in zip(assigned,incumbent))
    soft=w['preference']*pref+w['gap']*gaps+w['load']*overloaded+w['late']*late+w['spread']*spread
    if incumbent is not None: soft += 3*changes
    return {'cost':hard*w['hard']+soft,'hard':hard,'soft':soft,'pref':pref,'gaps':gaps,'overloaded':overloaded,'late':late,'spread':spread,'changes':changes,'schedule':assigned}

def _random_genes(events, data, rng):
    return [rng.randrange(max(1,len(valid_starts(data,e['duration'])))) for e in events]

def _greedy_construct(events,data,rng):
    """Build a feasible seed by assigning each event to a free compatible resource slot."""
    teachers={t['id']:t for t in data['teachers']}; rooms=data['rooms']
    tu=defaultdict(set); su=defaultdict(set); ru=defaultdict(set); genes=[]
    # Most constrained meetings first; retain original event order in the returned vector.
    placed={}
    order=list(range(len(events))); rng.shuffle(order)
    order.sort(key=lambda i:(events[i]['kind']!='lab',events[i]['teacher']))
    for i in order:
        e=events[i]; domain=valid_starts(data,e['duration']); candidates=domain[:]; rng.shuffle(candidates); t=teachers[e['teacher']]
        options=[]
        compatible=[r for r in rooms if r['kind']==e['kind'] and r['capacity']>=e['size']]
        for slot in candidates:
            cells=set(range(slot,slot+e['duration']))
            if cells & set(t.get('unavailable',[])) or cells & tu[e['teacher']] or cells & su[e['section']]: continue
            for room in compatible:
                if not cells & ru[room['id']]:
                    _,period=divmod(slot,6)
                    score=(period in t.get('avoid',[]))*5+(period==5 and e['kind']=='lecture')*2+rng.random()
                    options.append((score,slot,room['id'],cells)); break
        if not options:
            # Preserve the best available partial placement instead of accepting an arbitrary clash.
            alternatives=[]
            for slot0 in candidates:
                cells0=set(range(slot0,slot0+e['duration']))
                bad=(bool(cells0 & set(t.get('unavailable',[]))) + bool(cells0 & tu[e['teacher']]) + bool(cells0 & su[e['section']]))
                for room0 in compatible:
                    alternatives.append((bad+bool(cells0 & ru[room0['id']]),rng.random(),slot0,room0,cells0))
            if alternatives:
                _,_,slot,room,cells=min(alternatives,key=lambda x:x[:2])
            else:
                slot=candidates[0]; room={'id':'NO_ROOM'}; cells=set(range(slot,slot+e['duration']))
        else:
            _,slot,room_id,cells=min(options); room={'id':room_id}
        placed[i]=domain.index(slot); tu[e['teacher']].update(cells); su[e['section']].update(cells); ru[room['id']].update(cells)
    return [placed[i] for i in range(len(events))]

def _greedy_genes(events,data,rng):
    best=None
    for _ in range(500):
        genes=_greedy_construct(events,data,rng); score=evaluate(events,genes,data)['cost']
        if best is None or score<best[0]: best=(score,genes)
        if score<10000: break
    return best[1]

def genetic_algorithm(events, data, seed=1, generations=120, population=24, mutation=.12):
    start=time.perf_counter(); rng=random.Random(seed); domains=[len(valid_starts(data,e['duration'])) for e in events]
    pop=[_greedy_genes(events,data,random.Random(seed+j)) for j in range(max(1,population//2))]
    pop += [_random_genes(events,data,rng) for _ in range(population-len(pop))]
    best=None; curve=[]
    for gen in range(generations):
        scored=sorted(((evaluate(events,g,data),g) for g in pop),key=lambda x:x[0]['cost'])
        if best is None or scored[0][0]['cost']<best[0]['cost']: best=scored[0]
        curve.append(best[0]['cost']); nxt=[best[1][:]]
        while len(nxt)<population:
            a=rng.choice(scored[:max(2,population//2)])[1]; b=rng.choice(scored[:max(2,population//2)])[1]
            cut=rng.randrange(len(events)); child=a[:cut]+b[cut:]
            for i in range(len(child)):
                if rng.random()<mutation: child[i]=rng.randrange(max(1,domains[i]))
            nxt.append(child)
        pop=nxt
    result=evaluate(events,best[1],data); result.update(runtime=time.perf_counter()-start,curve=curve,algorithm='GA',seed=seed,parameters={'generations':generations,'population':population,'mutation':mutation})
    return result

def simulated_annealing(events, data, seed=1, iterations=3000, start_temp=30., cooling=.997):
    start=time.perf_counter(); rng=random.Random(seed); cur=_greedy_genes(events,data,rng); cur_eval=evaluate(events,cur,data); best=cur[:]; best_eval=cur_eval
    temp=start_temp; curve=[]
    for it in range(iterations):
        i=rng.randrange(len(cur)); nxt=cur[:]; nxt[i]=rng.randrange(max(1,len(valid_starts(data,events[i]['duration']))))
        ev=evaluate(events,nxt,data); delta=ev['cost']-cur_eval['cost']
        if delta<=0 or rng.random()<pow(2.718281828,-delta/max(temp,1e-9)): cur,cur_eval=nxt,ev
        if cur_eval['cost']<best_eval['cost']: best,best_eval=cur[:],cur_eval
        temp*=cooling; curve.append(best_eval['cost'])
    result=evaluate(events,best,data); result.update(runtime=time.perf_counter()-start,curve=curve,algorithm='SA',seed=seed,parameters={'iterations':iterations,'start_temp':start_temp,'cooling':cooling})
    return result

def repair(events,data,existing,unavailable_teacher=None,closed_room=None,seed=1,steps=500):
    # Lock unaffected event placements by penalizing any moved event; disruption genes still optimized.
    old={(a['id']):a for a in existing}; rng=random.Random(seed)
    for t in data['teachers']:
        if t['id']==unavailable_teacher:
            blocked={p for a in existing if a['teacher']==t['id'] for p in range(a['slot'],a['slot']+a['duration'])}
            t['unavailable']=sorted(set(t.get('unavailable',[]))|blocked)
    if closed_room:
        for room in data['rooms']:
            if room['id']==closed_room: room['capacity']=0
        for a in existing:
            if a['room']==closed_room: old.pop(a['id'],None)
    genes=[]
    for e in events:
        prev=old.get(e['id']); starts=valid_starts(data,e['duration'])
        genes.append(starts.index(prev['slot']) if prev and prev['slot'] in starts else rng.randrange(len(starts)))
    current=genes[:]; best_eval=evaluate(events,current,data,incumbent=[old.get(e['id'],{}).get('slot',-99) for e in events]); best=current[:]
    for _ in range(steps):
        i=rng.randrange(len(events)); candidate=current[:]; candidate[i]=rng.randrange(len(valid_starts(data,events[i]['duration'])))
        oldslots=[old.get(e['id'],{}).get('slot',-99) for e in events]
        ev=evaluate(events,candidate,data,incumbent=oldslots)
        if ev['cost']<best_eval['cost']: best,best_eval=candidate,ev
        if ev['cost']<=evaluate(events,current,data,incumbent=oldslots)['cost']: current=candidate
    out=evaluate(events,best,data,incumbent=[old.get(e['id'],{}).get('slot',-99) for e in events]); out.update(algorithm='Repair',runtime=0,curve=[],seed=seed)
    return out

def export_csv(result,path):
    with open(path,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['section','course','name','teacher','day','period','duration','room','slot']); w.writeheader()
        for x in sorted(result['schedule'],key=lambda a:(a['section'],a['day'],a['period'])): w.writerow({k:x[k] for k in w.fieldnames})
