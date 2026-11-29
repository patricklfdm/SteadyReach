"""Reproduce two field checks from a registered snapshot. All model coordinates are local."""
import argparse
from copy import deepcopy
from pathlib import Path
from statistics import mean
import sys

import h5py
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from examples.east_fork_wy.field_trial import FT, GRID, river_inputs
from ras_workflow import common as c, native
from ras_workflow.qa import BASE

CASES=('river4','river7','river13','pipe_large','pipe_small')


def need(ok,message):
    if not ok:raise ValueError(message)


def river_case(spec,level):
    g,_=river_inputs(spec,0,1,'event',spec['n'])
    originals=g['cross_sections']
    # Match the measured ends and banks, then linearly blend homologous positions.
    def at(section,frac):
        x=np.array(section['station_ft'])
        controls=[x[0],*section['bank_stations_ft'],x[-1]]
        pos=np.interp(frac,[0,1,2,3],controls)
        return pos,np.interp(pos,x,section['elevation_ft'])
    sections=[]
    for upper,lower in zip(originals,originals[1:]):
        sections.append(deepcopy(upper))
        for j in range(1,level):
            weight=j/level
            def blend(a,b):return (1-weight)*a+weight*b
            grid=np.linspace(0,3,61)
            x1,z1=at(upper,grid);x2,z2=at(lower,grid)
            x,z=blend(x1,x2),blend(z1,z2)
            rs=blend(upper['rs'],lower['rs'])
            y=rs*FT;half=(x[-1]-x[0])/2
            sections.append(dict(rs=rs,station_ft=x.tolist(),elevation_ft=z.tolist(),bank_stations_ft=[x[20],x[40]],
                center_xy=[0,y],cutline_xy=[[half,y],[-half,y]],expansion_contraction=upper['expansion_contraction']))
    sections.append(deepcopy(originals[-1]))
    for i,row in enumerate(sections):
        row['reach_lengths_ft']=[(row['rs']-sections[i+1]['rs'])*FT if i<len(sections)-1 else 0.]*3
    g['cross_sections']=sections
    stages=[];profiles=[]
    for event in spec['events']:
        for suffix,delta in [('BASE',0.),('LOW',spec['criteria']['boundary_steps_ft'][0]),('HIGH',spec['criteria']['boundary_steps_ft'][1])]:
            profiles.append(dict(id=event['id']+suffix,flow_cfs=round(event['q_m3s']*FT**3,3)))
            stages.append((spec['offset_m']+mean(event['outlet_m']))*FT+delta)
    g['boundaries']['downstream']['stages_ft']=stages
    return g,dict(id='event',channel_n=spec['n'],overbank_n=spec['n'],profiles=profiles)


def pipe_case(spec,scale):
    m=spec['mercer'];a=m['diagnostic_assumptions']
    stations=[67.4,57.4,9.,8.]
    z=m['approach_elevations_ft']
    x=m['approach_stations_ft']
    sections=[]
    for i,rs in enumerate(stations):
        drop=m['inverts_ft'][1]-m['inverts_ft'][0] if i>=2 else 0.
        sections.append(dict(rs=rs,station_ft=x,elevation_ft=[v+drop for v in z],
            bank_stations_ft=[x[1],x[-2]],center_xy=[5.,rs],cutline_xy=[[10.,rs],[0.,rs]],
            reach_lengths_ft=[rs-stations[i+1] if i<3 else 0.]*3,expansion_contraction=[.3,.1]))
    group=dict(name='Mercer',shape='circular',count=1,length_ft=m['length_ft'],rise_ft=m['diameter_ft'],
        span_ft=m['diameter_ft'],us_invert_ft=m['inverts_ft'][0],ds_invert_ft=m['inverts_ft'][1],
        distance_us_ft=m['approach_distance_ft'],centers_ft=[[5.,5.]],chart_scale=[3,scale],
        entrance_loss=a['entrance_loss'],exit_loss=a['exit_loss'],bottom_type='smooth concrete',
        inlet_description='Conditional beveled-ring proxy',depth_blocked_ft=0.,evidence_class='assumed')
    g=dict(schema_version='1.0',model_type='culvert',river='Mercer trib',reach='Local survey',
        hydraulic_unit='international_ft',horizontal_crs=GRID,map_reference='local_survey_chainage',
        channel_geometry_basis='conditional_approach_survey',vertical_datum='USGS EX01 local vertical datum',
        flow_regime='subcritical',boundaries={'downstream':dict(type='known_stage',stages_ft=[m['tailwater_ft']])},
        cross_sections=sections,structure=dict(rs=30.,us_xs_rs=57.4,ds_xs_rs=9.,groups=[group],
            road=dict(station_ft=[0.,10.],elevation_ft=[a['hypothetical_crest_ft']]*2,distance_us_ft=6.4,
                      width_ft=m['length_ft'],weir_coefficient=3.)),provenance=a)
    s=dict(id='mercer',culvert_n=m['barrel_n'],channel_n=m['approach_n'],overbank_n=m['approach_n'],
           profiles=[dict(id='METER',flow_cfs=m['flow_cfs'])])
    return g,s


