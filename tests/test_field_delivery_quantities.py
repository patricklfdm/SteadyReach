import unittest
import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from ras_workflow import delivery_quantity as quantities, feasibility, quantity_return, stage_return
from ras_workflow.validation_plan import scope_update


class FieldDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.spec=dict(event='Field 1', date='2000-01-01', profile='Flood', rs='30',
                       tolerance_cfs=2., basis='Pre-agreed test threshold',window_start='2000-01-01T12:00:00+00:00',
                       window_end='2000-01-01T12:15:00+00:00')
        self.p=dict(profile_id='Flood',flow_cfs=20.,headwater_rs='40',metrics={},qa={'wet_edges':[]})
        self.scope=dict(purpose='review',flow_paths='single',delivery_quantity='road_flow',quantity_protocol=self.spec)
        self.summary=dict(configuration=dict(production_scope=self.scope),
                          hydraulics=dict(profiles=[self.p]))
        self.form=dict(self.spec,method='direct_discharge',unit='cfs',total=20.,observed=5.,uncertainty=.5,
                       total_method='independent_measurement',observed_at=self.spec['window_start'],flow_at=self.spec['window_end'])

    def compare(self):
        with patch.object(quantity_return,'verified_profiles',return_value={'Flood':{'40':10.}}), \
             patch.object(quantity_return,'station_flows',return_value={('Flood','40'):20.}), \
             patch.object(quantity_return,'bound_inputs',return_value=({},dict(structure={'rs':30}),[])):
            return quantity_return.compare(self.summary,self.form)

    def test_targets_match_model_and_protocol_is_frozen(self):
        self.assertEqual(feasibility.scope(self.scope)['quantity_protocol'],self.spec)
        with self.assertRaises(ValueError):
            quantities.validate('road_flow','river')
        with self.assertRaises(ValueError):
            feasibility.scope(dict(self.scope,delivery_quantity='headwater'))
        self.assertTrue(scope_update({},self.scope)['validation_protocol_active'])

    def test_same_day_other_peak_and_missing_flow_origin_cannot_pass(self):
        self.p['metrics']['roadway_flow_software_cfs']=5.
        for change in [dict(observed_at='2000-01-01T19:00:00Z'),dict(total_method=None),dict(total_method='reconstruction')]:
            prior=self.form.copy();self.form.update(change)
            self.assertEqual(self.compare()['state'],'missing');self.form=prior
        self.form['role']='boundary'
        with self.assertRaises(ValueError):self.compare()

    def test_road_readback_and_independent_method(self):
        self.assertEqual(self.compare()['state'],'missing')
        self.p['metrics']['roadway_flow_software_cfs']=5.5
        self.assertEqual(self.compare()['state'],'met')
        self.form['uncertainty']=None
        self.assertEqual(self.compare()['state'],'missing')
        self.form['observed']=2.
        self.assertEqual(self.compare()['state'],'exceeded')
        self.form['method']='reconstruction'
        with self.assertRaises(ValueError):self.compare()

    def test_direct_partial_measurement_waits_for_matching_total(self):
        self.p['metrics']['roadway_flow_software_cfs']=5.
        for total in (None,30.):
            self.form['total']=total
            row=self.compare()
            self.assertEqual(row['state'],'missing')
            self.assertNotIn('Residual',row['en'])

    def test_direct_road_measurement_with_mixed_total_requires_new_independent_source(self):
        self.p['metrics']['roadway_flow_software_cfs']=5.
        self.form['total_method']='mixed'
        self.assertEqual(self.compare()['state'],'missing')
        direct=dict(self.form,total_method='independent_measurement')
        self.assertFalse(quantity_return.supplements(self.form,direct))
        self.assertTrue(quantity_return.supplements(self.form,direct,distinct_original=True))
        self.assertFalse(quantity_return.supplements(self.form,dict(direct,observed=6.),distinct_original=True))

    def test_total_and_reconstruction_cannot_score_as_direct_flow(self):
        self.p['metrics']['roadway_flow_software_cfs']=5.
        self.form.pop('observed');self.form.pop('uncertainty')
        for method,context in [('total_only',None),('reconstructed_component',5.)]:
            self.form.update(method=method,context_value=context)
            r=self.compare()
            self.assertEqual((r['state'],r['observed_component_cfs'],r['reconstructed_component_cfs']),('missing',None,context))
            self.assertEqual(r['event_total_cfs'],20.)
            self.assertNotIn('Residual',r['en'])
            self.form['observed']=0.
            with self.assertRaises(ValueError):self.compare()
            self.form.pop('observed')
        self.form.update(method='total_only',context_value=None,total=None)
        with self.assertRaises(ValueError):self.compare()

    def test_direct_supplement_needs_new_original_and_preserves_context_and_run(self):
        from ras_workflow import app_core, common as c
        self.summary['hydraulics']['run_id']='unchanged'
        self.p['metrics']['roadway_flow_software_cfs']=5.
        context=dict(self.form,method='reconstructed_component',context_value=5.)
        del context['observed'],context['uncertainty']
        with TemporaryDirectory() as tmp, patch.object(c,'ROOT',Path(tmp)), \
             patch.object(app_core,'folder',return_value=Path(tmp)),patch.object(app_core,'persist'), \
             patch.object(app_core,'require_idle'),patch.object(quantity_return,'verified_profiles',return_value={'Flood':{'40':10.}}), \
             patch.object(quantity_return,'station_flows',return_value={('Flood','40'):20.}), \
             patch.object(quantity_return,'bound_inputs',return_value=({},dict(structure={'rs':30}),[])):
            p=Path(tmp)/'summary.json';c.save(p,self.summary);ref=c.item(p)
            model=dict(revision=1,summary=ref)
            def submit(form,content):
                original=dict(name='test.csv',content=base64.b64encode(content).decode())
                return quantity_return.attach('test',dict(observation=form,original=original,revision=model['revision'],summary_hash=ref['sha256']))
            with patch.object(app_core,'model',return_value=model):
                self.assertEqual(submit(context,b'estimate')['state'],'missing')
                self.assertFalse(submit(context,b'estimate')['changed'])
                with self.assertRaises(ValueError):submit(self.form,b'estimate')
                with self.assertRaises(ValueError):submit(dict(self.form,total=22.),b'meter')
                result=submit(self.form,b'meter')
                self.assertEqual((result['state'],result['run'],result['solver_runs']),('met','unchanged',0))
                self.assertEqual(len(model['quantity_supplements']),1)
                _,refs=quantity_return.load(model,ref,self.summary)
                self.assertEqual(len(refs),4);self.assertTrue(c.intact(refs))
                with self.assertRaises(ValueError):submit(dict(self.form,observed=0.),b'meter2')

    def test_event_identity_and_only_direct_wet_dry(self):
        self.form['date']='2000-01-02'
        with self.assertRaises(ValueError):self.compare()
        self.scope['delivery_quantity']='overtopping'
        self.form.update(date=self.spec['date'],method='timed_field_observation',wet=False,total_method='independent_measurement')
        self.assertEqual(self.compare()['state'],'missing')
        self.p['metrics']['roadway_flow_software_cfs']=0.
        self.assertEqual(self.compare()['state'],'met')
        self.p['metrics']['roadway_flow_software_cfs']=1.
        self.assertEqual(self.compare()['state'],'exceeded')
        self.scope['calibration_dates']=[self.spec['date']]
        with self.assertRaises(ValueError):self.compare()

    def test_field_occurrence_can_be_recorded_before_discharge_is_known(self):
        self.scope['delivery_quantity']='overtopping'
        self.form.update(method='timed_field_observation',wet=True,total=None)
        self.p['metrics']['roadway_flow_software_cfs']=5.
        recorded=self.compare()
        self.assertTrue(recorded['observed_wet'])
        self.assertEqual(recorded['state'],'missing')
        self.assertIn('road wet',recorded['en'])
        for method in (None,'reconstruction','unknown'):
            self.form.update(total=20.,total_method=method)
            self.assertEqual(self.compare()['state'],'missing')

    def test_local_agreement_requires_geometry_and_independent_approach(self):
        self.p['metrics']['roadway_flow_software_cfs']=5.
        record=self.compare()
        def decision(target,rows=(),check=None):
            return quantities.assessment(target,self.summary,self.p,rows,{},[],check)['state']
        self.assertEqual(decision('road_flow',check=record),'missing')
        self.summary['configuration']['acceptance_geometry']=dict(documented=True,crossing=dict(groups=['one'],missing=[]))
        self.assertEqual(decision('road_flow',check=record),'met')
        row=dict(profile='Flood',event='one',date='2000-01-01',role='holdout',rs='10',state='WITHIN')
        self.assertEqual(decision('headwater',[row]),'missing')
        self.assertEqual(decision('headwater',[dict(row,rs='40')]),'met')
        self.assertEqual(decision('river_stage',[row]),'missing')

    def test_split_requires_side_and_matching_section(self):
        self.scope['delivery_quantity']='overbank_split'
        self.spec.update(side='left',rs='40')
        self.form.update(side='left',rs='40',observed=5.)
        with patch('ras_workflow.lateral_coverage.hydraulic_context',return_value={40.:(11.,.25,.01)}):
            self.p['flow_cfs']=40.
            self.assertEqual(self.compare()['state'],'met')
            self.form['side']='right'
            with self.assertRaises(ValueError):self.compare()

    def test_original_reading_and_known_accuracy_survive_reupload(self):
        old=dict(profile='Flood',role='holdout',location={'rs':'40'},event='one',date='2000-01-01',observed_ft=5.,uncertainty_ft=None)
        supplemented=dict(old,uncertainty_ft=.1)
        self.assertEqual(stage_return.supplement([old],[supplemented]),[supplemented])
        for change in [dict(uncertainty_ft=.05),dict(observed_ft=5.2),dict(uncertainty_ft=None)]:
            with self.assertRaises(ValueError):stage_return.supplement([supplemented],[dict(supplemented,**change)])
        timed=dict(supplemented,observed_at='2000-01-01T12:00Z')
        with self.assertRaises(ValueError):stage_return.supplement([timed],[dict(timed,observed_at='2000-01-01T12:01Z')])
