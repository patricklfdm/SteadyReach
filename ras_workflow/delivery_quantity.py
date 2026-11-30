"""Evidence needed for one requested hydraulic result on a frozen edition."""
from .common import finite
from .revision_inputs import station_key

# Labels and requirements are also included in the pre-run assessment.
REQUIREMENTS = {
    'river_stage': ('river','High-flow reach stages','高流量河段水位',
        'Survey the event bed and floodplain extent. Reserve two interior stages on the model datum with uncertainty. Check steady conditions, boundary sensitivity and spacing.',
        '核实事件河床和漫滩范围，预留两处同基准且有精度记录的内点水位。核查恒定流适用性、边界敏感性和断面加密。'),
    'overbank_split': ('river','Overbank flow split','漫滩分流',
        'Obtain a simultaneous independent branch and total discharge at the identified section, with the opening survey and measurement uncertainty.',
        '补相同断面、同一时刻的独立分股与总流量、开口测量和测流精度。'),
    'headwater': ('culvert','Approach water level','涵前水位',
        'Tie the inlet, outlet, approach, exit and road crest to the event datum. Reserve the observed approach stage separately from tailwater and flow.',
        '将涵底、进出流断面与路面低点联测到事件基准。尾水和流量作为输入，涵前水位单独留作核验。'),
    'overtopping': ('culvert','Road overtopping occurrence','道路是否漫顶',
        'Obtain a dated wet or dry observation at the surveyed low crest during the modeled event, with timing and elevation accuracy.',
        '补同期路面低点的过水或未过水原始记录、路面高程、发生时刻及精度。'),
    'road_flow': ('culvert','Road discharge','道路越流量',
        'Obtain same-event independent road and total discharges with uncertainty. Preserve the method of any reconstruction.',
        '补同事件的独立道路流量、总流量和精度；保留反算资料的方法。'),
}


def validate(value, model_type=None):
    if value is not None and (not isinstance(value,str) or value not in REQUIREMENTS or
                              model_type and model_type != REQUIREMENTS[value][0]):
        raise ValueError('Select a delivery quantity for this model / 请选择与模型匹配的交付量')
    return value


def assessment(target, summary, profile, planned, limits, studies, field_check=None):
    """Assess point comparisons independently of the remaining intended-use checks."""
    model, en, zh, need_en, need_zh = REQUIREMENTS[target]
    name = profile['profile_id']
    label = f'{name} · {en}. '
    caption = f'{name} · {zh}。'
    rows = [r for r in planned if r['profile']==name and r['role']=='holdout']
    if target=='headwater':
        station=profile.get('headwater_rs')
        rows=[r for r in rows if station is not None and r['rs']==station_key(station)]
    state='missing'
    if target in ('river_stage','headwater'):
        minimum = 2 if target=='river_stage' else 1
        groups={}
        for r in rows:
            groups.setdefault((r['event'],r['date']),set())
            if r['state']=='WITHIN':
                groups[r['event'],r['date']].add(r['rs'])
        complete=bool(groups) and all(len(v)>=minimum for v in groups.values()) and all(r['state']=='WITHIN' for r in rows)
        if any(r['state']=='EXCEEDED' for r in rows):
            state='exceeded'
        elif complete:
            coverage=(profile.get('qa') or {}).get('wet_edges')
            config=summary.get('configuration') or {}
            geom=config.get('acceptance_geometry') or {}
            documented=geom.get('documented') is True
            if target=='headwater':
                crossing=geom.get('crossing') or {}
                verified_controls=bool(crossing.get('groups')) and crossing.get('missing')==[]
            else:
                regime=summary['hydraulics'].get('flow_regime')
                sides={'subcritical':['downstream'],'mixed':['upstream','downstream']}.get(regime,[])
                boundaries=[limits.get((name,side),{}) for side in sides]
                converged=next((r for s in reversed(studies or []) for r in
                    (s.get('convergence') or {}).get('rows',[]) if r.get('profile')==name),{})
                verified_controls=(config.get('production_scope',{}).get('flow_paths')=='single' and bool(boundaries)
                                   and all(b.get('complete') and not b.get('affected') for b in boundaries)
                                   and converged.get('status')=='STABLE_AT_REVIEW_THRESHOLD')
            if documented and coverage==[] and verified_controls:
                state='met'
        count=max((len(v) for v in groups.values()),default=0)
        label+=f'{count} qualifying station(s) in the best-covered event. '
        caption+=f'覆盖最完整的事件有 {count} 处满足测点误差门槛。'
        if state=='met':
            need_en='Station comparisons and numerical checks passed for the registered event. Review the remaining project conditions and timing before adoption.'
            need_zh='登记事件的测点对比及数值核查通过。采用前请核对其余用途条件与事件时序。'
    else:
        q=(profile.get('metrics') or {}).get('roadway_flow_software_cfs')
        if target in ('road_flow','overtopping') and finite(q):
            label+=f'Native road flow {q:g} cfs. '
            caption+=f'原生道路越流量 {q:g} cfs。'
        if field_check and field_check['kind']==target and field_check['profile']==name:
            state=field_check['state']
            label+=field_check['en']+' '
            caption+=field_check['zh']
            config=summary['configuration']
            geom=config.get('acceptance_geometry') or {}
            located=geom.get('documented') is True
            if model=='culvert':
                crossing=geom.get('crossing') or {}
                located=located and bool(crossing.get('groups')) and crossing.get('missing')==[]
            if state=='met' and located and config['production_scope'].get('flow_paths')=='single':
                need_en='Comparison applies only to this quantity, station and event.'
                need_zh='对比仅适用于本交付量、断面和事件。'
            elif state=='met':
                state='missing'
                need_en='Local reading agrees. Confirm the surveyed flow path and geometry before delivery.'
                need_zh='本测点一致。交付前须核实过流路径和实测几何。'
        else:
            label+='Independent field comparison pending. '
            caption+='独立现场核验待完成。'
    details={}
    if field_check and field_check['kind']==target and field_check['profile']==name:
        for k in ('event','date','location','observed_wet','modeled_cfs','total_method','observed_at','flow_at','source'):
            if field_check.get(k) is not None:details[k]=field_check[k]
        location=field_check.get('location') or {}
        where=' · '.join(str(x) for x in (field_check.get('event'),field_check.get('date'),('RS '+str(location['rs'])) if 'rs' in location else None) if x)
        label+=where+' · ';caption+=where+' · '
    return dict(**details,state=state,quantity=target,profile=name,heading=dict(en='Selected delivery quantity',zh='所选交付量'),
                en=label+need_en,zh=caption+need_zh)
