"""A recipient-safe description of the computed edition shared by screen and reports."""
from .common import finite, digest
from .river_observations import holdout_stages
from .validation_plan import usable


def build(summary, decision, events, steps=(), comparison=None, studies=(), question=None):
    h = summary['hydraulics']
    config = summary.get('configuration') or {}
    scope = config.get('production_scope') or {}
    model_type = h.get('model_type') or config.get('model_type')
    measured, missing, _ = holdout_stages(usable(events, scope))
    observed = sorted({(str(row['location']['rs']), row['flow_cfs']) for row in measured
                       if (row.get('location') or {}).get('rs') is not None and finite(row.get('flow_cfs'))})
    profiles = [f"{row['profile_id']} ({row['flow_cfs']:g} cfs)" for row in h.get('profiles', [])
                if row.get('profile_id') and finite(row.get('flow_cfs'))]
    profiles_text = ', '.join(profiles[:3])
    if len(profiles) > 3:
        profiles_text += f' (+{len(profiles)-3})'
    if profiles_text:
        flows = (f'Modeled {profiles_text}.', f'已计算 {profiles_text}。')
    else:
        flows = ('Consult the native profile table for discharge.', '流量见原生工况表。')
    if observed:
        locations = ', '.join(f'RS {rs} @ {flow:g} cfs' for rs,flow in observed[:3])
        if len(observed) > 3:
            locations += f' (+{len(observed)-3})'
        field = ('Field comparison at '+locations+'.', '有现场水位对照的位置与流量为 '+locations+'。')
    else:
        field = ('Independent field stage comparison is pending.', '尚缺可比的独立实测水位。')

    if config.get('case_kind') == 'software_validation':
        condition = ('Reference example inputs define the result.', '结果取决于教学或数值算例输入。')
        follow = ('Modeler: compare with the registered reference output.', '建模工程师核对已登记的参考输出。')
    elif h.get('channel_geometry_basis') == 'conditional_surface_dem':
        condition = ('The surface DEM approximates the submerged bed.', '当前以地表 DEM 近似水下河床。')
        follow = ('Survey team: collect dated bed-to-bank sections at the hydraulic controls.', '请测量组补控制断面从河床到岸顶的同期剖面。')
    elif model_type == 'culvert':
        condition = ('Opening and invert elevations control headwater and overtopping.', '洞口几何及进出口涵底高程影响涵前水位与漫顶。')
        follow = ('Structure survey team: check the barrel openings, both inverts and road crest against the model.', '请结构测量组核对各孔洞口、两端涵底和路面顶高程。')
    elif missing:
        condition = ('Vertical uncertainty is missing for comparable stage observations.', '部分可比水位缺少高程测量精度。')
        follow = ('Survey lead: supply the vertical uncertainty and datum tie for the observed stages.', '请测量负责人补水位测量精度和高程基准联测记录。')
    else:
        condition = ('Event discharge and outlet stage govern the water-surface profile.', '事件流量与出口水位影响沿程水位。')
        follow = ('Hydrologist: verify event discharge and outlet control. Survey team: confirm interior water levels.', '请水文工程师核对同期流量与出口控制，测量组核查河段内实测水位。')

    if config.get('case_kind')=='software_validation':
        answer=('Reproduces the reference calculation.', '复算给定参考工况。')
    elif model_type=='culvert':
        answer=('Calculates water levels at the crossing.', '计算过水设施处的水位。')
    else:
        answer=('Calculates steady-flow water levels along the reach.', '计算该河段的恒定流水面线。')

    def row(en_title, zh_title, en, zh):
        return dict(heading=dict(en=en_title, zh=zh_title), en=en, zh=zh)
    from .method_review import conclusions
    from .hydraulic_triage import recommendation, disposition
    from .delivery_templates import delivery_row
    contract = delivery_row(scope)
    next_decision = recommendation(decision, steps, comparison, studies, summary)
    from .issue_followup import baseline_choice, first_action, inherited_row, route, selection_row
    from .edition_advice import build as edition_advice
    chosen = baseline_choice(summary)
    retained = (chosen or {}).get('investigation')
    if next_decision['code'] in ('CHECK_FIELD_CONTROL','KEEP_REFERENCE','RESTORE_COMPARISON'):
        retained = None
    if retained and retained['code'] != 'REGISTER_CRITERIA':
        next_decision = retained
    source_issue = inherited_row(summary)
    selected = selection_row(summary, chosen)
    advice = edition_advice(summary,comparison,question,studies)
    if (not retained and question and question.get('question')=='boundary' and
            next_decision.get('code') not in ('CHECK_FIELD_CONTROL','KEEP_REFERENCE','RESTORE_COMPARISON') and
            any(c['affected'] and len(c['paths'])==1 and c['paths'][0].split('.')[1]=='downstream' for c in question['cases'])):
        next_decision=dict(code='VERIFY_OUTLET_INFLUENCE',action=dict(tool='field-feedback'),
            heading=dict(en='Next engineering decision',zh='下一项工程判断'),
            en='The confirmed downstream boundary trials exceed the stage threshold. Check the event outlet control before choosing stages for delivery.',
            zh='已确认的下游边界试算超过水位门槛，选用水位成果前须核实同期出口控制。')
    origin_advice = (chosen or {}).get('advice')
    advice_rows = list((advice or {}).get('rows',[]))
    if origin_advice:
        advice_rows += origin_advice['rows']
    followup = route(next_decision)
    first, survey = first_action(next_decision, decision, summary, bool(retained))
    operating_action = disposition(next_decision, decision)
    first.insert(1,operating_action)
    from .survey_order import build as survey_order
    priorities=survey_order(survey,summary,decision)
    first.extend(priorities)
    return dict(run_id=h.get('run_id'), next_decision=next_decision, operating_action=operating_action, issue_token=digest(next_decision), followup=followup,
                survey_task=survey, survey_priorities=priorities, edition_advice=advice, selected_advice=origin_advice,
                first_row_count=1+len(first)+len(advice_rows)+bool(selected), rows=[
        row('Edition use', '本版用途', answer[0]+' '+decision['en'], answer[1]+decision['zh']),
        *first, *advice_rows, *([selected] if selected else []),
        row('Flow and field coverage', '流量和实测范围', ' '.join((flows[0],field[0])), flows[1]+field[1]),
        row('Key assumption or limitation', '关键假设或限制', *condition),
        *([] if survey else [row('Supporting records', '其他资料依据', *follow)]),
        *([contract] if contract else []),
        *([source_issue] if source_issue else []), followup,
        *decision.get('use_limits', []),
        *decision.get('evidence_extent', []),
        *conclusions(summary,steps,comparison),
        dict(next_decision,heading=dict(en='Evidence from the edition comparison' if retained else 'Basis for the first action',
                                        zh='选版所依据的两版对比' if retained else '首要行动的依据')),
    ])
