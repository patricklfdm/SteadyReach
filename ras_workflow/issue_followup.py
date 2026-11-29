"""Carry a reviewed engineering question from the source run into later editions."""
from .common import ROOT, digest, intact, item, read, save
from . import app_core as core

ROUTES = {
    'VERIFY_BARREL_INVERTS': ('invert-request',
        'Request each group’s inlet and outlet elevations on the model datum and the original survey. Compare headwater, road flow and wet ends after revision.',
        '逐组索取同基准的进出口涵底及原始测量。修订后对比涵前水位、路面越流及湿端。'),
    'VERIFY_OUTLET_INFLUENCE': ('field-feedback',
        'Obtain event-matched outlet control with a datum tie. Check the affected stations and repeat the applicable boundary tests on the revised geometry.',
        '取得同期出口控制及高程联测资料。核对受影响断面，在修订几何上重新检验适用边界。'),
    'VERIFY_FLOW_PATH': ('field-feedback',
        'Request surveyed overbank openings and connected sections at the flagged reach. Compare native flow shares and stages before choosing the geometry.',
        '索取异常河段的漫滩开口及连通断面测量。选用几何前核对原生分流比例和水位。'),
}


def route(issue):
    tool, en, zh = ROUTES.get(issue['code'], (
        (issue.get('action') or {}).get('tool', 'qa'),
        'Check the cited evidence. If it changes an input, confirm and compute a separate revision. Compare the affected controls before selecting an edition.',
        '核查所列依据。若输入改变，在独立修订版中确认并重算，比较受影响的控制项后选版。'))
    return dict(tool=tool, heading=dict(en='Evidence and revision check', zh='所需资料与修订核查'), en=en, zh=zh)


def first_action(issue, decision, summary, retained=False):
    code = issue['code']
    action = issue.get('action') or {}
    def row(en_title, zh_title, en, zh):
        return dict(heading=dict(en=en_title, zh=zh_title), en=en, zh=zh)
    steps = []
    survey = None
    if code == 'VERIFY_BARREL_INVERTS':
        survey = dict(kind='inverts')
        first = ('Ask the structure survey team for the unverified inlet and outlet invert elevations, by opening group.',
                 '先请结构测量组按涵孔组补齐尚未核实的进口、出口涵底高程。')
        effect = ('Check headwater and road overtopping after the documented controls are applied. Estimated inverts keep those results conditional.',
                  '实测涵底回传后复核涵前水位和路面漫顶；沿用估计值时，这两项结论仍有条件。')
    elif code == 'VERIFY_ROAD_CREST':
        survey=dict(kind='road')
        first=(issue['en'],issue['zh'])
        effect=('Recheck freeboard and road discharge using the surveyed crest.','按实测路面复核净空与道路越流量。')
    elif code == 'VERIFY_FLOW_PATH' and action.get('station') is not None:
        station = float(action['station'])
        side = action.get('side')
        survey = dict(kind='opening', station=station, side=side, profile=action.get('profile'))
        bank = {'left':('left overbank','左漫滩'),'right':('right overbank','右漫滩')}.get(side,('floodplain','漫滩'))
        first = (f"Ask the survey team to trace the {bank[0]} opening at RS {station:g} and survey its connection to adjacent sections.",
                 f"先请测量组核实 RS {station:g} 的{bank[1]}开口，测出它与相邻断面的过流通道。")
        effect = ('Compare flow shares and stages at the same controls before choosing the geometry for this flow path.',
                  '回传后在相同控制位置对比分流比例和水位，再决定采用哪一版过流几何。')
    elif code == 'VERIFY_OUTLET_INFLUENCE':
        survey = dict(kind='outlet')
        first = ('Request the downstream control elevation, event discharge and datum tie for the modeled flow.',
                 '先向水文或测量组索取与本工况流量对应的出口控制水位、同期流量和高程联测原件。')
        effect = ('After checking time, location and datum, retest the boundary on this geometry before quoting affected stages.',
                  '核对时间、位置与基准后，在本版几何上复验边界，再引用受影响断面的水位。')
        coverage = next((r for r in decision.get('use_limits',[]) if r.get('side')=='downstream' and r.get('stations')),None)
        if coverage:
            stations = sorted(coverage['stations'],key=float)
            where = f"{coverage['profile']} · RS {stations[0]}–{stations[-1]} ({len(stations)})"
            effect = (effect[0]+' Flagged sections within '+where+'.', effect[1]+' 本次标记的断面分布于 '+where+'。')
    else:
        first = (issue['en'],issue['zh'])
        effect = None
    if retained:
        first = ('Keep the selected baseline. '+first[0], '已选回基准版。'+first[1])
    steps.append(row('Do this first','先做这件事',*first))
    if effect:
        steps.append(row('Decision after the return','回传后能判断什么',*effect))
    ends = [r.get('station') if isinstance(r,dict) else r for p in summary['hydraulics'].get('profiles',[])
            for r in (p.get('qa') or {}).get('wet_edges',[])]
    def station_order(rs):
        try:
            return (0, float(rs))
        except ValueError:
            return (1,rs)
    wet = sorted({str(rs) for rs in ends if rs is not None}, key=station_order)
    if wet and survey:
        rs = ', '.join(wet)
        steps.append(row('In parallel','可同时处理',f'Check wet section ends on terrain and imagery at RS {rs}. The survey request remains open.',
                         f'在地形和航片核查 RS {rs} 的过水端点。此项可与补测并行。'))
    pending = [r for r in decision.get('use_limits',[]) if r.get('complete') is False and 'side' in r]
    if pending:
        steps.append(row('Tests due on this edition','本版尚需试算',
                         ' '.join(r['en'] for r in pending), ''.join(r['zh'] for r in pending)))
    return steps, survey


