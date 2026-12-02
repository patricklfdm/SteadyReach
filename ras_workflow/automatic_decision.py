"""Engineer-facing disposition for one bounded native review and its selected result."""
from .common import ROOT, intact, item, read, rel, save, unique_id


LABELS = {
    'CONTROL': ('Check the bed and same-event water level at the control sections', '核对控制断面的水下河床和同期水位'),
    'SPLIT': ('Verify floodplain connectivity and side-specific flow at high water', '核实高水时漫滩连通性及单侧流量'),
    'ENDS': ('Extend the surveyed floodplain or resolve barriers at the remaining wet ends', '补充仍过水一侧的地形或核实阻水边界'),
    'BED': ('Verify submerged bed elevations at the reported flow', '补测目标流量控制段的水下床面'),
    'STRUCTURE': ('Verify the assumed crossing measurements', '复测采用估计值的涵洞及道路参数'),
    'SPACING': ('Resolve local stage changes in the nested spacing test', '核实两级加密中水位仍变化的区段'),
    'RANGE': ('Constrain the sensitive input using site observations', '用现场观测约束敏感参数'),
    'COVERAGE': ('Obtain the missing overbank output for the selected profiles', '补齐相关工况的漫滩分流输出'),
    'UNKNOWN': ('Inspect the native messages with unresolved meanings', '逐条复核其余原生提示'),
    'NATIVE': ('Supply editable geometry before making native-model revisions', '修订导入模型前需取得可编辑且有来源的几何'),
    'GROUP_TABLE': ('Reconcile the native culvert table with the HDF before using group results', '核对涵洞原生表与 HDF 差异后，再引用涵孔结果'),
    'SHIFT': ('Check observed water levels or side flows where two plausible geometries disagree', '用实测水位或侧向流量核实两个合理几何产生差异的位置'),
    'LIMIT': ('The terrain search reached its computation limit. Inspect the alternatives and unresolved controls', '地形搜索已达计算上限，请核对各方案和仍未确定的控制条件'),
}
GRADES = {
    'INVALID': ('Native result requires correction', '原生结果需要修复'),
    'OPEN_GEOMETRY': ('Geometry remains open', '过流几何仍待解决'),
    'EVIDENCE_REQUIRED': ('Field evidence or engineering interpretation required', '需补资料或工程判读'),
    'SCREENING_REVIEW': ('Ready for conditional screening review', '可提交条件性初筛复核'),
    'PURPOSE_REVIEW': ('Ready for intended-use engineering review', '可按约定用途提交工程师验收'),
}


STOP_REASONS = {
    'NATIVE_ERROR': ('Correct the native errors before hydraulic review.', '先修复原生计算错误，再复核水力结果。'),
    'SEARCH_LIMIT': ('The confirmed terrain trial limit was reached. Review the remaining issues before extending the search.', '已达到本次确认的地形试算上限，可依据剩余问题决定是否扩大搜索。'),
    'NO_FURTHER_ELIGIBLE_GEOMETRY': ('No further geometry change fitted the permitted terrain and protected sections.', '现有地形和受保护断面范围内，已无可采用的几何修正。'),
    'MISSING_EVIDENCE_OR_INTERPRETATION': ('Further use requires the evidence or engineering decisions listed below.', '进一步使用需补齐下列证据或完成相应工程判读。'),
    'READY_FOR_ENGINEER': ('The available checks are complete for engineering review.', '当前可执行的检查已完成，可交工程师复核。'),
}


def locations(records):
    from .revision_inputs import station_key
    return sorted({station_key(row['rs']) for row in records if row.get('rs') is not None}, key=float, reverse=True)


def comparable_decision(decision):
    # Native tables can label the same station as both "600" and "600.00".
    # Older sealed receipts preserve their original spelling for portable evidence.
    return dict(decision,findings=[dict(f,stations=locations([dict(rs=rs) for rs in f['stations']]))
                                   for f in decision['findings']])


