"""Native computations and matched-station interpretation for the paced demo."""
import math
import os
from ras_workflow import inputs,cli,automatic_ranking as ranking
from ras_workflow.common import ROOT,item,read,save,sha,utc
from ras_workflow.section_spacing import confirm_geometry,refine,intervals
from .preparation import artifact,load,sample
from .sources import KIT,FIS

def slopes(rows,factor):
    from ras_workflow.river_boundary import trend
    def bed(r):
        l,u=r['bank_stations_ft']
        return min(z for x,z in zip(r['station_ft'],r['elevation_ft']) if l<=x<=u)
    def distance(a,b):return math.dist(a,b)*factor
    result={}
    for side,group in [('upstream',rows[:3]),('downstream',rows[-3:])]:
        vals=[(bed(a)-bed(b))/distance(a['center_xy'],b['center_xy']) for a,b in zip(group,group[1:])]
        derived=trend(rows,side,bed,distance) if min(vals)<=0 else None
        result[side]=round(sum(vals)/len(vals),6) if min(vals)>0 else derived['slope'] if derived else None
    return result

def seal(d,g,parameters,o):
    d.mkdir(parents=True,exist_ok=True)
    p=parameters.copy()
    config=inputs.template('pagosa_demo',o['scope']['latitude'],o['scope']['longitude'])
    def relative(entry):return os.path.relpath(ROOT/entry['path'],d)
    t=o['terrain'];fis=o['fis']
    config.update(title='Pagosa Springs | San Juan River Q100',model_type='river',production_scope={'purpose':'screening'},
        terrain=dict(mode='local',raster=relative(t['dem']),provenance=relative(t['provenance']),vertical_unit='m',vertical_datum='NAVD88'),
        geometry='geometry.json',authorization='authorization.json',geometry_review='Explicit operator step for a conditional enterprise demonstration.',
        delivery=dict(enabled=False,mapping_enabled=True,imagery=dict(mode='local',raster=os.path.relpath(KIT/'aerial.tif',d),source=str(read(KIT/'sources.json')['files']['aerial.tif']['origin'])),
                      additional_sources=[os.path.relpath(KIT/FIS,d),os.path.relpath(KIT/'sources.json',d)]))
    config['scenarios'][0].update(channel_n=p['channel_n'],overbank_n=p['overbank_n'],parameter_source=f"FEMA FIS {FIS} p. {fis['roughness_page']}, San Juan River ranges; operator-selected conditional n values.")
    note=f"FEMA FIS {FIS}, p. {fis['flow_page']}, {fis['location_row']}, 1% AEP table value {fis['flow_cfs']} cfs."
    if p['flow_cfs']!=fis['flow_cfs']:note+=' Operator changed Q for this trial; the adjusted input is an assumption.'
    config['scenarios'][0]['profiles'][0].update(flow_cfs=p['flow_cfs'],source=note,approved_for_model=True)
    g.update(provenance=[t['dem'],t['provenance'],o['reach']['record']],channel_geometry_basis=p['bed'],flow_regime=p['regime'],boundaries={k:{'type':'normal_depth'} for k in ('upstream','downstream')},
             boundary_slopes={k:p[k+'_slope'] for k in ('upstream','downstream')})
    check=artifact(d,'confirmation.json',dict(inputs=p,created=utc(),purpose='Conditional screening',geometry_source='USGS surface DEM, unmeasured submerged bed'))
    g=confirm_geometry(g,check,basis='Displayed terrain sections, banks, slopes and reach scope accepted for this conditional calculation.')
    save(d/'geometry.json',g)
    save(d/'authorization.json',dict(project_id=config['project_id'],allowed_geometry_sha256=sha(d/'geometry.json'),decision=check,
                                     scope='Local request for a Pagosa conditional trial. Engineering acceptance pending.'))
    cp=d/'project.json';save(cp,config)
    gate,_=inputs.gate(cp,config,config['scenarios'][0])
    if gate['blocking_items']:raise ValueError(str(gate['blocking_items'][:8]))
    return item(cp),item(d/'geometry.json')

