"""Same-host edition regression. Run inside a disposable checkout containing the three frozen projects."""
import argparse
from html import unescape
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from docx import Document
from pypdf import PdfReader
from ras_workflow import app_core as core, app_parameters, app_revision, edition_advice, iteration_choice, recipient_handoff, result_guidance
from ras_workflow.common import code_identity, digest, intact, lock, read, safe_path, save, utc
from ras_workflow.delivery_pair import check
from crossing_return_replay import replay


def need(value,message):
    if not value:raise ValueError(message)


def ack(key):
    model=core.model(key)
    return dict(revision=model['revision'],summary_hash=model['summary']['sha256'])


def choose(key,choice,advice):
    prev=iteration_choice.latest(core.model(key)) or {}
    return iteration_choice.choose(key,dict(**ack(key),choice=choice,previous=prev.get('token'),
        advice_token=advice['token'],reason='Isolated release test. Internal diagnostic use only.'))


def rejected(action, fragment):
    try:action()
    except ValueError as error:
        if fragment in str(error):return str(error)
        raise
    raise ValueError('Expected rejection: '+fragment)


def verify(key, selection=None):
    args=ack(key)
    if selection:args['selected_from']=selection
    package=recipient_handoff.export(key,args)
    folder=safe_path(ROOT,package['folder'])
    brief=result_guidance.collect(key,dict(**ack(key),include_assessment=True))['assessment']['edition_brief']
    reports=folder/'Complete/Reports'
    need(brief==read(reports/'report_data.json')['edition_brief'],'Results and report data disagree')
    pair=check(folder/'Complete',folder/'Minimal')
    need(pair['run_id']==brief['run_id'] and pair['summary_sha256']==args['summary_hash'],'Wrong handoff edition')
    advice=brief.get('selected_advice') or brief['edition_advice']
    selected=next(r for r in brief['rows'] if r['heading']['en']=='Working edition decision')
    def compact(s):return re.sub(r'\s+','',s.replace('\xad',''))
    for lang,code,page in [('en','EN','Start_EN.html'),('zh','CN','Start_zh-CN.html')]:
        doc=compact(' '.join(p.text for p in Document(reports/f'Report_{code}.docx').paragraphs))
        pdf=compact(' '.join(p.extract_text() or '' for p in PdfReader(reports/f'Report_{code}.pdf').pages))
        html=compact(unescape(re.sub('<[^>]*>',' ',(folder/page).read_text('utf8'))))
        for r in [brief['operating_action'],*advice['rows'],*brief.get('survey_priorities',[]),
                  *(r for r in brief['rows'] if r.get('quantity')),selected]:
            for kind,rendered in [('DOCX',doc),('PDF',pdf),('HTML',html)]:
                need(compact(r[lang]) in rendered,f'Missing {lang} {kind} decision: {r[lang]}')
    return dict(project=key,folder=package['folder'],pair=pair,choice=advice['choice'],rows=advice['rows'])


def pagosa_revision(parent,out,number):
    pointer=out/f'pagosa_revision_{number}.json'
    origin=core.model(parent)['summary']
    if pointer.is_file():
        checkpoint=read(pointer)
        need(checkpoint['parent']==origin,'Changed Pagosa checkpoint origin')
        child=checkpoint['child']
    else:
        child=app_revision.create(parent,dict(revision=core.model(parent)['revision'],confirmed=True))['id']
        save(pointer,dict(parent=origin,child=child))
    m=core.model(child)
    need(m['parent_revision']['summary']==origin,'Revision parent changed')
    if not m.get('summary'):
        field='c.scenarios.0.channel_n'
        prior=app_parameters.objects(core.model(parent))[3]['scenarios'][0]['channel_n']
        new=round(prior+.001,5)
        if app_parameters.objects(m)[3]['scenarios'][0]['channel_n']!=new:
            core.update(child,dict(revision=m['revision'],values={field:new},classes={field:'assumed'}))
        review=app_parameters.review(core.model(child))
        need(review['ready'],str(review['errors']))
        app_parameters.confirm(core.model(child),review['review_token'])
        core.run(child)
    advice=edition_advice.for_model(core.model(child))
    need(advice and advice['choice']=='wait' and any('5.937' in r['en'] and '1400' in r['en']
         and r['heading']['en']=='Prior edition limitation' for r in advice['rows']),'Lost historical boundary limitation')
    return child


