"""One consent covers bounded fixed-input geometry trials and documented diagnostics."""
import shutil

from . import app_core as core, study
from .automatic_ranking import native_edition, rank_versions
from .common import ROOT, digest, intact, item, read, rel, safe_path, save, unique_id, utc


def policy():
    return dict(version='steady_review_2', geometry_runs=12, width_ft=2000, sensitivity_parameters=4,
                crossing_actions=['external_straight','external_bend'], diagnostics_on='selected_edition',
                spacing_intervals=12, spacing_runs=3, reserve_mib=512,
                en='After the first run SteadyReach checks every profile. It may run up to 12 terrain alternatives (width limit 2,000 ft), two nested spacing levels with their control, and up to eight one-factor tests at adopted ranges. Original inputs are retained. Review the ranked results and outstanding field evidence before use.',
                zh='首次计算后自动检查全部工况。最多试算 12 个地形方案（断面总宽上限 2,000 ft）、两级加密及其对照，以及最多 8 个已采用范围的单因素工况。保留原始输入，结束后按排序核对推荐版本和待补资料。')


def enabled(model):
    receipt = model.get('run_confirmation')
    return bool(receipt and intact([receipt]) and read(ROOT/receipt['path']).get('automatic_review_policy') == policy())


def token(model):
    return digest([model['id'], model['revision'], model['summary'], policy()])


def folder(model):
    return core.folder(model['id'])/'auto'/token(model)[:16]


def authorize_existing(model, presented):
    if not model.get('summary') or token(model) != presented or not intact([model['summary']]):
        raise ValueError('Reload the computed edition and its automatic review limits.')
    path = folder(model)/'authorization.json'
    if not path.exists():
        save(path, dict(project_id=model['id'], baseline=model['summary'], policy=policy(),
                        action='CONFIRM_AUTOMATIC_RESULT_REVIEW', created_utc=utc()))


def authority(model):
    path = folder(model)/'authorization.json'
    if not path.exists():
        if not enabled(model):
            raise ValueError('Confirm automatic review for this edition.')
        receipt = model['run_confirmation']
        review = read(ROOT/receipt['path'])['review']
        if not intact([review]) or read(ROOT/review['path']).get('automatic_review_policy') != policy():
            raise ValueError('Original automatic review scope changed.')
        save(path, dict(project_id=model['id'], baseline=model['summary'], policy=policy(),
                        action='AUTOMATIC_REVIEW_FROM_START', confirmation=receipt, created_utc=utc()))
    auth = read(path)
    if (auth['project_id'] != model['id'] or auth['baseline'] != model['summary'] or auth['policy'] != policy()
            or auth.get('confirmation') and not intact([auth['confirmation']])):
        raise ValueError('Automatic review authorization differs from this edition.')
    return item(path)


def view(model):
    path = folder(model)/'progress.json'
    out = dict(token=token(model), state='AVAILABLE')
    if path.exists():
        saved = read(path)
        if saved['baseline'] != model['summary']:
            raise ValueError('Automatic review baseline changed.')
        out.update(saved)
        ref = saved.get('decision')
        if ref and intact([ref]):
            out['result'] = read(ROOT/ref['path'])
            from .automatic_decision import STOP_REASONS
            out['stop_label']=dict(zip(('en','zh'),STOP_REASONS[out['result']['stop']]))
    return out


