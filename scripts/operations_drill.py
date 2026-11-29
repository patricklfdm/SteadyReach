"""Exercise storage, native export and PDF recovery on a disposable computed culvert edition."""
import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ras_workflow import app_core as core,app_outputs,native_session,project_support,queue_operations,report_tools
from ras_workflow.common import intact,read,save,unique_id
from ras_workflow.delivery_pair import check


def private_desktop(key):
    # Set only the disposable child thread's desktop. Its desktop is never displayed.
    user=ctypes.WinDLL('user32',use_last_error=True)
    user.CreateDesktopExW.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.ULONG,wintypes.LPVOID]
    user.CreateDesktopExW.restype=wintypes.HANDLE
    user.SetThreadDesktop.argtypes=[wintypes.HANDLE]
    handle=user.CreateDesktopExW('SteadyReachQA'+unique_id(),None,None,0,0x01ff,None,256,None)
    if not handle:
        raise OSError('Creating a 256 KiB private desktop failed: '+str(ctypes.WinError(ctypes.get_last_error())))
    if not user.SetThreadDesktop(handle):
        raise OSError('Assigning the disposable child thread failed: '+str(ctypes.WinError(ctypes.get_last_error())))
    if native_session.export_desktop()!='UNAVAILABLE':
        raise ValueError('Private desktop incorrectly classified as the active input desktop')
    try:app_outputs.retry(key)
    except RuntimeError as exc:
        if project_support.classify(str(exc),'native-export')=='DESKTOP_UNAVAILABLE':return
        raise
    raise ValueError('A disconnected desktop proceeded to native export')


def drill(key,out):
    model=core.model(key)
    original=model['summary'];hyd=read(ROOT/original['path'])['hydraulics']
    native=hyd['raw_hdf'];run=hyd['run_id']
    out.mkdir(parents=True,exist_ok=False)
    try:
        with queue_operations.reserve(out,shutil.disk_usage(ROOT).free+1):
            raise ValueError('Unfulfillable disk reservation succeeded')
    except queue_operations.SpaceUnavailable:pass
    subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--disposable-root',str(ROOT),
                    '--project',key,'--private-desktop'],check=True)
    if original!=core.model(key)['summary'] or not intact([original,native]):
        raise ValueError('Blocked export changed the original calculation')
    with patch.object(report_tools,'RENDER_TIMEOUT_SECONDS',.001):
        try:core.regenerate(key,'report')
        except RuntimeError as exc:
            if project_support.classify(str(exc),'report')!='EXPORT_TIMEOUT':raise
        else:raise ValueError('Expected report worker timeout')
    if original!=core.model(key)['summary'] or not intact([original,native]):
        raise ValueError('PDF timeout changed the native run')
    app_outputs.retry(key)
    model=core.model(key);saved=read(ROOT/model['summary']['path'])
    if (model.get('native_export_attempt') or {}).get('status') not in ('COMPLETE','COMPLETE_WITH_DIFFERENCES'):
        raise ValueError('Reconnect the interactive export session: '+str(model.get('native_export_attempt')))
    supplement=app_outputs.validate(saved['native_supplement'])
    if not supplement.get('warning_source') or not supplement['rows'] or not all(r.get('field_sources') for r in supplement['rows']):
        raise ValueError('Native warning or per-field provenance is missing')
    receipt=model['latest_delivery']
    pair=check(*(ROOT/receipt[k]['path'] for k in ('complete','minimal')))
    if pair['native_hdf_sha256']!=native['sha256'] or pair['run_id']!=run or not intact([original,native]):
        raise ValueError('Recovered packages are from a different calculation')
    save(out/'operations.json',dict(status='PASSED',summary=original,run=run,native=native,low_space='REFUSED',
         inaccessible_desktop='BLOCKED_IN_PRIVATE_THREAD_DESKTOP',pdf_timeout='OWNED_RENDER_WORKER_TERMINATED',
         supplement=saved['native_supplement'],group_tables=len(supplement['rows']),pair=pair))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--disposable-root',type=Path,required=True)
    parser.add_argument('--project',required=True)
    parser.add_argument('--private-desktop',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.disposable_root.resolve()!=ROOT:parser.error('Run the copy of this script inside your disposable checkout')
    if args.private_desktop:private_desktop(args.project)
    else:
        out=ROOT/'status/operations_drills'/unique_id()
        drill(args.project,out)
        print(out/'operations.json')
