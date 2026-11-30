'use strict';
function observationReason(code){
 const messages={
  NEED_COORDINATES_AND_CRS:['Supply coordinates and their horizontal CRS','补充坐标及水平坐标系'],
  INVALID_COORDINATES:['Check the coordinate order and range','检查坐标顺序和范围'],
  INVALID_COORDINATES_OR_CRS:['Check coordinates and CRS','检查坐标及坐标系'],
  OUTSIDE_SECTION_TOLERANCE:['Point outside the 5 m section match','测点超出断面 5 m 匹配范围'],
  MULTIPLE_NEARBY_SECTIONS:['Multiple nearby sections','有多个邻近断面'],
  VERTICAL_DATUM_MISMATCH:['Verify the vertical datum or supply a documented transformation','核实高程基准或提供有依据的转换'],
  NO_MATCHED_EVENT_RUN:['A calculation for this flood date and flow is needed','需要同场洪水、同流量的试算'],
  NEED_GAGE_ZERO:['Supply the gage zero in the stated datum and unit','补充同单位及基准的水尺零点'],
  NEED_EVENT_DISCHARGE:['Supply a positive measured event discharge','补充该次洪水的实测流量'],
  BOUNDARY_REQUIRES_DOWNSTREAM_OBSERVATION:['A boundary stage must match the downstream end','边界水位须匹配下游末端'],
  EVENT_DISCHARGE_MISMATCH:['Recorded and calculated discharges differ','记录流量与试算流量不符'],
  NEED_MEASUREMENT_KIND:['Choose a supported measurement kind','选择支持的测量类型'],
  NEED_OBSERVATION_ROLE:['Specify the intended use','指定观测用途'],
  NEED_SOURCE:['Provide the source or survey reference','补充观测出处'],
  NEED_ISO_DATE:['Enter YYYY-MM-DD','填写 YYYY-MM-DD 日期'],NEED_EVENT_ID:['Enter an event name','填写事件名'],
  NEED_ELEVATION_AND_UNIT:['Provide a measurement and supported unit','补充测量数值及有效单位'],
  INVALID_VERTICAL_UNCERTAINTY:['Check vertical uncertainty','核对高程不确定度'],
  INVALID_POSITION_UNCERTAINTY:['Check position uncertainty','核对位置不确定度'],
  POSITION_UNCERTAINTY_TOO_LARGE:['Coordinate uncertainty exceeds the matching tolerance','坐标不确定度超出匹配范围'],
  DOWNSTREAM_STAGE_USED_AS_BOUNDARY:['This stage location supplied the trial boundary','该点水位已用作本次边界条件'],
  NO_GEOMETRY:['No usable sections','缺少可用断面']
 };
 return messages[code]?tr(...messages[code]):code;
}
function renderRiverObservations(parent){
 const box=details(parent,'Field observations and event checks','实测资料与洪水事件校核');
 const link=el('a',tr('Download a blank CSV template','下载空白 CSV 模板'));link.href='observation-template.csv';link.download='observations.csv';box.append(link);
 box.append(el('p',tr('Use one row per observation. Keep a separate flood as holdout. A measured downstream stage used as a boundary is shown as an input.','一条观测一行。可保留另一次洪水作独立验证。用于下游边界的实测水位会列为输入。')));
 const file=field(box,'observations-file','Select a local CSV','选择本地 CSV','','file');file.accept='.csv,text/csv';
 const raw=field(box,'observations-text','Or paste the complete CSV, including its header','也可粘贴包含表头的完整 CSV','','textarea');
 file.addEventListener('change',async()=>{try{const selected=file.files[0];if(!selected)return;if(selected.size>2000000)throw Error(tr('Maximum 2 MB','最大 2 MB'));raw.value=await selected.text();notify(tr('CSV ready to check','CSV 已就绪，可检查'));}catch(error){notify(error.message,true);}});
 box.append(button('Check and save observations','核查并保存观测',async()=>{
   await api('river-observations',{id:current.id,revision:current.revision,summary_hash:current.summary.sha256,csv:raw.value});await open(current.id);
   document.getElementById('field-observations').closest('details').open=true;notify(tr('Observations saved. Review the matches and missing evidence.','观测已保存，请查看匹配情况与待补证据。'));
 }));box.id='field-observations';
 const packet=current.observation_review;if(!packet)return;
 const fmt=(v,n=2)=>Number.isFinite(v)?v.toFixed(n):'—';
 const showRows=(rows,target)=>table(target,[tr('Event / date','事件／日期'),tr('Use / type','用途／类型'),tr('Reading / datum','读数／基准'),tr('Located section','断面匹配'),tr('Flow (cfs)','流量（cfs）'),tr('Calculated (ft)','计算（ft）'),tr('Model − observed (ft)','计算减实测（ft）'),tr('Evidence / checks','出处／核查')],rows.map(r=>{
   let reading=(r.raw_elevation??'—')+' '+(r.raw_unit||'')+' · '+(r.observed_datum||'—');
   if(r.kind==='gage_height'&&Number.isFinite(r.observed_ft))reading+=' → '+fmt(r.observed_ft)+' ft';
   if(Number.isFinite(r.uncertainty_ft))reading+=' (±'+fmt(r.uncertainty_ft)+' ft)';
   return [r.event+' / '+r.date,r.role+' / '+r.kind,reading,r.location?'RS '+r.location.rs+' · '+fmt(r.location.distance_m,1)+' m':'—',fmt(r.flow_cfs),fmt(r.model_ft,3),r.role==='boundary'?tr('Boundary input','边界输入'):fmt(r.residual_ft,3),[r.source,...r.issues.map(observationReason)].filter(Boolean).join(' · ')];
 }));
 showRows(packet.rows,box);
 const action=el('div');box.append(action);
 function preview(plan,token){
   action.replaceChildren();const e=plan.event;
   action.append(el('p',e.event+' · '+e.date+' · '+fmt(e.flow_cfs)+' cfs · '+(Number.isFinite(e.downstream_ft)?tr('Measured downstream stage ','实测下游水位 ')+fmt(e.downstream_ft)+' ft':tr('Baseline boundary method','沿用原边界方法'))));
   const consent=check(action,'I reviewed this event and its boundary','我已核对此次洪水与边界',false,()=>{});
   action.append(button('Compute this observed event','计算该实测事件',async()=>{
     if(!consent.checked)throw Error(tr('Confirm the displayed event first','请先确认显示的事件'));
     await api('study-start',{id:current.id,revision:current.revision,confirmed:true,token});await open(current.id);
   }));
 }
 const used=new Set();
 for(const row of packet.rows.filter(r=>r.event_eligible)){
   const key=JSON.stringify([row.event,row.date]);if(used.has(key))continue;used.add(key);
   const name=row.event+' · '+row.date;
   box.insertBefore(button('Preview event '+name,'预览事件 '+name,async()=>{
    const p=await api('study-prepare',{id:current.id,revision:current.revision,kind:'observed_event',event:row.event,date:row.date});preview(p.plan,p.token);
   }),action);
 }
 if(current.pending_study_plan?.analysis_kind==='river_observed_event')preview(current.pending_study_plan,current.pending_study.sha256);
 for(const result of current.observed_events||[]){const group=details(box,'Computed event '+result.event.date,'已计算事件 '+result.event.date);showRows(result.rows,group);}
}

