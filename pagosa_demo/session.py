"""Durable, single-transition sessions. Every native edition gets its own directory."""
import re
import traceback
import uuid
from ras_workflow.common import ROOT, read, save, utc, item, lock
from .steps import IDS, STEPS, defaults, validate
from .preparation import stage, load
from .hydraulics import compute
from .dependencies import keys

BASE=ROOT/'runs'/'pg_demo'
PREP=set(IDS[:9])|{'repair','repair2'}

def folder(sid):
    if not isinstance(sid,str) or not re.fullmatch('[0-9a-f]{8}',sid):raise ValueError('Invalid demo ID')
    return BASE/sid

def new():
    sid=uuid.uuid4().hex[:8];p=folder(sid);p.mkdir(parents=True)
    save(p/'session.json',dict(id=sid,revision=0,done=[],history=[],draft={},status='paused',attempts=0,error='',created=utc()))
    return sid

def outputs(state):
    return {k:load(ref)['output'] for k,ref in zip(IDS,state['done'])}

def upgrade(p,s):
    if s.get('step_order')==IDS:return s
    for index,ref in enumerate(s['done']):
        if index>=len(IDS) or load(ref)['step']!=IDS[index]:
            s['history'].append(dict(from_step=IDS[index],archived=s['done'][index:],at=utc()))
            s.update(done=s['done'][:index],draft={},status='paused',revision=s['revision']+1,error='New presentation checkpoints are ready.')
            break
    s['step_order']=list(IDS);save(p/'session.json',s);return s

def recover(p,s):
    if s['status']=='running':
        s.update(status='paused',error='Interrupted before completion. Inspect the attempt and retry this step.',revision=s['revision']+1)
        save(p/'session.json',s)
    return s

def view(sid):
    p=folder(sid);s=read(p/'session.json')
    if s.get('step_order')!=IDS:
        with lock(p/'operation.lock'):s=upgrade(p,read(p/'session.json'))
    if s['status']=='running':
        try:
            with lock(p/'operation.lock'): s=recover(p,read(p/'session.json'))
        except RuntimeError:pass
    index=len(s['done']);out=outputs(s);key=IDS[index] if index<len(IDS) else None
    return dict(**s,next_step=key,step_count=len(IDS),steps=STEPS,input_owners=keys(key,out) if key else [],
                inputs={k:s['draft'].get(key,{}).get(k,v) for k,v in defaults(key,out).items()} if key else {},
                receipts=[dict(step=k,receipt=r,inputs=load(r)['inputs'],output=out[k]) for k,r in zip(IDS,s['done'])])

def change(sid,rev,step,values,action='run'):
    p=folder(sid)
    with lock(p/'operation.lock'):
        s=upgrade(p,recover(p,read(p/'session.json')))
        idx=len(s['done'])
        if rev!=s['revision']:raise ValueError('The page is stale. Reload the saved step.')
        if action=='rewind':
            if step not in IDS[:idx]:raise ValueError('Choose a completed step.')
            pos=IDS.index(step);old=s['done'][pos:];old_values=load(old[0])['inputs']
            s['history'].append(dict(from_step=step,archived=old,at=utc()))
            s.update(done=s['done'][:pos],draft={step:old_values},status='paused',error='',revision=rev+1)
            save(p/'session.json',s);return
        if idx>=len(IDS) or IDS[idx]!=step:raise ValueError('Only the next waiting step may start.')
        out=outputs(s);validate(step,values,defaults(step,out))
        s['draft'][step]=values
        if action=='save':
            s.update(revision=rev+1,error='');save(p/'session.json',s);return
        if action!='run':raise ValueError('Unknown action')
        s.update(attempts=s['attempts']+1,status='running',revision=rev+1,error='')
        save(p/'session.json',s)
        d=p/f"{idx+1:02}_{s['attempts']:02}";d.mkdir()
        try:
            if step in ('fis','reach','terrain','trace','sections','spatial','repair','repair2','parameters','gate','map_plan','gis_export'):
                from .sources import verify
                verify()
            if step in PREP:result=stage(step,values,out,d)
            elif step in ('decision','reports','map_plan','native_terrain','gis_export','mapper','delivery','maps','verify'):
                from .finish import finish
                result=finish(step,values,out,d)
            else:result=compute(step,values,out,d)
            receipt=d/'receipt.json'
            direct={k:s['done'][IDS.index(k)] for k in keys(step,out)}
            save(receipt,dict(step=step,inputs=values,dependencies=direct,upstream=list(s['done']),output=result,completed=utc()))
            s['done'].append(item(receipt));s.update(status='complete' if idx+1==len(IDS) else 'paused',error='')
        except Exception as exc:
            (d/'error.txt').write_text(traceback.format_exc(),encoding='utf8')
            s.update(status='paused',error=f'{exc} ({d.name}/error.txt)')
            raise
        finally:
            s['revision']+=1;save(p/'session.json',s)
