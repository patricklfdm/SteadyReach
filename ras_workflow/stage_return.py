"""Attach reserved interior measurements to an existing native calculation."""
import csv
import io
from . import common as c
from .river_observations import COLUMNS, parse
from .survey_events import profile_rows, merge_holdouts
from .validation_plan import score, station_flows
from .event_timing import FIELDS


def accepted(text,summary):
    raw=parse(text)
    scope=summary['configuration'].get('production_scope') or {}
    plan=[r for r in scope.get('validation_plan',[]) if r['role']=='holdout' and r['date'] not in scope.get('calibration_dates',[])]
    buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=[*COLUMNS,*FIELDS,'profile'])
    writer.writeheader()
    for row in raw:
        profiles={r['profile'] for r in plan if (r['event'],r['date'])==(row['event'],row['date'])}
        if len(profiles)!=1 or row['role']!='holdout' or row['kind'] not in ('stage','gage_height'):
            raise ValueError('Return one reserved stage per row for a uniquely registered event/profile / 请按算前登记的唯一事件工况回传独立水位')
        writer.writerow(dict(row,profile=next(iter(profiles))))
    rows=profile_rows(buf.getvalue(),summary,'stage_return.csv')
    hyd=summary['hydraulics'];flows=station_flows(hyd)
    scored=score(summary,rows,flows)
    for row in rows:
        rs=(row.get('location') or {}).get('rs')
        matches=[r for r in scored if (r['profile'],r['rs'],r['event'],r['date'])==(row['profile'],rs,row['event'],row['date'])]
        if len(matches)==1 and matches[0].get('steady_window',{}).get('code') not in (None,'SUPPORTED'):
            finding=matches[0]['steady_window']
            raise ValueError(finding['en']+' / '+finding['zh'])
        if row.get('issues') or len(matches)!=1 or matches[0]['count']!=1 or matches[0]['state'] in ('BOUNDARY','CALIBRATION'):
            raise ValueError('Check station, role, datum, observation and discharge times, and independent measurement methods / 请核对测点、用途、基准、观测与测流时刻及独立测量方法 '+str(row.get('issues') or rs))
    return rows


def supplement(existing, incoming):
    """An uncertainty may arrive later. A changed field reading needs its own edition."""
    for new in incoming:
        for old in existing:
            if (old.get('role')=='holdout' and (old.get('location') or {}).get('rs')==(new.get('location') or {}).get('rs')
                    and all(old.get(k)==new.get(k) for k in ('event','date','profile'))):
                for key in ('observed_ft','uncertainty_ft'):
                    if c.finite(old.get(key)) and (not c.finite(new.get(key)) or abs(old[key]-new[key])>1e-6):
                        raise ValueError('Preserve the scored observation. Submit a corrected reading on a separate revision / 请在独立修订版提交更正的读数或精度')
                for key in ('observed_at','flow_at','measurement_method','total_method','flow_cfs'):
                    if old.get(key) not in (None,'','unknown') and old[key]!=new.get(key):
                        raise ValueError('Keep the original observation time, method and flow. Submit corrections on a separate revision / 请在独立修订版更正原观测时刻、方法或流量')
    return merge_holdouts(existing,incoming)


def merge(summary,ref,existing,returns):
    rows=list(existing);sources=[]
    for record in returns:
        if record['summary']!=ref or not c.intact([record['csv']]):
            raise ValueError('Restore the matching stage-return file and calculation / 请恢复本版水位回传原件')
        text=(c.ROOT/record['csv']['path']).read_text(encoding='utf-8-sig')
        rows=supplement(rows,accepted(text,summary))
        sources.append(record['csv'])
    return rows,sources


def attach(key,body):
    from . import app_core as core
    from .river_review_report import collect
    model=core.model(key);core.require_idle(model)
    ref=model.get('summary')
    if not ref or model['revision']!=body.get('revision') or ref['sha256']!=body.get('summary_hash') or not c.intact([ref]):
        raise ValueError('Reopen the current result / 请重新打开当前结果')
    summary=c.read(c.ROOT/ref['path']);text=body['csv']
    incoming=accepted(text,summary)
    current,_=collect(c.ROOT/ref['path'],summary)
    prior=current.get('events',[])
    scope=summary['configuration'].get('production_scope') or {}
    for row in incoming:
        rs=row['location']['rs']
        plan=next(p for p in scope['validation_plan'] if p['role']=='holdout' and p['rs']==rs and
                  all(p[k]==row[k] for k in ('profile','date','event')))
        if not plan.get('window_start') and not any(old.get('role')=='holdout' and
                (old.get('location') or {}).get('rs')==rs and all(old.get(k)==row.get(k) for k in
                ('profile','date','event','observed_ft','uncertainty_ft','flow_cfs','source')) for old in prior):
            raise ValueError('Reserve a time window in a new edition before scoring a new reading / 新实测需在独立版本预留比对时段')
    supplement(prior,incoming)
    import hashlib
    payload=text.encode('utf8');digest=hashlib.sha256(payload).hexdigest()
    path=core.folder(key)/'observations'/digest/'stage_return.csv'
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if c.sha(path)!=digest:raise ValueError('Saved source fingerprint mismatch')
    else:path.write_bytes(payload)
    record=dict(summary=ref,csv=c.item(path,'returned_stage_observations'))
    history=model.setdefault('scored_stage_returns',[])
    changed=record not in history
    if changed:
        history.append(record);model['exports_need_refresh']=True;model['revision']+=1
        core.persist(model,'RESCORE_OBSERVATIONS',dict(rows=len(incoming),run_id=summary['hydraulics']['run_id']))
    return dict(run=summary['hydraulics']['run_id'],rows=len(incoming),native=summary['hydraulics']['raw_hdf'],
                changed=changed,solver_runs=0,exports_need_refresh=bool(model.get('exports_need_refresh')))
