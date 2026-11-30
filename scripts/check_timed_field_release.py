"""Verify timed field returns and a resumed boundary study in an isolated checkout."""
import argparse
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from docx import Document
from pypdf import PdfReader
from ras_workflow import app_core, common as c, report, result_guidance
from examples.field_checks.bank_replay import run as replay_banks
from edition_release import need, verify
from missing_boundary_handoff import check as missing_boundary
from replay_stage_return import replay as replay_stages


def check_stage(manifest,out):
    replay_stages(manifest,out/'new_madrid.json')
    source=c.read(manifest)
    ref=source['summary']
    records=c.read(out/'new_madrid.json')
    need(abs(records['stages']['28645.04']['residual_ft']+1.3663)<.0001,'Changed first blind reading')
    need(abs(records['stages']['16479.75']['residual_ft']-.5447)<.0001,'Changed second blind reading')
    key=source['key']
    guide=result_guidance.collect(key,dict(revision=app_core.model(key)['revision'],
                                  summary_hash=ref['sha256'],include_assessment=True))
    brief=guide['assessment']['edition_brief']
    folder=out/'new_madrid_reports'
    manifest_file=folder/'report_manifest.json'
    if not manifest_file.is_file():
        report.generate(ROOT/ref['path'],folder)
    files=c.read(manifest_file)
    need(files['summary']['sha256']==ref['sha256'] and c.intact([files['data'],files['summary'],
         *(r[k] for r in files['reports'] for k in ('docx','pdf'))]),'New Madrid report identity changed')
    need(brief==c.read(folder/'report_data.json')['edition_brief'],'New Madrid result/report disagreement')
    for lang,code in [('en','EN'),('zh','CN')]:
        pdf=' '.join(p.extract_text() or '' for p in PdfReader(folder/f'Report_{code}.pdf').pages)
        doc=' '.join(p.text for p in Document(folder/f'Report_{code}.docx').paragraphs)
        for text in (pdf,doc):
            compact=lambda s:re.sub(r'\s+','',s.replace('\xad',''))
            need(compact(records['action'][lang]) in compact(text),'Missing stop instruction in '+code)
            for reading in records['stages'].values():
                need(compact(reading[lang]) in compact(text),'Missing station residual in '+code)
    return dict(action=records['action']['mode'],solver_runs=records['solver_runs'],reports=c.item(folder/'report_manifest.json'))


def check_pagosa(receipt,out):
    original=c.read(receipt)
    key=original['key']
    paused=original['paused']
    first=next(r for r in original['verified_cases'] if r['case']==paused['case'])
    need(first['jobs']==paused['jobs'] and first['native']==paused['native'] and first['run']==paused['run'] and
         original['repeat_new']==0 and len(original['verified_cases'])==5,'Unverified interruption/resumption')
    folder=out/'handoff'
    if not (folder/'release.json').exists():
        missing_boundary(key,folder)
    evidence=c.read(folder/'release.json')
    need(evidence['status']=='PASS' and evidence['prior']==original['baseline'] and evidence['new']==1 and
         evidence['repeat_new']==0 and len(evidence['reused_runs'])==3,'Wrong single-factor release')
    runs=original['verified_cases']+evidence['reused_runs']+evidence['verified_cases']
    need(c.intact([item for r in runs for item in (r['summary'],r['native'])]),'Missing native run or changed receipt')
    verified=verify(key)
    need(verified['pair']==evidence['handoff']['pair'] and verified['choice']=='wait','Changed handoff')
    return dict(resumed_after=paused['case'],original_trials=4,reused=3,new=1,repeat_new=0,
                handoff=verified['folder'],pair=verified['pair'],engineering_advice='wait')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('events','bed','mercer','wisconsin','new-madrid','pagosa-resume','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    replay(args)


def replay(args):
    out=c.safe_path(ROOT,args.output);out.mkdir(parents=True,exist_ok=True)
    replay_banks(args.events,args.bed,args.mercer,args.wisconsin,out/'field')
    field=c.read(out/'field/field_coverage.json')
    banks=c.read(out/'field/bank_replay.json')['rows']
    wet={k:len(v) for k,v in field['east_fork']['wet'].items()}
    need(wet=={'JUN12':8,'JUN20PM':3} and len(banks)==16 and not any(r['paired'] or r['located'] for r in banks),
         'Changed historical edge coverage')
    need(field['wisconsin']['field_occurrence']=='OBSERVED_WET' and field['wisconsin']['independent_road_flow_cfs'] is None and
         field['mercer']['road_discharge']=='UNKNOWN','Unexpected independent road validation')
    madrid=check_stage(args.new_madrid,out)
    pagosa=check_pagosa(args.pagosa_resume,out)
    c.save(out/'release.json',dict(software_checks='PASS',east_fork_wet_ends=wet,field_bank_rows=16,
           road_discharge_validation='AWAITING_INDEPENDENT_FIELD_RECORD',new_madrid=madrid,pagosa=pagosa))
    print(out/'release.json')


if __name__=='__main__':
    main()
