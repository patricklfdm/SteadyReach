"""Freeze sources, predict without the holdout readings, then score two field checks."""
import argparse
import json
import math
import sys
from pathlib import Path
from statistics import mean

import h5py

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from examples.east_fork_wy.field_trial import FT, river_inputs
from ras_workflow import common as c, native
from ras_workflow.qa import BASE


def require(value, message):
    if not value:
        raise ValueError(message)


def barrel_depth(flow, diameter, slope, roughness):
    """US customary Manning depth for an open circular section below its discharge maximum."""
    def capacity(y):
        theta = 2 * math.acos(1 - 2 * y / diameter)
        area = diameter**2 * (theta - math.sin(theta)) / 8
        wetted = diameter * theta / 2
        return 1.486 * area * (area / wetted)**(2/3) * math.sqrt(slope) / roughness

    low, high = 0.0, 0.93 * diameter
    require(0 < flow <= capacity(high), 'Flow outside the registered part-full branch')
    for _ in range(60):
        mid = (low + high) / 2
        if capacity(mid) < flow:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def refs():
    return [c.item(p) for p in (HERE/'protocol.json', HERE/'observations.json', Path(__file__),
        REPO/'examples/east_fork_wy/training.json', REPO/'examples/east_fork_wy/field_trial.py',
        REPO/'ras_workflow/native.py', REPO/'ras_workflow/qa.py')]


def freeze(out, paths):
    protocol = c.read(HERE/'protocol.json')
    require(paths and len(paths)==3, 'Supply the original river, bed and culvert PDFs in that order')
    for key, path in zip(('river','bed','culvert'), paths):
        require(c.sha(path)==protocol['sources'][key]['sha256'], 'Source fingerprint mismatch: '+key)
    require(c.sha(REPO/'examples/east_fork_wy/training.json')==protocol['river']['training_sha256'],
            'Survey/roughness training data changed')
    out.mkdir(parents=True, exist_ok=False)
    c.save(out/'registration.json', dict(time=c.utc(), protocol=protocol, files=refs()))


def model_inputs(river):
    spec = c.read(REPO/'examples/east_fork_wy/training.json')
    return river_inputs(spec, mean(river['boundary']['bank_stages_m']), river['flow_m3s'], 'june12', river['n'])


def predict(out, reg):
    river, pipe = reg['protocol']['river'], reg['protocol']['culvert']
    engine = native.discover()
    require(engine['status']=='READY', str(engine.get('blocking_items')))
    geometry, scenario = model_inputs(river)
    project, expected = native.build(out/'model',dict(project_id='east_fork_june12',solver_logging='diagnostic'),
                                     scenario,geometry,survey_stationing_only=True)
    req = dict(run_id=c.unique_id(),case_kind='field_benchmark',project=c.rel(project),engine=engine,
               expected=expected,profiles=scenario['profiles'])
    c.save(out/'request.json',req)
    record = native.run_isolated(out/'request.json',180)
    hdf = project.with_suffix('.p01.hdf')
    require(record.get('compute_completed') and record.get('output_identity_verified') and
            c.sha(hdf)==record.get('hdf_sha256'), 'Unverified HEC-RAS completion; inspect execution.json')
    seal = dict(time=c.utc(),registration=c.item(out/'registration.json'),native=c.item(hdf),
                execution=c.item(out/'execution.json'),run=req['run_id'],
                river=native_rows(hdf,geometry,scenario,river),culvert=pipe_rows(pipe))
    c.save(out/'prediction.json',seal)


def native_rows(hdf, geometry, scenario, river):
    sections = {s['rs']:s for s in geometry['cross_sections']}
    rows = []
    with h5py.File(hdf) as f:
        group = f[BASE+'/Cross Sections']
        stations = f['Results/Steady/Output/Geometry Info/Cross Section Attributes']['Station']
        require(list(f[BASE+'/Profile Names'].asstr()[:])==['JUNE12'], 'Unexpected native profile')
        for index, station in enumerate(stations):
            rs = float(station)
            stage = float(group['Water Surface'][0,index])
            q = float(group['Flow'][0,index])
            z = sections[rs]['elevation_ft']
            require(math.isfinite(stage) and abs(q-scenario['profiles'][0]['flow_cfs'])<=river['local_flow_readback_cfs'],
                    'Missing stage or unexpected local discharge')
            rows.append(dict(rs=rs,stage_ft=stage,flow_cfs=q,wet_ends=[stage>z[0],stage>z[-1]]))
    require(sorted(r['rs'] for r in rows)==sorted(sections), 'Native stations do not match the frozen reach')
    boundary = next(r for r in rows if r['rs']==river['boundary']['rs'])
    require(abs(boundary['stage_ft']-geometry['boundaries']['downstream']['stages_ft'][0]) <=
            river['boundary_readback_ft'], 'Outlet readback mismatch')
    return rows


