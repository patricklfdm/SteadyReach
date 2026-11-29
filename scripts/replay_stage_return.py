"""Check a sealed New Madrid field return and its release decision on a disposable edition."""
import argparse
import csv
import io
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ras_workflow import app_core, common as c, recipient_handoff, result_guidance, stage_return
from ras_workflow.river_observations import COLUMNS


def replay(manifest,output):
    record=c.read(manifest)
    key=record['key']
    ref=record['summary']
    def args():
        return dict(revision=app_core.model(key)['revision'],summary_hash=ref['sha256'])
    def decision():
        a=result_guidance.collect(key,dict(**args(),include_assessment=True))['assessment']
        return a['purpose_decision']['evidence_extent'],a['edition_brief']['operating_action']
    folder=c.ROOT/ref['path']
    native=record['native']
    def runs():
        return sorted(str(p.relative_to(c.ROOT)) for p in app_core.folder(key).rglob('summary.json') if 'jobs' in p.parts)
    before=runs()
    with (folder.parent.parent.parent/'observed_profiles.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    def encode(values):
        buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=COLUMNS,extrasaction='ignore')
        w.writeheader();w.writerows(values)
        return buf.getvalue()
    scores,action=decision()
    result=stage_return.attach(key,dict(**args(),csv=encode(rows)))
    duplicate=stage_return.attach(key,dict(**args(),csv=encode(rows)))
    changed=[dict(r) for r in rows];changed[0]['elevation']=str(float(changed[0]['elevation'])+1)
    try:stage_return.attach(key,dict(**args(),csv=encode(changed)))
    except ValueError:pass
    else:raise ValueError('A changed blind reading was accepted on the same edition')
    try:recipient_handoff.export(key,args())
    except ValueError as error:
        if 'refresh the delivery' not in str(error):raise
    else:raise ValueError('Stale packages were released after a field return')
    after,final=decision()
    pts={r['station']:r for r in after if r['quantity']=='stage'}
    if not (after==scores and action['mode']==final['mode']=='STOP' and
            {k:v['state'] for k,v in pts.items()}=={'28645.04':'EXCEEDED','16479.75':'WITHIN'} and
            duplicate['changed'] is False and result['solver_runs']==0 and
            result['native']==native and c.intact([ref,native]) and before==runs()):
        raise ValueError('Changed native run, blind score, action or repeat behavior')
    c.save(output,dict(status='PASS',source_score_sha256=record['source_score_sha256'],summary=ref,native=native,
                       solver_runs=0,initial_return=result,repeated_return=duplicate,stages=pts,action=final,
                       decision='hold engineering release',changed_reading_rejected=True,stale_handoff_rejected=True))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();replay(a.manifest,a.output)
