"""First-page handoff from the same sealed data used for the report tables."""
from .common import finite


def sensitivity_peak(data):
    from .river_review import response
    studies=[p for p in data.get('studies') or [] if 'cases' in p and 'comparisons' in p]
    rows=response(studies)
    return max(rows,key=lambda r:abs(r['signed_peak_ft']),default=None)


def edition_tests(data,cn):
    """Summarize only comparisons bound to this selected edition by the generator."""
    rows=data.get('edition_sensitivity') or []
    values=[r['max_abs_matched_xs_change_ft'] for r in rows if finite(r.get('max_abs_matched_xs_change_ft'))]
    if values:
        yield (f'本版有 {len(values)} 项单因素试算，共同断面最大绝对水位差为 {max(values):.3f} ft。' if cn else
               f'Across {len(values)} single-factor trials of this edition, the largest absolute stage change at a common station was {max(values):.3f} ft.')
    for row in data.get('edition_spacing') or []:
        deltas=row.get('last_two_max_xs_deltas_ft') or []
        if len(deltas)==2 and all(finite(x) for x in deltas):
            values=' / '.join(f'{x:.3f}' for x in deltas)
            yield (f"{row['profile']} 局部两级加密的最大水位差依次为 {values} ft。区间和判据见选版说明。" if cn else
                   f"{row['profile']} local refinement produced successive maximum stage differences of {values} ft. See the selection review for coverage and criteria.")


