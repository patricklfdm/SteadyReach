"""Carry verified boundary trials and flow-path limits across independent revisions."""
from .common import ROOT, digest, intact, item, read, save


def comparison_limits(comparison):
    from .edition_advice import row
    if not comparison:
        return []
    if comparison['status'] != 'COMPARISON_NOT_ACCEPTANCE':
        why = comparison.get('error') or comparison['status']
        return [row('Comparison unavailable','两版不可比',
                    f'Check the event, flow, datum and original output. {why}',
                    f'请核对事件、流量、基准及原生输出。{why}')]
    missing = (comparison.get('overbank_changes') or {}).get('unavailable',[])
    rows = []
    for profile,reason in sorted({(r['profile'],r['reason']) for r in missing}):
        stations = ', '.join(f"{r['station']:g}" for r in missing if
                             r['profile']==profile and r['reason']==reason and 'station' in r)
        location = f' · RS {stations}' if stations else ''
        label = dict(UNMATCHED_SECTION=('Section or center differs','断面或中心不对应'),
                     MISSING_OVERBANK_VALUES=('Native left and right flows are incomplete in one or both editions','至少一版缺少完整的原生左右漫滩流量'),
                     NATIVE_TABLE_UNAVAILABLE=('Native floodplain table unavailable','缺少可用的原生漫滩流量表'),
                     FLOW_OR_EVENT_MISMATCH=('Profile or discharge differs','工况或流量不同'))[reason]
        rows.append(row('Limits of comparison','比较范围限制',
                        f'{profile}{location}. {label[0]}.',f'{profile}{location}。{label[1]}。'))
    return rows


def previous_limits(summary,studies):
    from .edition_advice import row
    origin=(summary.get('configuration',{}).get('revision_origin') or {})
    records=origin.get('hydraulic_limits',[])
    rows, sources = [], []
    for record in records:
        if not intact([record]):
            raise ValueError('Restore the prior edition evidence / 请恢复先前版本的核验依据')
        evidence=read(ROOT/record['path'])
        if not intact(evidence['sources']):
            raise ValueError('Restore the source results for the prior limitation / 请恢复历史限制对应的原生结果')
        sources.extend([record,*evidence['sources']])
        for fact in evidence['facts']:
            run=evidence['run']
            rows.append(row('Prior edition limitation','以往版本的适用限制',
                            f"{run} · {fact['en']} Verify applicability to this edition.",
                            f"{run} · {fact['zh']} 请核验此限制对本版的适用范围。"))
    from .app_core import folder
    from .app_check_batch import verify_question
    from .edition_advice import boundary_rows
    key=summary.get('configuration',{}).get('project_id')
    if key and (folder(key)/'app.json').is_file():
        model=read(folder(key)/'app.json')
        ref=model.get('summary')
        if ref and model.get('prior_questions') and intact([ref]) and read(ROOT/ref['path'])==summary:
            for entry in model['prior_questions']:
                q,refs=verify_question(entry,ref,ROOT/ref['path'],summary,studies)
                if q['question']!='boundary':continue
                for fact in boundary_rows(q,studies):
                    if fact['heading']['en']=='Boundary trial evidence':
                        rows.append(row('Earlier tested boundary range','本版早先试算的边界范围',fact['en'],fact['zh']))
                        sources.extend(refs+[c['source'] for c in q['cases']])
    return rows,sources


def carry_forward(model):
    from .app_core import folder
    from .edition_advice import for_model
    ref=model['summary']
    summary=read(ROOT/ref['path'])
    if (summary.get('hydraulics') or {}).get('model_type')!='river':
        return []
    records=list((summary['configuration'].get('revision_origin') or {}).get('hydraulic_limits',[]))
    advice=for_model(model)
    facts=[r for r in (advice or {}).get('rows',[]) if r['heading']['en'] in
           ('Boundary trial evidence','Earlier tested boundary range','Paired native results','Field record needed','Missing trial evidence')]
    if facts:
        sources=[ref,*advice['sources']]
        if model.get('latest_question'):
            qref=model['latest_question']
            q=read(ROOT/qref['path'])
            sources.extend([qref,q['plan'],q['review']])
        entry=dict(run=advice['run'],facts=facts,sources=list({s['path']:s for s in sources}.values()))
        path=folder(model['id'])/'review'/'hydraulic_limits'/(digest(entry)+'.json')
        if not path.exists():save(path,entry)
        if read(path)!=entry:raise ValueError('Prior edition record changed / 历史选版依据已改变')
        bound=item(path)
        if bound not in records:records.append(bound)
    return records
