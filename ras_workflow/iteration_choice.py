"""An engineer's working choice for one computed edition, separate from hydraulic QA."""
from . import app_core as core
from .app_revision import compare
from .common import ROOT, intact, lock, read, save, unique_id, utc


def latest(model):
    path = core.folder(model['id']) / 'review' / 'iteration_choice.json'
    try:
        record = read(path)
    except FileNotFoundError:
        return None
    except ValueError:
        return {'choice': 'unavailable'}
    if not isinstance(record, dict) or not isinstance(record.get('summary'), dict):
        return {'choice': 'unavailable'}
    if record['summary'] != model.get('summary'):
        return None
    if record.get('choice') not in ('current', 'parent', 'wait', 'review') or not isinstance(record.get('token'),str) or not record['token']:
        return {'choice': 'unavailable'}
    if record['choice'] == 'parent' and record.get('selected') != {
            k: (model.get('parent_revision') or {}).get(k) for k in ('summary', 'project_id')}:
        return {'choice': 'unavailable'}
    if record.get('advice') and record.get('question_ref') != model.get('latest_question'):
        return dict(record,choice='unavailable',selected=None)
    if record.get('advice'):
        snapshot=path.parent/'choices'/(record['token']+'.json')
        try:
            matches=snapshot.resolve().parent==path.parent/'choices' and read(snapshot)==record
        except (OSError,ValueError):
            matches=False
        if not matches:
            return dict(record,choice='unavailable',selected=None)
    return record


def choose(key, body):
    with lock(core.folder(key)/'review'/'iteration_choice.lock'):
        return save_choice(key,body)


def save_choice(key, body):
    model = core.model(key)
    core.require_idle(model)
    summary = model.get('summary')
    if (not summary or body.get('summary_hash') != summary['sha256']
            or body.get('revision') != model['revision'] or not intact([summary])):
        raise ValueError('Reopen the current result before choosing an edition. / 请重新打开当前结果后选择版本。')
    prior = latest(model) or {}
    choice = body.get('choice')
    if body.get('previous') != prior.get('token') and (choice != prior.get('choice') or body.get('reason',prior.get('reason','')) != prior.get('reason','')):
        raise ValueError('The review choice changed in another tab. Reopen the result. / 复核选择已更新，请重开结果。')
    if choice not in ('current', 'parent', 'wait', 'review'):
        raise ValueError('Unknown review choice')
    selected = {'project_id': key, 'summary': summary} if choice == 'current' else None
    parent = model.get('parent_revision')
    comparison = None
    if choice == 'parent' or (choice == 'current' and parent):
        comparison = compare(model, read(ROOT / summary['path'])) if parent else None
        if not comparison or comparison['status'] != 'COMPARISON_NOT_ACCEPTANCE' or not comparison.get('profiles'):
            raise ValueError('Both editions need comparable results. / 两版均须有可比的原生结果。')
        if choice == 'parent':
            original = core.model(parent['project_id'])
            if original.get('summary') != parent['summary'] or core.deletion_record(original['id']).exists():
                raise ValueError('Restore the matching baseline edition first. / 请先恢复匹配的基准版本。')
            selected = {'project_id': original['id'], 'summary': parent['summary']}
    reason=body.get('reason',prior.get('reason','') if prior.get('choice')==choice else '')
    if not isinstance(reason,str) or len(reason)>500:
        raise ValueError('Use up to 500 characters for the selection note.')
    reason=reason.strip()
    advice=None
    if (read(ROOT/summary['path']).get('hydraulics') or {}).get('model_type')=='river':
        from .edition_advice import for_model
        advice=for_model(model,comparison)
    if body.get('advice_token') is not None and (advice or {}).get('token')!=body['advice_token']:
        raise ValueError('Trial evidence changed. Reopen the edition choice. / 试算依据已变化，请重新打开选版。')
    unchanged = (prior.get('choice')==choice and prior.get('selected')==selected and prior.get('reason','')==reason
                 and prior.get('advice')==advice and (not advice or prior.get('question_ref')==model.get('latest_question')))
    if unchanged:
        record = dict(prior)
    else:
        history=list(prior.get('history',[]))
        if prior.get('token') and not history:
            history.append({k:prior.get(k) for k in ('choice','token','selected','utc')})
        record = dict(choice=choice, summary=summary, selected=selected, reason=reason,token=unique_id(),utc=utc())
        if advice:
            record.update(advice=advice,question_ref=model.get('latest_question'))
        event={k:record[k] for k in ('choice','token','selected','utc')}
        if advice:
            event.update(advice_token=advice['token'],reason=reason)
        record['history']=history+[event]
    if choice=='parent' and 'investigation' not in record:
        from .issue_followup import selected_issue
        record['investigation'] = selected_issue(comparison,model)
    if record != prior:
        if advice:
            save(core.folder(key)/'review'/'choices'/(record['token']+'.json'),record)
        save(core.folder(key) / 'review' / 'iteration_choice.json', record)
    if choice=='parent':
        # The baseline links to the source decision; it never supplies its own copy of the reason.
        pointer = dict(source=key, token=record['token'], selected=selected)
        path = core.folder(selected['project_id'])/'review'/'selected_baseline.json'
        if not path.exists() or read(path) != pointer:
            save(path,pointer)
    if unchanged:
        return record
    if advice or prior.get('advice') or model.get('active_issue') or (parent or {}).get('issue'):
        model['exports_need_refresh'] = True
        core.persist(model, 'ISSUE_EDITION_CHOSEN', dict(choice=choice, token=record['token']))
    return record