def transfer(key,choice,out):
    advice=edition_advice.for_model(core.model(key))
    selected=choose(key,choice,advice)
    target=selected['selected']['project_id']
    source=dict(id=key,token=selected['token']) if key!=target else None
    # Refresh only presentation artifacts when restoring a saved selection.
    try:result=verify(target,source)
    except (OSError,ValueError):
        core.regenerate(target,'delivery')
        result=verify(target,source)
    save(out,result)
    return result


def source_editions(fixtures):
    ids=read(fixtures)
    need(set(ids)=={'midway','pagosa','merced'} and len(set(ids.values()))==3,'Expected three isolated projects')
    roots={key:core.model(value)['summary'] for key,value in ids.items()}
    need(all(isinstance(r,dict) for r in roots.values()) and intact(list(roots.values())),'Restore the three frozen source results')
    return ids,roots


def check_cases(fixtures,out,interrupt_after_first=False):
    ids,roots=source_editions(fixtures)
    out.mkdir(parents=True,exist_ok=True)
    start=out/'inputs.json'
    if start.exists():need(read(start)==roots,'Different source edition in this release directory')
    else:save(start,roots)
    cases={}
    refusals={}
    for n in (1,2):
        path=out/f'midway_{n}.json'
        result=replay(ids['midway'],path,n)
        refusals[f'midway_{n}_stale_worksheet']=result['stale_worksheet_error']
        cases[f'midway_{n}']=verify(result['project'])
        print('Verified Midway',n,flush=True)
    p=ids['pagosa']
    advice=edition_advice.for_model(core.model(p))
    need(advice and any('5.937' in r['en'] and '14 sections' in r['en'] for r in advice['rows']),'Wrong Pagosa evidence')
    for n in (1,2):
        parent=p
        p=pagosa_revision(parent,out,n)
        if n==1:
            completed=core.model(p)['summary']
            if interrupt_after_first:
                save(out/'interrupted.json',dict(child=p,summary=completed,native=read(ROOT/completed['path'])['hydraulics']['raw_hdf']))
                os._exit(73)  # Deliberately terminate only the designated release-test child.
            restored=pagosa_revision(parent,out,n)
            need(restored==p and core.model(restored)['summary']==completed and intact([completed]),
                 'Resuming the completed Pagosa step changed its native result')
        print('Verified Pagosa revision',n,p,flush=True)
    cases['pagosa']=transfer(p,'current',out/'pagosa.json')
    m=ids['merced']
    advice=edition_advice.for_model(core.model(m))
    need(advice and advice['choice']=='parent' and any('1.93% → 70.14%' in r['en'] and '4700' in r['en']
         for r in advice['rows']),'Wrong Merced evidence')
    refusals['stale_selection']=rejected(lambda:choose(m,'parent',dict(advice,token='obsolete')),'evidence changed')
    cases['merced']=transfer(m,'parent',out/'merced.json')
    refusals['unselected_edition']=rejected(lambda:recipient_handoff.export(m,ack(m)),'selected baseline')
    full=safe_path(ROOT,cases['merced']['folder'])/'Complete'
    other=safe_path(ROOT,cases['pagosa']['folder'])/'Minimal'
    refusals['mixed_packages']=rejected(lambda:check(full,other),'fingerprint mismatch')
    with TemporaryDirectory(dir=out) as temp:
        minimal=Path(temp)/'Minimal'
        shutil.copytree(full.parent/'Minimal',minimal)
        selected_hdf=Path(read(full/'Evidence/summary.original.json')['hydraulics']['raw_hdf']['path']).name
        other_result=read(other.parent/'Complete/Evidence/summary.original.json')['hydraulics']['raw_hdf']
        shutil.copyfile(other/'HEC_RAS'/Path(other_result['path']).name,minimal/'HEC_RAS'/selected_hdf)
        refusals['wrong_result_hdf']=rejected(lambda:check(full,minimal),selected_hdf)
        clone=Path(temp)/'Complete'
        shutil.copytree(full,clone)
        (clone/'Reports/Report_EN.pdf').unlink()
        refusals['missing_pdf']=rejected(lambda:check(clone,full.parent/'Minimal'),'Report_EN.pdf')
    need(all(core.model(ids[k])['summary']==v for k,v in roots.items()),'A frozen source result changed')
    from registered_flood_replay import audit
    field=audit(ROOT/'status/field_followup/blind_native')
    from midway_release import page_action
    browser={case:page_action(data['project'],'edition-evidence',rows=data['rows']) for case,data in cases.items()}
    return dict(status='PASS',roots=roots,cases=cases,resumed_pagosa_result=completed,expected_refusals=refusals,independent_event=field,
                browser=browser,human='DEFERRED',cross_machine='DEFERRED')


