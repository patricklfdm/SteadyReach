"""Working-edition guidance from a verified boundary batch or paired native flow split."""
from .common import ROOT, digest, finite, intact, read


def row(en_title, zh_title, en, zh):
    return dict(heading=dict(en=en_title,zh=zh_title),en=en,zh=zh)


def boundary_rows(question,studies):
    threshold = question['threshold_ft']
    records = []
    for case in question['cases']:
        if len(case['paths']) != 1 or not case['affected']:
            continue
        side = case['paths'][0].split('.')[1]
        if side not in ('upstream','downstream'):
            continue
        records.append((side,case))
    rows = []
    for profile,side in sorted({(case['profile'],side) for side,case in records}):
        cases = [c for end,c in records if end==side and c['profile']==profile]
        peak = max(cases,key=lambda c:abs(c['signed_peak_ft']))
        stations = sorted({float(a['rs']) for c in cases for a in c['affected']})
        where = ', '.join(f'{rs:g}' for rs in stations)
        value = f"{peak['signed_peak_ft']:+.3f} ft @ RS {float(peak['peak_rs']):g}"
        zh_side = '上游' if side=='upstream' else '下游'
        lookup = next((c for s in studies if s['analysis']==peak['source'] for c in s['cases'] if c['id']==peak['case']),{})
        change = next((v for v in lookup.get('changes',[]) if v['path']==peak['paths'][0]),None)
        setting=''
        if change:
            unit='ft/ft' if peak['paths'][0].startswith('boundary_slopes.') else 'ft'
            setting=f" ({change['before']:g} → {change['after']:g} {unit})"
        rows.append(row('Boundary trial evidence','边界试算依据',
            f"{profile}, {side}{setting}. Peak change {value}. Across the tested endpoints, the absolute stage change exceeded {threshold:g} ft at {len(stations)} sections (RS {where}).",
            f"{profile}，{zh_side}端{setting}。最大水位变化 {value}。所试端值中，共 {len(stations)} 条断面的绝对水位差超过 {threshold:g} ft（RS {where}）。"))
        rows.append(row('Field record needed','何时补测',
            f'Before using those stages, obtain the {side} water level and discharge for the modeled event, tied to the section location and model datum. Recheck the affected sections after updating the control.',
            f'引用这些断面水位前，需取得同事件的{zh_side}水位和流量，核对边界断面位置并联测至模型高程基准。更新控制条件后复核受影响断面。'))
    return rows


def paired_split(summary, comparison, finding=None):
    if not comparison or comparison.get('status') != 'COMPARISON_NOT_ACCEPTANCE':
        return None
    review = comparison.get('review') or {}
    if review.get('field_regression') or review.get('field_regression_error'):
        return None
    finding = finding or next((r for r in review.get('investigation',[]) if r.get('kind')=='overbank_share'),None)
    if not finding:
        return None
    profile,rs,side = (finding[k] for k in ('profile','station','side'))
    water = next((r for r in comparison.get('cross_sections',[]) if r['profile']==profile
                  and float(r['station'])==rs and r['location_status']=='SAME_CENTER'),None)
    splits = next((r for r in (comparison.get('overbank_changes') or {}).get('rows',[])
                   if r['station']==rs and r.get('profile','Q100')==profile),None)
    if not water or not splits:
        return None
    parent = comparison['parent']['summary']
    if not intact([parent]):
        raise ValueError('Restore the source run for the edition comparison / 请恢复用于选版对比的原运行')
    previous = read(ROOT/parent['path'])['hydraulics']
    def discharge(h):
        return next((p['flow_cfs'] for p in h['profiles'] if p['profile_id']==profile),None)
    flow = discharge(summary['hydraulics'])
    if not finite(flow) or flow<=0 or flow!=discharge(previous):
        return None
    i = ('left','right').index(side)
    old,new = splits['previous_percent'][i],splits['current_percent'][i]
    from .lateral_coverage import SHARE_CHANGE
    if abs(new-old)<100*SHARE_CHANGE:
        return None
    zh_side = ('左','右')[i]
    facts = f"{old:.2f}% → {new:.2f}%"
    stage = f"{water['previous']:.3f} → {water['current']:.3f} ft"
    return [row('Paired native results','同位置原生对比',
            f"{profile} ({flow:g} cfs), RS {rs:g}. Previous → revision: {side} overbank share {facts}; water level {stage}. Reference run {previous['run_id']}.",
            f"{profile}（{flow:g} cfs），RS {rs:g}。上一版至修订版的{zh_side}漫滩流量占比为 {facts}，水位为 {stage}。参考运行 {previous['run_id']}。"),
        row('Field record needed','何时补测',
            f'Before adopting this flow split, verify the {side} overbank opening and its connection to adjacent sections at RS {rs:g}. Obtain surveyed sections and, where available, a measured event flow split.',
            f'采用此处分流比例前，请在 RS {rs:g} 核查{zh_side}漫滩开口与相邻断面的连通，取得实测断面，有条件时补同事件分股流量。')]


