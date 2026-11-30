"""Evaluate the intended use fixed at confirmation against evidence from that edition."""
from .common import finite
from .river_observations import holdout_stages

PURPOSE = {'screening': ('conditional site screening','条件性场地初筛'),
           'comparison': ('comparison of alternatives','方案比较'),
           'review': ('submission for engineering review','提交工程复核')}


def criteria(raw):
    allowed = {'profile','dry_ends','site_geometry','min_freeboard_ft','event','max_residual_ft','rs','basis'}
    if not isinstance(raw,dict) or set(raw)-allowed:
        raise ValueError('Unknown acceptance condition / 验收条件无效')
    result = {}
    for key in ('profile','event','rs','basis'):
        val = raw.get(key,'')
        if not isinstance(val,str) or len(val)> (500 if key=='basis' else 120):
            raise ValueError('Invalid acceptance text / 验收条件文本无效')
        if val.strip():
            result[key] = val.strip()
    for key in ('min_freeboard_ft','max_residual_ft'):
        if key in raw and raw[key] is not None:
            if type(raw[key]) not in (int,float) or not finite(raw[key]) or raw[key]<0:
                raise ValueError('Supply a finite nonnegative limit in ft / 请输入非负有限英尺值')
            result[key] = raw[key]
    for key in ('dry_ends','site_geometry'):
        if key in raw and not isinstance(raw[key],bool):
            raise ValueError('Invalid evidence condition / 资料条件选项无效')
        if raw.get(key):
            result[key] = True
    if ('event' in result) != ('max_residual_ft' in result) or ('rs' in result and 'event' not in result):
        raise ValueError('Specify the observed event and its stage tolerance together / 请同时填写实测事件及水位容差')
    if any(key in result for key in ('min_freeboard_ft','max_residual_ft')) and not result.get('basis'):
        raise ValueError('Give the source for the project limit / 请说明项目阈值的依据')
    return result


