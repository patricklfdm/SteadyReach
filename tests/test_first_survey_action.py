import base64
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from ras_workflow import app_core, common, field_packet, field_return, issue_followup, issue_survey, iteration_choice


class FirstSurveyAction(unittest.TestCase):
    def test_priorities_depend_on_the_active_control_and_event(self):
        from ras_workflow.survey_order import build
        summary=dict(hydraulics=dict(run_id='test',profiles=[dict(profile_id='Q100',flow_cfs=100)]),
                     configuration=dict(acceptance_geometry=dict(crossing=dict(missing=['g.structure.road.elevation_ft']))))
        decision=dict(purpose='review')
        for task,order in [(dict(kind='inverts'),['inverts','road']),(dict(kind='outlet'),['outlet','stage']),
                           (dict(kind='opening',station=4700,side='left'),['opening','split'])]:
            rows=build(task,summary,decision)
            self.assertEqual([r['kind'] for r in rows],order)
            self.assertTrue(all('Q100' in r['en'] and '100 cfs' in r['zh'] for r in rows))

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for module in (app_core, common, field_packet, field_return, issue_followup, iteration_choice):
            self.enterContext(patch.object(module,'ROOT',root))
        self.enterContext(patch.object(app_core,'BASE',root/'projects'))
        self.summary = dict(configuration={'project_id':'baseline'},hydraulics={'run_id':'run-a','profiles':[{'profile_id':'Q100','flow_cfs':457}]})
        for key in ('baseline','revision'):
            folder=app_core.folder(key)
            path=folder/'summary.json'
            common.save(path,self.summary if key=='baseline' else dict(hydraulics=dict(run_id='run-b')))
            model=dict(id=key,title=key,summary=common.item(path),revision=1,status='RESULTS_READY')
            if key=='revision':
                model['parent_revision']=dict(project_id='baseline',summary=app_core.model('baseline')['summary'])
            common.save(folder/'app.json',model)

    def test_selected_baseline_keeps_the_opening_until_source_choice_changes(self):
        comparison=dict(status='COMPARISON_NOT_ACCEPTANCE',profiles=['Q100'],review=dict(flags=['CHECK_WATER_LEVEL_CHANGE'],
            investigation=[dict(kind='overbank_share',station=4700,profile='Q100',side='left',en='Split',zh='分流')]))
        m=app_core.model('revision')
        body=dict(revision=1,summary_hash=m['summary']['sha256'])
        with patch.object(iteration_choice,'compare',return_value=comparison):
            choice=iteration_choice.choose('revision',dict(body,choice='parent'))
            issue=issue_followup.baseline_investigation(self.summary)
            rows,task=issue_followup.first_action(issue,{},self.summary,retained=True)
            self.assertEqual(task,dict(kind='opening',station=4700,side='left',profile='Q100'))
            self.assertIn('基准版',rows[0]['zh'])
            iteration_choice.choose('revision',dict(body,choice='review',previous=choice['token']))
            self.assertIsNone(issue_followup.baseline_investigation(self.summary))

    def test_download_excludes_verified_end_and_retains_assumption_and_datum_checks(self):
        upstream='g.structure.groups.0.us_invert_ft'
        g=dict(structure=dict(groups=[dict(name='Box')],us_xs_rs=20,ds_xs_rs=10),cross_sections=[
            dict(rs=20,center_xy=[500000,4100100]),dict(rs=10,center_xy=[500000,4100000])],
            horizontal_crs='EPSG:26911',vertical_datum='NAVD88')
        g['structure']['groups'][0].update(us_invert_ft=12,ds_invert_ft=11)
        fields=field_return.targets(g,{})
        self.summary['configuration']['acceptance_geometry']=dict(crossing=dict(missing=[upstream]))
        model=app_core.model('baseline')
        brief=dict(survey_task=dict(kind='inverts'),run_id='run-a',issue_token='abc',first_row_count=1,
                   rows=[dict(en='Verify inlet',zh='核实进口')])
        assessment=dict(level=2,summary=model['summary'],edition_brief=brief)
        with patch.object(field_return,'context',return_value=(model,self.summary,g,fields)):
            with self.assertRaisesRegex(ValueError,'Reopen'):
                issue_survey.issue('baseline',{'issue_token':'old'},assessment)
            def download():
                return issue_survey.issue('baseline',{'issue_token':'abc'},assessment)
            packet=download()
            self.assertEqual(packet,download())
        with ZipFile(io.BytesIO(base64.b64decode(packet['content']))) as zipfile:
            rows=list(csv.DictReader(io.StringIO(zipfile.read('Field_values.csv').decode('utf-8-sig'))))
            manifest=json.loads(zipfile.read('Manifest.json'))
        self.assertEqual([r['field'] for r in rows],[upstream])
        self.assertEqual(manifest['features'][0]['geometry']['type'],'Point')
        row=dict(rows[0],value='12.1',source='Software test',evidence_class='assumed')
        buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=row.keys());w.writeheader();w.writerow(row)
        h=model['summary']['sha256']
        values,details=field_packet.evidence('baseline',buf.getvalue(),h)
        self.assertIsNone(details[upstream]['date'])
        self.assertEqual(field_return.changes(values,fields,g,h,False)[0]['classification'],'assumed')
        with self.assertRaisesRegex(ValueError,'核对单位与高程基准'):
            field_return.changes(values.replace('NAVD88','UNKNOWN'),fields,g,h,False)
