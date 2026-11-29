"""Describe exactly which quantity has independent field support for a computed edition."""
from .common import finite
from .validation_plan import STATES


def build(summary, decision, scored):
    hyd = summary.get('hydraulics') or {}
    config = summary.get('configuration') or {}
    purpose = decision['purpose']
    records = []
    def add(quantity, state, profile, station, en, zh, event=None, **detail):
        records.append(dict(quantity=quantity, state=state, profile=profile, station=station,event=event,
                            run=hyd.get('run_id'), purpose=purpose,
                            heading=dict(en='Evidence for intended use', zh='用途与证据范围'), en=en, zh=zh,**detail))

    for p in hyd.get('profiles', []):
        name = p.get('profile_id')
        if not name or (decision.get('criteria') or {}).get('profile') not in (None, name):
            continue
        flow = p.get('flow_cfs')
        caption = f'{name} ({flow:g} cfs)' if finite(flow) else name
        points = [r for r in scored if r['profile']==name and r['role']=='holdout' and r['state'] not in ('BOUNDARY','CALIBRATION')]
        if not points:
            add('stage','NO_REGISTERED_HOLDOUT',name,None,
                caption+' · No independently scored stage under a frozen station and event protocol.',
                caption+' · 尚无按冻结断面与事件方案独立评分的水位。')
        for r in points:
            q=r.get('flow_cfs')
            location_flow=f'{name} ({q:g} cfs)' if finite(q) else name
            site = f"{location_flow} · {r['event']} · {r['date']} · RS {r['rs']}"
            en,zh = STATES[r['state']]
            delta = r.get('residual_ft')
            uncertainty = r.get('uncertainty_ft')
            comparison = f" Δ {delta:+.3f} ft / ±{r['tolerance_ft']:g} ft." if finite(delta) else ''
            if finite(uncertainty):
                comparison += f" u = {uncertainty:g} ft."
            add('stage',r['state'],name,r['rs'],site+' · Stage: '+en+'.'+comparison,
                site+' · 水位：'+zh+'。'+comparison,event=r['event'],date=r['date'],flow_cfs=q,
                residual_ft=delta,uncertainty_ft=uncertainty,tolerance_ft=r['tolerance_ft'])
        if (hyd.get('model_type') or config.get('model_type'))=='culvert':
            known=finite((p.get('metrics') or {}).get('roadway_flow_software_cfs'))
            add('road_flow','MODELED_ONLY' if known else 'MISSING_NATIVE',name,None,
                caption+(' · Computed road flow. Field verification requires an independent road-flow record.' if known else ' · Road flow unknown. Obtain the native output before interpreting overtopping.'),
                caption+(' · 已有计算道路越流量。实测核验还需独立道路越流记录。' if known else ' · 道路越流量未知，判断漫顶前须取得原生输出。'))
        elif (hyd.get('model_type') or config.get('model_type'))=='river':
            add('overbank_split','NO_INDEPENDENT_SPLIT',name,None,
                caption+' · To validate a floodplain split, obtain branch discharges at the same flow and section.',
                caption+' · 核验漫滩分流比例须取得同流量、同断面的分股流量。')
    return records
