const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ui = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(__dirname, '../ras_workflow/templates/app_results.js'), 'utf8'), ui);
const finished = {
  state: 'FINISHED', packages: {minimal:'min', complete:'full'}, reports:'reports',
  result:{grade:'PURPOSE_REVIEW', recommended:'trial_02'}
};
const next = (review, extra={}) => ui.resultNextStep({
  status:'RESULTS_READY', automatic_result_review:review, automatic_review_policy:{en:'scope'}, ...extra
});

test('the next action distinguishes legacy runs, authorized progress, recovery and recorded holds', () => {
  assert.equal(next(null), 'original');
  assert.equal(next({state:'AVAILABLE'}), 'start');
  assert.equal(next({state:'RUNNING'},{status:'PROCESSING'}), 'running');
  assert.equal(next({state:'RUNNING'}), 'resume');
  assert.equal(next({...finished,state:'RECOVERY_REQUIRED'}), 'resume');
  for(const choice of ['wait','parent','unavailable'])
    assert.equal(next(finished,{iteration_choice:{choice}}), 'choice');
});

test('hydraulic evidence and edition integrity control the handoff route', () => {
  for(const [grade, route] of Object.entries({
    INVALID:'warnings', OPEN_GEOMETRY:'geometry', EVIDENCE_REQUIRED:'evidence',
    SCREENING_REVIEW:'packages', PURPOSE_REVIEW:'packages', UNKNOWN:'evidence'
  })) assert.equal(next({...finished,result:{grade,recommended:grade==='INVALID'?null:'trial_02'}}), route);
  for(const incomplete of [{result:null},{reports:null},{packages:{minimal:'min'}}])
    assert.equal(next({...finished,...incomplete}), 'restore');
});