def inputs(case,spec):
    if case.startswith('river'):return river_case(spec,{'river4':1,'river7':2,'river13':4}[case])
    return pipe_case(spec,2 if case=='pipe_large' else 1)


def freeze(folder,paths):
    spec=c.read(HERE/'event_geometry.json')
    for key,p in zip(('bed','stages','mercer'),paths,strict=True):
        need(c.sha(p)==spec['sources'][key],'Different source document: '+key)
    folder.mkdir(parents=True,exist_ok=False)
    files=[HERE/'event_geometry.json',HERE/'event_observations.json',Path(__file__),HERE.parent/'east_fork_wy/field_trial.py']
    files.extend(c.ROOT/'ras_workflow'/n for n in ('native.py','structures.py','inputs.py','worker.py','river.py'))
    c.save(folder/'registration.json',dict(time=c.utc(),files=[c.item(p) for p in files],case_inputs={
        name:c.digest(inputs(name,spec)) for name in CASES},criteria=spec['criteria']))


def native_rows(project):
    with h5py.File(project.with_suffix('.p01.hdf')) as h:
        names=list(h[BASE+'/Profile Names'].asstr()[:])
        stations=[float(s) for s in h['Results/Steady/Output/Geometry Info/Cross Section Attributes']['Station']]
        w=h[BASE+'/Cross Sections/Water Surface'][:];q=h[BASE+'/Cross Sections/Flow'][:]
        need(w.shape==q.shape==(len(names),len(stations)) and np.isfinite(w).all() and np.isfinite(q).all(),'Native inventory')
        return {n:{str(rs):dict(wse_ft=float(w[i,j]),flow_cfs=float(q[i,j])) for j,rs in enumerate(stations)} for i,n in enumerate(names)}


def predict(folder,reg,spec):
    engine=native.discover()
    need(engine['status']=='READY',str(engine.get('blocking_items')))
    for name in CASES:
        case=folder/name;g,s=inputs(name,spec)
        need(c.digest((g,s))==reg['case_inputs'][name],'Frozen scenario changed')
        if (case/'seal.json').is_file():continue
        case.mkdir(exist_ok=False)
        c.save(case/'inputs.json',dict(geometry=g,scenario=s))
        project,expected=native.build(case/'model',dict(project_id=name,solver_logging='diagnostic'),s,g,survey_stationing_only=True)
        req=dict(run_id=c.unique_id(),case_kind='field_benchmark',project=c.rel(project),engine=engine,expected=expected,profiles=s['profiles'])
        c.save(case/'request.json',req)
        run=native.run_isolated(case/'request.json',180)
        hdf=c.item(project.with_suffix('.p01.hdf'))
        need(run.get('compute_completed') and run.get('output_identity_verified') and run['hdf_sha256']==hdf['sha256'],'Native identity: '+name)
        c.save(case/'seal.json',dict(native=hdf,execution=c.item(case/'execution.json'),controller=c.item(project.parent/'controller_output.json'),
                 inputs=c.item(case/'inputs.json'),run=req['run_id'],registration=c.item(folder/'registration.json')))
        print(name,req['run_id'],flush=True)