def evaluate(summary, events=(), comparison=None, studies=(), quantity_check=None, bank_surveys=()):
    scope = summary.get('configuration',{}).get('production_scope') or {}
    from .validation_plan import score,usable,STATES
    planned=score(summary,events)
    events=usable(events,scope)
    purpose = scope.get('purpose','screening')
    rules = scope.get('criteria')
    if rules is not None:
        rules = criteria(rules)
    from .use_limits import comparison_coverage, control_changes, boundary_limits, boundary_rows
    hyd = summary.get('hydraulics') or {}
    inventory = None
    if studies and (scope.get('delivery_quantity')=='river_stage' or
                    scope.get('delivery_template') == 'between_bridges_v1' and purpose == 'review'):
        from .qa import verified_profiles
        try:
            inventory = verified_profiles(hyd)
        except (ValueError, OSError, KeyError, TypeError):
            pass
    limits = boundary_limits(studies, inventory)
    requested = (rules or {}).get('profile')
    computed = {p['profile_id'] for p in hyd.get('profiles', []) if not requested or p['profile_id'] == requested}
    use_rows = [row for row in boundary_rows(limits) if row['profile'] in computed]
    rows = []
    tool='revision'
    profile=None
    def add(state,en,zh,stations=None):
        row=dict(state=state,en=en,zh=zh)
        if state!='met':
            row['action']=dict(tool=tool,profile=profile,stations=list(stations or []))
        rows.append(row)
    if rules is None:
        add('missing','Set acceptance conditions on an editable edition and confirm before running.',
            '请在可编辑版本设置用途验收条件，确认后计算。')
    else:
        profiles = [p for p in hyd.get('profiles',[]) if not rules.get('profile') or p['profile_id']==rules['profile']]
        if not profiles or not hyd.get('run_id'):
            add('missing','Supply a verified calculation for the selected profile '+str(rules.get('profile',''))+'.',
                '请补充所选工况的可追溯计算结果 '+str(rules.get('profile',''))+'。')
        if scope.get('delivery_template') and scope.get('flow_paths') in ('parallel','bridge','unsteady'):
            add('exceeded','The declared flow paths or structure require a different model scope.',
                '已声明的过流路径、桥梁或非恒定过程超出本模板适用范围。')
        if scope.get('delivery_template') and purpose=='review' and scope.get('flow_paths','unknown')=='unknown':
            add('missing','Confirm a single applicable flow path before engineering review.',
                '提交工程复核前请确认单主过流路径适用。')
        for p in profiles:
            profile=p['profile_id']
            tool='revision'
            name = profile+' · '
            if not finite(p.get('flow_cfs')) or p['flow_cfs']<=0:
                add('missing',name+'Check the discharge.',name+'请核对工况流量。')
            else:
                add('met',name+f"Modeled flow {p['flow_cfs']:g} cfs.",name+f"计算流量 {p['flow_cfs']:g} cfs。")
            if rules.get('dry_ends'):
                wet = (p.get('qa') or {}).get('wet_edges')
                tool='atlas'
                if not isinstance(wet,list):
                    add('missing',name+'Obtain the cross-section end coverage check.',name+'请补各断面端点过水检查。')
                elif wet:
                    stations=', '.join(map(str,wet))
                    add('exceeded',name+'Check floodplain connectivity and extend wetted ends at RS '+stations,
                        name+'请核对漫滩连通性并延伸湿端，RS '+stations,wet)
                else:
                    add('met',name+'All section ends clear the computed water.',name+'各断面端点均高于计算水位。')
            if 'min_freeboard_ft' in rules:
                tool='native'
                value=(p.get('metrics') or {}).get('road_freeboard_ft')
                limit=rules['min_freeboard_ft']
                unit=hyd.get('unit')
                if unit=='US survey foot' and finite(value):
                    value=value*(1200/3937)/.3048
                if not finite(value) or unit not in ('ft','international ft','international foot','US survey foot'):
                    add('missing',name+f'Obtain road crest and headwater on a common datum for the {limit:g} ft limit.',
                        name+f'请补同一基准下的路顶与涵前水位，要求余高至少 {limit:g} ft。')
                else:
                    add('met' if value>=limit else 'exceeded',name+f'Road margin {value:.3f} ft; required ≥ {limit:g} ft.',
                        name+f'道路余高 {value:.3f} ft，要求 ≥ {limit:g} ft。')
        profile=None
        if purpose=='comparison':
            tool='comparison'
            for p in profiles:
                profile = p['profile_id']
                coverage = comparison_coverage(comparison, profile)
                add(coverage['state'], coverage['en'], coverage['zh'], coverage['excluded'])
                use_rows.append(dict(heading=dict(en='Extent of comparison', zh='方案可比范围'),
                                     profile=profile, **coverage))
                for control in control_changes(comparison, profile):
                    add('missing',control['en'],control['zh'],control['control_stations'])
                    use_rows.append(control)
            profile = None
            unpaired = sorted(set((comparison or {}).get('unmatched_previous_profiles', [])) |
                              set((comparison or {}).get('unmatched_current_profiles', [])))
            if not requested and unpaired:
                names = ', '.join(unpaired)
                en, zh = 'No paired calculation for profiles '+names+'.', '以下工况缺少对应计算：'+names+'。'
                add('missing',en,zh)
                use_rows.append(dict(heading=dict(en='Unpaired profiles',zh='缺少配对的工况'),en=en,zh=zh))
        if rules.get('site_geometry'):
            tool='field-feedback' if hyd.get('model_type')=='river' else 'invert-request'
            evidence=summary.get('configuration',{}).get('acceptance_geometry',{})
            documented=evidence.get('documented') is True
            add('met' if documented else 'missing',
                'Site geometry records supplied; verify their applicability.' if documented else
                ('Supply surveyed submerged sections with the survey manifest, originals and datum.' if hyd.get('model_type')=='river'
                 else 'Supply both invert elevations for each opening group with the original source and model datum.'),
                '已提供场地几何记录，请复核适用性。' if documented else
                ('请补水下断面测量、测量清单、原件及高程基准。' if hyd.get('model_type')=='river' else
                 '请逐组补进出口内底高程、原件及模型高程基准。'))
        tool='revision'
        if purpose=='review' and 'max_residual_ft' not in rules and not rules.get('site_geometry'):
            add('missing','Specify field geometry evidence or a held-out stage event and error limit for review.',
                '请为工程复核指定场地几何资料要求，或约定独立实测水位事件及误差。')
        if scope.get('delivery_template') and purpose == 'review':
            if scope['delivery_template'] == 'between_bridges_v1' and not any(r['role']=='holdout' for r in planned):
                tool='observations'
                add('missing','Before solving, register the independent interior station, event, flow profile and stage tolerance.',
                    '请在求解前登记独立内点断面、事件、流量工况和水位容差。')
            if scope['delivery_template'] == 'between_bridges_v1':
                if not rules.get('site_geometry') and not (summary.get('configuration',{}).get('acceptance_geometry') or {}).get('documented'):
                    tool='field-feedback'
                    add('missing','Supply the surveyed channel bed on the model datum for this reach.',
                        '请补该河段同模型基准的水下实测断面。')
                tool = 'sensitivity'
                required = {'mixed': ('upstream', 'downstream'), 'subcritical': ('downstream',),
                            'supercritical': ('upstream',)}.get(hyd.get('flow_regime'))
                if not required:
                    add('missing', 'Verify the native flow regime to identify the controlling boundaries.',
                        '请核对原生流态，以确定需要检验的控制边界。')
                for p in profiles:
                    profile = p['profile_id']
                    for side in required or ():
                        covered = limits.get((profile, side), {}).get('complete', False)
                        en = profile+' · '+side+' boundary '+('tested independently.' if covered else 'needs a single-factor test covering the native sections.')
                        zh = profile+' · '+('上游' if side=='upstream' else '下游')+'边界'+('已完成独立单因素试算。' if covered else '需单独试算，并覆盖本工况原生断面。')
                        add('met' if covered else 'missing', en, zh)
                        use_rows.append(dict(heading=dict(en='Required boundary check', zh='必要边界试算'), profile=profile,
                                             side=side, complete=covered, en=en, zh=zh))
                profile=None
            if scope['delivery_template'] == 'single_culvert_v1':
                proof=summary.get('configuration',{}).get('acceptance_geometry',{}).get('crossing') or {}
                tool='revision'
                add('met' if proof.get('documented') else 'missing',
                    'Crossing control records linked.' if proof.get('documented') else 'Verify the source records for barrel dimensions, length, inverts and road profile.',
                    '涵洞控制参数已关联原件。' if proof.get('documented') else '请核对并关联洞口净尺寸、涵长、涵底及道路控制线原件。')
                for p in profiles:
                    tool='native';profile=p['profile_id']
                    known=finite((p.get('metrics') or {}).get('roadway_flow_software_cfs'))
                    add('met' if known else 'missing',profile+' · '+('Native roadway discharge available.' if known else 'Obtain native roadway discharge.'),
                        profile+' · '+('已有原生道路越流量。' if known else '请补原生道路越流量。'))
                profile=None
        if 'max_residual_ft' in rules:
            tool='observations'
            event,limit=rules['event'],rules['max_residual_ft']
            rs=rules.get('rs')
            selected=[r for r in events if r.get('event')==event and (not rs or same_rs(rs,(r.get('location') or {}).get('rs')))]
            boundaries=[r for r in events if r.get('event')==event and r.get('role')=='boundary'
                        and (not rules.get('profile') or r.get('profile',event)==rules['profile'])]
            selected=[r for r in selected if r.get('role')=='holdout' and r.get('kind') in ('stage','gage_height')
                      and (not rules.get('profile') or r.get('profile',event)==rules['profile'])]
            from .validation_plan import end_stations,station_flows
            native_flows=station_flows(hyd) if hyd.get('model_type')=='culvert' and selected else {}
            ends={p['profile_id']:end_stations(hyd,p,native_flows) for p in profiles}
            def controls_stage(row):
                station=(row.get('location') or {}).get('rs')
                return station is not None and any(same_rs(station,end) for name,stations in ends.items()
                    if row.get('profile') in (None,name) for end in stations)
            selected=[r for r in selected if not controls_stage(r)]
            measured,missing,_=holdout_stages(selected)
            where=event+((' · RS '+rs) if rs else '')
            if missing:
                add('missing',where+' · Supply documented vertical measurement uncertainty for the interior stage.',
                    where+' · 请补充内点实测水位的垂直测量不确定度及其依据。')
            if not measured or len(measured)!=len(selected):
                add('missing',where+f' · Supply comparable independent stages with uncertainty; allowed error {limit:g} ft.',
                    where+f' · 请补可比的独立实测水位及测量不确定度，允许误差 {limit:g} ft。')
            for row in boundaries:
                station=str((row.get('location') or {}).get('rs','?'))
                add('missing' if row.get('issues') else 'met',f'Prescribed boundary RS {station} excluded from scoring.',
                    f'给定边界 RS {station} 已从独立评分中排除。')
            for row in selected:
                if row.get('issues'):
                    problems=', '.join(row['issues'])
                    add('missing',where+' · Resolve '+problems,where+' · 请核实 '+problems)
            if measured:
                for row in measured:
                    if not finite(row.get('observed_ft')) or not finite(row.get('model_ft')):
                        continue
                    station=str((row.get('location') or {}).get('rs','?'))
                    where_at=f"{row.get('date','')} · RS {station} · {row.get('observed_datum','')} · "
                    values=f"{row['observed_ft']*.3048:.4f} / {row['model_ft']*.3048:.4f} m"
                    delta=f"{row['residual_ft']*.3048:+.4f} m"
                    src=str(row.get('source') or '')
                    uncertainty=row.get('uncertainty_ft')
                    verdict=('exceeded' if abs(row['residual_ft'])>limit else
                             'met' if finite(uncertainty) and uncertainty>0 and abs(row['residual_ft'])+uncertainty<=limit else 'missing')
                    add(verdict,
                        where_at+f'Observed / modeled {values}. Modeled minus observed {delta}. Investigation limit {limit*.3048:.3f} m. '+src,
                        where_at+f'实测／计算 {values}。计算减实测 {delta}，调查门槛 {limit*.3048:.3f} m。'+src)
                    rows[-1]['field_check']=dict(rs=station,profile=row.get('profile'),residual_ft=row['residual_ft'],limit_ft=limit)
                peak=max(abs(r['residual_ft']) for r in measured)
                bounded=all(finite(r.get('uncertainty_ft')) and r['uncertainty_ft']>0 and
                            abs(r['residual_ft'])+r['uncertainty_ft']<=limit for r in measured)
                add('exceeded' if peak>limit else 'met' if bounded else 'missing',
                    where+f' · Peak absolute stage error {peak:.3f} ft (limit {limit:g} ft). Acceptance includes vertical uncertainty.',
                    where+f' · 最大绝对水位误差 {peak:.3f} ft（限值 {limit:g} ft）。验收按误差绝对值加垂直测量不确定度判断。')
    if scope.get('calibration_dates') and not any(r['role']=='holdout' for r in planned) and purpose=='review':
        add('missing','Reserve a replacement independent event before claiming field performance.',
            '需另行登记独立验证事件，才能评价现场表现。')
    for result in planned:
        if result['role']!='holdout':continue
        state=result['state'];prefix=result['event']+' · '+result['date']+' · RS '+result['rs']+' · '
        tool='observations';profile=result['profile']
        add('met' if state=='WITHIN' else 'exceeded' if state=='EXCEEDED' else 'missing',
            prefix+STATES[state][0],prefix+STATES[state][1],[result['rs']])
        if finite(result.get('residual_ft')):
            rows[-1]['field_check']=dict(rs=result['rs'],profile=result['profile'],residual_ft=result['residual_ft'],limit_ft=result['tolerance_ft'])
    target=scope.get('delivery_quantity')
    quantity_rows=[]
    banks={}
    if target in ('river_stage','overbank_split') and hyd.get('unit')=='international ft' and hyd.get('raw_hdf') and hyd.get('raw_controller'):
        from .bank_coverage import sides
        try:banks=sides(hyd)
        except (KeyError,IndexError,OSError,ValueError,TypeError):pass
    if target:
        from .delivery_quantity import assessment
        for p in hyd.get('profiles',[]):
            if p.get('profile_id') not in computed:continue
            quantity=assessment(target,summary,p,planned,limits,studies,quantity_check)
            if target in ('river_stage','overbank_split') and quantity['state']=='met':
                checked=banks.get(p['profile_id'])
                if not checked or any(r['status']!='DRY' for r in checked):
                    quantity['state']='missing'
                    quantity['en']+=' Confirm both floodplain limits before adopting this result.'
                    quantity['zh']+=' 采用本结果前请先核实两岸漫滩覆盖。'
            for field in bank_surveys:
                if target in ('river_stage','overbank_split') and field['profile']==p['profile_id'] and field['pending']:
                    if quantity['state']=='met':quantity['state']='missing'
                    quantity['en']+=' '+field['en'];quantity['zh']+=' '+field['zh']
            quantity_rows.append(quantity)
            if target in ('river_stage','headwater'):
                tool='rescore-stages' if any(r['role']=='holdout' and r['profile']==p['profile_id'] for r in planned) else 'revision'
            else:
                tool='quantity-return' if scope.get('quantity_protocol',{}).get('profile')==p['profile_id'] else 'revision'
            profile=p['profile_id']
            add(quantity['state'],quantity['en'],quantity['zh'])
    state = ('REVISE' if any(r['state']=='exceeded' for r in rows) else
             'NEED_EVIDENCE' if any(r['state']=='missing' for r in rows) else 'CONDITIONS_MET')
    labels = {'REVISE':('Revise before intended-use delivery','修订后再按约定用途交付'),
              'NEED_EVIDENCE':('Collect evidence before intended-use delivery','补齐资料后再按约定用途交付'),
              'CONDITIONS_MET':('Purpose conditions met','已满足约定的用途条件')}
    allowed=PURPOSE[purpose]
    localized=any(r.get('stations') or r.get('excluded') or r.get('control_stations') for r in use_rows)
    from .evidence_extent import build
    evidence=build(summary,dict(purpose=purpose,criteria=rules),planned,quantity_rows,banks)+list(bank_surveys)
    return dict(state=state,purpose=purpose,criteria=rules,rows=rows,use_limits=use_rows,evidence_extent=evidence,
                en=labels[state][0]+' · '+allowed[0]+(' · See the station-specific limits.' if localized else ''),
                zh=labels[state][1]+' · '+allowed[1]+(' · 请按断面适用范围引用。' if localized else ''),
                note_en='Apply the hydraulic QA limitations and verify the matching packages before release. Open items may be shared for diagnostic review.',
                note_zh='交付前须核对水力 QA 的适用限制和对应交付包。有未闭合事项时，可转交诊断资料供复核。')