function renderBankSurvey(parent){
 const panel=details(parent,'Check surveyed water edges by bank','按岸核对实测水边');
 panel.id='qa-tool-bank-survey';
 const identity={id:current.id,revision:current.revision,summary_hash:current.summary.sha256};
 panel.append(el('p',tr('Use one bank per CSV row. The axis increases from the left bank looking downstream. Enter the survey coordinate of the modeled left endpoint. Both clocks must use the same stated basis.','CSV 每行一岸，站距沿面向下游的左岸至右岸递增。left_end 填计算断面左端在原测线上的桩号。两个时刻使用同一时间基准。')));
 const header='profile,event,date,rs,side,edge,axis_unit,left_end,survey_time,flow_time,clock_basis,source,crs,left_x,left_y,right_x,right_y,accuracy_m,role,measurement_method,total_method,edge_uncertainty,flow,flow_unit';
 const link=el('a',tr('Download blank bank survey','下载逐岸测表模板'));link.href='data:text/csv;charset=utf-8,'+encodeURIComponent(header+'\r\n');link.download='bank-survey.csv';panel.append(link);
 const file=field(panel,'bank-survey-csv','Survey worksheet (CSV)','逐岸调查表（CSV）','','file');file.accept='.csv';
 const output=el('div');output.setAttribute('aria-live','polite');let draft;
 const names={LOCATE:tr('Locate both survey ends','补两端定位'),TIME:tr('Check survey and flow times','查观测和测流时刻'),PAIR:tr('Verify frozen event and precision','核实冻结事件和精度'),SURVEY:tr('Survey outer ground and connections','补外侧地形和连通性'),REVIEW:tr('Review adjacent sections','复核相邻断面')};
 function show(result){
  const extent={WITHIN_SURVEY:tr('Inside','测线内'),OUTSIDE_LOCATED:tr('Outside','测线外'),OUTSIDE_UNBOUNDED:tr('Beyond limit','超出测线，仅有限界'),AT_SURVEY_END:tr('At end','在端点'),UNCERTAIN_EDGE:tr('Uncertain at end','端点附近，精度不足'),BOUND_ONLY:tr('Bound only','仅有界限'),UNKNOWN_AXIS:tr('Unknown axis','测线未对应')};
  output.replaceChildren();table(output,[tr('Profile / RS','工况／断面'),tr('Bank','岸侧'),tr('Measured / extent','水边／范围'),tr('Computed end','计算端点'),tr('Event / survey and flow times','事件／调查和测流时刻'),tr('Source','原件'),tr('Next action','下一步')],result.rows.map(r=>[
   r.profile+' / '+r.rs,r.side==='left'?tr('Left','左'):tr('Right','右'),r.edge+' '+r.axis_unit+' · '+extent[r.extent],
   r.native_status+(Number.isFinite(r.native_depth_ft)?' ('+r.native_depth_ft.toFixed(2)+' ft)':''),[r.event,r.date,r.survey_time||'—',r.flow_time||'—',r.clock_basis].join(' · '),r.source,r.actions.map(a=>a==='PAIR'&&r.pair_details?tr(r.pair_details.en,r.pair_details.zh):names[a]).join(' · ')]));
  const csv=el('a',tr('Download per-bank field tasks','下载逐岸外业任务'));csv.download='bank-tasks.csv';csv.href='data:text/csv;base64,'+result.worksheet;output.append(csv);
  const located=result.rows.filter(r=>r.located);
  if(located.length){
   const values=located;
   const choice=field(output,'bank-survey-map','Located bank observation','已定位岸侧观测','0','select',values.map((r,i)=>[String(i),[r.profile,'RS '+r.rs,r.side,r.date,r.survey_time].join(' · '),[r.profile,'RS '+r.rs,r.side==='left'?'左岸':'右岸',r.date,r.survey_time].join(' · ')]));
   output.append(button('Locate on section map','在断面图上定位',()=>{const r=values[Number(choice.value)];openGuidanceTool('atlas');document.getElementById('qa-tool-atlas')?.dispatchEvent(new CustomEvent('steadyreach-inspect-section',{detail:{rs:r.rs,profile:r.profile}}));}));
   if(result.saved&&document.getElementById('qa-tool-coverage'))output.append(button('Preview this bank only','仅预览所选岸侧',()=>{
    const r=values[Number(choice.value)];if(r.native_status!=='WET'||!r.paired||!['OUTSIDE_UNBOUNDED','OUTSIDE_LOCATED','AT_SURVEY_END'].includes(r.extent))throw Error(tr('Select a matched, located observation reaching or extending beyond the wet end.','请选择水边达到或超出湿端，且定位、流量和时刻均已匹配的观测。'));
    openGuidanceTool('coverage');document.getElementById('qa-tool-coverage').dispatchEvent(new CustomEvent('steadyreach-bank-scope',{detail:r}));
   }));
  }
 }
 file.onchange=()=>{draft=null;output.replaceChildren();};
 panel.append(button('Preview survey checks','预览逐岸核查',async()=>{
  if(!file.files[0]||file.files[0].size>2000000)throw Error(tr('Select a bank CSV up to 2 MB.','请选择不超过 2 MB 的逐岸 CSV。'));
  const csv=await file.files[0].text();const result=await api('bank-survey',{...identity,csv});draft={csv,token:result.token};show(result);
  output.append(button('Save reviewed worksheet','保存核对过的测表',async()=>{if(!draft)return;await api('bank-survey',{...identity,...draft,save:true});await open(identity.id);notify(tr('Worksheet saved. Refresh packages before handoff.','已保存测表，交接前请刷新交付包。'));}));
 }),output);
 if(current.bank_survey_returns?.length)panel.append(button('Open saved field tasks','打开已存外业任务',async()=>show(await api('bank-survey',{...identity,history:true}))));
}