def add(document,data,cn):
    s=data['summary'];h=s['hydraulics']
    tr=lambda en,zh:zh if cn else en
    brief=data.get('edition_brief')
    if brief:
        language='zh' if cn else 'en'
        document.add_paragraph(tr('Solver run','求解运行')+' · '+str(brief['run_id']))
        for row in brief['rows']:
            line=document.add_paragraph()
            line.add_run(row['heading'][language]+'  ').bold=True
            line.add_run(row[language])
    document.add_heading(tr('Scope and decision','用途与复核决定'),2)
    review=(data.get('revision_comparison') or {}).get('review') or {}
    steps=[r for r in [review.get('field_regression'),*data.get('review_steps',[])] if r]
    steps.extend(r for r in review.get('investigation',[]) if r.get('kind')=='overbank_share')
    if steps:
        document.add_heading(tr('Where to investigate and when to stop','先查哪里，何时暂停试算'),3)
        for row in steps:
            document.add_paragraph(tr(row['en'],row['zh']))
    if review.get('field_regression_error'):
        document.add_paragraph(tr('Restore the paired observation records before judging the change in field fit.',
                                  '请先恢复两版可比的观测记录，再判断修订对实测吻合程度的影响。'))
    decision=data.get('purpose_decision')
    if decision:
        lang='zh' if cn else 'en'
        document.add_paragraph(decision[lang])
        for row in decision['rows']:
            document.add_paragraph(row[lang])
        if (decision['criteria'] or {}).get('basis'):
            document.add_paragraph(tr('Project basis','项目依据')+' · '+decision['criteria']['basis'])
        document.add_paragraph(decision['note_'+lang])
    run=h.get('run_id')
    qa=h.get('hydraulic_qa_status') or tr('Pending review','待复核')
    document.add_paragraph((tr('Run ','运行 ')+run+'  ·  ' if run else '')+tr('Hydraulic QA ','水力 QA ')+str(qa))
    if s['configuration'].get('case_kind')=='software_validation':
        document.add_paragraph(tr('Use for software regression with the stated reference inputs.','可用于给定参考输入的软件回归。'))
        return
    document.add_paragraph(tr('Apply the edition-specific location and use limits above when quoting water levels or comparing alternatives.',
                              '引用水位或比较方案时，请遵守上列本版的位置及用途限制。'))
    if h.get('channel_geometry_basis')=='conditional_surface_dem':
        document.add_paragraph(tr('Material assumption: surface DEM elevations stand in for the submerged channel. Verify channel bathymetry at the controlling sections.',
                                  '重要假设为使用地表 DEM 近似水下河床。请核对控制断面的河床测量。'))
    else:
        key='channel_geometry_basis'
        if h.get(key) in ('surveyed_channel','combined_survey_and_dem'):
            document.add_paragraph(tr('Check the survey dates, bed elevations and boundary stage transfer against the event being assessed.',
                                      '请按待评估事件核对测量日期、河床高程及边界水位传递。'))
    diag=data.get('diagnostics')
    if diag:
        severe=sorted(diag.get('issues',[]), key=lambda r:({'ERROR':0,'WARNING':1}.get(str(r.get('severity')).upper(),2)))
        stations=list(dict.fromkeys(str(a['station']) for a in severe if a.get('station') is not None))
        if stations:
            document.add_paragraph(tr('Start hydraulic review at ','优先核对 ')+', '.join('RS '+r for r in stations[:3])+tr('. See the grouped findings for the full station list.','。完整站号见分组检查结果。'))
    river_checks=data.get('river_checks') or {}
    if river_checks.get('screen') or river_checks.get('events'):
        from .river_observations import holdout_stages
        events=river_checks.get('events',[])
        for row in events:
            if row.get('role')=='boundary' and not row.get('issues') and row.get('uncertainty_ft') is None:
                rs=(row.get('location') or {}).get('rs','?')
                document.add_paragraph(tr(f"At RS {rs}, the imposed {row.get('profile','')} outlet water level has no quantified vertical uncertainty. Confirm its accuracy before engineering acceptance.",
                                          f"RS {rs} 的 {row.get('profile','')} 出口采用指定水位，垂直精度尚未量化。工程验收前须核实精度。"))
        measured,missing,exceeds=holdout_stages(events)
        if measured:
            row=max(measured,key=lambda r:abs(r['residual_ft']))
            text=tr('Largest modeled minus observed stage in registered holdouts','已登记留出事件中最大的计算减实测水位差')
            text+=f" · {row['date']} · RS {row['location']['rs']} · {row['residual_ft']:+.3f} ft"
            text+=tr(f" (n = {len(measured)}).",f"（共 {len(measured)} 笔可比读数）。")
            if missing:
                text+=tr(f" Readings without stated vertical uncertainty: {len(missing)}.",f"其中 {len(missing)} 笔缺少垂直测量不确定度。")
            if exceeds:
                text+=tr(f" Readings outside the stated measurement uncertainty: {len(exceeds)}.",f"其中 {len(exceeds)} 笔偏差超过所填测量不确定度。")
            document.add_paragraph(text)
        else:
            document.add_paragraph(tr('Field observations are registered. A comparable held-out event stage is still needed.',
                                      '已登记现场资料，仍需可比的留出事件水位。'))
    comparison=river_checks.get('extent_review') or {}
    change=comparison.get('max_wse_change')
    if change:
        document.add_paragraph(tr('Largest change between the two selected runs','所选两个版本的最大水位变幅')+
                               f" · RS {change['station']} · {change['signed_ft']:+.3f} ft")
    peak=sensitivity_peak(data)
    if peak:
        document.add_paragraph(tr('Largest tested parameter sensitivity','已测试参数中的最大水位变幅')+
            f" · {peak['profile']} / {peak['case']} · RS {peak['peak_rs']} · {peak['signed_peak_ft']:+.3f} ft")
    elif data.get('edition_sensitivity') or data.get('edition_spacing'):
        for line in edition_tests(data,cn):document.add_paragraph(line)
    elif not change:
        document.add_paragraph(tr('Site sensitivity has yet to be quantified in this edition.','本版尚无可量化的场地敏感性结果。'))
    decision=comparison.get('decision')
    if decision:
        labels={'request_survey':('Field survey requested','已登记补测'),'keep_first':('First run retained','保留首个计算'),
                'defer':('Decision deferred','暂缓取舍'),'prefer_second':('Second run preferred','倾向第二方案')}
        document.add_paragraph(tr(*labels[decision['choice']])+' · RS '+decision['station']+' · '+
                               (decision.get('preferred_run') or decision['reference_run']))
        if decision.get('reason'):document.add_paragraph(decision['reason'])
    revision=data.get('revision_comparison') or {}
    context=revision.get('input_context') or {}
    if context.get('status')=='VERIFIED':
        updates=', '.join(r['field'] for r in context['input_changes'][:3])
        count=context['geometry']['changed_sections']
        row=max((r for r in revision['cross_sections'] if r.get('location_status')=='SAME_CENTER' and finite(r.get('change'))),
                key=lambda r:abs(r['change']),default=None)
        message=tr('Reissue compared with its parent','本次重发与父版本对比')+' · '+str(count)+tr(' shared sections with geometry changes',' 个共有断面几何有变更')
        if updates:message+=' · '+updates
        if row:message+=tr(' · largest same-center WSE change',' · 同位置最大水位变化')+f" {row['change']:+.3f} ft @ RS {row['station']} ({row['profile']})"
        document.add_paragraph(message)
    if h.get('model_type')=='culvert':
        document.add_paragraph(tr('Check the source of the opening sizes, barrel lengths and invert elevations before using the computed headwater or overtopping results.',
                                  '引用涵前水位或道路漫顶结果前，请核对开口尺寸、涵长及两端涵底的原始依据。'))