def decide(model, selected_model, ranked, geometry, sensitivity, spacing, state, auth):
    from .report_data import collect
    first = ranked[0]
    data = collect(ROOT/first['summary']['path'])
    purpose = data['purpose_decision']
    hyd = data['summary']['hydraulics']
    findings = []
    def add(code, details='', stations=()):
        en, zh = LABELS[code]
        findings.append(dict(code=code, en=en, zh=zh, details=details, stations=list(stations)))

    messages = first['messages']
    m = first['metrics']
    if m['wet_ends']:
        wet = sorted({str(row['rs']) for row in data['sections'] if any(
            min(row['elevation_ft'][0],row['elevation_ft'][-1]) < p['wse_ft'] for p in row['profiles'].values())},key=float,reverse=True)
        add('ENDS', str(m['wet_ends']), wet)
    elif messages.get('edge'):
        add('ENDS', stations=locations(messages['edge']))
    if messages.get('control'):
        add('CONTROL', stations=locations(messages['control']))
    if first['missing_shares']:
        add('COVERAGE', ', '.join(first['missing_shares']))
    if messages.get('divided') or first['jumps']:
        stations = locations(messages.get('divided', [])+[dict(rs=j[k]) for j in first['jumps'] for k in ('upstream','downstream')])
        add('SPLIT', stations=stations)
    if messages.get('other'):
        add('UNKNOWN', ', '.join(sorted({v['code'] for v in messages['other']})), locations(messages['other']))
    if hyd.get('channel_geometry_basis')=='conditional_surface_dem':
        add('BED')
    if hyd.get('model_type') != 'river':
        raw=data['summary'].get('automatic_native_outputs') or {}
        if (not data['summary'].get('native_supplement') or raw.get('status')=='COMPLETE_WITH_DIFFERENCES'):
            add('GROUP_TABLE', raw.get('error',''))
        receipt = model.get('run_confirmation')
        if receipt and intact([receipt]):
            ref = read(ROOT/receipt['path']).get('review')
            if ref and intact([ref]):
                fields = [f['key'] for f in read(ROOT/ref['path']).get('fields', [])
                          if f.get('evidence_class') in ('assumed','estimated','inferred','terrain_derived')
                          and f['key'].startswith('g.structure.') and
                          any(term in f['key'] for term in ('invert','length','opening','span','rise','road','loss','blocked'))]
                if fields:
                    add('STRUCTURE', ', '.join(fields))
    if model.get('native_review') and (m['wet_ends'] or messages.get('control') or messages.get('spacing')):
        add('NATIVE')
    response = []
    if sensitivity:
        response = sensitivity['measurement_priorities']
        for row in response:
            if row['priority']=='SENSITIVE_IN_TESTED_RANGE':
                add('RANGE', f"{row.get('parameter_path',row['id'])} · {row['max_abs_matched_xs_change_ft']:.3f} ft")
    spacing_rows = (spacing or {}).get('convergence', {}).get('rows', [])
    if spacing and (spacing.get('status')=='NOT_CONVERGED' or
                    spacing.get('end_coverage',{}).get('status')=='PROVISIONAL_WET_SECTION_ENDS'):
        add('SPACING', ', '.join(row['profile']+' '+str(row['last_two_max_xs_deltas_ft'])+' ft' for row in spacing_rows))
    if m['errors']:
        grade='INVALID'
    elif m['wet_ends']:
        grade='OPEN_GEOMETRY'
    elif (purpose['purpose']!='screening' and (findings or purpose['state']!='CONDITIONS_MET')
          or any(f['code'] in ('COVERAGE','UNKNOWN','GROUP_TABLE') for f in findings)):
        grade='EVIDENCE_REQUIRED'
    elif purpose['purpose']=='screening' or findings:
        grade='SCREENING_REVIEW'
    else:
        grade='PURPOSE_REVIEW'
    # A dry baseline does not establish that controlled geometry alternatives agree with it.
    differences=[row for row in ranked if row['id']!='baseline' and not row['metrics']['errors']
                 and not row['metrics']['wet_ends'] and (row['stage_sensitive'] or row['split_sensitive'])]
    if differences:
        stations=locations([dict(rs=r['stage_difference']['rs']) for r in differences if r['stage_sensitive']]
                           +[dict(rs=r['split_difference']['rs']) for r in differences if r['split_sensitive']])
        add('SHIFT', ', '.join(r['id'] for r in differences), stations)
        if grade=='PURPOSE_REVIEW':
            grade='EVIDENCE_REQUIRED'
    stop=(geometry or {}).get('stop')
    if stop=='BUDGET_REACHED':
        add('LIMIT')
        if grade=='PURPOSE_REVIEW':
            grade='EVIDENCE_REQUIRED'
    if m['errors']:
        termination='NATIVE_ERROR'
    elif stop=='BUDGET_REACHED':
        termination='SEARCH_LIMIT'
    elif m['wet_ends'] and geometry:
        termination='NO_FURTHER_ELIGIBLE_GEOMETRY'
    elif grade in ('OPEN_GEOMETRY','EVIDENCE_REQUIRED'):
        termination='MISSING_EVIDENCE_OR_INTERPRETATION'
    else:
        termination='READY_FOR_ENGINEER'
    constraints=[]
    if geometry:
        constraints=[dict(action=r['action'],reason=r['reason'],omitted=r.get('omitted',[]))
                     for r in geometry['skipped'] if r.get('parent')==first['id'] and r.get('action')]
    base=next(row for row in ranked if row['id']=='baseline')
    base_metrics=base['metrics']
    reason=dict(en=f"At matching discharge, the preferred edition has {m['wet_ends']} wet ends and {m['critical']} critical-control messages. The original had {base_metrics['wet_ends']} and {base_metrics['critical']}.",
                zh=f"同流量下，首选版有 {m['wet_ends']} 个湿端、{m['critical']} 条临界控制提示；原版分别有 {base_metrics['wet_ends']} 个和 {base_metrics['critical']} 条。")
    if first['id']=='baseline' and differences:
        reason['en']+=' Other dry trials materially shift stage or side flow without independent support.'
        reason['zh']+=' 其他干端方案中有水位或单侧分流明显变化的版本，仍缺独立观测支持。'
    if grade=='INVALID':
        reason=dict(en='Every examined edition has a native error.',zh='本轮所有可比较版本都存在原生错误。')
    return dict(schema='automatic_decision_1', baseline=model['summary'], selected_summary=first['summary'],
                authorization=auth, recommended=first['id'] if first['recommended'] else None,
                grade=grade, label=dict(zip(('en','zh'), GRADES[grade])), purpose=purpose,
                findings=findings, ranking=ranked, steps=state['steps'], sensitivity_baseline=selected_model['summary'],
                sensitivity=response, spacing_baseline=selected_model['summary'] if spacing else None,
                spacing=spacing_rows, search_stop=stop, stop=termination, constraints=constraints,
                reason=reason, engineering_acceptance='NOT_ASSESSED')


