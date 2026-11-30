"""Bind the mandatory field replay to a clean checkout and pinned original files."""
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ras_workflow.common import read,save,sha

SOURCES=('events','bed','mercer','wisconsin','new_madrid','pagosa_resume')

def inputs(manifest):
    if not manifest:
        raise ValueError('Supply --field-fixture with the six frozen originals')
    manifest=Path(manifest).resolve()
    refs=read(manifest)
    if not isinstance(refs,dict) or set(refs)!=set(SOURCES):
        raise ValueError('The field fixture needs exactly: '+', '.join(SOURCES))
    files={}
    for name in SOURCES:
        ref=refs[name]
        path=(manifest.parent/ref['path']).resolve()
        if not path.is_file() or sha(path)!=ref['sha256']:
            raise ValueError('Restore the frozen field input: '+name)
        files[name]=path
    if files['events'].name!='score.json':raise ValueError('Select the registered score.json for the river replay')
    return files

def commit():
    def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
    if git('status','--porcelain','--untracked-files=normal'):
        raise ValueError('Qualify a clean checkout of the intended commit')
    return git('rev-parse','HEAD')

def tool_versions():
    from ras_workflow import native,report_tools,qgis_runtime
    ras=native.discover();pdf=report_tools.discover()
    if ras['status']!='READY' or pdf['status']!='READY':raise ValueError('Restore the native solver and report tools')
    qgis,env=qgis_runtime.environment()
    version=subprocess.check_output([str(qgis/'bin/python3.exe'),'-c','from qgis.core import Qgis; print(Qgis.QGIS_VERSION)'],env=env,text=True,timeout=60).strip()
    return dict(python=sys.version.split()[0],hec_ras=ras['selected']['file_version'],controller=ras['selected']['sha256'],
                engine={r['name']:r['sha256'] for r in ras['executables']},qgis=version,pdf=pdf['libreoffice']['version'])

def qualify(manifest,out,revision):
    from argparse import Namespace
    from check_timed_field_release import replay
    from ras_workflow import common as c
    files=inputs(manifest)
    fingerprints={k:sha(v) for k,v in files.items()}
    tools=tool_versions()
    files['events']=files['events'].parent
    replay(Namespace(output=out,**files))
    evidence=read(out/'release.json')
    if fingerprints!={k:sha(v) for k,v in inputs(manifest).items()} or commit()!=revision:
        raise ValueError('Release inputs or checkout changed during replay')
    pair=evidence['pagosa']['pair']
    folder=c.safe_path(ROOT,evidence['pagosa']['handoff'])
    from ras_workflow.delivery_pair import verified_member
    packages={}
    for kind in ('Complete','Minimal'):
        inventory=folder/kind/'PACKAGE_MANIFEST.json'
        for entry in read(inventory)['files']:
            verified_member(inventory.parent,entry['path'],entry['sha256'])
        packages[kind]=sha(inventory)
    madrid=read(out/'new_madrid.json')
    result=dict(schema=1,status='PASSED',git_commit=revision,sources=fingerprints,tools=tools,
        east_fork_wet_ends=evidence['east_fork_wet_ends'],road_discharge=evidence['road_discharge_validation'],
        new_madrid=dict(native=madrid['native']['sha256'],summary=madrid['summary']['sha256'],
                        reports=evidence['new_madrid']['reports']['sha256'],action=evidence['new_madrid']['action']),
        pagosa=dict(native=pair['native_hdf_sha256'],summary=pair['summary_sha256'],reports=pair['report_manifest_sha256'],packages=packages),
        field_receipt_sha256=sha(out/'release.json'))
    save(out/'qualification.json',result)
    return result


def distribution_record(standard,revision):
    standard=Path(standard)
    release=read(standard)
    required=('midway','edition_handoff','timed_field')
    if release.get('status')!='SOFTWARE_CHECKS_PASSED' or release.get('git_commit')!=revision or any(release.get(k,{}).get('status')!='PASSED' for k in required):
        raise ValueError('A complete matching standard release receipt is required')
    for key,name in zip(required,('midway.json','edition_handoff/release.json','timed_field/qualification.json')):
        if sha(standard.parent/name)!=release[key]['sha256']:raise ValueError('Changed qualification evidence: '+key)
    record=read(standard.parent/'timed_field/qualification.json')
    if (record.get('git_commit')!=revision or record['status']!='PASSED' or
        set(record['sources'])!=set(SOURCES) or record['road_discharge']!='AWAITING_INDEPENDENT_FIELD_RECORD' or
        sha(standard.parent/'timed_field/release.json')!=record['field_receipt_sha256']):
        raise ValueError('Different field replay or engineering scope')
    return dict(qualification='SAME_MACHINE_SOFTWARE',engineering_approval='PENDING',
                release_sha256=sha(standard),field=record)
