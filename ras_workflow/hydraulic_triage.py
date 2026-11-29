"""Select the next investigation from edition-bound evidence, without changing its score."""
from .common import finite


def disposition(issue, decision):
    """Give the operator an action and an observable condition for changing it."""
    code = issue['code']
    tool = (issue.get('action') or {}).get('tool')
    if code in ('CHECK_FIELD_CONTROL', 'KEEP_REFERENCE'):
        mode = 'STOP'
        en = 'Keep the scored run. Resume with a separate revision only when a documented change to the control, surveyed geometry or flow path can test a specific cause. Preserve the original validation score.'
        zh = '保留当前评分。取得能检验具体成因的新边界、几何或过流路径资料后，再开独立修订版。保留原验证评分。'
    elif code in ('VERIFY_BARREL_INVERTS','VERIFY_ROAD_CREST','VERIFY_FLOW_PATH',
                  'VERIFY_OUTLET_INFLUENCE','COMPLETE_FIELD_EVIDENCE') or (
            code=='RESOLVE_CRITERION' and tool in ('observations','invert-request','field-feedback')):
        mode = 'FIELD'
        en = 'Check existing records first, then request the missing measurement. Recompute only if a confirmed return changes a hydraulic input. An independent observation alone calls for rescoring the saved run.'
        zh = '先查现有原件，再补缺少的测量。确认回传资料改变了水力输入时才重算；仅新增独立观测时，直接复核原运行。'
    elif code=='RESOLVE_CRITERION' and tool=='sensitivity' and any(
            r.get('complete') is False and r.get('side') and
            r.get('profile')==(issue.get('action') or {}).get('profile') for r in decision.get('use_limits',[])):
        mode = 'RUN'
        en = 'Confirm the documented range and run the missing single-factor boundary cases on this edition. Reuse completed cases with matching inputs.'
        zh = '确认有依据的取值范围，在本版只补跑缺少的单因素边界工况。输入一致且已完成的工况沿用原结果。'
    elif code=='RESTORE_COMPARISON':
        mode = 'RESTORE'
        en = 'Restore the matching source run and comparison records before selecting an edition.'
        zh = '先恢复对应原运行和对比记录，再选版。'
    else:
        mode = 'REVIEW'
        en = 'Inspect the cited condition on this edition. Keep the current run while the evidence and intended use are reviewed.'
        zh = '先核对本版所列条件。核查依据与用途期间保留当前运行。'
    heading = {'STOP': ('Stop tuning','停止调参'), 'FIELD': ('Obtain field evidence','查原件或补测'),
               'RUN': ('Run missing trials','补跑试算'), 'RESTORE': ('Restore evidence','恢复依据'),
               'REVIEW': ('Review the current run','核对现有结果')}[mode]
    return dict(mode=mode,heading=dict(en=heading[0],zh=heading[1]),en=en,zh=zh)


