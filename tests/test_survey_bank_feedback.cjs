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

test('quantity form sends only fields for the evidence present in the original', async () => {
  const fields=new Map(), buttons=new Map(), submitted=[], links=[];
  const node=()=>({append(){},replaceChildren(){},setAttribute(){}});
  const context=vm.createContext({
    el(tag){const n=node();if(tag==='a')links.push(n);return n;},details:node,tr:(en)=>en,check:()=>({checked:true}),URLSearchParams,
    current:{id:'fixture',revision:1,summary:{sha256:'sha'},production_scope:{
      delivery_quantity:'road_flow',quantity_protocol:{event:'Flood',rs:'30',date:'2000-01-01',profile:'Q'}}},
    field(parent,id,en,zh,value){
      const input={value,parentElement:{},addEventListener(name,fn){this[name]=fn;}};
      fields.set(id,input);return input;
    },
    button(en,zh,fn){buttons.set(en,fn);return node();},
    encodeFiles:async()=>[{}],api:async(name,body)=>{submitted.push(body.observation);return {};},
    open:async()=>{},notify(){}
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../ras_workflow/templates/app_observations.js'),'utf8'),context);
  context.renderQuantityReturn(node());
  const station=fields.get('quantity-usgs-station'),search=buttons.get('Show official record links');
  station.value='12';assert.throws(search);
  station.value='USGS-06424000';search();assert.equal(links.length,2);
  assert.equal(new URL(links[0].href).searchParams.get('monitoring_location_id'),'USGS-06424000');
  assert.match(links[1].href,/channel-measurements/);
  const method=fields.get('return-method'),flow=fields.get('return-discharge'),estimate=fields.get('return-estimate');
  fields.get('quantity-original').files=[{}];fields.get('return-total').value='20';
  const submit=buttons.get('Compare with this native run');
  await assert.rejects(submit);
  method.value='direct_discharge';method.change();flow.value='4';
  method.value='reconstructed_component';method.change();estimate.value='5';
  assert.equal(flow.disabled,true);assert.equal(flow.value,'');
  await submit();assert.equal(submitted[0].context_value,5);assert.equal(submitted[0].observed,undefined);
  method.value='total_only';method.change();assert.equal(estimate.parentElement.hidden,true);
  await submit();assert.equal(submitted[1].total,20);assert.equal(submitted[1].context_value,undefined);
  method.value='direct_discharge';method.change();await assert.rejects(submit);
  flow.value='0';await submit();assert.equal(submitted[2].observed,0);
});