def run_native(d,cp,geom):
    config=load(cp);load(geom)
    path=ROOT/cp['path']
    code=cli.execute(path,'q100',True,240,trial_only=True)
    state=read(path.parent/'state.json')
    if code not in (0,3) or state['calculation_status']!='COMPUTED' or state.get('errors'):raise ValueError('HEC-RAS: '+str(state.get('errors')))
    summary=state['latest_summary'];doc=load(summary);h=doc['hydraulics']
    if doc['solver_reused'] or h['run_id']!=doc['attempt_id']:raise ValueError('Fresh native run identity mismatch')
    e=ranking.native_edition('case',summary);metrics=e['metrics'];p=h['profiles'][0]
    return dict(run_id=h['run_id'],summary=summary,hdf=h['raw_hdf'],geometry=geom,configuration=cp,
                stages_ft=e['stages']['Q100'],sections=len(e['stages']['Q100']),metrics=metrics,flow_cfs=p['flow_cfs'],
                flow_residual_cfs=p['qa']['flow_balance_residual_cfs'],upstream_wse_ft=p['metrics']['upstream_wse_ft'],
                downstream_wse_ft=p['metrics']['downstream_wse_ft'],warning_file=e['native_file'])

def matched(a,b):
    vals={k:b['stages_ft'][k]-z for k,z in a['stages_ft'].items()}
    k=max(vals,key=lambda name:abs(vals[name]))
    return dict(max_abs_ft=abs(vals[k]),signed_ft=vals[k],station=k,all_ft=vals)

def chosen(o):
    return o[o['rank']['recommended']]

def compute(step,v,o,d):
    if step=='parameters':return dict(**v,reference_flow_cfs=o['fis']['flow_cfs'],bed_limit='Surface DEM only; no submerged survey',
        source_rows=o['fis']['rows'],bridge_effect='Normal-depth proxies; bridge backwater not modeled.')
    pars=o['parameters']
    if step=='gate':
        cp,geom=seal(d/'base',load(o['banks']['geometry']),pars,o)
        return dict(configuration=cp,geometry=geom,status='READY_CONDITIONAL',sections=o['banks']['count'])
    if step=='baseline':return run_native(d,o['gate']['configuration'],o['gate']['geometry'])
    if step=='qa':
        e=ranking.native_edition('baseline',o['baseline']['summary'])
        return dict(metrics=e['metrics'],messages=e['messages'],lateral_flow_jumps=e['jumps'],original=e['native_file'])
    if step in ('revision','revision2'):
        preview=o['repair' if step=='revision' else 'repair2']
        cp,geom=seal(d/'case',load(preview['geometry']),pars,o)
        return run_native(d,cp,geom)
    if step=='rank':
        versions=[ranking.native_edition(k,o[k]['summary']) for k in ('baseline','revision','revision2')]
        ranked=ranking.rank_versions(versions)
        if not ranked[0]['recommended']:raise ValueError('No eligible native edition for comparison.')
        return dict(recommended=ranked[0]['id'],ranking=artifact(d,'ranking.json',ranked),
                    comparison=[dict(edition=r['id'],**r['metrics'],max_wse_change=r['stage_difference'],side_flow_change=r['split_difference']) for r in ranked])
    best=chosen(o)
    if step in ('up_low','up_high','down_low','down_high'):
        side='upstream' if step.startswith('up_') else 'downstream'
        key=side+'_slope';values=dict(pars);values[key]*=v['multiplier']
        cp,geom=seal(d/'case',load(best['geometry']),values,o)
        result=run_native(d,cp,geom)
        return dict(**result,boundary=side,base_slope=pars[key],trial_slope=values[key],delta=matched(best,result))
    if step=='intervals':
        g=load(best['geometry']);s=sample(o)
        all_pairs=intervals(g,[],'all');e=ranking.native_edition('source',best['summary'])
        flagged={float(row['rs']) for group in e['messages'].values() for row in group if row.get('rs') and str(row['rs']).replace('.','',1).isdigit()}
        ordered=sorted(all_pairs,key=lambda p:-(int(p['upstream_rs'] in flagged)+int(p['downstream_rs'] in flagged)))
        selected=[];skipped=[]
        for pair in ordered:
            try:
                first,_,more=refine(g,[*selected,pair],s)
                second,_,_=refine(first,more,s)
            except ValueError as exc:
                skipped.append(dict(pair=pair,reason=str(exc)));continue
            selected.append(pair)
            if len(selected)>=v['interval_count']:break
        if not selected:raise ValueError('No compatible two-level interval. Revisit section geometry.')
        first,_,more=refine(g,selected,s);second,_,_=refine(first,more,s)
        return dict(selected=selected,excluded=skipped,total=len(all_pairs),threshold_ft=v['threshold_ft'],
                    level1=artifact(d,'level1.json',first),level2=artifact(d,'level2.json',second),
                    counts=[len(x['cross_sections']) for x in (g,first,second)])
    if step in ('level1','level2'):
        cp,geom=seal(d/'case',load(o['intervals'][step]),pars,o)
        r=run_native(d,cp,geom);previous=best if step=='level1' else o['level1']
        return dict(**r,delta=matched(previous,r))
    raise KeyError(step)