def start(key, body):
    from .result_guidance import collect
    m = core.model(key)
    core.require_idle(m)
    summary = m.get('summary')
    if not summary or body.get('summary_hash') != summary['sha256'] or body.get('revision') != m['revision']:
        raise ValueError('Reopen the current result / 请重新打开当前结果')
    assessment = collect(key, dict(summary_hash=summary['sha256'], include_assessment=True))['assessment']
    issue = (assessment.get('edition_brief') or {}).get('next_decision')
    if not issue or assessment.get('level') == 0 or body.get('issue_token') != digest(issue):
        raise ValueError('The primary issue changed. Refresh the result. / 首要问题已变化，请刷新本次结果。')
    record = dict(project=key, summary=summary, run=assessment['run_id'], issue=issue)
    path = core.folder(key)/'review'/'issues'/(digest(record)+'.json')
    if not path.exists():
        save(path, record)
    if read(path) != record:
        raise ValueError('Restore the recorded investigation / 请恢复问题记录')
    ref = item(path, 'engineering_issue')
    if m.get('active_issue') != ref:
        m['active_issue'] = ref
        core.persist(m, 'FOLLOW_ENGINEERING_ISSUE', ref)
    return ref


def active(m):
    ref = m.get('active_issue')
    if not ref:
        return None
    if not intact([ref]):
        raise ValueError('Restore the linked issue record / 请恢复已关联的问题记录')
    if read(ROOT/ref['path'])['summary'] == m.get('summary'):
        return ref
    return None


def selected_issue(comparison, model):
    """Retain the reason to investigate at the baseline, separate from its hydraulics."""
    ref = active(model)
    from .hydraulic_triage import recommendation
    comparison_issue = recommendation(dict(en='', zh=''), comparison=comparison)
    if ref:
        issue = read(ROOT/ref['path'])['issue']
        if issue['code'] == comparison_issue['code']=='VERIFY_FLOW_PATH':
            return dict(issue, action=comparison_issue['action'])
        return issue
    return comparison_issue


def baseline_choice(summary):
    from .iteration_choice import latest
    key = (summary.get('configuration') or {}).get('project_id')
    if not key:
        return None
    folder = core.folder(key)
    pointer = folder/'review'/'selected_baseline.json'
    if not pointer.is_file():
        return None
    ref = read(pointer)
    model = core.model(key)
    source_path = core.folder(ref['source'])/'app.json'
    if not source_path.is_file() or core.deletion_record(ref['source']).exists():
        return None
    record = latest(core.model(ref['source'])) or {}
    chosen = dict(project_id=key, summary=model.get('summary'))
    if (ref['selected'] != chosen or record.get('selected') != chosen or record.get('choice') != 'parent'
            or record.get('token') != ref['token'] or not intact([chosen['summary']])
            or read(ROOT/chosen['summary']['path'])['hydraulics']['run_id'] != summary['hydraulics'].get('run_id')):
        return None
    own = latest(model) or {}
    if own.get('utc','') > record.get('utc',''):
        return None
    if record.get('advice'):
        from .edition_advice import for_model
        if for_model(core.model(ref['source'])) != record['advice']:
            return None
    return record


def baseline_investigation(summary):
    return (baseline_choice(summary) or {}).get('investigation')


def selection_row(summary, chosen=None):
    from .iteration_choice import latest
    key = (summary.get('configuration') or {}).get('project_id')
    if not key or not (core.folder(key)/'app.json').is_file():
        return None
    model = core.model(key)
    record = chosen or latest(model) or {}
    if not (chosen or record.get('advice') or model.get('active_issue') or (model.get('parent_revision') or {}).get('issue')):
        return None
    ref = record['selected']['summary'] if chosen else record.get('summary')
    if record.get('choice')=='unavailable' or not ref or not intact([ref]) or read(ROOT/ref['path']).get('hydraulics', {}).get('run_id') != summary['hydraulics'].get('run_id'):
        return None
    labels = {'wait': ('Wait for field records', '等待补资料'), 'review': ('Review resumed', '已恢复复核'),
              'parent': ('Retain previous calculation', '保留上一版'), 'current': ('Use this working edition', '采用本工作版')}
    en, zh = labels[record['choice']]
    selected = (record.get('selected') or {}).get('summary')
    if selected and intact([selected]):
        run = read(ROOT/selected['path'])['hydraulics']['run_id']
        en += ' · '+run
        zh += ' · '+run
    if record.get('reason'):
        en += ' · '+record['reason']
        zh += ' · '+record['reason']
    result=dict(heading=dict(en='Working edition decision', zh='工作版本选择'), en=en, zh=zh)
    if record.get('advice'):
        source_id=read(ROOT/record['summary']['path'])['configuration']['project_id']
        snapshot=core.folder(source_id)/'review'/'choices'/(record['token']+'.json')
        result['sources']=[item(snapshot),record['summary']]
        if record.get('question_ref'):
            question=read(ROOT/record['question_ref']['path'])
            result['sources'].extend([record['question_ref'],question['plan'],question['review']])
    return result


def inherited_row(summary):
    origin = summary.get('configuration', {}).get('revision_origin') or {}
    ref = origin.get('issue')
    if not ref:
        return None
    heading = dict(en='Issue carried from the baseline', zh='从基准版沿用的问题')
    if intact([ref]):
        source = read(ROOT/ref['path'])
        if source['summary'] == origin.get('issue_summary', origin['summary']) and source['project'] == origin['project_id']:
            issue = source['issue']
            return dict(heading=heading,en=source['run']+' · '+issue['en'],zh=source['run']+' · '+issue['zh'])
    return dict(heading=heading,en='Restore the source-run issue record before selecting an edition.',
                zh='选版前请恢复原运行的问题记录。')