function renderStageReturn(parent){
 const box=details(parent,'Rescore reserved stages on this run','在本次原生结果上复核预留水位');
 box.id='qa-tool-rescore-stages';
 box.append(el('p',tr('Use the registered event, date and interior station. Confirm measured discharge, datum, units and source. The original run ID is retained.','使用算前登记的事件、日期和内点断面，核对实测流量、基准、单位和原件。评分沿用原运行号。')));
 const template=el('a',tr('Download observation CSV header','下载观测 CSV 表头'));template.href='observation-template.csv';template.download='observations.csv';box.append(template);
 box.append(el('p',tr('For a registered time window, include observed_at and flow_at with UTC offsets. Use direct_stage and independent_measurement only when documented by the field record.','按原件填写 observed_at、flow_at（带 UTC 时差）。直接水位填 measurement_method=direct_stage，独立测流填 total_method=independent_measurement。')));
 const file=field(box,'stage-return-file','Measured stages CSV','实测水位 CSV','','file');file.accept='.csv,text/csv';
 box.append(button('Check measurements and rescore','核对观测并重新评分',async()=>{
  const selected=file.files[0];if(!selected||selected.size>2000000)throw Error(tr('Select a CSV up to 2 MB.','请选择不超过 2 MB 的 CSV。'));
  const key=current.id,revision=current.revision,summary_hash=current.summary.sha256;
  const result=await api('rescore-stages',{id:key,revision,summary_hash,csv:await selected.text()});
  await open(key);notify(tr('Measurements checked on the saved run','已使用原运行复核观测')+' · '+result.rows+' · '+result.run+
   (result.exports_need_refresh?tr(' · Refresh packages before handoff.',' · 交接前请刷新交付包。'):''));
 }));
}

