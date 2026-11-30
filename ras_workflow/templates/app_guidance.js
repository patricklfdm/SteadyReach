'use strict';
const guidanceRequests=new Map();
function assessmentFact(row){
 const f=row.facts||{},decimal=(v,d)=>Number.isFinite(v)?v.toFixed(d):'—';
 if(row.code==='GEOMETRY_FLOW_PATH')return 'RS '+f.station+' · '+(f.side==='L'?tr('left','左侧'):tr('right','右侧'))+' '+decimal(f.baseline_share_pct,2)+'% → '+decimal(f.alternative_share_pct,2)+'% · '+tr('new end depth ','新过水端深 ')+decimal(f.end_excess_ft,3)+' ft';
 if(row.code==='BOUNDARY_INFLUENCE')return f.profile+' · '+sensitivityParameterLabel(f.parameter)+' · RS '+f.station+' · Δ '+decimal(f.delta_ft,3)+' ft · '+f.affected+'/'+f.compared+tr(' sections above ',' 条断面的绝对差超过 ')+f.threshold_ft+' ft';
 if(row.code==='FIELD_RESIDUAL' && f.missing_uncertainty!==undefined)return 'RS '+f.station+' · Δ '+decimal(f.peak_ft,3)+' ft · '+tr('Missing accuracy','缺测量精度')+' '+f.missing_uncertainty+' · '+tr('Outside accuracy','超出测量精度')+' '+f.outside_uncertainty;
 if(f.peak_ft!==undefined)return 'RS '+f.station+' · Δ '+decimal(f.peak_ft,3)+' ft';
 if(f.screened!==undefined)return tr('Screened observations','已初筛的测点')+' · '+f.screened;
 if(f.stations)return 'RS '+f.stations.join(', ');
 if(f.missing)return f.missing.join(', ');
 if(f.error)return f.error;
 if(f.errors)return f.errors.join(' · ');
 if(f.codes)return f.codes.join(' · ');
 if(f.records!==undefined)return f.records+tr(' diagnostic records',' 条诊断记录');
 if(f.status)return assessmentState(f.status);
 return '';
}
function assessmentState(value){
 const labels={VERIFIED_MAPPED:['Both mapped packages verified','两个制图包已核验'],VERIFIED_NATIVE_ONLY:['Native files only','仅有原生文件'],STALE:['Refresh required','需更新'],INCOMPLETE:['Incomplete','未完整生成'],UNVERIFIED:['Unverified','尚未核验'],EDITION_MISMATCH:['Edition mismatch','版本不符'],NO_CURRENT_SUBMISSION:['No bound QA submission','无绑定本次结果的 QA 提交'],REVIEW_IN_PROGRESS:['Review in progress','复核中'],DIFFERENT_ISSUE_INVENTORY:['Reviewed issue list differs','复核问题清单与当前不同'],CLOSED_WITH_RECORDED_CONDITIONS:['Closed with recorded conditions','已记录条件并闭合'],REVIEW_REQUIRED:['Review required','待复核'],NOT_TESTED:['No verified trial','尚无已核验的试算'],NOT_CONVERGED:['Unconverged','未收敛'],PENDING:['Pending','待复核'],NOT_PERFORMED:['Not performed','尚未执行']};
 return labels[value]?tr(...labels[value]):value||'—';
}
function showFactorDiagnostic(parent){
 const box=details(parent,'Test one explanation for a stage error','单独检验一种水位偏差原因');box.id='qa-factor';
 const labels=[['bed','Submerged bed elevation','水下河床高程'],['boundary','Observed outlet stage','实测出口水位'],['terrain','Alternative terrain survey','另一时期地形'],['spacing','Section spacing','断面间距']];
 const label=k=>{const v=labels.find(r=>r[0]===k);return v?tr(v[1],v[2]):k;};
 const profiles=current.results.metrics.map(p=>[p.profile_id,p.profile_id,p.profile_id]);
 if(!profiles.length)return;
 const pending=current.pending_study_plan?.analysis_kind==='river_factor_diagnostic'?current.pending_study_plan:null;
 let queue=pending?{plan:pending,token:current.pending_study.sha256}:null;
 const options=pending?.options||{};
 const profile=field(box,'factor-profile','Event profile','事件工况',options.profile||profiles[0][0],'select',profiles);
 const factor=field(box,'factor-kind','Change to test','要检验的变化',options.factor||'bed','select',labels);
 const fields=el('div');box.append(fields);
 const basis=field(box,'factor-basis','Source or physical assumption for this change','变化的来源或物理假设',options.basis||'','text');
 const append=field(box,'factor-append','Include previously previewed factors in this confirmation','本次确认同时运行已预览的其他因素','','checkbox');append.checked=!!pending;append.disabled=!pending;
 const checks=field(box,'factor-checks','Optional diagnostic stage comparisons (CSV)','可选的诊断水位对照表（CSV）','','file');checks.accept='.csv';
 box.append(el('small',tr('CSV columns: profile,rs,stage_ft,flow_cfs,vertical_datum,source_record. Use a measured non-outlet stage for this event. An existing screened observation table is used when available.','CSV 列名为 profile,rs,stage_ft,flow_cfs,vertical_datum,source_record。使用同事件非出口实测高程；有已核验内点表时可直接沿用。')));
 const out=el('div');out.setAttribute('aria-live','polite');
 let value,source,unit,datum;
 function controls(){
  fields.replaceChildren();out.replaceChildren();value=source=unit=datum=null;
  const k=factor.value;
  if(k==='bed'||k==='boundary'){
   const bed=k==='bed';
   fields.append(el('p',bed?tr('Apply a tapered elevation change inside the banks. Negative lowers the bed, positive raises it. Floodplain elevations stay fixed.','在两岸之间渐变调整河底。负值下切、正值抬高，岸站处变化归零。'):tr('Use the absolute outlet water elevation for the selected event in the project datum.','使用本事件在项目高程基准下的出口绝对水位。')));
   value=field(fields,'factor-value',bed?'Bed change at midchannel (ft)':'Outlet stage (ft)',bed?'主槽中央高程变化 (ft)':'出口水位 (ft)',k===options.factor?options.value_ft??'':'','number');
  }else{
   source=field(fields,'factor-file',k==='terrain'?'Alternative GeoTIFF (15 MB max)':'Optional nested geometry JSON (blank = generate from DEM)',k==='terrain'?'替代 GeoTIFF（最多 15 MB）':'可选加密几何 JSON（留空则自动从 DEM 采样）','','file');
   source.accept=k==='terrain'?'.tif,.tiff':'.json';
   if(k==='terrain'){
    unit=field(fields,'factor-unit','Alternative raster elevation unit','替代地形高程单位','','select',[['','Select unit','选择单位'],['m','Metres','米'],['international foot','International feet','国际英尺'],['US survey foot','US survey feet','美国测量英尺']]);
    datum=field(fields,'factor-datum','Verified alternative vertical datum','已核实的替代地形高程基准','','text');
    fields.append(el('small',tr('Both rasters are sampled at the same section points; the existing bed correction is retained.','两份地形在相同断面点采样，沿用原有河床修正。')));
   }
  }
 }
 factor.onchange=controls;controls();
 const show=(plan,token)=>{
  out.replaceChildren();const p=plan.options;
  out.append(el('p',tr('Each case starts from the parent. Confirmed queue: ','各工况分别从同一父版开始。待确认队列：')+plan.cases.map(c=>label(c.id)).join(' / ')));
  out.append(el('p',label(p.factor)+' · '+p.profile+' · '+p.flow_cfs+' cfs · '+p.datum+' · '+p.original_sections+' → '+p.trial_sections+tr(' sections',' 条断面')));
  out.append(el('p',p.basis+' · '+(p.value_ft!=null?p.value_ft+' ft · ':'')+p.checks.length+tr(' comparison records',' 条实测对照记录')));
  if(p.alternative||p.section_source)out.append(el('p',(p.alternative||p.section_source).original_name+' · SHA-256 '+(p.alternative||p.section_source).sha256));
  if(p.length_change_ft)out.append(el('p',tr('Total length change, left / channel / right (ft): ','左漫滩／主槽／右漫滩总流程长度变化 (ft)：')+p.length_change_ft.join(' / ')));
  out.append(button('Confirm trial queue and compute','确认队列并计算',async()=>{
   await api('study-start',{id:current.id,revision:current.revision,token,confirmed:true});await open(current.id);
  },'primary'));
 };
 for(const event of ['input','change'])box.addEventListener(event,()=>out.replaceChildren());
 box.append(button('Freeze inputs and preview trial','冻结输入并预览试算',async()=>{
  const file=async f=>f?.files?.length?(await encodeFiles([f.files[0]]))[0]:null;
  if(value&&!value.value.trim())throw Error(tr('Enter the requested elevation or change','请填写高程或变化量'));
  const p=await api('study-prepare',{id:current.id,revision:current.revision,kind:'river_factor_diagnostic',factor:factor.value,profile:profile.value,
   basis:basis.value,value:value?Number(value.value):null,unit:unit?.value,datum:datum?.value,source:await file(source),checks:await file(checks),append_token:append.checked?queue?.token:null});
  queue=p;append.checked=true;append.disabled=false;
  show(p.plan,p.token);
 }),out);
 if(pending)show(pending,current.pending_study.sha256);
 const report=current.factor_diagnostic;if(!report)return;
 if(report.status==='INCOMPLETE'&&pending&&current.active_study?.study?.sha256===current.pending_study.sha256){
  box.append(button('Retry the confirmed queue','重试已确认队列',async()=>{
   await api('study-start',{id:current.id,revision:current.revision,token:current.pending_study.sha256,confirmed:true,retry:true});await open(current.id);
  }));
 }
 for(const r of report.comparisons||[report]){
 if(!r.max_change){box.append(el('p',label(r.options.factor)+' · '+tr('Trial incomplete. ','试算未完成。')+(r.errors||[]).join(' · '),'warning'));continue;}
 const m=r.max_change,wet=r.wet_sections;
 const outcome={RETAIN_PARENT_OBSERVATION_WORSENED:tr('Retain the parent; the trial increased measured stage error.','保留父版；试算增加了实测水位偏差。'),FIELD_CHECK_REQUIRED:tr('Obtain field controls before another adjustment.','继续调整前应补现场控制资料。'),REVIEW_TESTED_FACTOR:tr('Review this factor within its tested event and range.','在本事件和已试范围内复核该因素。')};
 box.append(el('p',outcome[r.stop],'warning'),el('p',label(r.options.factor)+' · '+r.options.profile+' · RS '+m.rs+' · Δ '+m.delta_ft.toFixed(3)+' ft · '+tr('wet sections ','湿端断面 ')+wet[0].length+' → '+wet[1].length));
 if(r.checks.length)table(box,['RS',tr('Observed (ft)','实测 (ft)'),tr('Parent error (ft)','父版偏差 (ft)'),tr('Trial error (ft)','试算偏差 (ft)')],r.checks.map(c=>[c.rs,c.observation_ft,c.parent_error_ft.toFixed(3),c.trial_error_ft.toFixed(3)]));
 box.append(el('p',tr('Native warnings (parent → trial): ','原生警告（父版 → 试算）：')+r.warning_counts.map(v=>v??tr('export unavailable','缺完整导出')).join(' → ')));
 const all=details(box,'Changes at common sections','共同断面沿程变化');
 table(all,['RS',tr('Parent (ft)','父版 (ft)'),tr('Trial (ft)','试算 (ft)'),'Δ ft'],r.rows.map(x=>[x.rs,x.parent.wse_ft.toFixed(3),x.trial.wse_ft.toFixed(3),x.delta_ft.toFixed(3)]));
 for(let i=0;i<2;i++)all.append(el('p',(i?tr('Trial wet sections: ','试算湿端断面：'):tr('Parent wet sections: ','父版湿端断面：'))+(wet[i].join(', ')||'—')));
 }
}
function showFieldSearch(box,a){
 const panel=details(box,'Find records and plan fieldwork','查资料与最小补测清单');
 panel.id='qa-tool-field-search';
 const result=el('div');let pending=false;
 async function load(refresh=false){
  if(pending)return;pending=true;result.setAttribute('aria-busy','true');
  result.replaceChildren(el('p',tr('Searching local records and official USGS sources…','正在核对本地资料并查询 USGS 官方来源…')));
  try{
   const packet=await api('qa-field-search',{id:current.id,summary_hash:a.summary.sha256,refresh});
   result.replaceChildren(el('p',tr('Evidence review prepared','本次资料复核生成时间')+' · '+packet.created_utc+' · '+tr(packet.limitations.en,packet.limitations.zh)));
   for(const r of packet.field_requests)result.append(el('p','RS '+r.rs+' · '+r.latitude+', '+r.longitude+' · '+tr(r.need.en,r.need.zh)+' '+tr(r.decision.en,r.decision.zh)));
   if(packet.boundary_evidence?.length){
    const b=details(result,'Can this rating supply the boundary?','这条评级曲线能否用作边界？');
    const reasons={FLOW_OUTSIDE_RATING:tr('Flow outside rating','流量超出评级范围'),AMBIGUOUS_STAGE:tr('Stage bracket unavailable','水位区间不明确'),CHECK_GAGE_ZERO:tr('Verify zero and datum','核实零点与基准'),CONFLICTING_DATUM_METADATA:tr('Station metadata disagree on datum','测站资料对高程基准的记载不同'),BOUNDARY_TRANSFER_REQUIRED:tr('Need gage-to-boundary transfer','需测站到边界的水位传递依据'),CONFIRM_RATING_AND_ZERO_DATE:tr('Check dates of rating, shifts and zero','核实评级、修正值和零点适用期'),NEED_BOUNDARY_UNCERTAINTY:tr('Need boundary uncertainty','需边界不确定度')};
    for(const r of packet.boundary_evidence){
     b.append(el('strong',r.station+' · '+r.profile+' · '+r.flow_cfs+' cfs'),el('p',r.range_cfs.join('–')+' cfs · '+r.distance_m+tr(' m to downstream boundary',' m 至下游边界')+' · '+(r.rating_start??'—')+' / '+(r.rating_end??tr('end unreported','未注明终止日'))));
     if(r.station_wse_bracket_ft)b.append(el('p',tr('At the gage only, tabulated bracket','仅测站处的查表区间')+' · '+r.station_wse_bracket_ft.join('–')+' ft '+r.station_datum));
     b.append(el('p',r.issues.map(i=>reasons[i]||i).join(' · ')));
     if(r.historical_dates_outside.length)b.append(el('p',tr('Peak dates outside this rating period','评级期以外的历史洪峰日期')+' · '+r.historical_dates_outside.join(', ')));
    }
   }
   if(packet.worksheet){const link=el('a',tr('Open observation candidate CSV','打开观测候选 CSV'));link.href='file/'+packet.worksheet.path.split('/').map(encodeURIComponent).join('/');link.download='Observation_candidates.csv';result.append(link,
    el('p',tr('Check gage zero, date, simultaneity and uncertainty, then import the reviewed rows under Field observations.','核实水尺零点、同期性、日期和误差后，在实测资料面板导入已核对的行。')),button('Open field observations','打开实测资料',()=>openGuidanceTool('observations')));}
   const groups={gage:['Streamgages','河道测站'],gage_history:['Gage datum and station history','水尺基准与站点历史'],rating:['Stage–discharge ratings','水位流量关系'],peak:['Annual peak records','历史洪峰'],catalog:['Public survey records','公开测量目录'],linear_context:['Road or levee context','附近道路或堤线'],local_document:['Project documents','项目文件'],screened_observation:['Screened field records','已初筛的观测']};
   for(const [kind,names] of Object.entries(groups)){
    const rows=packet.candidates.filter(r=>r.kind===kind);if(!rows.length)continue;
    const sub=details(result,names[0]+' ('+rows.length+')',names[1]+'（'+rows.length+'）');
    if(kind==='gage_history')sub.append(el('p',tr('Check that the gage zero and location apply on the observation date.','请核对观测当日适用的水尺零点和测站位置。')));
    for(const r of rows){
     const line=[r.name,r.station,r.date,r.parameter,r.value,r.unit,r.qualifier,r.rs?'RS '+r.rs:null,r.vertical_datum,
      r.distance_to_section_m!=null?tr('Section distance ','距断面 ')+r.distance_to_section_m+' m':null,
      r.distance_to_boundary_m!=null?tr('Boundary distance ','距边界 ')+r.distance_to_boundary_m+' m':null,
      r.datum_matches===false?tr('Check vertical datum','需核对高程基准'):null,r.position_accuracy,
      r.min_cfs!=null?r.min_cfs+'–'+r.max_cfs+' cfs':null,r.profile_in_range?Object.entries(r.profile_in_range).map(([p,v])=>p+' '+(v?tr('inside range','在曲线流量范围内'):tr('outside range','超出曲线流量范围'))).join(', '):null,...(r.validity||[]),...(r.issues||[])].filter(v=>v!=null&&v!=='');
     const p=el('p',line.join(' · '));sub.append(p);
     if(r.statement)p.append(' · ',r.statement);
     if(r.landing||r.url){const link=el('a',tr('Official record','官方记录'));link.href=r.landing||r.url;link.target='_blank';link.rel='noopener';p.append(' · ',link);}
    }
   }
   const attempts=details(result,'Search coverage and failures','查询覆盖与失败记录');
   table(attempts,[tr('Source','来源'),tr('Outcome','状态'),tr('Details','详情')],packet.searches.map(r=>[r.kind,r.status,r.error||[r.count,r.retrieval==='ARCHIVED'?tr('Verified local copy','已校验本机原件'):r.retrieval==='FETCHED'?tr('Downloaded','本次下载'):'',r.retrieved_utc].filter(v=>v!=null&&v!=='').join(' · ')]));
  }catch(e){result.replaceChildren(el('p',e.message,'warning'));}
  finally{pending=false;result.removeAttribute('aria-busy');}
 }
 panel.append(button('Refresh official sources','重新查询官方资料',()=>load(true)),result);
 panel.parentElement.addEventListener('toggle',()=>{if(panel.parentElement.open&&!result.hasChildNodes())void load();});
 if(panel.parentElement.open)void load();
}
async function openInvertRequest(panel){
 const id=current.id,revision=current.revision,summary_hash=current.summary.sha256;
 const v=await api('invert-request',{id,summary_hash});
 if(!panel.isConnected||current.id!==id)return;
 panel.replaceChildren(el('p',tr('Fill the measured inside-bottom elevations, datum and source. Keep the group and edition identifiers. Attach the survey record with the returned CSV.','填写实测内底高程、高程基准和来源，保留孔组与版本标识，导回时附上测量原件。')));
 table(panel,[tr('Group','孔组'),tr('End','位置'),tr('Prior (ft)','原值（ft）'),tr('Model datum','模型高程基准')],v.rows.map(r=>[r.opening_group,r.end==='inlet'?tr('Inlet','进口'):tr('Outlet','出口'),r.prior_ft??'—',r.datum||'—']));
 panel.append(button('Download invert survey worksheet','下载涵底补测表',()=>{
  const url=URL.createObjectURL(new Blob(['\ufeff'+v.csv],{type:'text/csv;charset=utf-8'})),a=el('a');a.href=url;a.download='invert_'+v.run+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  notify(tr('Worksheet exported. You can pause this review until records arrive.','补测表已导出，可暂停复核等待回传。'));
 }),button('Pause until survey returns','暂停并等待补测',async()=>{
  await api('iteration-choice',{id,revision,summary_hash,previous:current.iteration_choice?.token||null,choice:'wait'});
  await open(id);notify(tr('Waiting for survey records.','已保存等待补测状态。'));
 }),button('Import returned survey in a new revision','新建修订版并导回补测表',async()=>{
  const child=await api('revision',{id,revision,confirmed:true});await open(child.id);await openModelTool('site-file-import');
  notify(tr('Choose the returned worksheet and its survey source, then save and extract.','请选择回传表和测量原件，然后保存并解析。'));
 }));
}

