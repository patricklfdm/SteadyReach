"""Assess the original discharge series across the registered reach/event interval."""
from datetime import timedelta
from functools import lru_cache
import math
from . import common as c
from .event_timing import instant
from .revision_inputs import station_key

REASONS={
    'NEED_SERIES':('Attach a discharge series and document the station transfer and travel time.',
                   '补事件流量过程、测站位置传递依据与河段传播时间。'),
    'NO_COVERAGE':('Obtain a series bracketing the transferred window and preceding travel time.',
                   '补齐覆盖传递后时段及前置传播时间的过程线。'),
    'TIME_GAP':('Recover finer or missing observations across the event window.',
                '补齐事件时段缺测值或更密的测站记录。'),
    'FLOW_CHANGED':('Discharge departed from the registered steady range. Check flood timing or another event.',
                    '流量超出预留的恒定范围，请核实洪峰传播或另选事件。'),
    'SUPPORTED':('The registered series meets the sampling and discharge bounds for this window.',
                 '所用过程线在登记窗口内满足采样间隔和流量变化条件。')
}

def controls(raw):
    out={}
    for k in ('event','date','rs','basis'):
        value=raw.get(k)
        if not isinstance(value,str) or not value.strip() or len(value)>500:raise ValueError('Supply the survey event, station and transfer basis / 请填写事件、断面和传递依据')
        out[k]=value.strip()
    from datetime import date
    out['date']=date.fromisoformat(out['date']).isoformat()
    out['rs']=station_key(out['rs'])
    for k in ('lag_minutes','travel_minutes','max_gap_minutes','max_deviation_pct'):
        value=raw.get(k)
        if not c.finite(value) or (k!='lag_minutes' and value<=0) or (k=='max_deviation_pct' and value>=100) or abs(value)>525600:
            raise ValueError('Check the signed lag, positive travel time, sampling gap and percent band / 请核实传递时差、传播时间、最大采样间隔及百分比范围')
        out[k]=value
    return out


def identity(source):
    spec=source.get('comparison') or {}
    return source['profile'],spec.get('event'),spec.get('date'),spec.get('rs')


@lru_cache(maxsize=4)
def timed_samples(raw):
    from .method_review import samples
    _,_,values=samples(raw)
    return sorted(values.items())


def assessment(scope,spec,flow):
    if not spec.get('series_required'):return None
    key=(spec['profile'],spec['event'],spec['date'],spec['rs'])
    source=next((s for s in scope.get('event_series',[]) if identity(s)==key),None)
    def finding(code,**details):
        en,zh=REASONS[code]
        return dict(code=code,en=en,zh=zh,**details)
    if not source or not spec.get('window_start') or not c.finite(flow) or flow<=0:return finding('NEED_SERIES')
    rule=controls(source['comparison'])
    ref=source['source']
    raw=c.safe_path(c.ROOT,ref['path']).read_bytes()
    from hashlib import sha256
    if sha256(raw).hexdigest()!=ref['sha256'] or source['source_sha256']!=ref['sha256']:
        raise ValueError('Restore the original registered hydrograph / 请恢复已登记的过程线原件')
    start=instant(spec['window_start'])-timedelta(minutes=rule['lag_minutes']+rule['travel_minutes'])
    end=instant(spec['window_end'])-timedelta(minutes=rule['lag_minutes'])
    points=timed_samples(raw)
    from bisect import bisect_left,bisect_right
    a=bisect_right(points,start,key=lambda p:p[0])-1
    b=bisect_left(points,end,key=lambda p:p[0])
    details=dict(station=source['station'],source_sha256=ref['sha256'],window_start=start.isoformat(),
                 window_end=end.isoformat(),flow_cfs=flow,controls=rule)
    if a<0 or b==len(points):return finding('NO_COVERAGE',**details)
    window=points[a:b+1]
    gap=max((q[0]-p[0]).total_seconds()/60 for p,q in zip(window,window[1:]))
    deviation=max(abs(q-flow)/flow*100 for _,q in window)
    details.update(samples=len(window),longest_gap_minutes=gap,range_cfs=[min(q for _,q in window),max(q for _,q in window)],
                   max_deviation_pct=deviation)
    code='TIME_GAP' if gap>rule['max_gap_minutes'] else 'FLOW_CHANGED' if deviation>rule['max_deviation_pct'] and not math.isclose(deviation,rule['max_deviation_pct']) else 'SUPPORTED'
    result=finding(code,**details)
    lo,hi=details['range_cfs']
    for lang in ('en','zh'):
        result[lang]+=f" {source['station']} · {start.isoformat()} – {end.isoformat()} · {lo:g}–{hi:g} cfs."
    return result


def assessments(scope,profiles):
    flows={p.get('id',p.get('profile_id')):p.get('flow_cfs') for p in profiles}
    rows=[*scope.get('validation_plan',[]),scope.get('quantity_protocol') or {}]
    return [(r,assessment(scope,r,flows.get(r['profile']))) for r in rows
            if r.get('series_required') and r.get('role','holdout')=='holdout']