def geometry_record(geometry,answers,sources):
    """Only explicit, source-linked records survive input compilation."""
    from .river_observations import datum
    if geometry.get('model_type')=='river':
        survey=geometry.get('channel_geometry_basis') in ('combined_survey_and_dem','surveyed_channel')
        records=[s for s in geometry.get('provenance',[]) if isinstance(s,dict) and s in sources
                 and s.get('role') in ('survey_manifest','survey_source')]
        documented=False
        if survey and {s['role'] for s in records}=={'survey_manifest','survey_source'}:
            from .common import ROOT,intact,read
            manifests=[s for s in records if s['role']=='survey_manifest']
            if len(manifests)==1 and intact(records):
                original=read(ROOT/manifests[0]['path'])['geometry']
                def profiles(g):
                    return [[r.get(k) for k in ('rs','station_ft','elevation_ft','cutline_xy')]
                            for r in g.get('cross_sections',[])]
                documented=(bool(original.get('cross_sections')) and profiles(geometry)==profiles(original)
                            and datum(geometry.get('vertical_datum'))==datum(original.get('vertical_datum')))
        return dict(documented=documented,records=records)
    model_datum=datum(geometry.get('vertical_datum'))
    evidence=[]
    groups=(geometry.get('structure') or {}).get('groups') or []
    for i,group in enumerate(groups):
        for field in ('us_invert_ft','ds_invert_ft'):
            answer=answers.get(f'g.structure.groups.{i}.{field}',{})
            record=answer.get('candidate_record') or {}
            source=record.get('source')
            if (answer.get('evidence_class')=='reported' and source and source in sources and
                finite(group.get(field)) and group[field]==record.get('value') and
                model_datum not in ('','UNKNOWN','UNSPECIFIED','NONE','LOCAL') and datum(record.get('datum'))==model_datum):
                evidence.append(source)
    return dict(documented=bool(groups) and len(evidence)==2*len(groups),records=evidence)


def same_rs(a,b):
    try:
        return float(a)==float(b)
    except (TypeError,ValueError):
        return str(a)==str(b)