let stationControlSequence=0;
function purposeAction(parent,row){
 const a=row.action;if(!a)return;
 const tool=a.tool==='revision'&&current.native_review?'native':a.tool;
 if(tool==='invert-request'&&!current.native_review){
  const out=el('div');out.setAttribute('aria-live','polite');
  parent.append(button('Request inlet and outlet elevations','索取各组进出口涵底高程',()=>openInvertRequest(out)),out);return;
 }
 const labels={atlas:['Inspect computed section','查看计算断面'],revision:['Revise inputs and conditions','修订输入和用途条件'],native:['Check this run’s native output','核对此次原生输出'],observations:['Check observed event','检查实测事件'],comparison:['Compare editions','比较两版'], 'field-feedback':['Request surveyed channel geometry','索取河槽测量资料']};
 Object.assign(labels,{qa:['Review hydraulic checks','查看水力检查'],coverage:['Review section coverage','复核断面覆盖'],delivery:['Inspect delivery evidence','检查交付证据'],sensitivity:['Review sensitivity','复核敏感性']});
 Object.assign(labels,{'rescore-stages':['Compare reserved stages','核验预留水位'],'quantity-return':['Compare the field record','核验现场原件']});
 let target=tool==='invert-request'?'native':tool;
 if(target==='comparison'&&!current.comparison)target=current.native_review?'native':'revision';
 if(target==='field-feedback'&&current.native_review)target='native';
 if(['rescore-stages','quantity-return'].includes(target)&&current.native_review)target='native';
 const stations=a.stations||[];
 const station=target==='atlas'&&stations.length?field(parent,'qa-wet-'+(++stationControlSequence),'Wet cross section','过水端点断面',String(stations[0]),'select',stations.map(s=>[String(s),'RS '+s,'RS '+s])):null;
 parent.append(button(...(labels[target]||labels.revision),()=>{
  openGuidanceTool(target);
  if(station)document.getElementById('qa-tool-atlas').dispatchEvent(new CustomEvent('steadyreach-inspect-section',{detail:{profile:a.profile,rs:station.value}}));
 }));
}