def build(summary, comparison=None, question=None,studies=()):
    model_type=summary['hydraulics'].get('model_type') or (summary.get('configuration') or {}).get('model_type')
    if model_type=='culvert':
        if not comparison or not summary.get('configuration',{}).get('revision_origin'):
            return None
        from .crossing_choice import guidance
        choice, rows = guidance(summary, comparison)
        hyd = summary['hydraulics']
        sources = [v for v in (hyd.get('raw_hdf'),hyd.get('raw_controller')) if v]
        sources.extend(comparison.get('sources',[]))
        evidence = dict(run=hyd['run_id'], choice=choice, rows=rows,
                        sources=list({s['path']:s for s in sources}.values()))
        return dict(evidence,token=digest(evidence))
    split = []
    for finding in ((comparison or {}).get('review') or {}).get('investigation',[]):
        if finding.get('kind')=='overbank_share':
            split.extend(paired_split(summary,comparison,finding) or [])
    boundary = question if question and question.get('question')=='boundary' else None
    from .edition_history import previous_limits, comparison_limits
    prior_rows, prior_sources = previous_limits(summary,studies)
    limits = comparison_limits(comparison)
    if not boundary and not split and not prior_rows and not limits:
        return None
    run = summary['hydraulics']['run_id']
    rows = boundary_rows(boundary,studies) if boundary else []
    incomplete = boundary and (boundary['status']=='INSUFFICIENT_EVIDENCE' or (not rows and boundary['status']!='STOP_WITHIN_TESTED_RANGE'))
    if incomplete:
        rows.append(row('Missing trial evidence','尚缺试算依据',
            'Review the applicable boundary ranges and complete the missing one-factor comparisons on this edition.',
            '请核对本版适用的边界范围，补齐尚缺的单因素对比。'))
    if rows:
        choice='wait'
        guidance=('Keep this run for diagnosis. Defer reliance on the affected stages until the boundary check is resolved.',
                  '本次计算可供诊断。边界问题解决前，暂缓采用受影响断面的水位。')
    elif prior_rows or (limits and not split):
        choice='wait'
        guidance=('Keep this edition for diagnosis while the listed comparisons and prior limitations are checked.',
                  '本版可作诊断。选用相关成果前，请核对所列比较条件及以往版本的限制。')
    elif split:
        choice='parent'
        guidance=('Retain the previous geometry as the working reference. Use the revision to investigate the floodplain flow path.',
                  '建议保留上一版几何作工作参考，用修订版排查漫滩过流路径。')
    else:
        choice='current'
        guidance=('Use this edition for the tested boundary range, subject to the other delivery conditions.',
                  '可将本版用于已测试的边界范围，交付时仍需满足其余用途条件。')
    if split:
        rows.extend(split)
    rows.extend(limits)
    rows.extend(prior_rows)
    rows.insert(0,row('Recommended working choice','建议选用版本',f'Run {run}. '+guidance[0],f'运行 {run}。'+guidance[1]))
    sources=[r for r in (summary['hydraulics'].get('raw_hdf'),summary['hydraulics'].get('raw_controller')) if r]
    if split or limits:
        sources.extend(comparison.get('sources',[]))
    sources.extend(prior_sources)
    if boundary:
        sources.extend(c['source'] for c in boundary['cases'])
    sources=list({r['path']:r for r in sources}.values())
    stamp=dict(run=run,choice=choice,rows=rows,question=boundary,prior_sources=prior_sources,
               native=summary['hydraulics'].get('raw_hdf'),parent=((comparison or {}).get('parent') or {}).get('summary'))
    return dict(run=run,choice=choice,rows=rows,token=digest(stamp),sources=sources)


def for_model(model, comparison=None, summary=None):
    from .app_revision import compare
    from .app_check_batch import reported_question
    from .report_studies import collect
    path=ROOT/model['summary']['path']
    if summary is None:summary=read(path)
    model_type=(summary.get('hydraulics') or {}).get('model_type') or (summary.get('configuration') or {}).get('model_type')
    if model_type not in ('river','culvert'):
        return None
    origin=summary.get('configuration',{}).get('revision_origin')
    if not origin:
        comparison=None
    elif comparison is None or (comparison.get('parent') or {}).get('summary')!=origin.get('summary'):
        comparison=compare(dict(parent_revision=origin),summary)
    question=None;studies=[]
    if model.get('latest_question'):
        studies,_=collect(path,summary)
        question,_=reported_question(path,summary,studies)
    return build(summary,comparison,question,studies)
