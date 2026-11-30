"""Describe exactly which quantity has independent field support for a computed edition."""
from .common import finite
from .validation_plan import STATES


def build(summary, decision, scored, selected=(),bank_rows=None):
    hyd = summary.get('hydraulics') or {}
    config = summary.get('configuration') or {}
    purpose = decision['purpose']
    records = []
    bank_rows=bank_rows or {}
    def add(quantity, state, profile, station, en, zh, event=None, **detail):
        records.append(dict(quantity=quantity, state=state, profile=profile, station=station,event=event,
                            run=hyd.get('run_id'), purpose=purpose,
                            heading=dict(en='Evidence for intended use', zh='用途与证据范围'), en=en, zh=zh,**detail))

    for p in hyd.get('profiles', []):
        name = p.get('profile_id')
        if not name or (decision.get('criteria') or {}).get('profile') not in (None, name):
            continue
        flow = p.get('flow_cfs')
        chosen={r['quantity']:r for r in selected if r['profile']==name}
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
            window=r.get('steady_window') or {}
            add('stage',r['state'],name,r['rs'],(site+' · Stage: '+en+'.'+comparison+' '+window.get('en','')).rstrip(),
                (site+' · 水位：'+zh+'。'+comparison+' '+window.get('zh','')).rstrip(),event=r['event'],date=r['date'],flow_cfs=q,
                residual_ft=delta,uncertainty_ft=uncertainty,tolerance_ft=r['tolerance_ft'])
        if (hyd.get('model_type') or config.get('model_type'))=='culvert':
            metrics=p.get('metrics') or {}
            road=metrics.get('roadway_flow_software_cfs')
            known=finite(road) and 0<=road<1e20
            if 'road_flow' not in chosen:
                add('road_flow','MODELED_ONLY' if known else 'MISSING_NATIVE',name,None,
                caption+(' · Computed road flow. Field verification requires an independent road-flow record.' if known else ' · Road flow unknown. Obtain the native output before interpreting overtopping.'),
                caption+(' · 已有计算道路越流量。实测核验还需独立道路越流记录。' if known else ' · 道路越流量未知，判断漫顶前须取得原生输出。'))
            if 'overtopping' not in chosen:
                add('overtopping','MODELED_ONLY' if known else 'MISSING_NATIVE',name,None,
                    caption+' · Road wet/dry: '+(('modeled wet' if road>0 else 'modeled dry') if known else 'unknown')+'. Seek a dated road observation.',
                    caption+' · 路面干湿：'+(('计算过水' if road>0 else '计算未过水') if known else '未知')+'。需同期现场记录。')
            if 'headwater' not in chosen:
                station=p.get('headwater_rs')
                from .revision_inputs import station_key
                hw=[r for r in points if station is not None and r['rs']==station_key(station)]
                state=next((s for s in ('EXCEEDED','PENDING','WITHIN') if any(r['state']==s for r in hw)),None)
                add('headwater',state or 'NO_REGISTERED_HOLDOUT',name,station,
                    caption+' · Approach stage: '+(STATES[state][0]+'.' if state else 'reserve an independent approach-stage mark.'),
                    caption+' · 涵前水位：'+(STATES[state][1]+'。' if state else '需独立的进口接近断面水位。'))
            balance=(p.get('qa') or {}).get('flow_balance_residual_cfs')
            barrel=metrics.get('culvert_total_flow_cfs')
            checked=known and finite(balance) and abs(balance)<1e20 and all(finite(v) and 0<=v<1e20 for v in (barrel,flow))
            derived=p.get('culvert_total_flow_basis')=='DERIVED_Q_TOTAL_MINUS_OBSERVED_Q_WEIR'
            note_en='barrel flow derived by subtraction' if derived else 'computed flow components'
            note_zh='涵管流量由差值推导' if derived else '计算流量分项核对'
            add('crossing_balance',('DERIVED_BALANCE' if derived else 'COMPUTED') if checked else 'MISSING_COMPONENT',name,None,
                caption+' · Crossing flow balance: '+(f'{balance:+.3f} cfs ({note_en}).' if checked else 'unknown; obtain total, barrel and roadway flows.'),
                caption+' · 整处流量平衡：'+(f'{balance:+.3f} cfs（{note_zh}）。' if checked else '未知，需同时取得总流量、涵管流量和道路流量。'))
        elif (hyd.get('model_type') or config.get('model_type'))=='river' and 'overbank_split' not in chosen:
            add('overbank_split','NO_INDEPENDENT_SPLIT',name,None,
                caption+' · To validate a floodplain split, obtain branch discharges at the same flow and section.',
                caption+' · 核验漫滩分流比例须取得同流量、同断面的分股流量。')
        for q in chosen.values():
            records.append(dict(q,run=hyd.get('run_id'),purpose=purpose,flow_cfs=flow))
        if 'river_stage' in chosen or 'overbank_split' in chosen:
            from .bank_coverage import summary_row
            records.append(summary_row(hyd,name,bank_rows.get(name)))
    return records