function renderFieldReturn(parent){
 if(current.native_review||!current.summary)return;
 const box=details(parent,'Import a field return and compare changes','导回补测并核对变化');
 box.id='qa-tool-return';
 const mode=field(box,'return-mode','Returned evidence','回传内容','geometry','select',[
  ['geometry','Elevations and surveyed profiles','涵底、道路、河床剖面或下游边界水位'],
  ...(current.model_type==='river'?[['observation','Independent event stage','独立事件实测水位']]:[])]);
 box.append(el('p',tr('Keep unused rows blank. For a surveyed profile, enter elevations at the listed stations. Reported values require the original record.','无新资料的行留空。实测剖面按表内站距顺序填写高程。填报实测值时请附原始记录。')));
 const identity={id:current.id,summary_hash:current.summary.sha256};
 if(current.model_type==='river'){
  const packet=details(box,'Request historical surveys at specific locations','按位置索取历史测量原件');
  packet.append(el('p',tr('Choose the period represented by your model. The packet maps the surveyed controls, diagnostic sections and an interior search area.','填写模型需要代表的日期范围。补测包在地图上标出待联测控制点、诊断断面和河段内部水位搜索位置。')));
  const first=field(packet,'survey-start','Earliest applicable survey date','可用测量最早日期','','date');
  const last=field(packet,'survey-end','Latest applicable survey date','可用测量最晚日期','','date');
  const extra=field(packet,'survey-rs','Other transects (RS, comma-separated, optional)','额外测线（RS，以逗号分隔，可留空）','');
  const message=el('p');message.setAttribute('aria-live','polite');
  packet.append(button('Download mapped field request','下载带定位的补测包',async()=>{
   const data=await api('survey-packet',{...identity,start:first.value,end:last.value,stations:extra.value});
   const bytes=Uint8Array.from(atob(data.content),c=>c.charCodeAt(0));
   const a=el('a'),url=URL.createObjectURL(new Blob([bytes],{type:'application/zip'}));
   a.href=url;a.download=data.file;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
   message.textContent=tr('Download prepared','下载已准备')+' · '+data.file+' · '+data.count+' '+tr('mapped requests','处定位请求');
  }),message);
 }
 box.append(button('Download field-return worksheet','下载本版补测表',async()=>{
  let csv;
  if(mode.value==='observation')csv='event,date,role,kind,x,y,horizontal_crs,elevation,unit,vertical_datum,gage_zero,flow,flow_unit,vertical_uncertainty,horizontal_uncertainty_m,source,profile\r\n';
  else csv=(await api('return-request',identity)).csv;
  const a=el('a'),url=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}));
  a.href=url;a.download='Field_return_'+mode.value+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }));
 function picker(id,en,zh,accept){
  const label=el('label',tr(en,zh)),input=el('input');input.id=id;input.type='file';input.accept=accept;label.append(input);box.append(label);return input;
 }
 const csv=picker('return-csv','Returned CSV','回传 CSV','.csv'),doc=picker('return-record','Field original','测量原件','.pdf,.txt,.csv,.json,.jpg,.jpeg,.png');
 const output=el('section');output.setAttribute('aria-live','polite');let preview=null;
 const invalidate=()=>{preview=null;output.replaceChildren();};
 for(const f of [mode,csv,doc])f.addEventListener('change',invalidate);
 box.append(button('Preview returned values','预览回传数值',async()=>{
  invalidate();
  if(!csv.files[0]||csv.files[0].size>2000000)throw Error(tr('Choose a CSV up to 2 MB.','请选择 2 MB 以内的 CSV。'));
  const f=doc.files.length?(await encodeFiles(doc.files))[0]:null;
  const body={...identity,mode:mode.value,csv:await csv.files[0].text(),document:f?{name:f.name,data:f.content}:null};
  const view=await api('return-preview',body);preview={body,token:view.token};
  output.append(el('p',tr('Source run','来源运行')+' · '+view.run));
  table(output,[tr('Location or event','位置或事件'),tr('Previous','原值'),tr('Returned','回传值'),tr('Unit and datum','单位和基准'),tr('Basis','依据')],
    view.rows.map(r=>[r.location,JSON.stringify(r.before)??'—',JSON.stringify(r.after),r.unit+' '+r.datum,r.classification+' · '+r.source]));
  for(const r of view.rows.filter(r=>'uncertainty_ft' in r)){
   const unknown=tr('unreported','未说明');
   output.append(el('p',r.location+' · '+tr('Measurement uncertainty (ft)','测量不确定度（ft）')+' · '+(r.prior_uncertainty_ft??unknown)+' → '+(r.uncertainty_ft??unknown)));
  }
  if(view.other_fields.length)output.append(el('p',tr('Other values retained','沿用原值的其他位置')+' · '+view.other_fields.join(', ')));
  output.append(button('Confirm return and open revision','确认回传并打开修订版',async()=>{
   if(!preview)throw Error(tr('Preview current selections again.','请重新预览当前文件。'));
   const child=await api('return-apply',{...preview.body,token:preview.token,confirmed:true});await open(child.id);
   notify(tr('Return saved. Open the parameter review to see the affected inputs and retained confirmations.','回传已保存。前往参数核对，查看受影响的输入和沿用的确认。'));
  },'primary'));
 }),output);
}
function priorityRows(assessment,comparison){
 const rows=assessment.purpose_decision?.rows||[],review=comparison?.review,items=[];
 const seen=new Set();
 function add(key,en,zh,target,action){
  if(seen.has(key))return;
  seen.add(key);items.push({en,zh,action:action||{tool:target,stations:[]}});
 }
 const errors=(assessment.findings||[]).filter(f=>['OUTPUT_CONSISTENCY','EVIDENCE_GAPS','WARNING_COVERAGE'].includes(f.code));
 for(const f of errors)add(f.code,f.reason.en,f.reason.zh,f.target);
 const decision=assessment.edition_brief?.next_decision;
 if(['KEEP_REFERENCE','CHECK_FIELD_CONTROL','VERIFY_FLOW_PATH','VERIFY_OUTLET_INFLUENCE','VERIFY_BARREL_INVERTS','VERIFY_ROAD_CREST'].includes(decision?.code)){
  add(decision.code,decision.en,decision.zh,decision.action.tool,decision.action);
 }
 if(review?.field_regression&&decision?.code!=='KEEP_REFERENCE'){const r=review.field_regression;add(r.code,r.en,r.zh,r.action.tool,r.action);}
 if(review?.field_regression_error)add('observation-error','Restore the paired observation records before judging the change in field fit.','请先恢复两版可比的观测记录，再判断修订对实测吻合程度的影响。','comparison');
 if(decision?.code!=='VERIFY_FLOW_PATH'&&review?.flags?.includes('CHECK_WATER_LEVEL_CHANGE')&&review.maximum_at_verified_center){
  const v=review.maximum_at_verified_center,delta=Number(v.change).toFixed(3);
  let en=v.profile+' · RS '+v.station+' · signed stage change '+delta+' ft.',zh=v.profile+' · RS '+v.station+' · 水位变化 '+delta+' ft。';
  const split=(review.investigation||[]).find(r=>r.kind==='overbank_share'||r.en.includes('overbank share'));
  if(split){en+=' '+split.en;zh+=' '+split.zh;}
  add('revision-change',en,zh,'comparison');
 }
 else if(decision?.code!=='VERIFY_FLOW_PATH'&&review?.investigation){const split=review.investigation.find(r=>r.kind==='overbank_share');if(split)add('revision-change',split.en,split.zh,'comparison');}
 for(const r of assessment.review_steps||[]){
  if(decision?.code==='VERIFY_OUTLET_INFLUENCE'&&decision.en.startsWith(r.en))continue;
  add(r.code,r.en,r.zh,r.action.tool,r.action);
 }
 for(const state of ['exceeded','missing']){
  for(const row of rows.filter(r=>r.state===state&&r.action)){
   const key=row.action.tool;
   add(key,row.en,row.zh,key,row.action);
  }
 }
 for(const f of assessment.next_actions||[])if(f.target&&f.reason)add(f.target,f.reason.en,f.reason.zh,f.target);
 return items;
}
function renderIssueFollowup(parent,assessment){
 const brief=assessment.edition_brief;
 const panel=details(parent,'Follow this issue through edition selection','从本问题跟进到选版',!!current.active_issue);
 const progress=el('p');progress.setAttribute('role','status');panel.append(progress);
 const actions=el('div',undefined,'actions');panel.append(actions);
 function draw(linked){
  actions.replaceChildren();
  progress.textContent=linked?tr('Linked to this run. A returned record or editable revision will carry this question forward.','问题已关联本次运行。导入补测或创建修订版时将沿用此问题。'):tr('Keep the source run and its question with the next revision.','将本次计算及所查问题随下一修订版保留。');
  if(!linked){
   actions.append(button('Track this issue','跟进此问题',async()=>{
    const ref=await api('follow-issue',{id:current.id,revision:current.revision,summary_hash:current.summary.sha256,issue_token:brief.issue_token});
    current.active_issue=ref;current.active_issue_token=brief.issue_token;draw(true);
   }));return;
  }
  if(brief.next_decision.code==='VERIFY_OUTLET_INFLUENCE'||brief.next_decision.code==='VERIFY_FLOW_PATH'){
   const outlet=brief.next_decision.code==='VERIFY_OUTLET_INFLUENCE';
   if(outlet&&current.parent_revision)actions.append(button('Review missing boundary trials','核对本修订版缺少的边界试算',()=>openGuidanceTool('check-batch')));
   actions.append(button(outlet?'Request the event boundary record':'Request floodplain and opening surveys',outlet?'索取同期边界记录':'索取漫滩断面和开口测量',()=>openGuidanceTool('field-feedback')));
  }else purposeAction(actions,{action:{tool:brief.followup.tool}});
  actions.append(button('Review returned evidence','核对回传资料',()=>openGuidanceTool('return')),
   button('Prepare a revision','准备修订并确认重算',()=>openGuidanceTool('revision')),
   button('Choose an edition or wait','选版或等待资料',()=>openGuidanceTool('iteration')));
 }
 draw(current.active_issue_token===brief.issue_token);
 if(current.parent_revision?.issue){
  panel.append(button('Compare with the source run','核对原运行与本修订',()=>openGuidanceTool('comparison')),
   button('Select the working edition','选择工作版本',()=>openGuidanceTool('iteration')));
 }
}
function showResultAssessment(overview,a,box=overview){
 const label=s=>tr(s.en,s.zh),ordered=a.next_actions||a.findings,primary=ordered[0];
 overview.append(el('h2',tr('Delivery assessment','结果交付评估')+' · L'+a.level+' · '+label(a.title)));
 if(a.purpose_decision){
  const d=a.purpose_decision, panel=el('section',undefined,'card');overview.append(panel);
  if(a.edition_brief){
    const brief=el('section');brief.id='edition-brief';panel.append(brief);
    brief.append(el('h3',tr('Working edition and next action','本版用途与下一步')),el('code',a.edition_brief.run_id));
    const list=el('dl');brief.append(list);
    const count=a.edition_brief.first_row_count||a.edition_brief.rows.length;
    for(const item of a.edition_brief.rows.slice(0,count)){
     const term=el('dt',label(item.heading)),description=el('dd',label(item));
     if(item.mode){
      term.dataset.disposition=item.mode;
      if(item.mode==='RUN'&&!current.native_review&&a.level>0){
       description.append(button('Review missing boundary trials','核对缺少的边界试算',()=>{
        openGuidanceTool('check-batch');
        document.getElementById('qa-tool-check-batch')?.dispatchEvent(new CustomEvent('steadyreach-review-boundary'));
       }));
      }
     }
     list.append(term,description);
    }
    if(a.edition_brief.survey_task && a.level>0 && !current.native_review){
     const identity={id:current.id,revision:current.revision,summary_hash:current.summary.sha256,issue_token:a.edition_brief.issue_token};
     const bar=el('div',undefined,'actions');brief.append(bar);
     bar.append(button('Download survey task','下载测量任务',async()=>{
      const data=await api('issue-survey',identity);
      const bytes=Uint8Array.from(atob(data.content),c=>c.charCodeAt(0));
      const url=URL.createObjectURL(new Blob([bytes],{type:'application/zip'})),link=el('a');
      link.href=url;link.download=data.file;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
      notify(tr('Survey map and return worksheet downloaded','测量定位图和回传表已导出')+' · '+data.file);
     },'primary'),button('Import returned measurements','导入测量回传',()=>openGuidanceTool('return')));
     const task=a.edition_brief.survey_task;
     if(task.station!=null)bar.append(button('Locate the section','定位断面',()=>{
      openGuidanceTool('atlas');
      document.getElementById('qa-tool-atlas')?.dispatchEvent(new CustomEvent('steadyreach-inspect-section',{detail:{rs:String(task.station),profile:task.profile}}));
     }));
    }
    const evidence=details(brief,'Run evidence and remaining conditions','本版依据和其他条件');
    const rest=el('dl');evidence.append(rest);
    for(const item of a.edition_brief.rows.slice(count))rest.append(el('dt',label(item.heading)),el('dd',label(item)));
    for(const row of a.edition_brief.rows.filter(r=>r.quantity==='bank_coverage' && r.worksheet)){
     const link=el('a',tr('Download bank endpoint checks','下载逐岸端点核查表')+' · '+row.profile);
     link.download='bank-endpoints.csv';link.href='data:text/csv;base64,'+row.worksheet;evidence.append(link);
    }
    if(current.model_type==='river'&&!current.native_review)evidence.append(button('Check surveyed water edges','核对实测水边',()=>openGuidanceTool('bank-survey')));
    if(a.edition_brief.next_decision?.action)purposeAction(brief,a.edition_brief.next_decision);
    if(!current.native_review && a.level>0 && a.edition_brief.issue_token)renderIssueFollowup(brief,a);
    panel.append(el('p',tr(d.note_en,d.note_zh)));
  }else{panel.append(el('h3',label(d)),el('p',tr(d.note_en,d.note_zh)));}
  const orderedPriorities=priorityRows(a,current.comparison), priorities=orderedPriorities.slice(0,3);
  if(priorities.length){
   const first=details(panel,'Additional review actions','其他可做的复核');first.id='result-priorities';
   for(const row of priorities){const card=el('div');first.append(card);card.append(el('p',label(row)));purposeAction(card,row);}
   if(orderedPriorities.length>3){
    const more=details(first,'Other review actions','其他复核动作');
    for(const row of orderedPriorities.slice(3)){more.append(el('p',label(row)));purposeAction(more,row);}
   }
  }
  const all=details(panel,'All project acceptance conditions','查看全部用途条件');
  for(const row of d.rows){all.append(el('p',label(row),row.state==='met'?'muted':'warning'));if(!priorities.some(p=>p.action===row.action))purposeAction(all,row);}
  if(current.model_type!=='river')for(const p of current.results?.metrics||[]){
   if(!Number.isFinite(p.metrics?.roadway_flow_software_cfs))panel.append(el('p',p.profile_id+' · '+tr('Native roadway discharge is unknown.','原生路面越流量未知。'),'warning'),
    button('Inspect native roadway discharge','核对原生路面流量',()=>openGuidanceTool('native')));
  }
 }
 if(!current.native_review&&a.run_id)overview.append(button('Compare and import returned field records','补测回来了，核对并导入',()=>openGuidanceTool('return')));
 if(a.use_guide){
  const panel=el('section',undefined,'card');overview.append(panel);
  panel.append(el('h3',tr('What can I use this run for?','这次计算可以用到什么程度？')),
   el('strong',tr('Use now','当前可用')),el('p',label(a.use_guide.allowed)),
   el('strong',tr('Hold for review','暂缓用途')),el('p',label(a.use_guide.deferred)));
  const limits=(a.findings||[]).filter(row=>row.ceiling===a.level);
  if(limits.length){
   const reason=details(panel,'Why this level? ('+limits.length+')','为什么是这个等级？（'+limits.length+' 项）');
   for(const row of limits)reason.append(el('p',label(row.reason)));
  }
 }
 function action(parent,row){
  const f=row.facts||{};
  parent.append(el('p',(row.scope==='CANDIDATE'?tr('Unadopted alternative · ','未采用方案 · '):'')+label(row.reason)),el('p',assessmentFact(row),'muted'));
  if(row.code==='FLOW_SPLIT_COVERAGE'){
   parent.append(el('p',tr('For the same profile, compare total discharge with the culvert, road and bypass entries in HEC-RAS. A blank road entry leaves overtopping unresolved.','对同一工况，逐项对照 HEC-RAS 的总流量、涵孔流量、路面与绕流流量。路面栏空白时，是否漫顶仍待核实。')),
    button('Inspect native structure output','查看原生结构输出',()=>openGuidanceTool('native')));
  }
  if(row.code==='FIELD_RESIDUAL'&&f.observations?.length){
   const detailsBox=details(parent,'Independent observations needing field records','需补现场记录的独立事件测点');
   table(detailsBox,[tr('Event / date','事件／日期'),'RS',tr('Residual (ft)','偏差（ft）'),tr('Survey uncertainty (ft)','实测不确定度（ft）'),tr('Source','来源')],f.observations.map(o=>[o.event+' / '+o.date,o.location?.rs??'—',o.residual_ft.toFixed(3),o.uncertainty_ft>0?o.uncertainty_ft:tr('Request survey record','待补联测或精度记录'),o.source||'—']));
  }
  if(row.code==='FIELD_RESIDUAL'||row.code==='BOUNDARY_INFLUENCE')parent.append(button('Add field feedback or export a request','补录现场反馈或导出索资清单',()=>openGuidanceTool('field-feedback')));
  const toolLabels={'field-search':['Find field records','查找实测资料'],observations:['Compare observed levels','对比实测水位'],qa:['Inspect warnings','查看警告'],floodplain:['Inspect overbank flow','检查漫滩流量'],delivery:['Check delivery files','检查交付文件']};
  parent.append(button(...(toolLabels[row.target]||['Open related tool','打开对应工具']),()=>{
   openGuidanceTool(row.target);
   if(row.target==='floodplain'&&f.station)document.getElementById('qa-tool-floodplain')?.dispatchEvent(new CustomEvent('steadyreach-inspect-floodplain',{detail:{rs:f.station,geometry:f.case}}));
  }));
 }
 renderIterationChoices(overview,a,primary);
 if(primary&&!a.purpose_decision){const first=el('div');overview.append(first);action(first,primary);}
 if(a.event_tailwaters?.length){
  const panel=details(box,'Measured tailwater by observed event','按实测事件核对尾水');
  table(panel,[tr('Event / date','事件／日期'),'RS','cfs',tr('Datum','基准'),tr('Observed interval (ft)','观测区间（ft）')],a.event_tailwaters.map(r=>[r.event+' / '+r.date,r.rs,r.flow_cfs,r.datum,r.interval_ft?.map(v=>v.toFixed(3)).join('–')??tr('Need verified event record and uncertainty','待补匹配事件资料与测量精度')]));
  panel.append(el('p',tr('Intervals use the imported measurement uncertainty for the named event. Review the source before using an interval for sensitivity testing.','区间按该场事件导入的观测不确定度计算，作为敏感性试算依据前请核对原件。')));
 }
 if(a.delivery){
  const d=a.diagnostics,counts=a.delivery.files;
  overview.append(el('p',tr('Delivery files','交付文件')+' · '+assessmentState(a.delivery.status)+(counts?' · Minimal '+counts.minimal+' / Complete '+counts.complete:''),
   'status'),el('p',tr('Native messages','原生信息')+' '+(d.native_messages??'—')+' · '+tr('Combined diagnostic records','综合诊断记录')+' '+(d.records??'—')+' · QA '+assessmentState(a.qa.status)));
 }
 if(ordered.length>1){const more=details(box,'Next actions in priority order ('+(ordered.length-1)+')','其余事项（按优先顺序，共 '+(ordered.length-1)+' 项）');for(const r of ordered.slice(1))action(more,r);}
 if(a.candidate_findings?.length&&!ordered.some(row=>row.scope==='CANDIDATE')){
  const candidates=details(box,tr('Unadopted geometry alternatives','未采用的几何候选'), '未采用的几何候选');
  for(const row of a.candidate_findings)action(candidates,row);
 }
 if(a.area&&current.model_type==='river'){
  const panel=details(box,'Engineering area of interest','工程关注河段');
  panel.append(el('p',tr('Whole adopted edition','采用版全河段')+' · L'+a.level+' | '+tr('Area of interest','关注河段')+' · RS '+a.area.selected[0]+'–'+a.area.selected.at(-1)+' · L'+a.area.level),
   el('p',tr('The area grade restricts boundary influence to these stations and retains the other whole-model checks.','关注河段按选定断面评估边界影响，其他检查沿用全模型的结果。')));
  const options=a.area.stations.map(rs=>[rs,'RS '+rs,'RS '+rs]);
  const up=field(panel,'assessment-area-us','Upstream end','关注河段上端',a.area.selected[0],'select',options);
  const down=field(panel,'assessment-area-ds','Downstream end','关注河段下端',a.area.selected.at(-1),'select',options);
  panel.append(button('Apply review limits','采用关注范围',async()=>{
   await api('qa-assessment-area',{id:current.id,summary_hash:a.summary.sha256,upstream:up.value,downstream:down.value});
   await open(current.id);
  }));
  const decimal=v=>Number.isFinite(v)?v.toFixed(3):'—';
  if(a.boundary_cases.length)table(panel,[tr('Case','工况'),tr('Boundary RS / Δ ft','边界 RS／水位差 ft'),tr('Area peak RS / Δ ft','关注河段峰值 RS／水位差 ft'),tr('Affected / compared in area','关注河段超阈／比对数')],
   a.boundary_cases.map(c=>[c.profile+' / '+c.case,c.boundary_rs+' / '+decimal(c.boundary_delta_ft),(c.area.station??'—')+' / '+decimal(c.area.delta_ft),c.area.affected+' / '+c.area.compared]));
 }
 if(a.run_id&&!current.native_review){const actions=el('div',undefined,'actions');box.append(actions);
  if(current.model_type==='river')actions.append(button('Review checks in one batch','集中核对本版试算',()=>{
   openGuidanceTool('check-batch');
   document.getElementById('qa-tool-check-batch')?.dispatchEvent(new CustomEvent('steadyreach-recommend-checks',{detail:a.recommended_checks}));
  }));
  actions.append(button('Prepare QA revision suggestions','根据 QA 创建修订建议',prepareQaRevision),button('Open editable revision tool','打开独立修订入口',()=>openGuidanceTool('revision')));}
 if(a.run_id&&current.model_type==='river'){
  if(!current.native_review)showFactorDiagnostic(box);
  showFieldSearch(box,a);
 }
 const scope=details(box,'Grading scope and evidence','分级范围与核验依据');
 for(let i=0;i<a.levels.length;i++)scope.append(el('p','L'+i+' · '+label(a.levels[i])));
 scope.append(el('p',tr('Grades describe the permitted handoff. Engineering approval and visual map inspection remain separate. Section counts exclude manifest files.','等级描述本版可交付的用途。工程签发和地图目视验收单列判断。文件数不含清单自身。')));
 if(a.run_id){
  const output=el('p');
  box.append(button('Save assessment summary (.txt)','保存评估摘要（.txt）',async()=>{
   const result=await api('qa-assessment-save',{id:current.id,summary_hash:a.summary.sha256,assessment_hash:a.evidence_hash,language:lang});
   const link=el('a',tr('Open saved summary','打开已保存摘要'));
   link.href='file/'+result.file.path.split('/').map(encodeURIComponent).join('/');
   link.target='_blank';link.rel='noopener';output.replaceChildren(link,el('span',' · '+result.file.path));
  }),output);
  scope.append(el('p','Run '+a.run_id+' · '+a.profiles.join(', ')+' · '+a.input_adequacy),
  el('p',tr('Map visual review recorded in the delivery receipt','交付回执记录的地图目视验收')+' · '+assessmentState(a.delivery.visual_review)));
  if(a.boundary_cases.length)table(scope,[tr('Parameter / case','参数／工况'),'RS','Δ WSE (ft)',tr('Affected / compared','受影响／已比对')],a.boundary_cases.map(c=>[sensitivityParameterLabel(c.parameter)+' / '+c.profile+' / '+c.case,c.station,c.delta_ft.toFixed(3),c.affected+' / '+c.compared]));
  const refs=details(scope,'Source files ('+a.sources.length+')','来源文件（'+a.sources.length+'）');
  for(const ref of a.sources)refs.append(el('p',ref.path+' · '+ref.sha256,'muted'));}
}
function openGuidanceTool(key){
 const node=document.getElementById(key==='observations'?'field-observations':'qa-tool-'+key)||document.getElementById('qa-tool-qa');
 if(!node)throw Error(tr('Reopen this result to load the review tool.','请重新打开结果以加载复核工具。'));
 const panel=node.closest('[role="tabpanel"]');if(panel?.hidden)panel.dispatchEvent(new CustomEvent('steadyreach-show-panel'));
 for(let p=node;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;
 node.scrollIntoView({block:'start',behavior:'smooth'});
 node.setAttribute('tabindex','-1');node.focus({preventScroll:true});
 notify(tr('Review tool opened. No input changed and no calculation started.','已展开相应复核工具；未修改输入、未启动计算。'));
}
function renderGuidance(parent,reviewPage=parent){
 const assessment=el('section',undefined,'result-assessment');parent.append(assessment);
 const box=details(reviewPage,'Diagnostic priorities by location','按位置查看诊断优先项');
 const secondary=el('section');reviewPage.append(secondary);
 const content=el('div');box.append(content);
 const id=current.id,hash=current.summary.sha256,edition=current.revision;
 async function load(){
  assessment.setAttribute('aria-live','polite');
  assessment.replaceChildren(el('p',tr('Assessing native results, warning coverage and both delivery packages…','正在评估原生结果、警告覆盖及两个交付包…'),'status'));
  content.replaceChildren(el('p',tr('Checking result evidence and completed studies…','正在核对结果证据与已完成试算…'),'status'));
  content.setAttribute('aria-busy','true');
  const key=id+'|'+hash+'|'+current.revision;
  try{
   let request=guidanceRequests.get(key);
   if(!request){request=api('qa-guidance',{id,summary_hash:hash,include_assessment:true});guidanceRequests.set(key,request);}
   const data=await request;
   if(!content.isConnected||current?.id!==id||current.summary?.sha256!==hash||current.revision!==edition)return;
   current.station_use_limits=data.assessment?.purpose_decision?.use_limits;
   current.choiceNeedsEvidence=!!data.assessment?.edition_brief?.edition_advice;
   current.hasBaselineDecision=!!data.assessment?.edition_brief?.selected_advice;
   document.getElementById('recipient-action')?.dispatchEvent(new Event('iteration-updated'));
   document.getElementById('qa-tool-atlas')?.dispatchEvent(new Event('station-use-ready'));
   assessment.replaceChildren();
   secondary.replaceChildren();if(data.assessment)showResultAssessment(assessment,data.assessment,secondary);
   content.replaceChildren();
   if(data.assessment?.level===0){content.append(el('p',tr('Reopen this result and restore the displayed evidence.','请重新打开本次结果，按上方提示恢复证据。')));return;}
   content.append(el('p',tr('Suggested work order, not a risk score. Opening a tool does not accept a change or start the solver.','以下为建议处理顺序，不是风险评分。打开工具不代表接受修改，也不会启动求解器。')),
    el('p',(data.issue_count??'—')+tr(' diagnostic records · ',' 条诊断记录 · ')+data.verified_study_count+tr(' authenticated studies for this calculation.',' 项已核验且属于本次计算的试算。'),'status'));
   if(data.operator_actions){
    const log=data.operator_actions,counts=log.counts;
    const panel=details(content,'Recorded operations for this project edition','本项目版本的实际操作记录');
    panel.append(el('p',log.recorded_requests+tr(' successful workflow requests. Background tasks, reads and polling are excluded.',' 次成功操作请求。后台任务、读取和轮询均不计入。')));
    if(data.operator_lineage?.editions.length>1){
     const history=data.operator_lineage;
     panel.append(el('p',tr('This branch, including ancestor activity before each revision: ','本分支及各祖先版本在派生前的记录合计：')+history.recorded_requests+tr(' successful requests. ',' 次成功请求。')+(history.complete?'':tr('Earlier history is partial.','早期操作历史不完整。'))));
    }
    if(log.coverage!=='FROM_CREATION')panel.append(el('p',tr('This count covers recorded requests only. Earlier actions or previous editions may have their own history.','此处仅汇总已记录的请求。更早操作或其他版本有各自的历史。'),'warning'));
    table(panel,[tr('Action','操作'),tr('Count','次数')],[[tr('Submitted hydraulic or geometry fields','手动提交水力或几何数值字段'),counts.manual_hydraulic_fields||0],[tr('Named reach selections','河段范围选择'),counts.reach_selections||0],[tr('Decision requests','决定请求'),counts.decision_requests||0],[tr('Compute confirmations (included above)','其中运算确认'),counts.compute_consents||0],[tr('Bank pairs submitted','提交岸站对'),counts.bank_pairs_submitted||0],[tr('Manual geometry preview entries','手动几何预览条目'),counts.section_adjustments_submitted||0],[tr('Map point saves','地图选点保存'),counts.map_save_requests||0]]);
   }
   if(data.local_problems?.length){
    const panel=details(content,'Issues grouped by section and profile','按河段和工况集中复核',true);
    for(const issue of data.local_problems){
     const title=tr(issue.title.en,issue.title.zh)+' · '+(issue.profile||'—')+' · '+(issue.stations.length?'RS '+issue.stations[0]+(issue.stations.length>1?' – '+issue.stations.at(-1):''):tr('Unlocated','位置未绑定'));
     const card=details(panel,title,title);
     for(const rs of issue.stations){
      card.append(button('Profile and neighbors · RS '+rs,'剖面和邻近断面 · RS '+rs,()=>{
       openGuidanceTool('atlas');
       document.getElementById('qa-tool-atlas').dispatchEvent(new CustomEvent('steadyreach-inspect-section',{detail:{rs,profile:issue.profile}}));
      }));
     }
     card.append(el('p',tr(issue.explanation.en,issue.explanation.zh)),el('p',issue.records+tr(' records',' 条记录')+' · '+issue.codes.join(', ')),button('Review this issue','查看这组问题',()=>openGuidanceTool(issue.target)));
    }
   }
   if(data.parameter_response?.length){
    const stopped=details(content,'When to stop this check','这轮检查何时结束',true);
    for(const r of data.parameter_response){
     const affected=r.affected.map(v=>'RS '+v.rs).join(', ');
     stopped.append(el('p',r.profile+' · '+r.case+' · '+r.paths.map(sensitivityParameterLabel).join(', ')+' · ΔWSE '+r.minimum_ft.toFixed(3)+' … '+r.maximum_ft.toFixed(3)+' ft. '+
      (affected?tr('Above the screening limit at ','超过筛查值的断面为 ')+affected+tr('. Check field support for this range before choosing another condition.','。先查清该范围的现场依据，随后决定是否另设条件。'):
       tr('All compared sections are within the screening limit. End this comparison for the tested range.','本次可比断面均在筛查值内，这组范围的比较可结束。'))));
    }
    stopped.append(el('p',tr('Each result covers only the named profile, compared stations and tested range. Missing controls require evidence before another batch.','各结论只覆盖所列工况、可比断面和已试范围。缺少控制依据时应先补资料，再启动下一批。')));

    const panel=details(content,'Where did the tested inputs change water levels?','已测试参数影响了哪些断面的水位？',true);
    table(panel,[tr('Case and profile','工况'),tr('Tested parameter','测试参数'),tr('Peak signed change (ft)','最大有符号变化（ft）'),tr('Stations above screening threshold','超过筛查值的断面')],data.parameter_response.map(r=>[r.case+' · '+r.profile,r.paths.map(sensitivityParameterLabel).join(' + '),'RS '+r.peak_rs+' · '+r.signed_peak_ft.toFixed(3),r.affected.length+' / '+r.compared+' ('+r.threshold_ft+' ft) · '+r.affected.map(a=>a.rs).join(', ')]));
   }
   for(const [index,row]of data.actions.entries()){
    const title=(index+1)+'. '+tr(row.title.en,row.title.zh);
    const item=details(content,title,title,index===0);
    item.append(el('p',tr(row.explanation.en,row.explanation.zh)));
    if(row.errors?.length)item.append(el('p',row.errors.join('\n'),'warning'));
    if(row.records)item.append(el('p',row.records+tr(' records; locations — ',' 条记录；位置 — ')+row.locations.map(v=>v.filter(Boolean).join(' · RS ')).join(', ')));
    if(row.outcome){const labels={NOT_TESTED_FOR_THIS_BASELINE:tr('Not tested for this baseline','本基准尚未检验'),NOT_CONVERGED:tr('Convergence remains open','收敛仍待处理'),STABLE_AT_REVIEW_THRESHOLD:tr('Meets the internal comparison threshold; review scope','达到内部比较阈值，仍须核对范围')};item.append(el('p',labels[row.outcome]||row.outcome,'status'));}
    if(row.excluded_intervals?.length)item.append(el('p',tr('Excluded intervals remain unresolved: ','排除区间仍未闭合：')+row.excluded_intervals.map(v=>v.upstream_rs+' → '+v.downstream_rs).join(', '),'warning'));
    if(row.tested?.length)table(item,[tr('Parameter','参数'),tr('Case','工况'),tr('Max matched-section |ΔWSE| ft','对应断面最大 |Δ水位| ft')],row.tested.map(v=>[sensitivityParameterLabel(v.parameter),v.case,v.max_delta_ft.toFixed(4)]));
    item.append(button('Open relevant review tool','打开对应复核工具',()=>openGuidanceTool(row.target)));
   }
   content.append(el('p',tr('No warning is closed by this list. Input adequacy, hydraulic QA and engineering acceptance remain separate.','此清单不会关闭任何警告；输入充分性、水力 QA 和工程接受仍分别判断。'),'warning'));
  }catch(error){if(content.isConnected){assessment.replaceChildren(el('p',tr('Assessment unavailable. ','评估暂不可用。')+error.message,'warning'),button('Retry assessment','重新评估',load));content.replaceChildren(el('p',tr('Could not organize the next steps: ','暂时无法整理下一步：')+error.message,'warning'),button('Retry next-step guidance','重试整理下一步',load));}}
  finally{guidanceRequests.delete(key);content.removeAttribute('aria-busy');}
 }
 void load();
}