function renderQuantityReturn(parent){
 const scope=current.production_scope,spec=scope.quantity_protocol,target=scope.delivery_quantity;
 const box=details(parent,'Compare a reserved field quantity','复核已登记的分流或道路观测');
 box.id='qa-tool-quantity-return';
 box.append(el('p',[spec.event,spec.date,spec.profile,'RS '+spec.rs,spec.side,spec.tolerance_cfs&&spec.tolerance_cfs+' cfs',spec.basis].filter(Boolean).join(' · ')));
 if(target==='road_flow'){
  const search=details(box,'Find USGS field records for this event','查找本事件的 USGS 现场记录');
  const station=field(search,'quantity-usgs-station','USGS station number','USGS 测站号','');
  const links=el('div');links.setAttribute('aria-live','polite');
  station.addEventListener('input',()=>links.replaceChildren());
  search.append(button('Show official record links','显示官方原件链接',()=>{
   const id=station.value.trim().replace(/^USGS-/i,'');
   if(!/^\d{8,15}$/.test(id))throw Error(tr('Enter the 8–15 digit USGS station number.','请输入 8 至 15 位 USGS 测站号。'));
   const day=Date.parse(spec.date+'T00:00:00Z'),utc=ms=>new Date(ms).toISOString();
   const query=new URLSearchParams({monitoring_location_id:'USGS-'+id,datetime:utc(day-86400000)+'/'+utc(day+2*86400000-1),limit:'100',f:'json'});
   links.replaceChildren();
   for(const [collection,label] of [['field-measurements',tr('Visit totals and stages','测次总流量与水位')],['channel-measurements',tr('Road and channel measurements','路面及分渠道测量')]]){
    const a=el('a',label);a.href='https://api.waterdata.usgs.gov/ogcapi/v0/collections/'+collection+'/items?'+query;
    a.target='_blank';a.rel='noopener noreferrer';const line=el('p');line.append(a);links.append(line);
   }
   links.append(el('p',tr('Results include the adjacent UTC dates. Match the crossing, visit ID, times and units. Check the named road channel and the total measurement method.','查询含相邻 UTC 日期。请核对涵洞位置、测次 ID、时刻、单位、路面分项名称和总流量测法。')));
  }),links);
 }
 const unit=field(box,'return-unit','Discharge unit','流量单位','cfs','select',[['cfs','cfs','cfs'],['m3/s','m³/s','m³/s']]);
 const total=field(box,'return-total','Total event discharge','实测事件总流量','','number');
 if(target==='overtopping')box.append(el('p',tr('If only wet/dry was observed, leave discharge blank. The occurrence is retained and model verification waits.','仅有路面干湿记录时，实测流量可留空。现场事实会保留，模型核验继续待办。')));
 const observedAt=field(box,'quantity-observed-at','Field observation date and time','现场观测日期时间','');
 const flowAt=field(box,'quantity-flow-at','Total discharge measurement time','总流量测量时刻','');
 observedAt.placeholder=flowAt.placeholder='2026-06-12T12:30-06:00';
 box.append(el('p',[spec.window_start,spec.window_end].filter(Boolean).join(' — ')||tr('No time window was registered. Reserve another event for quantitative verification.','本版未冻结时段，新增定量验证请另行预留事件。')));
 let method,flow,estimate,accuracy,wet;
 if(target==='overtopping'){
  wet=field(box,'crest-wet','Condition at the road crest','事件时路面低点情况','','select',[['','Select','请选择'],['yes','Wet','过水'],['no','Dry','未过水']]);

 }
 else{
  method=field(box,'return-method','What does the original record?','原件记录了什么？','','select',[
   ['','Choose the evidence available','选择已有资料'],['direct_discharge','Directly measured component flow','独立实测分流量'],
   ['total_only','Total discharge only','只有总流量'],['reconstructed_component','Reconstructed component flow','反算分流量']]);
  flow=field(box,'return-discharge','Measured component flow','实测分流量','','number');
  estimate=field(box,'return-estimate','Reconstructed component flow','反算分流量','','number');
  accuracy=field(box,'return-accuracy','Measurement uncertainty (blank if unknown)','测流不确定度（未知留空）','','number');
  function updateFields(){
   for(const [input,visible] of [[flow,method.value==='direct_discharge'],[accuracy,method.value==='direct_discharge'],[estimate,method.value==='reconstructed_component']]){
    input.disabled=!visible;input.parentElement.hidden=!visible;
    if(!visible)input.value='';
   }
  }
  method.addEventListener('change',updateFields);updateFields();
  box.append(el('p',tr('A total or reconstruction can be saved now. Add the direct road or overbank measurement later on this run.','只有总流量或反算值也可保存。取得路面或漫滩独立测流原件后，可在同一运行补录。')));
 }
 const totalMethod=field(box,'crest-total-method','Source of event discharge','事件总流量来源','unknown','select',[
  ['unknown','Unknown or unavailable','未知或缺失'],['mixed','Mixed methods','混合测法'],['reconstruction','Hydraulic reconstruction','水力反算'],
  ['independent_measurement','Independent measured discharge','独立实测流量']]);
 const file=field(box,'quantity-original','Original field record','观测原件','','file');file.accept='.csv,.pdf,.txt,.png,.jpg,.jpeg,.xlsx,.json,.geojson';
 const agreed=check(box,'I checked the event, location and evidence type against this original.','我已对照原件核实事件、位置和资料类型。',false,()=>{});
 box.append(button('Compare with this native run','与本版原生结果对比',async()=>{
  const sourceMethod=wet?'timed_field_observation':method.value;
  if(!agreed.checked||!file.files[0]||!sourceMethod||(wet&&!wet.value)||
    (sourceMethod==='direct_discharge'&&flow.value==='')||(sourceMethod==='total_only'&&total.value==='')||
    (sourceMethod==='reconstructed_component'&&estimate.value===''))throw Error(tr('Complete the fields for this evidence type and attach the original.','请填写此类资料对应的数值并附原件。'));
  const observation={...spec,unit:unit.value,total:total.value===''?null:Number(total.value),method:sourceMethod};
  Object.assign(observation,{observed_at:observedAt.value.trim(),flow_at:flowAt.value.trim(),total_method:totalMethod.value});
  if(wet)observation.wet=wet.value==='yes';
  else if(sourceMethod==='direct_discharge')Object.assign(observation,{observed:Number(flow.value),uncertainty:accuracy.value===''?null:Number(accuracy.value)});
  else if(sourceMethod==='reconstructed_component')observation.context_value=Number(estimate.value);
  const key=current.id,revision=current.revision,summary_hash=current.summary.sha256;
  const [original]=await encodeFiles([file.files[0]]);
  const r=await api('quantity-return',{id:key,revision,summary_hash,observation,original});await open(key);notify(tr(r.en,r.zh)+
   (r.exports_need_refresh?tr(' Refresh packages before handoff.',' 交接前请刷新交付包。'):''));
 }));
}