def score(folder,reg,spec):
    obs=c.read(HERE/'event_observations.json')
    all_rows={};seals={}
    for name in CASES:
        case=folder/name; rec=c.read(case/'seal.json');seals[name]=rec
        need(rec['registration']==c.item(folder/'registration.json') and c.intact([rec[k] for k in ('native','execution','controller','inputs')]),'Evidence changed')
        run=c.read(case/'execution.json')
        g,s=inputs(name,spec);source=c.read(case/'inputs.json')
        need(run['run_id']==rec['run'] and run['hdf_sha256']==rec['native']['sha256'] and
             reg['case_inputs'][name]==c.digest((source['geometry'],source['scenario']))==c.digest((g,s)), 'Case identity mismatch')
        rows=native_rows(case/'model/Model.prj');all_rows[name]=rows
        for i,p in enumerate(s['profiles']):
            sections=rows[p['id']]
            need(set(sections)=={str(float(x['rs'])) for x in g['cross_sections']},'Station mismatch')
            need(all(abs(v['flow_cfs']-p['flow_cfs'])<=spec['criteria']['flow_readback_cfs'] for v in sections.values()),'Flow readback')
            tail=sections[str(float(g['cross_sections'][-1]['rs']))]['wse_ft']
            need(abs(tail-g['boundaries']['downstream']['stages_ft'][i])<=spec['criteria']['tailwater_readback_ft'],'Tailwater mismatch')
    river={}
    for event in spec['events']:
        key=event['id'];profile=key+'BASE';base=all_rows['river4'][profile]
        target=obs['events'][key];rows=[]
        for rs,pair in target.items():
            modeled=base[str(float(rs))]['wse_ft'];value=(spec['offset_m']+mean(pair))*FT
            rows.append(dict(rs=rs,modeled_ft=modeled,observed_ft=value,residual_ft=modeled-value,
                state='EXCEEDED' if abs(modeled-value)>reg['criteria']['stage_ft'] else 'PENDING_ACCURACY'))
        def delta(a,b,stations):
            return max((dict(rs=k,delta_ft=a[k]['wse_ft']-b[k]['wse_ft']) for k in stations),key=lambda r:abs(r['delta_ft']))
        changes=[delta(all_rows[b][profile],all_rows[a][profile],all_rows[a][profile]) for a,b in [('river4','river7'),('river7','river13')]]
        wet={}
        for sec in spec['sections']:
            level=base[str(float(sec['rs']))]['wse_ft']
            wet[str(sec['rs'])]=[level>(spec['offset_m']+sec['z'][i])*FT for i in (0,-1)]
        interior=[str(float(k)) for k in target]
        river[key]=dict(role=event['role'],q_m3s=event['q_m3s'],scores=rows,wet_ends=wet,spacing_changes=changes,
            spacing_within=all(abs(k['delta_ft'])<=reg['criteria']['spacing_ft'] for k in changes),
            boundary_changes=[delta(all_rows['river4'][key+suffix],base,interior) for suffix in ('LOW','HIGH')],
            use='DIAGNOSTIC_PENDING_FLOODPLAIN_AND_ACCURACY')
    pipe={}
    for case in ('pipe_large','pipe_small'):
        stage=all_rows[case]['METER']['57.4']['wse_ft'];meas=obs['mercer']['approach_ft']
        controller=c.read(c.ROOT/seals[case]['controller']['path'])
        structure=next(r for r in controller['rows'] if r.get('node_type'))
        vals=structure['metrics']
        def metric(k):
            v=(vals.get(k) or [None])[0]
            return v if c.finite(v) and abs(v)<1e29 else None
        barrel=metric('Q Culv Group');road=metric('Q Weir')
        balance=None if road is None or barrel is None else spec['mercer']['flow_cfs']-barrel-road
        pipe[case]=dict(modeled_ft=stage,observed_ft=meas,residual_ft=stage-meas,flow_cfs=spec['mercer']['flow_cfs'],
            barrel_cfs=barrel,road_cfs=road,balance_cfs=balance,within_balance=None if balance is None else abs(balance)<=reg['criteria']['mercer_q_balance_cfs'],
            within_numeric_limit=abs(stage-meas)<=reg['criteria']['mercer_stage_ft'],headwater='PENDING_SITE_GEOMETRY_AND_ACCURACY',
            road_overtopping='PENDING_FIELD_DATA',road_flow='PENDING_FIELD_DATA')
    result=dict(registration=c.item(folder/'registration.json'),native=seals,river=river,mercer=pipe,
        published_cap_residual_ft=round(obs['mercer']['published_cap_approach_ft']-obs['mercer']['approach_ft'],3))
    dest=folder/'score.json'
    if dest.exists():need(c.read(dest)==result,'Existing score differs')
    else:c.save(dest,result)
    print(dest,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step',choices=['freeze','predict','score'])
    parser.add_argument('folder',type=Path);parser.add_argument('pdfs',nargs='*',type=Path)
    args=parser.parse_args();folder=c.safe_path(c.ROOT,args.folder)
    if args.step=='freeze':freeze(folder,args.pdfs)
    else:
        reg=c.read(folder/'registration.json');need(c.intact(reg['files']),'Registered input or program changed')
        with c.lock(folder/'trial.lock'):
            (predict if args.step=='predict' else score)(folder,reg,c.read(HERE/'event_geometry.json'))
