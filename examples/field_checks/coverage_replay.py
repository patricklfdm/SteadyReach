"""Audit surveyed water edges and crossing observations against the frozen field runs."""
import argparse
import csv
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from ras_workflow import common as c
from ras_workflow.bank_coverage import sides
from ras_workflow.quantity_return import road_occurrence
from scripts.published_crossings import pages
from examples.field_checks.event_replay import score, need


def crossing_report(path):
    doc=pages(path,'73c1a46261c72c37ea85a6d9fd2539707762070909b198a22213836b7a094fcd')
    # Built stream-simulation geometry appears in table 4.2. Table 4.1 lists replacement alternatives.
    site=re.search(r'13\s*McCarthy\s+9\.7\s+Alum box\s+(10\.00)\s+(4\.83)\s+(31\.5)\s+2010',doc[33])
    wet=re.search(r'13\s*McCarthy3\.04\.1(Yes|No)Survived',doc[10])
    road=re.search(r'13\s*McCarthy\s*(172)\s*(37)\s*0\.56',doc[27])
    need(site and wet and road and 'FR 184218MC3' in doc[9] and '470155116' in doc[9],'McCarthy source rows changed')
    need('estimated by adjusting' in doc[15] and 'derived from the detailed culvert output' in doc[15],
         'Confirm the reconstruction method before classifying road discharge')
    observed=wet[1]=='Yes'
    state,en,zh=road_occurrence(observed,None,False)
    return dict(site='McCarthy Creek / FR 184',site_number=13,site_id='218MC3',event='July 2016 Wisconsin flood',
                source_sha256=c.sha(path),printed_pages=[6,7,12,24,27,30],shape='aluminum box',
                span_ft=float(site[1]),rise_ft=float(site[2]),length_ft=float(site[3]),
                field_occurrence='OBSERVED_WET' if observed else 'OBSERVED_DRY',photo='Figure 5a, post-flood surface',
                published_peak_cfs=470,published_road_cfs=int(road[1]),published_share_pct=int(road[2]),
                flow_method='reconstructed from event flood marks',independent_road_flow_cfs=None,
                native_comparison=state,notes=dict(en=en,zh=zh),required=['original model and road survey','independent event discharge'])


def registered_files(folder,records):
    """Forecasts retain their original engine code, even as the release under test changes."""
    for ref in records:
        if c.intact([ref]):continue
        name=Path(ref['path'])
        if name.parent!=Path('ras_workflow') or name.suffix!='.py':return False
        archived=c.safe_path(c.ROOT,folder/'registered_code'/name)
        if not archived.is_file() or archived.stat().st_size!=ref['size_bytes'] or c.sha(archived)!=ref['sha256']:
            return False
    return bool(records)


def run(folder,bed,mercer,wisconsin,dest):
    from scripts.published_crossings import audit
    spec=c.read(HERE/'event_geometry.json');history=c.read(HERE/'event_edges.json')
    need(c.sha(bed)==history['bed_sha256']==spec['sources']['bed'],'East Fork survey edition changed')
    need(c.sha(mercer)==spec['sources']['mercer'],'Mercer publication changed')
    reg=c.read(folder/'registration.json')
    need(registered_files(folder,reg['files']),'Restore the registered originals and exact historical engine files under registered_code/')
    score(folder,reg,spec)
    original=c.read(folder/'score.json')
    rec=original['native']['river4'];scenario=c.read(c.ROOT/rec['inputs']['path'])['scenario']
    hyd=dict(raw_hdf=rec['native'],raw_controller=rec['controller'],run_id=rec['run'],
             profiles=[dict(profile_id=p['id']) for p in scenario['profiles']])
    native=sides(hyd)
    sections={str(s['rs']):s for s in spec['sections']}
    observations={(r['event'],r['rs']):r for r in history['data']}
    rows=[]
    for event in spec['events']:
        for edge in native[event['id']+'BASE']:
            rs=edge['rs'];side=edge['side'];station=sections[rs];obs=observations[event['id'],rs]
            value=obs[side];coordinate=float(value.lstrip('<>'))
            limit=station['start_m']+(len(station['z'])-1 if side=='right' else 0)
            outside=coordinate<limit if side=='left' else coordinate>limit
            coverage=('OUTSIDE_UNBOUNDED' if value[0] in '<>' else 'OUTSIDE_LOCATED' if outside else
                      'AT_SURVEY_END' if coordinate==limit else 'WITHIN_SURVEY')
            rows.append(dict(event=event['id'],**edge,survey_page=obs['page'],survey_local_time=obs['time'],
                             discharge_local_time=event['flow_time'],geometry_date='1980-06-12',
                             measured_edge_m=value,model_end_m=limit,field_extent=coverage,
                             action='obtain outer topography and flood limit' if coverage!='WITHIN_SURVEY' or edge['status']!='DRY' else 'retain measured extent'))
    need(len(rows)==16,'Two banks at four stations in two events required')
    wet={key:[(r['rs'],r['side']) for r in rows if r['event']==key and r['status']=='WET'] for key in original['river']}
    need(len(wet['JUN12'])==8 and set(wet['JUN20PM'])=={('301','right'),('421','left'),('421','right')},'Changed native wet ends')
    published=audit(mercer,wisconsin)['mercer'];pipe=original['mercer']
    for v in pipe.values():
        need(v['observed_ft']==8.65 and v['within_numeric_limit'] and v['road_cfs'] is None and v['balance_cfs'] is None,'Mercer crossing result changed')
    out=dict(original_score=c.item(folder/'score.json'),east_fork=dict(rows=rows,wet=wet,
             event_scores=original['river'],georeference='local measured chainage only',
             status='PENDING_EVENT_FLOODPLAIN_AND_VERTICAL_ACCURACY'),
             mercer=dict(source=published,cases=pipe,field_occurrence='UNKNOWN',road_discharge='UNKNOWN',flow_balance='UNKNOWN'),
             wisconsin=crossing_report(wisconsin))
    need(out['wisconsin']['field_occurrence']=='OBSERVED_WET' and out['wisconsin']['native_comparison']=='missing','Road occurrence classification')
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/'bank_survey.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    c.save(dest/'field_coverage.json',out)
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('folder','bed','mercer','wisconsin','dest'):parser.add_argument(name,type=Path)
    run(**vars(parser.parse_args()))