def pipe_rows(pipe):
    return [dict(flow_cfs=q,depth_ft=barrel_depth(q,pipe['diameter_ft'],pipe['slope'],pipe['training']['n']))
              for q in pipe['holdout_flows_cfs']]


def comparison(modeled, observed, limit, uncertainty):
    delta = modeled-observed
    if abs(delta)>limit:
        state='EXCEEDED'
    elif uncertainty is None:
        state='PENDING_ACCURACY'
    else:
        state='WITHIN' if abs(delta)+uncertainty<=limit else 'INDETERMINATE'
    return dict(modeled_ft=modeled,observed_ft=observed,residual_ft=delta,tolerance_ft=limit,
                uncertainty_ft=uncertainty,state=state)


def score(out, reg):
    pred = c.read(out/'prediction.json')
    require(pred['registration']==c.item(out/'registration.json') and c.intact([pred['native'],pred['execution']]),
            'Registration or native evidence changed')
    river, pipe = reg['protocol']['river'],reg['protocol']['culvert']
    record=c.read(c.ROOT/pred['execution']['path'])
    require(record['run_id']==pred['run'] and record['hdf_sha256']==pred['native']['sha256'] and
            record['compute_completed'] and record['output_identity_verified'], 'Unverified solver identity')
    geometry,scenario=model_inputs(river)
    require(pred['river']==native_rows(c.ROOT/pred['native']['path'],geometry,scenario,river)
            and pred['culvert']==pipe_rows(pipe),'Predictions differ from the native result or frozen pipe inputs')
    data = c.read(HERE/'observations.json')
    stages = data['river']['interior']
    depths = data['culvert']['observations']
    require(data['river']['event']==river['event'] and [r['rs'] for r in stages]==river['holdouts'] and
            data['river']['upstream_diagnostic']['rs']==river['diagnostic_rs'] and
            river['boundary']['rs'] not in river['holdouts'] and river['diagnostic_rs'] not in river['holdouts'] and
            data['culvert']['quantity']==pipe['quantity'] and
            [r['flow_cfs'] for r in depths]==pipe['holdout_flows_cfs'], 'Holdouts differ from the registration')
    by_rs = {r['rs']:r for r in pred['river']}
    offset = c.read(REPO/'examples/east_fork_wy/training.json')['offset_m']
    def stage(r):
        obs = (offset+mean(r['bank_m']))*FT
        return dict(rs=r['rs'],time=r['time'],**comparison(by_rs[r['rs']]['stage_ft'],obs,
                           river['absolute_stage_tolerance_ft'],river['stage_uncertainty_ft']))
    q_to_depth = {r['flow_cfs']:r['depth_ft'] for r in pred['culvert']}
    result = dict(time=c.utc(),prediction=c.item(out/'prediction.json'),run=pred['run'],native=pred['native'],
        river=[stage(r) for r in stages],diagnostic_only=stage(data['river']['upstream_diagnostic']),
        wet_ends=[r for r in pred['river'] if any(r['wet_ends'])],
        culvert=[dict(flow_cfs=r['flow_cfs'],**comparison(q_to_depth[r['flow_cfs']],r['depth_ft'],
                     pipe['depth_tolerance_ft'],pipe['depth_uncertainty_ft'])) for r in depths],
        crossing='PENDING_FIELD_DATA',crossing_missing=pipe['crossing_requirements'])
    result['river_use']='DIAGNOSTIC_WET_ENDS' if result['wet_ends'] else 'STATION_SCORES_ONLY'
    result['culvert_use']='BARREL_COMPONENT_ONLY'
    target=out/'score.json'
    if target.exists():
        original=c.read(target)
        result['time']=original['time']
        require(result==original,'Existing score differs; keep it and investigate')
    else:
        c.save(target,result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('step',choices=['freeze','predict','score'])
    cli.add_argument('directory',type=Path)
    cli.add_argument('pdfs',nargs='*',type=Path)
    args=cli.parse_args()
    folder=c.safe_path(REPO,args.directory)
    if args.step=='freeze':
        freeze(folder,args.pdfs)
    else:
        reg=c.read(folder/'registration.json')
        require(c.intact(reg['files']), 'Registered inputs or runner changed')
        with c.lock(folder/'trial.lock'):
            if args.step=='predict':
                require(not (folder/'prediction.json').exists(), 'Prediction already sealed; proceed to score')
                predict(folder,reg)
            else:
                score(folder,reg)