def lines(decision, zh):
    lang='zh' if zh else 'en'
    rows=[('自动复核与推荐版本' if zh else 'Automatic review and recommended edition'),
          ('推荐版本 ' if zh else 'Recommended edition ')+str(decision['recommended'] or '—'),
          decision['label'][lang], decision['reason'][lang], decision['purpose'][lang],
          STOP_REASONS[decision['stop']][int(zh)]]
    rows.append('条件性试算。最终工程验收由工程师完成。' if zh else 'Conditional calculations. Final acceptance rests with the engineer.')
    for f in decision['findings']:
        rows.append(' · '.join(filter(None,[f[lang], f['details'], 'RS '+', '.join(f['stations']) if f['stations'] else ''])))
    rows.append('版本排序（与原版同流量、共同断面比较）' if zh else 'Editions at matching flow and original stations')
    for r in decision['ranking']:
        m=r['metrics']; d=r['stage_difference']; s=r['split_difference']
        share=(f"{s['delta_points']:+.2f} pp @ RS {s['rs']} ({s['side']})" if s else '—')
        rows.append(f"{r['position']}. {r['id']}  | "+('警告 / 湿端' if zh else 'warnings / wet ends')
                    +f" {m['warnings']} / {m['wet_ends']}  | ΔWSE {d['delta_ft']:+.3f} ft @ RS {d['rs']}  | ΔOB {share}")
    if decision['search_stop']:
        rows.append(('地形搜索停止条件 ' if zh else 'Geometry search stop ')+decision['search_stop'])
    if decision['sensitivity']:
        rows.append('单因素试算采用推荐版几何。' if zh else 'Single-factor sensitivities use the recommended geometry.')
    if decision['spacing']:
        rows.append('两级加密采用推荐版几何。' if zh else 'Nested spacing tests use the recommended geometry.')
    return rows


def deliver(model, work, state):
    from .report import generate as reports
    from .site_delivery import generate, verify
    from .automatic_review import policy
    from .common import safe_path
    import shutil
    decision_ref = state['decision']
    decision = read(ROOT/decision_ref['path'])
    summary = decision['selected_summary']
    if summary != model['summary']:
        raise ValueError('Selected delivery belongs to another native result.')
    delivery_ref = state.get('delivery')
    if delivery_ref:
        if not intact([delivery_ref]):
            raise ValueError('Stored delivery receipt changed.')
        receipt = read(ROOT/delivery_ref['path'])
        if receipt.get('summary')!=summary or receipt.get('automatic_decision')!=decision_ref:
            raise ValueError('Stored delivery does not match the recommendation.')
        for key in ('complete','minimal'):
            verify(safe_path(ROOT,receipt[key]['path']))
        return
    out=work/'delivery_editions'/unique_id()
    if shutil.disk_usage(work).free < policy()['reserve_mib']*1024**2:
        raise OSError('Free space before generating the recommended delivery.')
    previous = model.get('latest_delivery') or model.get('previous_delivery')
    if not previous and model.get('engine_state'):
        previous=read(ROOT/model['engine_state']).get('delivery')
    reuse = previous.get('complete',{}).get('path') if previous and previous.get('mapped') else None
    if reuse and not (safe_path(ROOT,reuse)/'PACKAGE_MANIFEST.json').is_file():
        reuse=None
    reports(ROOT/summary['path'],out/'reports',automatic_decision=decision_ref)
    result=generate(ROOT/summary['path'],out/'packages',reuse_package=reuse,refresh_imagery_extent=True,
                    automatic_decision=decision_ref,selected_reports=item(out/'reports'/'report_manifest.json'))
    state['reports']=rel(out/'reports')
    state['delivery']=item(out/'packages'/'delivery.json')
    state['packages']={k:result[k]['path'] for k in ('minimal','complete')}
