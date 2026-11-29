"""Same-host release check on a disposable Pagosa revision with four verified endpoint trials."""
import argparse
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ras_workflow import app_check_batch as batch, app_core as core, sensitivity_ranges, edition_advice
from ras_workflow.common import intact, read, safe_path, save
from ras_workflow.study import verified_case, case_project
from edition_release import transfer, need, choose


def check(key,out):
    out=safe_path(ROOT,out);out.mkdir(parents=True,exist_ok=True)
    m=core.model(key)
    need(m.get('parent_revision') and m.get('model_type')=='river','Select a computed river revision')
    prior=m['summary'];raw=read(ROOT/prior['path'])['hydraulics']['raw_hdf']
    planfile=out/'single.json'
    if not planfile.exists():
        before=batch.prepare(key,dict(revision=m['revision'],integrated=True,question='boundary'))
        step=before['plan']['steps'][0]
        need(before['plan']['maximum_calculations']==0 and len(step['reused'])==4,'Restore four matching cases')
        parameters=step['parameters'];dst=next(p for p in parameters if p['path']=='boundary_slopes.downstream')
        project=ROOT/m['active_project'];geometry=read(project.parent/read(project)['geometry'])
        dst['low']=(geometry['boundary_slopes']['downstream']+dst['low'])/2
        ranges=sensitivity_ranges.current(core.model(key),strict=True)
        opts=dict(integrated=True,question='boundary',range_token=ranges['token'],parameters=parameters,
                  threshold_ft=.10,threshold_basis='Pagosa Q100 diagnostic screen, 0.10 ft',calculation_budget=1)
        preview=batch.prepare(key,dict(**opts,revision=core.model(key)['revision']))
        mixed=preview['plan']['steps'][0]
        need(len(mixed['reused'])==3 and len(mixed['new_trials'])==1 and preview['plan']['maximum_calculations']==1,'Expected exactly one missing case')
        save(planfile,dict(key=key,prior=prior,raw=raw,entry=preview['entry'],token=preview['token'],step=mixed,options=opts))
    receipt=read(planfile)
    need(receipt['key']==key and receipt['prior']==prior and intact([raw,receipt['entry']]),'Restore original edition')
    jobfile=out/'job.json'
    if not jobfile.exists():
        job=batch.start(key,dict(revision=core.model(key)['revision'],confirmed=True,token=receipt['token']))
        save(jobfile,job)
    job=read(jobfile);until=time.monotonic()+1800
    while read(ROOT/job['task'])['status']=='RUNNING' and time.monotonic()<until:time.sleep(1)
    need(read(ROOT/job['task'])['status']=='FINISHED',str(read(ROOT/job['task'])))
    model=core.model(key);need(batch.progress(model)['status']=='COMPLETED_WITH_LIMITATIONS','Incomplete batch')
    direction=ROOT/receipt['step']['study']['path']
    study=read(direction);execution=read(direction.parent/'execution.json')
    verified=[]
    for case in study['cases']:
        row=next(r for r in execution['cases'] if r['id']==case['id'])
        cp=case_project(case);_,_,h=verified_case(row,cp,read(cp))
        jobs=list((direction.parent/'cases'/case['id']/'jobs').glob('*'))
        verified.append(dict(case=case['id'],run=h['run_id'],native=h['raw_hdf'],summary=row['summary'],jobs=len(jobs)))
    need(sum(r['jobs'] for r in verified)==1,'Unexpected new native job count')
    reused_runs=[]
    for cached in receipt['step']['reused']:
        need(intact([cached['source']]),'Original sensitivity analysis changed')
        previous=read(ROOT/cached['source']['path'])
        comparison=next(r for r in previous['comparisons'] if r['case']==cached['case'])
        need(intact(comparison['sources']) and prior in comparison['sources'],'Cached comparison does not match the baseline')
        ref=next(s for s in comparison['sources'] if s!=prior)
        h=read(ROOT/ref['path'])['hydraulics']
        need(h['run_id']==comparison['candidate_run_id'] and intact([h['raw_controller'],h['raw_hdf']]),'Cached native run changed')
        reused_runs.append(dict(case=cached['case'],run=h['run_id'],summary=ref,native=h['raw_hdf']))
    need(len({r['run'] for r in reused_runs+verified})==5,'Expected one baseline and four distinct single-factor trials')
    repeat=batch.prepare(key,dict(**receipt['options'],revision=model['revision']))
    need(repeat['plan']['maximum_calculations']==0 and len(repeat['plan']['steps'][0]['reused'])==4,'Repeat would start a solver')
    advice=edition_advice.for_model(core.model(key))
    need(advice and advice['choice']=='wait','Expected held boundary-control decision')
    held=choose(key,'wait',advice)
    need(held['selected'] is None,'Waiting for field evidence must leave the engineering selection open')
    # Select a working copy specifically for internal diagnostic handoff. Keep the field limitation.
    handoff=transfer(key,'current',out/'handoff.json')
    need(core.model(key)['summary']==prior and intact([raw]) and handoff['pair']['native_hdf_sha256']==raw['sha256'],'Original run changed')
    save(out/'release.json',dict(status='PASS',plan=receipt['entry'],verified_cases=verified,prior=prior,
         reused=receipt['step']['reused'],reused_runs=reused_runs,new=1,repeat_new=0,engineering_advice='wait',
         selected_working_copy='current',handoff_purpose='internal diagnostic review',handoff=handoff))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project');cli.add_argument('output',type=Path);a=cli.parse_args()
    check(a.project,a.output)
