const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

test('both bank observations at the same station can be inspected and selected independently', async () => {
  const buttons = new Map(), fields = new Map(), tables = [];
  const make = () => ({append() {}, replaceChildren() {}, setAttribute() {}});
  const source = {profile:'Flood', rs:'100', date:'2020-06-20', event:'E', native_status:'WET',
    native_depth_ft:.22, located:true, paired:true, extent:'OUTSIDE_LOCATED', source:'test sheet', actions:['SURVEY']};
  const rows = ['left','right'].map(side => ({...source,side,edge:'4',axis_unit:'ft'}));
  let selected;
  const context = vm.createContext({
    current:{id:'fixture', revision:4, summary:{sha256:'x'},bank_survey_returns:[{}]},
    el:make, tr:(en) => en, details:make,
    button(en,zh,handler){buttons.set(en,handler);return make();},
    field(parent,id,en,zh,value,kind,options){const input={value,options};fields.set(id,input);return input;},
    table(parent,header,entries){tables.push(entries);}, api: async () => ({rows,saved:true,worksheet:''}),
    openGuidanceTool(){}, CustomEvent:class {constructor(name,options){this.detail=options.detail;}},
    document:{getElementById(){return {dispatchEvent(e){selected=e.detail;}};}}
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../ras_workflow/templates/app_observations.js'),'utf8'),context);
  context.renderBankSurvey(make());
  await buttons.get('Open saved field tasks')();
  assert.match(tables[0][0].join(' '),/0.22 ft/);
  const select=fields.get('bank-survey-map');
  assert.equal(select.options.length,2);
  select.value='1';
  buttons.get('Preview this bank only')();
  assert.equal(selected.side,'right');
  rows[1].extent='WITHIN_SURVEY';
  assert.throws(buttons.get('Preview this bank only'),/extending beyond/);
});
