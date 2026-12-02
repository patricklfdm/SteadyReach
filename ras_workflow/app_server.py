"""Token-protected loopback UI. No command execution or remote file access API."""
import json
import mimetypes
import os
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,unquote,quote
from .common import ROOT,read,save,rel,safe_path,utc,lock
from . import app_core as core, edition_storage

def create():
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        # Keep large DEM/proposal responses alive until Content-Length is consumed.
        # HTTP/1.0 close-after-write reset a >255 KiB local preview on Windows.
        protocol_version='HTTP/1.1'
        timeout=30
        def log_message(self,*args):pass
        def route(self):
            if self.headers.get('Host')!=self.server.address:raise ValueError('Invalid local host')
            url=urlsplit(self.path);prefix='/'+token+'/'
            if not url.path.startswith(prefix) or url.query:raise ValueError('Invalid session')
            return unquote(url.path[len(prefix):])
        def send(self,code,value,mime='application/json; charset=utf-8',download=None):
            if code>=400 and isinstance(value,dict) and 'error' in value:
                from .project_support import classify
                value=dict(value,incident=classify(value['error'],urlsplit(self.path).path.rsplit('/',1)[-1]))
            raw=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False,allow_nan=False).encode()
            self.send_response(code)
            if download:
                self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(download,safe=''))
            if code>=400:
                # Rejected requests may have an unread body; never reuse that stream.
                self.close_connection=True;self.send_header('Connection','close')
            for k,v in {'Content-Type':mime,'Content-Length':str(len(raw)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
                'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}.items():self.send_header(k,v)
            self.end_headers();self.wfile.write(raw)
        def do_GET(self):
            try:
                route=self.route()
                if route=='delivery-templates.js':
                    from .delivery_templates import TEMPLATES
                    script='const deliveryTemplates = '+json.dumps(TEMPLATES,ensure_ascii=False)+';'
                    return self.send(200,script.encode('utf-8'),'application/javascript; charset=utf-8')
                if route=='east-fork-practice.json':
                    return self.send(200, read(ROOT/'examples/east_fork_wy/practice.json'))
                if route=='state':return self.send(200,dict(projects=core.listing(),deleted_projects=core.listing(deleted=True),archived_editions=edition_storage.archived(ROOT),scope='Single reach, one box/circular culvert crossing, 1D steady flow'))
                if route.startswith('project/'):
                    return self.send(200,core.view(route.split('/',1)[1]))
                if route.startswith('file/'):
                    path=safe_path(ROOT,route[5:])
                    if not path.is_relative_to(ROOT/'projects'):raise ValueError('Unsupported artifact')
                    if path.suffix.lower() in ('.kmz','.kml','.xml','.tif','.tiff'):
                        project=path.relative_to(ROOT/'projects').parts[0]
                        source=next((s for s in core.model(project).get('attachments',[]) if s['path']==rel(path)),None)
                        if not source:raise ValueError('Unknown source attachment')
                        return self.send(200,path.read_bytes(),'application/octet-stream',download=path.name)
                    if path.suffix.lower() not in ('.pdf','.docx','.json','.txt','.csv','.png','.jpg','.jpeg'):raise ValueError('Unsupported artifact')
                    return self.send(200,path.read_bytes(),mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
                assets={'app_warning_study.js':('app_warning_study.js','application/javascript; charset=utf-8'),'app_field_feedback.js':('app_field_feedback.js','application/javascript; charset=utf-8'),'app_floodplain.js':('app_floodplain.js','application/javascript; charset=utf-8'),'app_observations.js':('app_observations.js','application/javascript; charset=utf-8'),'observation-template.csv':('observation-template.csv','text/csv; charset=utf-8'),'app_river_checks.js':('app_river_checks.js','application/javascript; charset=utf-8'),'app_check_batch.js':('app_check_batch.js','application/javascript; charset=utf-8'),'app_spacing_review.js':('app_spacing_review.js','application/javascript; charset=utf-8'),'app_atlas.js':('app_atlas.js','application/javascript; charset=utf-8'),'app_guidance.js':('app_guidance.js','application/javascript; charset=utf-8'),'app_sensitivity.js':('app_sensitivity.js','application/javascript; charset=utf-8'),'app_geometry_auto.js':('app_geometry_auto.js','application/javascript; charset=utf-8'),'app_results.js':('app_results.js','application/javascript; charset=utf-8'),'app_automation.js':('app_automation.js','application/javascript; charset=utf-8'),'app_map.js':('app_map.js','application/javascript; charset=utf-8'),'app_section_repair.js':('app_section_repair.js','application/javascript; charset=utf-8'),'':('app.html','text/html; charset=utf-8'),'app.js':('app.js','application/javascript; charset=utf-8'),'app_editor.js':('app_editor.js','application/javascript; charset=utf-8'),'app_sources.js':('app_sources.js','application/javascript; charset=utf-8'),'app.css':('app.css','text/css; charset=utf-8')}
                assets['app_support.js'] = ('app_support.js', 'application/javascript; charset=utf-8')
                assets['interface.css'] = ('interface.css', 'text/css; charset=utf-8')
                assets['app_practice.js']=('app_practice.js','application/javascript; charset=utf-8')
                assets['app_extent.js']=('app_extent.js','application/javascript; charset=utf-8')
                assets['app_team_review.js']=('app_team_review.js','application/javascript; charset=utf-8')
                assets['app_handoff.js']=('app_handoff.js','application/javascript; charset=utf-8')
                assets['app_raw_measurements.js']=('app_raw_measurements.js','application/javascript; charset=utf-8')
                if route not in assets:return self.send(404,dict(error='Not found'))
                file,mime=assets[route];self.send(200,(ROOT/'ras_workflow/templates'/file).read_bytes(),mime)
            except Exception as e:self.send(400,dict(error=str(e)))
        def do_POST(self):
            with self.server.mutation_lock:self.post()
        def post(self):
            try:
                route=self.route()
                if self.headers.get('Origin')!=self.server.origin or self.headers.get('X-Workflow-Token')!=token:return self.send(403,dict(error='Invalid local request origin'))
                length=int(self.headers.get('Content-Length','0'))
                if self.headers.get('Content-Type')!='application/json' or not 0<length<=70_000_000:raise ValueError('Invalid JSON request size')
                body=json.loads(self.rfile.read(length).decode('utf-8'))
                if not isinstance(body,dict):raise ValueError('JSON object required')
                if route=='survey-preview':
                    from .survey_import import parse
                    from .survey_events import suggestion
                    manifest,files=parse(body.get('survey_files'))
                    result=dict(title=manifest.get('title'),profiles=[p['id'] for p in manifest['scenario']['profiles']],
                                files=list(files),criteria=suggestion(manifest,files))
                elif route=='create':
                    m=core.create(body)
                    if body.get('native_path') or body.get('files'):core.native_inputs(m['id'],body)
                    from .feasibility import OUTSIDE
                    try:
                        result = (dict(id=m['id'],status=m['status']) if m.get('production_scope',{}).get('flow_paths') in OUTSIDE
                                  else core.launch(m['id'],'prepare'))
                    except core.ActiveProjectJob:
                        result=dict(id=m['id'],status=m['status'],preparation_waiting=True)
                else:
                    key=body['id']
                    if route in ('storage-preview','storage-capacity','storage-archive','storage-retire','storage-restore','storage-pin'):
                        result=edition_storage.perform(ROOT,key,route.removeprefix('storage-'),body)
                    elif route in ('flood-inspect','flood-catalog','flood-capture','flood-replay','flood-roles'):
                        from .flood_register import action
                        result=action(key,body,route.removeprefix('flood-'))
                    elif route in ('raw-inspect','raw-columns','raw-preview','raw-apply'):
                        from .raw_intake import action
                        result=action(key,body,route.removeprefix('raw-'))
                    elif route in ('intake-inspect','intake-freeze','intake-replay','intake-survey-copy','intake-note'):
                        from .intake_freeze import perform
                        result=perform(key,route.removeprefix('intake-'),body)
                    elif route in ('delete-project','restore-project'):result=core.set_deleted(key,body,deleted=route=='delete-project')
                    elif route in ('handoff-inspect','handoff-repair'):
                        from . import handoff
                        result=(handoff.inspection if route=='handoff-inspect' else handoff.repair)(key,body)
                    elif route=='follow-issue':
                        from .issue_followup import start
                        result=start(key,body)
                    elif route=='iteration-choice':
                        from .iteration_choice import choose
                        result=choose(key,body)
                    elif route in ('team-inspect','team-form','team-scope','team-file','team-decide'):
                        from . import team_delivery,team_review
                        if route=='team-inspect':result=team_review.inspect(key)
                        elif route=='team-scope':result=team_delivery.preview(key)
                        elif route=='team-file':result=team_delivery.preview_file(key,body)
                        elif route=='team-form':result=team_review.offline_form(key,body.get('head'))
                        else:result=team_review.decide(key,body)
                    elif route=='handoff-export':
                        from .recipient_handoff import export
                        result=export(key,body)
                    elif route in ('support-preview','support-export'):
                        from . import project_support
                        result=(project_support.preview if route=='support-preview' else project_support.export)(key,body)
                    elif route=='work-metrics':
                        from .release_metrics import metrics
                        core.model(key)
                        result=metrics(core.folder(key))
                    elif route=='pilot-clock':
                        from .pilot_session import update
                        result=update(key,body)
                    elif route=='spacing-diagnostics':
                        from .spacing_diagnostics import collect
                        result=collect(key,body)
                    elif route.startswith('field/'):
                        from . import field_feedback,field_followup,field_paths
                        action=route.split('/')[1]
                        if action=='latest':
                            model=field_feedback.model_for(key,body)
                            result={k:field_feedback.latest(model,k,body.get('event'),body.get('date')) for k in ('event','geometry')}
                        elif action=='resume':
                            model=core.model(key);core.require_idle(model)
                            if not model.get('feedback_spec') or body.get('confirmed') is not True:raise ValueError('Confirm this saved field run')
                            result=core.launch(key,'field-run')
                        else:
                            result={'request':field_feedback.exports,'preview':field_feedback.prepare,'confirm':field_followup.confirm,
                                    'compare':field_paths.compare}[action](key,body)
                    elif route=='qa-floodplain':
                        from .section_context import collect
                        result=collect(key,body)
                    elif route=='extent-decision':
                        from .extent_review import disposition
                        result=disposition(key,body)
                    elif route in ('extent-options','extent-review','extent-current'):
                        from . import extent_review
                        if route=='extent-current':
                            result=extent_review.current(extent_review.model_for(key,body))
                        else:
                            result=(extent_review.choices if route=='extent-options' else extent_review.analyze)(key,body)
                    elif route=='method-hydrograph':
                        from .method_review import attach
                        result=attach(key,body)
                    elif route=='issue-survey':
                        from .issue_survey import issue
                        result=issue(key,body)
                    elif route=='survey-packet':
                        from .field_packet import issue
                        result=issue(key,body)
                    elif route in ('return-request','return-preview','return-apply'):
                        from .field_return import perform
                        result=perform(key,body,route.split('-')[1])
                    elif route=='invert-request':
                        from .invert_request import issue
                        result=issue(key,body)
                    elif route=='qa-confidence':
                        from .result_guidance import load_evidence
                        from .report_data import collect
                        _,path,_,_,_,_=load_evidence(key,body)
                        result=collect(path)['river_checks'].get('confidence')
                        if not result:raise ValueError('Select a solved river reach / 请选择已计算的河道版本')
                    elif route=='qa-atlas':
                        from .result_atlas import collect
                        result=collect(key,body)
                    elif route=='qa-guidance':
                        from .result_guidance import collect
                        result=collect(key,body)
                    elif route=='qa-field-search':
                        from .review_evidence import search
                        result=search(key,body)
                    elif route=='qa-assessment-area':
                        from .assessment_area import select
                        result=select(key,body)
                    elif route=='qa-assessment-save':
                        from .result_assessment import save_summary
                        result=save_summary(key,body)
                    elif route=='save':result=core.update(key,body)
                    elif route=='native':result=core.native_inputs(key,body)
                    elif route=='use-native-values':result=core.use_native_values(key,body)
                    elif route=='candidate':result=core.use_candidate(key,body)
                    elif route in ('material-revision-preview', 'material-revision-apply'):
                        from .app_material_revision import perform
                        result=perform(key,body,apply=route=='material-revision-apply')
                    elif route=='resolve-dependencies':
                        from .app_dependency_review import resolve
                        result=resolve(key,body)
                    elif route=='prepare':result=core.launch(key,'prepare')
                    elif route=='automatic-prepare':
                        from .app_autoprepare import queue
                        result=queue(key,body)
                    elif route in ('acquire','analyze'):result=core.launch(key,route)
                    elif route.startswith('sources/'):
                        from . import app_acquisition as acquisition
                        actions={'folder':acquisition.import_folder,'survey':acquisition.configure_survey,'points':acquisition.select_points}
                        result=actions[route.split('/')[1]](key,body)
                    elif route=='opening-associations':
                        from .app_automation import perform
                        result=perform(key,body)
                    elif route=='catalog-import':
                        from .app_catalog import queue
                        result=queue(key,body)
                    elif route=='river-observations':
                        from .river_observations import import_table
                        result=import_table(key,body)
                    elif route=='bank-survey':
                        from .bank_survey import submit
                        result=submit(key,body)
                    elif route=='quantity-return':
                        from .quantity_return import attach
                        result=attach(key,body)
                    elif route=='rescore-stages':
                        from .stage_return import attach
                        result=attach(key,body)
                    elif route=='qgis-preview':
                        from .app_desktop import qgis
                        result=qgis(key,body)
                    elif route=='automatic-review':
                        if body.get('confirmed') is not True:
                            raise ValueError('Confirm the displayed automatic review scope.')
                        result=core.launch(key,'automatic-review',run_review=body.get('token'))
                    elif route=='next-review':
                        from .app_next_review import queue
                        result=queue(key,body)
                    elif route in ('checks-prepare','checks-start','checks-pause'):
                        from . import app_check_batch
                        result={'checks-prepare':app_check_batch.prepare,'checks-start':app_check_batch.start,
                                'checks-pause':app_check_batch.request_pause}[route](key,body)
                    elif route=='study-suggest':
                        from .sensitivity_ranges import suggest
                        result=suggest(key,body)
                    elif route in ('study-prepare','study-start'):
                        from . import app_study
                        result=(app_study.prepare if route=='study-prepare' else app_study.start)(key,body)
                    elif route=='native-outputs':
                        from .app_outputs import receive
                        result=receive(key,body)
                    elif route=='revision':
                        from .app_revision import create as revise
                        result=revise(key,body)
                    elif route=='start':result=core.start(key,body)
                    elif route=='recover-run':
                        from .calculation_recovery import request
                        result=request(key,body)
                    elif route=='review':
                        from .app_parameters import review
                        result=review(core.model(key))
                    elif route in ('report','delivery','native-export'):result=core.launch(key,route)
                    elif route=='attach':result=core.attach(key,body['files'])
                    elif route=='abandon':result=core.abandon(key)
                    elif route.startswith('geometry/'):
                        from .app_geometry import perform
                        result=perform(key,route.split('/')[1],body)
                    elif route=='open-folder':
                        m=core.model(key);path=safe_path(ROOT,body['path'])
                        if not path.is_dir() or not path.is_relative_to(core.folder(key)):raise ValueError('Choose this project\'s output folder')
                        os.startfile(path);result={'opened':rel(path)}
                    else:return self.send(404,dict(error='Unknown action'))
                from .operator_log import classify, confirmation_id, record
                counts = classify(route,body)
                if counts is not None:
                    try:
                        record(core.folder(m['id'] if route=='create' else result['id'] if route=='revision' else key),route,counts,
                               'workflow_page' if self.headers.get('X-SteadyReach-Client')=='page' else 'local_api',
                               field_names=body.get('values',{}).keys() if route=='save' and body.get('values') else None,
                               confirmation=confirmation_id(route,body))
                    except OSError as error:
                        result=dict(result,operation_log_warning=str(error))
                self.send(200,result)
            except OSError as e:
                import errno
                if e.errno==errno.ENOSPC or getattr(e,'winerror',None) in (39,112):
                    self.send(507,dict(error='Disk full. Free space, reopen the project to see the last saved step, then retry. / 磁盘已满，请释放空间，重新打开项目确认已保存进度后重试。'))
                else:self.send(409,dict(error=str(e)))
            except Exception as e:self.send(409,dict(error=str(e)))
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.daemon_threads=True
    server.mutation_lock=threading.RLock()
    server.address='127.0.0.1:'+str(server.server_port);server.origin='http://'+server.address;server.url=server.origin+'/'+token+'/'
    return server

def serve(open_browser=True):
    with lock(ROOT/'status/app/server.lock'):
        server=create();save(ROOT/'status/app/server.json',dict(url=server.url,pid=os.getpid(),started_utc=utc()))
        print('SteadyReach / 1D 恒定流工作流: '+server.url,flush=True)
        if open_browser:webbrowser.open(server.url)
        try:server.serve_forever(poll_interval=.5)
        except KeyboardInterrupt:pass
        finally:server.server_close()
    return 0
