"""Replay the ordinary bank-survey import with the archived East Fork field records."""
import argparse
import csv
import io
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from ras_workflow import bank_survey, common as c
from ras_workflow.bank_coverage import sides
from examples.field_checks.coverage_replay import run as field_coverage


def run(folder,bed,mercer,wisconsin,dest):
    result=field_coverage(folder,bed,mercer,wisconsin,dest)
    sealed=c.read(folder/'score.json')['native']['river4']
    inputs=c.read(c.ROOT/sealed['inputs']['path'])
    profiles=[dict(profile_id=p['id']) for p in inputs['scenario']['profiles']]
    native=sides(dict(raw_hdf=sealed['native'],raw_controller=sealed['controller'],profiles=profiles))
    original=c.read(HERE/'event_geometry.json')
    events={r['id']:r for r in original['events']}
    offsets={str(r['rs']):r['start_m'] for r in original['sections']}
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream,fieldnames=bank_survey.COLUMNS);writer.writeheader()
    for r in result['east_fork']['rows']:
        event=events[r['event']]
        writer.writerow(dict(event=r['event'],profile=r['event']+'BASE',date=event['date'],rs=r['rs'],side=r['side'],
                             axis_unit='m',left_end=offsets[r['rs']],edge=r['measured_edge_m'],survey_time=r['survey_local_time'],
                             flow_time=event['flow_time'],flow=event['q_m3s'],flow_unit='m3/s',role='context',
                             measurement_method='surveyed_edge',total_method='rating_curve',clock_basis='publication local time',
                             source=f"USGS OFR 82-360 p. {r['survey_page']}"))
    from ras_workflow.validation_plan import station_flows
    rows=bank_survey.inspect(stream.getvalue(),native,inputs['geometry'],flows=station_flows({'raw_hdf':sealed['native']}))
    for row,expected in zip(rows,result['east_fork']['rows'],strict=True):
        if (row['extent']!=expected['field_extent'] or row['native_status']!=expected['status'] or row['located']
                or row['timing']!='DIFFERENT_TIME' or 'LOCATE' not in row['actions']):
            raise ValueError('Historical survey coverage changed: '+str(row))
    (dest/'east_fork_import.csv').write_bytes(stream.getvalue().encode('utf-8-sig'))
    from base64 import b64decode
    (dest/'east_fork_tasks.csv').write_bytes(b64decode(bank_survey.worksheet(rows)))
    c.save(dest/'bank_replay.json',dict(rows=rows,brief=bank_survey.brief(rows),source_score=result['original_score'],
                                        native=sealed['native'],solver_runs=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('folder','bed','mercer','wisconsin','dest'):parser.add_argument(name,type=Path)
    run(**vars(parser.parse_args()))
