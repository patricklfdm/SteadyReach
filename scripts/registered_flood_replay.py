"""Audit the New Madrid holdout from the registered USGS series and two sealed native forecasts."""
from datetime import datetime
from pathlib import Path

from ras_workflow.common import ROOT, intact, item, read, safe_path
from ras_workflow.factor_study import native_frame
from ras_workflow.revision_inputs import station_key


PROTOCOL_SHA256 = '3cd93dc24f85c6e228f248825124945e4782373b8178b0233d9dbcdc6169976b'


def audit(folder):
    folder=safe_path(ROOT,folder)
    ref=read(folder/'registration.json')['protocol']
    seal=read(folder/'seal.json')
    if (ref['sha256']!=PROTOCOL_SHA256 or ref!=item(folder/'protocol.json') or seal['protocol']!=ref
            or not intact([seal['forecast_code'],*seal['forecasts'].values()])):
        raise ValueError('Restore the registered New Madrid event and both sealed forecasts')
    p=read(ROOT/ref['path'])
    if not intact([*p['inputs'],*p['geometry'].values()]):
        raise ValueError('Registered field series or geometry changed')
    frames={}
    forecasts={}
    for level in ('coarse','fine'):
        run=read(ROOT/seal['forecasts'][level]['path'])
        if run['protocol']!=ref or not intact([run['hdf'],*run['evidence']]):
            raise ValueError('Native forecast evidence changed: '+level)
        frame=native_frame(ROOT/run['hdf']['path'],'May06',p['q_cfs'])
        if frame!=run['sections']:raise ValueError('Native section results differ from sealed forecast')
        frames[level]=frame
        forecasts[level]=dict(run=run['run'],hdf=run['hdf'])
    # Open observations only after validating both inventories and native predictions.
    interior=[]
    for sensor,v in p['records'].items():
        if v['role']!='holdout':continue
        sources=[s for s in p['inputs'] if Path(s['path']).name=='series_'+sensor]
        if len(sources)!=1:raise ValueError('Missing registered water-level series: '+sensor)
        series,=read(ROOT/sources[0]['path'])['value']['timeSeries']
        if (series['sourceInfo']['siteCode'][0]['value']!=v['station']
                or series['variable']['variableCode'][0]['value']!='00065'):
            raise ValueError('Holdout sensor or observed property mismatch')
        values=[float(r['value']) for r in series['values'][0]['value'] if
                datetime.fromisoformat(r['dateTime'])==datetime.fromisoformat(p['event_utc']) and 'A' in r['qualifiers']]
        observed,=values
        rs=station_key(v['rs'])
        residuals={k:frame[rs]['wse_ft']-observed for k,frame in frames.items()}
        interior.append(dict(sensor=sensor,rs=rs,observed_ft=observed,uncertainty_ft=v['uncertainty_ft'],residual_ft=residuals))
    coarse, fine=frames['coarse'],frames['fine']
    delta={rs:fine[rs]['wse_ft']-row['wse_ft'] for rs,row in coarse.items()}
    peak=max(delta,key=lambda k:abs(delta[k]))
    s=read(folder/'score.json')
    for r in interior:
        saved,=[c for c in s['checks'] if c['sensor']==r['sensor']]
        if any(saved[k]['residual_ft']!=v for k,v in r['residual_ft'].items()):
            raise ValueError('Registered residual differs from original measurements')
    criteria=p['criteria']
    from ras_workflow.evidence_extent import build
    from ras_workflow.validation_plan import score
    event=p['event_utc'][:10]
    plan=[];observations=[];flows={}
    for row in interior:
        rs=row['rs'];observed=row['observed_ft'];modeled=coarse[rs]['wse_ft']
        spec=dict(profile='May06',rs=rs,event='New Madrid',date=event,role='holdout')
        plan.append(dict(spec,tolerance_ft=criteria['point_ft']))
        observations.append(dict(spec,location=dict(rs=rs),kind='stage',observed_ft=observed,
                            model_ft=modeled,residual_ft=modeled-observed,flow_cfs=p['q_cfs'],
                            uncertainty_ft=row['uncertainty_ft']))
        flows['May06',rs]=p['q_cfs']
    summary=dict(configuration=dict(production_scope=dict(validation_plan=plan)),hydraulics=dict(
        model_type='river',run_id=forecasts['coarse']['run'],profiles=[dict(profile_id='May06',flow_cfs=p['q_cfs'])]))
    extent=build(summary,dict(purpose='review'),score(summary,observations,flows))
    if {r['state'] for r in extent}!={'WITHIN','EXCEEDED','NO_INDEPENDENT_SPLIT'}:
        raise ValueError('The stage observations must support exactly one interior point and leave the split unverified')
    maxima={k:max(abs(r['residual_ft'][k]) for r in interior) for k in frames}
    mean={k:sum(r['residual_ft'][k] for r in interior)/len(interior) for k in frames}
    if (len(interior)!=criteria['independent_locations'] or len({r['rs'] for r in interior})!=len(interior)
            or set(r['sensor'] for r in interior)!={'h17','h21'} or maxima['coarse']<=criteria['point_ft']
            or abs(delta[peak])<=criteria['refinement_ft'] or s['status']!='INVESTIGATE'
            or delta[peak]!=s['refinement']['signed_change_ft'] or peak!=s['refinement']['worst_rs']):
        raise ValueError('New Madrid limitations differ from the preregistered regression')
    return dict(protocol=ref,seal=item(folder/'seal.json'),score=item(folder/'score.json'),status=s['status'],
                scope=p['scope'],criteria=criteria,holdouts=interior,mean_residual_ft=mean,maximum_abs_ft=maxima,
                spacing=dict(rs=peak,change_ft=delta[peak]),forecasts=forecasts,evidence_extent=extent)