def review_study(entry, auth, name):
    path = safe_path(ROOT, entry['path'])
    if not intact([entry, auth]):
        raise ValueError('Study or automatic-review receipt changed.')
    plan = read(path)
    limits = read(ROOT/auth['path'])['policy']
    if name == 'geometry':
        assert_policy = (plan.get('analysis_kind') == 'native_warning_review'
                         and plan['policy']['maximum_rounds'] <= limits['geometry_runs']
                         and plan['policy']['maximum_width_ft'] <= limits['width_ft'])
    elif name == 'spacing':
        assert_policy = (plan.get('analysis_kind') == 'section_spacing' and len(plan['cases']) == 3
                         and len(plan['intervals']) <= limits['spacing_intervals'] and not plan.get('coverage_policy'))
    else:
        assert_policy = (name == 'sensitivity' and plan['id'] == 'sensitivity'
                         and len(plan['cases']) <= 1+2*limits['sensitivity_parameters']
                         and all(t.get('range_record') for t in plan['measurement_topics']))
    if not assert_policy:
        raise ValueError('Proposed study falls outside the confirmed review limits.')
    review_path = path.parent/'automatic_confirmation.json'
    if not review_path.exists():
        save(review_path, dict(study_sha256=entry['sha256'], decision='APPROVE_CONDITIONAL_STUDY',
             policy=core.POLICY, confirmed=True, reviewer=None, authorization=auth,
             basis='Bounded '+name+' study selected by the confirmed automatic review policy.',
             approved_case_kind=plan['case_kind'], engineering_acceptance='NOT_ASSESSED', created_utc=utc()))
    review = read(review_path)
    if review.get('authorization') != auth:
        raise ValueError('Trial was authorized for a different automatic review.')
    study.reviewed(path, review_path)
    return item(review_path)


def prepare_geometry(model, dest):
    from .warning_study import make_plan
    limits = policy()
    return make_plan(model, dict(maximum_rounds=limits['geometry_runs'], maximum_width_ft=limits['width_ft'],
                                 lateral_review=True, crossing_extent=model.get('model_type')!='river'), dest)['entry']


def prepare_sensitivity(model, dest):
    from . import app_study, sensitivity_ranges
    from .app_check_batch import adopted_choices
    args = dict(revision=model['revision'])
    original=core.model(model['id'])
    packet = sensitivity_ranges.suggest_model(original, args)
    choices, deferred = adopted_choices(packet)
    save(dest/'ranges.json', dict(parameters=choices, deferred=deferred, source=core.model(model['id'])['sensitivity_suggestions']))
    if not choices:
        return None
    args.update(range_token=packet['token'], parameters=choices)
    return app_study.prepare_model(model,args,verified_changes={},automatic_folder=dest,range_model=original)['entry']


def prepare_spacing(model, dest):
    from .section_spacing import prepare
    return prepare(model, dict(scope='automatic', maximum_intervals=policy()['spacing_intervals']),
                   automatic_folder=dest)['entry']


def run_step(name, model, work, state, auth, prepare):
    steps = state['steps']
    progress = work/'progress.json'
    step = steps.setdefault(name, {})
    if step.get('state') == 'UNAVAILABLE':
        return None
    dest = work/{'geometry':'g', 'spacing':'xs', 'sensitivity':'s'}[name]
    if not step.get('study'):
        # A crash during draft preparation can leave partial local files; the prior
        # attempt is retained and only the durably registered study may run.
        attempt = dest/unique_id()[-8:]
        entry = prepare(model, attempt)
        if not entry:
            step.update(state='UNAVAILABLE', reason='NO_ADOPTED_RANGE', details=item(attempt/'ranges.json'))
            save(progress, state)
            return None
        step.update(study=entry, state='PREPARED')
        save(progress, state)
    entry = step['study']
    if not intact([entry]):
        raise ValueError('Prepared study changed: '+name)
    plan = read(ROOT/entry['path'])
    if plan.get('status') == 'NO_ELIGIBLE_INTERVALS':
        step.update(state='UNAVAILABLE', reason='NO_ELIGIBLE_INTERVALS')
        save(progress, state)
        return None
    if model['summary'] not in plan['evidence']:
        raise ValueError('Study belongs to a different edition.')
    review = review_study(entry, auth, name)
    if step.get('state') == 'COMPLETED':
        if not intact([step['analysis']]):
            raise ValueError('Completed analysis changed: '+name)
        result = read(ROOT/step['analysis']['path'])
        if result['study'] != entry or result['review'] != review or not intact([result['execution']]):
            raise ValueError('Completed analysis lost its native journal: '+name)
        return result
    step.update(state='RUNNING', review=review)
    state['phase'] = name
    save(progress, state)
    if shutil.disk_usage(work).free < policy()['reserve_mib']*1024**2:
        raise OSError('Free space on the project drive before resuming the saved study.')
    result = study.run(entry['path'], review['path'], timeout=240)
    if result['status'] in ('INCOMPLETE', 'PAUSED') or result.get('failed_cases'):
        raise RuntimeError('Native study incomplete: '+name+' / '+str(result.get('stop') or result.get('failed_cases') or result['status']))
    step.update(state='COMPLETED', analysis=item((ROOT/entry['path']).parent/'analysis.json'))
    save(progress, state)
    return result


