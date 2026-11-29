"""Exercise a copied Midway baseline through the real field-return, solve and selection paths."""
import base64
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ras_workflow import app_core as core, app_parameters, field_return, iteration_choice, recipient_handoff, result_guidance
from ras_workflow.common import intact, read, save
from ras_workflow.delivery_pair import check


def replay(key, output, count):
    from ras_workflow.edition_advice import for_model
    from ras_workflow.qa import verified_profiles
    parent = core.model(key)
    original = parent['summary']
    identity = dict(revision=parent['revision'], summary_hash=original['sha256'])
    worksheet = field_return.perform(key, identity, 'request')['csv']
    reader = csv.DictReader(io.StringIO(worksheet))
    ends = [r for r in reader if r['field'].endswith(('.us_invert_ft', '.ds_invert_ft'))]
    if len(ends) != 2 or count not in (1, 2):
        raise ValueError('Expected the Midway single-group crossing')
    table = io.StringIO(newline='')
    writer = csv.DictWriter(table, fieldnames=reader.fieldnames)
    writer.writeheader()
    label = 'Software acceptance fixture only. No field measurement. The submitted elevations are simulated.'
    for r in ends[:count]:
        writer.writerow(dict(r, value=str(round(float(r['prior']) + 0.05, 3)), evidence_class='reported', source=label))
    document = dict(name='Simulated_inverts.txt', data=base64.b64encode((label+'\n'+table.getvalue()).encode()).decode())
    body = dict(**identity, mode='geometry', csv=table.getvalue(), document=document)
    stale = dict(body, csv=body['csv'].replace(original['sha256'],'expired-result'))
    try:
        field_return.perform(key, stale, 'preview')
    except ValueError as error:
        if 'Edition mismatch' not in str(error):raise
        stale_worksheet_error = str(error)
    else:
        raise ValueError('A field worksheet bound to another run was accepted')
    preview = field_return.perform(key, body, 'preview')
    child = field_return.perform(key, dict(body, confirmed=True, token=preview['token']), 'apply')['id']
    model = core.model(child)
    if not model.get('summary'):
        review = app_parameters.review(model)
        reopened = {r['key'] for r in review['return_scope']['affected']}
        expected = {r['field'] for r in ends[:count]}
        if not review['ready'] or reopened != expected:
            raise ValueError(f"Unexpected confirmation scope {reopened}, {review['errors']}")
        app_parameters.confirm(core.model(child), review['review_token'])
        core.run(child)
        model = core.model(child)
    summary = read(ROOT/model['summary']['path'])
    hyd = summary['hydraulics']
    if not intact([original, hyd['raw_hdf']]) or model['summary'] == original:
        raise ValueError('A distinct, intact native calculation is required')
    verified_profiles(hyd)
    controls = summary['configuration']['acceptance_geometry']['crossing']
    missing = set(controls['missing'])
    if any((r['field'] in missing) != (i >= count) for i, r in enumerate(ends)):
        raise ValueError(f'Returned end evidence lost: {missing}')
    advice = for_model(model)
    if not advice or not any(r['heading']['en']=='Flow by opening group' for r in advice['rows']):
        raise ValueError('Missing crossing evidence')
    def ack(m):
        return dict(revision=m['revision'], summary_hash=m['summary']['sha256'])
    prior = iteration_choice.latest(model) or {}
    choice = iteration_choice.choose(child, dict(**ack(model), previous=prior.get('token'), choice='current',
        reason=label, advice_token=advice['token']))
    if core.model(child).get('exports_need_refresh'):
        core.regenerate(child, 'delivery')
    model = core.model(child)
    package = recipient_handoff.export(child, ack(model))
    folder = ROOT/package['folder']
    pair = check(folder/'Complete', folder/'Minimal')
    brief = result_guidance.collect(child, dict(**ack(model), include_assessment=True))['assessment']['edition_brief']
    packed = read(folder/'Complete/Reports/report_data.json')['edition_brief']
    if brief != packed or brief['edition_advice'] != choice['advice'] or pair['native_hdf_sha256'] != hyd['raw_hdf']['sha256']:
        raise ValueError('Working edition, reports or native result differ')
    if core.model(key)['summary'] != original:
        raise ValueError('Baseline changed')
    result = dict(simulated_record=True, returned_ends=count, stale_worksheet_error=stale_worksheet_error,
                  project=child, run=hyd['run_id'], summary=model['summary'],
                  native=hyd['raw_hdf'], choice=advice, controls=controls, pair=pair, folder=str(folder))
    save(output, result)
    print(child, hyd['run_id'], folder, flush=True)
    return result