def run(fixtures,out,interrupt_after_first=False):
    out=safe_path(ROOT,out)
    with lock(out/'release.lock'):
        receipt=out/'release.json'
        identity=dict(started=utc(),software=digest(code_identity()),fixtures=digest(read(fixtures)))
        save(receipt,dict(identity,status='RUNNING'))
        try:
            result=check_cases(fixtures,out,interrupt_after_first)
        except Exception as exc:
            save(receipt,dict(identity,status='FAILED',error=str(exc)))
            raise
        save(receipt,dict(result,**identity,finished=utc()))
        print(receipt,flush=True)


def verify_restart(fixtures,out):
    """Kill a test worker at its first durable Pagosa result, then resume through handoff."""
    out=safe_path(ROOT,out)
    need(not out.exists(),'Use a fresh directory for the interruption check')
    worker=subprocess.run([sys.executable,'-B','-u',str(Path(__file__).resolve()),'--fixtures',
                           str(fixtures.resolve()),'--out',str(out),'--interrupt-test-worker'],cwd=ROOT)
    need(worker.returncode==73 and read(out/'release.json')['status']=='RUNNING'
         and not (out/'pagosa_revision_2.json').exists(),'Unexpected interruption checkpoint')
    first=read(out/'interrupted.json')
    before={p.name for p in (ROOT/'projects').iterdir() if p.is_dir()}
    run(fixtures,out)
    result=read(out/'release.json')
    child=read(out/'pagosa_revision_2.json')['child']
    added={p.name for p in (ROOT/'projects').iterdir() if p.is_dir()}-before
    second=core.model(child)['summary']
    native=read(ROOT/second['path'])['hydraulics']['raw_hdf']
    need(result['status']=='PASS' and first['summary']==result['resumed_pagosa_result']
         and first['child']==read(out/'pagosa_revision_1.json')['child'] and added=={child}
         and native!=first['native'] and intact([first['summary'],first['native'],second,native]),
         'Recovery changed a completed result or ran an unexpected project')
    result['restart']=dict(worker_exit=worker.returncode,completed=first,new_project=child,second_summary=second,second_native=native)
    save(out/'release.json',result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures',required=True,type=Path)
    parser.add_argument('--out',required=True,type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--verify-restart',action='store_true',help='Use a fresh directory to prove recovery from an interrupted worker')
    mode.add_argument('--interrupt-test-worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    out=safe_path(ROOT,args.out)
    if args.verify_restart:verify_restart(args.fixtures,out)
    else:run(args.fixtures,out,args.interrupt_test_worker)