def execute(key):
    model = core.model(key)
    work = folder(model)
    auth = authority(model)
    path = work/'progress.json'
    state = read(path) if path.exists() else dict(baseline=model['summary'], authorization=auth, steps={})
    if state['authorization'] != auth or state['baseline'] != model['summary']:
        raise ValueError('Automatic review progress has a different authorization.')
    try:
        if not intact([model['summary']]):
            raise ValueError('The baseline result summary changed.')
        state.update(state='RUNNING', phase='native', error=None)
        save(path, state)
        model.update(status='PROCESSING', phase='AUTOMATIC_RESULT_REVIEW')
        core.persist(model)
        run_review(model, work, state, auth)
        state.update(state='FINISHED', phase='done', finished_utc=utc())
    except Exception as exc:
        import traceback
        traceback.print_exc()
        state.update(state='RECOVERY_REQUIRED', error=str(exc))
    save(path, state)
    model = core.model(key)
    model.update(status='RESULTS_READY', phase='AUTOMATIC_'+state['state'])
    core.persist(model, 'AUTOMATIC_RESULT_REVIEW', dict(state=state['state'], progress=rel(path)))
    return state


def run_review(model, work, state, auth):
    from .automatic_decision import comparable_decision, decide, deliver
    base = native_edition('baseline', model['summary'])
    editions = [base]
    metrics = base['metrics']
    own_geometry = not model.get('native_review') and bool(model.get('active_project'))
    river = own_geometry and base['model_type'] == 'river'
    geometry = None
    sensitivity = None
    spacing = None
    selected_model = model
    if not metrics['errors']:
        if (river and (metrics['low_ends'] or metrics['critical'] or metrics['numerical'] or metrics['divided'] or base['jumps'])
                or own_geometry and not river and metrics['wet_ends']):
            geometry = run_step('geometry', model, work, state, auth, prepare_geometry)
            for case in geometry['cases']:
                if not intact([case['audit'], case['project']]):
                    raise ValueError('Geometric alternative evidence changed.')
                if case['id'] != 'baseline':
                    editions.append(native_edition(case['id'], read(ROOT/case['audit']['path'])['summary']))
        ranked = rank_versions(editions)
        winner = ranked[0]
        if winner['id'] != 'baseline':
            cfg = (ROOT/geometry['study']['path']).parent/'cases'/winner['id']/'project.json'
            selected_model = dict(model, summary=winner['summary'], active_project=rel(cfg))
        if own_geometry:
            sensitivity = run_step('sensitivity', selected_model, work, state, auth, prepare_sensitivity)
        # Independently sampling the DEM cannot refine a surveyed submerged bed.
        if river and base['bed']=='conditional_surface_dem':
            spacing = run_step('spacing', selected_model, work, state, auth, prepare_spacing)
    else:
        ranked = rank_versions(editions)
    # Refresh the purpose gate using the same report evidence as the engineering report.
    decision = decide(model, selected_model, ranked, geometry, sensitivity, spacing, state, auth)
    decision_path = work/'decision.json'
    if decision_path.exists() and comparable_decision(read(decision_path)) != comparable_decision(decision):
        raise ValueError('The decision evidence changed. Open a new review edition.')
    if not decision_path.exists():
        save(decision_path, decision)
    state.update(decision=item(decision_path), phase='delivery')
    save(work/'progress.json', state)
    if decision['recommended']:
        deliver(selected_model, work, state)