def recommendation(decision, steps=(), comparison=None, studies=(), summary=None):
    review = (comparison or {}).get('review') or {}
    rows = decision.get('rows') or []
    outstanding = [row for row in rows if row['state'] in ('exceeded', 'missing')]
    field_rows = [r for r in outstanding if r['state'] == 'exceeded'
                  and (r.get('action') or {}).get('tool') == 'observations']
    def excess(row):
        f = row.get('field_check') or {}
        return abs(f['residual_ft'])-f['limit_ft'] if f else -1
    observation = max(field_rows, key=excess, default=None)
    profile = ((observation or {}).get('field_check') or {}).get('profile')
    spacing = next(((s['convergence'],r) for s in reversed(studies or [])
                    for r in (s.get('convergence') or {}).get('rows',[]) if profile and r.get('profile')==profile),None)
    heading = dict(en='Next engineering decision', zh='下一项工程判断')

    def result(code, action, evidence, en, zh):
        return dict(code=code, heading=heading, action=action, en=evidence['en']+' '+en,
                    zh=evidence['zh']+zh)

    paired = review.get('field_regression')
    if paired:
        return result('KEEP_REFERENCE', paired['action'], paired,
                      'Reopen edition selection after a single evidenced change has been tested.',
                      '取得一项有依据的输入改动并单独检验后，再比较选版。')
    if review.get('field_regression_error'):
        return result('RESTORE_COMPARISON', dict(tool='comparison'), decision,
                      'Restore the paired observations before using warning counts to rank these editions.',
                      '先恢复两版对应的实测记录，再解释警告数的变化。')
    if observation:
        note = cn = ''
        if spacing and finite(spacing[0].get('threshold_ft')):
            limit = spacing[0]['threshold_ft']
            if spacing[1].get('status')=='STABLE_AT_REVIEW_THRESHOLD':
                note,cn = f'The tested spacing series met its {limit:g} ft numerical threshold. ', f'已试算的加密序列达到 {limit:g} ft 数值门槛。'
            elif spacing[1].get('status')=='NOT_CONVERGED':
                note,cn = f'The spacing series remains open at {limit:g} ft. ', f'本工况断面加密尚未达到 {limit:g} ft 的要求。'
        facts = observation.get('field_check')
        evidence = observation
        if facts:
            values = f"RS {facts['rs']} · {facts['residual_ft']:+.3f} ft"
            evidence = dict(en=f"{values} modeled minus observed (limit {facts['limit_ft']:g} ft).",
                            zh=f"{values} 为计算减实测（限值 {facts['limit_ft']:g} ft）。")
        return result('CHECK_FIELD_CONTROL', observation['action'], evidence,
                      note+'Pause fitting. Verify event timing, vertical tie and the outlet control. If these agree, request the bed section or flow split at the discrepant reach before rerunning.',
                      cn+'暂停调参。先核对事件时刻、高程联测和出口控制；若均吻合，再补偏差河段的水下断面或分流测量后重算。')
    path_change = next((r for r in review.get('investigation', []) if r.get('kind') == 'overbank_share'), None)
    if path_change and 'CHECK_WATER_LEVEL_CHANGE' in review.get('flags', []):
        return result('VERIFY_FLOW_PATH', dict(tool='comparison', station=path_change.get('station'),
                      profile=path_change.get('profile'), side=path_change.get('side')), path_change,
                      'Check connected overbank flow against adjacent sections and opening surveys before accepting the revision.',
                      '选版前，沿相邻断面核对漫滩通道是否连通，并与开口测量比对。')
    boundary = next((s for s in steps if s.get('code','').startswith('BOUNDARY_DOWNSTREAM_')), None)
    if boundary:
        return result('VERIFY_OUTLET_INFLUENCE', boundary['action'], boundary,
                      'Compare the outlet control at the modeled event and datum before using stage at the affected sections.',
                      '引用受影响断面的水位前，先核对同事件、同基准的出口控制水位。')
    config = (summary or {}).get('configuration') or {}
    hyd = (summary or {}).get('hydraulics') or {}
    geometry = config.get('acceptance_geometry') or {}
    crossing = geometry.get('crossing') or {}
    missing = crossing.get('missing')
    missing_inverts = (any(k.endswith(('us_invert_ft','ds_invert_ft')) for k in missing)
                       if isinstance(missing,list) else not geometry.get('documented'))
    if (hyd.get('model_type') or config.get('model_type')) == 'culvert' and hyd.get('run_id') and missing_inverts:
        evidence = dict(en='Source-backed inlet and outlet elevations for all barrel groups are unverified in this edition.',
                        zh='本版尚未证实每组涵孔两端涵底与原件一致。')
        return result('VERIFY_BARREL_INVERTS', dict(tool='invert-request'), evidence,
                      'Request each end on the model datum. Headwater and road overtopping remain conditional until the controls are checked.',
                      '按模型高程基准逐组索取进出口涵底；核实这些控制高程前，涵前水位与漫顶评价按条件性结果使用。')
    if (hyd.get('model_type') or config.get('model_type'))=='culvert' and hyd.get('run_id') and any(k.startswith('g.structure.road.') for k in missing or ()):
        return result('VERIFY_ROAD_CREST',dict(tool='field-feedback'),dict(en='Road crest records remain open.',zh='路面控制线原件待补。'),
                      'Survey the road low point and crest profile before using the overtopping result.',
                      '采用漫顶结果前须补测路面低点及控制线。')
    if outstanding and all(r['state']=='missing' and (r.get('action') or {}).get('tool')=='observations' for r in outstanding):
        row = outstanding[0]
        return result('COMPLETE_FIELD_EVIDENCE', row.get('action'), row,
                      'Keep numerical screening within the modeled reach, flows and sampled locations. Obtain the missing survey accuracy or comparable independent observations before claiming field validation.',
                      '数值初筛限于已计算河段、流量及已核验测点。补齐测量精度或可比的独立观测后，再评价现场验证结果。')
    if outstanding:
        row = next((r for r in outstanding if r['state']=='exceeded'), outstanding[0])
        return result('RESOLVE_CRITERION', row.get('action'), row,
                      'Recheck this criterion after its source or hydraulic input changes.',
                      '该项的来源或水力输入有变化后，再核验这条用途条件。')
    if steps:
        row = steps[0]
        return result('CHECK_LOCAL_EVIDENCE', row.get('action'), row,
                      'Keep interpretation within the tested event and reach.',
                      '本次解释限定在已核验的事件和河段内。')
    if decision.get('state')=='CONDITIONS_MET':
        return result('REVIEW_SCOPED_USE', dict(tool='qa'), decision,
                      'Review native warnings, the modeled flows and independent observation coverage before transfer. Apply only to the stated scope.',
                      '交接前核对原生警告、本版流量和独立测点覆盖，仅在登记的范围内采用。')
    return result('REGISTER_CRITERIA', dict(tool='revision'), decision,
                  'Register intended use and evidence requirements before selecting an edition.',
                  '先登记用途及证据要求，再选用交付版本。')
