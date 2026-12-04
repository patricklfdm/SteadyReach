'use strict';
const $=s=>document.querySelector(s), root=$('#content'), msg=$('#message');
const token=document.querySelector('meta[name=demo-token]').content;
let en=localStorage.pagosaLang==='en', state=null, selected=null, working=false, timer=null, pending={}, listMode=true;
const tr=(zh,english)=>en?english:zh;
const groups=[['范围与资料','Scope & sources'],['河线与断面','River & sections'],['基准计算','Baseline'],['几何修订与选版','Geometry revisions'],['稳健性试算','Sensitivity & spacing'],['交付与解释','Delivery & interpretation']];
const labels={latitude:['纬度 °N','Latitude °N'],longitude:['经度 °E','Longitude °E'],source_mode:['资料模式','Source mode'],flow_page:['流量表 PDF 页码','Discharge PDF page'],roughness_page:['糙率表 PDF 页码','Roughness PDF page'],location_row:['FEMA 位置行','FEMA location row'],inset_m:['从桥向河段内退距 (m)','Reach inset from bridges (m)'],radius_m:['地形半径 (m)','Terrain radius (m)'],anchors_lonlat:['河线锚点 [经度, 纬度]','River anchors [lon, lat]'],maximum_width_ft:['允许的最大断面总宽 (ft)','Maximum section width (ft)'],allow_rotation:['允许在约束范围内旋转断面','Allow constrained rotation'],bank_overrides_ft:['岸站修订 {"200":[左岸站距,右岸站距]} (ft)','Bank overrides by RS, [left, right] (ft)'],expansion:['扩张系数','Expansion coefficient'],contraction:['收缩系数','Contraction coefficient'],flow_cfs:['Q100 (cfs)','Q100 (cfs)'],channel_n:['主槽 Manning n','Channel Manning n'],overbank_n:['两岸漫滩 Manning n','Overbank Manning n'],upstream_slope:['上游正常水深坡降 (ft/ft)','Upstream normal-depth slope (ft/ft)'],downstream_slope:['下游正常水深坡降 (ft/ft)','Downstream normal-depth slope (ft/ft)'],bed:['河床依据','Bed representation'],regime:['流态','Flow regime'],multiplier:['相对推荐版坡降的倍数','Multiplier of selected slope'],interval_count:['待加密区间数','Intervals to refine'],threshold_ft:['水位差筛查阈值 (ft)','Stage screening threshold (ft)'],contour_interval_ft:['展示图等高距 (ft)','Exhibit contour interval (ft)']};
labels.map_margin_fraction=['图幅留白比例 (0.04 = 4%)','Map margin fraction (0.04 = 4%)'];
const hints=[
['确认河段与演示用途。两座桥之间只建河道。','Confirm the screening scope between the bridges.'],
['读取本机已封存的公开原件，逐文件核对来源与 SHA-256。','Check the offline public originals and their fingerprints.'],
['核对 1% 年超越概率流量采用的表行，糙率范围来自另一页。','Check the 1% annual-exceedance row and the roughness ranges on the second page.'],
['端点应分别位于上桥下游和下桥上游。退距会影响后续全部几何。','Place the endpoints inside the bridges. Insets affect all downstream geometry.'],
['检查栅格范围、米制高程和 NAVD88。','Check raster coverage, elevations in metres and NAVD88.'],
['检查弯道。可以修改中间锚点，首尾锚点来自已确认的桥位。','Trace the bends. Interior anchors are editable. The endpoints come from the bridge step.'],
['预览断面数、宽度和相交清单，然后进入修正。','Inspect count, width and intersections before repair.'],
['用图核对变化；仍有相交时回到河线或断面宽度。','Inspect the changes. Revisit bends or widths if conflicts remain.'],
['比较两岸坡折、相邻断面宽度与流程长度。按 RS 修改有疑问的岸站。','Compare slope breaks, adjacent widths and reach lengths. Override individual stations by RS.'],
['公开表值、糙率区间与 DEM 推导的坡降有不同证据强度。可以逐项调整。','Review discharge, roughness choices and DEM-derived boundary slopes before freezing them.'],
['封存本次计算输入和几何，运行必要输入检查。','Freeze the actual inputs and geometry and check readiness.'],
['点击后仅启动一次原生 HEC-RAS 求解。','Start one native HEC-RAS solve.'],
['比较警告位置、湿端和分流突变，确定应延伸的位置。','Inspect native messages, wet ends and changes in side flow.'],
['按基准水位搜索可连通漫滩，宽度上限可改。','Search floodplain extensions using baseline stages and a width limit.'],
['只运行刚确认的第一版修订几何。','Compute the first reviewed revision.'],
['对第一轮重算仍过水的端点做第二轮几何预览。','Preview further extensions for remaining wet ends.'],
['第二版独立重算，保留基准和上一版结果。','Compute the second revision independently.'],
['核对推荐版、同断面水位差、分流差和仍然存在的警告。','Inspect ranking, matched stage and share differences, and residual warnings.'],
['只降低上游坡降，其他水力输入保持一致。','Reduce the upstream slope in isolation.'],
['只提高上游坡降，可试改倍数。','Increase the upstream slope in isolation.'],
['只降低下游坡降，比较尾水影响。','Reduce the downstream slope and inspect tailwater response.'],
['只提高下游坡降。核对原生结果中的实际响应。','Increase the downstream slope and check the native response.'],
['优先选取有警告且可合法加密的区间。核对实际试验覆盖率。','Prioritize flagged intervals compatible with nested refinement. Check coverage.'],
['第一级与推荐版的共同原断面比较。','Compare level one against the selected geometry at common sections.'],
['第二级与第一级共同断面比较，再核对两个尺度和湿端。','Compare level two against level one and inspect both deltas and wet ends.'],
['查看推荐依据、敏感区、未收敛区及需要的实测资料。','Review selection evidence, sensitivity, convergence and field requirements.'],
['生成中英文详细报告及英文摘要，逐份查看。','Generate the English and Chinese full reports and an English executive summary.'],
['先核对原生结果关联与出图范围，再确定等高距。','Check the selected run and exhibit footprint, then choose contour spacing.'],
['用经核对的出图范围和垂直单位调用原生工具建立 RAS 地形。','Build RAS terrain with the approved extent and vertical units.'],
['离线航片、断面和等高线进入 QGIS，并实际导出两种语言的版面。','Render offline imagery, sections and contours in QGIS and export both layouts.'],
['将地形与已选原生几何关联。逐项核对 Mapper 的相对路径。','Associate terrain with the selected native geometry and resolve Mapper references.'],
['封装本轮各步骤已生成的模型、报告、Mapper 和 QGIS 图件。','Assemble both packages from the outputs of the individual steps.'],
['打开中英文展示图，检查 Mapper 配置与 QGIS 图层清单。','Inspect both exhibits, the Mapper configuration and editable QGIS layers.'],
['对照两包的清单、HDF、报告和出图工况，输出交接核验记录。','Verify package manifests, HDF, reports and exhibit run identity.']];
function e(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function button(text,fn,cls){const n=e('button',text,cls);n.onclick=()=>Promise.resolve(fn()).catch(err=>notice(err.message,true));return n}
function notice(text='',err=false){msg.textContent=text;msg.className=err?'error':''}
function detail(title,child,open=false){const n=e('details');n.open=open;n.append(e('summary',title),child);return n}
function raw(value){return e('pre',JSON.stringify(value,null,2))}
async function api(path,data){const res=await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json','X-Demo':token},body:JSON.stringify(data)}:{});const x=await res.json();if(!res.ok)throw Error(x.error||res.statusText);return x}
function link(ref,title){const a=e('a',title||ref.path.split('/').pop(),'file');a.target='_blank';a.rel='noopener';a.href='/artifact?id='+state.id+'&path='+encodeURIComponent(ref.path);return a}
function refs(val,result=[]){if(!val||typeof val!=='object')return result;if(val.path&&val.sha256){result.push(val);return result}for(const x of Object.values(val))refs(x,result);return result}
const names={flow_cfs:'Q100 (cfs)',sections:tr('断面数','Sections'),upstream_wse_ft:'Upstream WSE (ft)',downstream_wse_ft:'Downstream WSE (ft)',flow_residual_cfs:'ΔQ (cfs)',grade:'QA',count:'XS',recommended:'Edition',warnings:'Warnings',wet_ends:'Wet ends',critical:'Critical',stage_ft:'WSE (ft)'};
function table(items){if(!items.length)return e('p','—');const wrap=e('div',undefined,'scroll'),t=e('table'),head=e('tr');const keys=Object.keys(items[0]);for(const k of keys)head.append(e('th',k));t.append(head);for(const item of items){const row=e('tr');for(const k of keys)row.append(e('td',typeof item[k]==='object'?JSON.stringify(item[k]):String(item[k]??'')));t.append(row)}wrap.append(t);return wrap}
function output(obj){
 const box=e('div',undefined,'results'),metrics=e('div',undefined,'grid');
 for(const [k,v] of Object.entries({...obj,...(obj.metrics||{})})){if(v===null||typeof v==='object'||['minimal','complete','run_id','horizontal_crs','crs'].includes(k)||String(v).length>95)continue;const n=e('div',undefined,'metric');n.append(e('small',names[k]||k),e('strong',typeof v==='number'&&!Number.isInteger(v)?+v.toFixed(5):String(v)));metrics.append(n)}
 box.append(metrics);if(obj.stages_ft||obj.geometry)box.append(stationPanel(obj));
 if(obj.files&&obj.manifest)box.append(detail(tr('原件及来源','Public originals and sources'),table(Object.entries(obj.files).map(([file,r])=>({file,source:r.origin,bytes:r.bytes})))));
 if(obj.reason)box.append(e('p',obj.reason[en?'en':'zh'],'tip'));
 if(obj.delta)box.append(e('p','ΔWSE '+obj.delta.signed_ft.toFixed(3)+' ft · RS '+obj.delta.station,'tip'));
 if(obj.findings)for(const f of obj.findings)box.append(e('p',[f[en?'en':'zh'],f.details,(f.stations||[]).join(', ')].filter(Boolean).join(' · ')));
 if(obj.map||obj.layouts){const images=obj.map?[obj.map]:Object.values(obj.layouts).map(x=>x.preview);for(const ref of images){const a=link(ref,'');a.textContent='';const img=e('img',undefined,'preview');img.src=a.href;img.alt=tr('本次运行生成的地图','Map from this run');a.append(img);box.append(a)}}
 for(const k of ['comparison','banks','changes','unresolved','layers','selected','documents','report_checks'])if(Array.isArray(obj[k])&&obj[k].length)box.append(detail(k+' ('+obj[k].length+')',typeof obj[k][0]==='object'?table(obj[k]):e('p',obj[k].join(' · ')),k==='comparison'));
 if(obj.stages_ft)box.append(detail(tr('逐断面水位','Stage by section'),table(Object.entries(obj.stages_ft).map(([rs,z])=>({RS:rs,'WSE (ft)':z})))));
 const files=e('div',undefined,'links');let paths=new Set();for(const r of refs(obj)){if(!paths.has(r.path)){paths.add(r.path);files.append(link(r))}}if(paths.size)box.append(detail(tr('打开证据与文件','Open evidence and files')+' ('+paths.size+')',files,true));
 if(obj.minimal&&obj.complete)for(const [key,label] of [['minimal',tr('在资源管理器打开最小包','Open Minimal in Explorer')],['complete',tr('在资源管理器打开完整包','Open Complete in Explorer')]])box.append(button(label,()=>api('/folder',{id:state.id,edition:key})));
 box.append(detail(tr('完整结构化输出','Full structured output'),raw(obj)));return box
}
function collect(){const data={};for(const n of root.querySelectorAll('[data-key]')){const k=n.dataset.key,t=n.dataset.type;data[k]=t==='boolean'?n.checked:t==='number'?(n.value.trim()===''?null:Number(n.value)):t==='object'?JSON.parse(n.value):n.value}return data}
function editForm(inputs){const grid=e('div',undefined,'grid');for(const [k,v] of Object.entries(inputs)){if(k==='confirm')continue;const lbl=e('label',undefined,'field'),name=labels[k]||[k,k];lbl.append(e('span',name[+en]));const type=typeof v,n=e(type==='object'?'textarea':'input');n.dataset.key=k;n.dataset.type=type;if(type==='boolean'){n.type='checkbox';n.checked=v}else{if(type==='number'){n.type='number';n.step='any'}n.value=type==='object'?JSON.stringify(v,null,1):v}if(['bed','regime','source_mode'].includes(k))n.readOnly=true;n.oninput=()=>{pending[k]=type==='boolean'?n.checked:n.value;notice(tr('输入有改动，可保存或直接开始本步。','Edited. Save the draft or start this step.'))};lbl.append(n);grid.append(lbl)}return grid}
async function refresh(sid,keep=false){state=await api('/state?id='+sid);listMode=false;if(!keep)selected=state.next_step||'verify';render();clearTimeout(timer);if(state.status==='running'&&!working)timer=setTimeout(()=>refresh(sid,true).catch(x=>notice(x.message,true)),1600)}
async function action(mode){if(working)return;let values=collect();if('confirm' in state.inputs)values.confirm=true;const sid=state.id;working=true;for(const n of document.querySelectorAll('button, main input, main textarea'))n.disabled=true;notice(mode==='run'?tr('本步执行中，请保留窗口。完成后会暂停。','Running this step. It will pause on completion.'):tr('正在保存…','Saving…'));
 if(mode==='run'){const progress=root.querySelector('aside .progress');if(progress)progress.textContent=state.receipts.length+' / '+state.step_count+' · '+tr('运行中','Running')}
 try{await api('/change',{id:sid,step:state.next_step,revision:state.revision,action:mode,inputs:values});pending={};working=false;await refresh(sid);notice(state.status==='complete'?tr('全部步骤已完成，两种交付包已核验。','All steps completed. Both packages verified.'):mode==='run'?tr('本步已完成并保存。可检查下方上一步产出，再开始下一步。','Step completed and saved. Inspect its output before proceeding.'):tr('草稿已保存。','Draft saved.'))}
 catch(x){working=false;await refresh(sid,true);notice(x.message,true)}finally{working=false;$('#lang').disabled=false;$('#home').disabled=false}}
async function rewind(step){if(!confirm(tr('从这一步重新编辑？后续旧结果会保留在运行历史，新分支需要逐步重算。','Reopen this step? Later receipts stay in history. Subsequent steps must be rerun.')))return;await api('/change',{id:state.id,step,revision:state.revision,action:'rewind',inputs:{}});pending={};await refresh(state.id);notice(tr('已建立修改分支。','Ready to edit the reopened step.'))}
function switchStep(k){if(working)return;selected=k;render()}
function guardHome(){if(Object.keys(pending).length&&!confirm(tr('离开会放弃未保存的输入。返回演示列表？','Leave this draft and return to sessions?')))return;return home()}
function render(){root.replaceChildren();document.documentElement.lang=en?'en':'zh-CN';$('#lang').textContent=en?'中文':'English';$('#home').textContent=tr('演示列表','Sessions');const title=e('div',undefined,'intro');title.append(e('p','SAN JUAN RIVER · COLORADO','progress'),e('h1','Pagosa Springs'),e('p',tr('Q100 两桥间河段 · 单步演示','Bridge-to-bridge Q100 screening · stepped demonstration'),'muted'));root.append(title);if(listMode)return;
 const shell=e('div',undefined,'layout'),nav=e('aside'),body=e('section');shell.append(nav,body);root.append(shell);
 const idx=state.steps.findIndex(s=>s[0]===selected),entry=state.steps[idx]||state.steps[0],pos=state.receipts.length,active=selected===state.next_step;
 nav.append(e('h2',tr('演示进度','Progress')),e('p',pos+' / '+state.step_count+' · '+(state.status==='running'?tr('运行中','Running'):state.status==='complete'?tr('已完成','Completed'):tr('等待指示','Paused')),'progress'));
 groups.forEach((g,gi)=>{const div=e('div');state.steps.forEach((s,i)=>{if(+s[1]!==gi+1)return;const n=button((i<pos?'✓ ':i===pos?'→ ':'')+String(i+1).padStart(2,'0')+' '+s[en?2:3],()=>switchStep(s[0]),'nav');n.disabled=i>pos||working;n.setAttribute('aria-current',s[0]===selected);div.append(n)});nav.append(detail(g[+en],div,+entry[1]===gi+1))});
 if(state.history.length)nav.append(detail(tr('历史分支','Previous branches'),raw(state.history)));
 const box=e('article',undefined,'card');body.append(box);box.append(e('p',(idx+1)+' / '+state.step_count+' · '+groups[+entry[1]-1][+en],'progress'),e('h2',entry[en?2:3]),e('p',hints[idx][+en],'muted'));
 const previous=state.receipts[idx-1];if(active){
   if(state.error)box.append(e('p',state.error,'tip'));
   box.append(e('h3',tr('本步输入','Step inputs')));for(const owner of state.input_owners){const r=state.receipts.find(x=>x.step===owner),s=state.steps.find(x=>x[0]===owner),b=e('div');b.append(button(tr('查看这份输入','Inspect this input'),()=>switchStep(owner)),link(r.receipt,tr('打开原始记录','Open source receipt')));box.append(detail(s[en?2:3],b))}
   if('confirm' in state.inputs)box.append(e('p',tr('使用已保存的上游结果。需要改动时，可从左侧重新打开相应步骤。','Uses the saved upstream results. Reopen their step to edit those inputs.')));
   box.append(editForm(state.inputs));for(const n of box.querySelectorAll('[data-key]'))if(n.dataset.key in pending){if(n.type==='checkbox')n.checked=pending[n.dataset.key];else n.value=pending[n.dataset.key]}
   const actions=e('div',undefined,'row actions');if(!('confirm' in state.inputs))actions.append(button(tr('保存本步输入','Save draft'),()=>action('save')));actions.append(button(tr('开始这一步','Start this step'),()=>action('run'),'main'));box.append(actions);
   if(state.status==='running')for(const n of box.querySelectorAll('button,input,textarea'))n.disabled=true;
   if(previous){const prev=e('article',undefined,'card');prev.append(e('h2',tr('上一步产出 · ','Last output · ')+state.steps[idx-1][en?2:3]),output(previous.output));body.append(prev)}
 }else{const done=state.receipts[idx];if(done){box.append(detail(tr('实际采用的输入','Inputs used'),raw(done.inputs)),output(done.output),link(done.receipt,tr('完整步骤记录','Step receipt')),button(tr('从这里修改并重新演示','Reopen from here'),()=>rewind(selected)));if(state.next_step)box.append(button(tr('返回待操作步骤','Return to waiting step'),()=>switchStep(state.next_step),'main'))}}
}
async function home(){clearTimeout(timer);listMode=true;state=null;selected=null;pending={};history.replaceState(null,'',location.pathname);notice();render();const data=await api('/sessions');const box=e('section',undefined,'card');box.append(e('h2',tr('演示会话','Demo sessions')),e('p',tr('每一步由演示者启动。可回看输入、查看产出，也可关闭页面后继续。','Start each step explicitly. Revisit inputs, inspect outputs, and resume after closing the page.')),button(tr('新建 Pagosa 演示','New Pagosa demonstration'),async()=>{const r=await api('/new',{});await enter(r.id)},'main'));root.append(box);for(const s of data){const row=e('div',undefined,'edition');row.append(e('span',s.id+' · '+s.created.slice(0,16).replace('T',' ')+' UTC · '+s.count+' '+tr('步已完成','steps complete')),button(tr('打开','Open'),()=>enter(s.id)));box.append(row)}}
async function enter(id){pending={};history.replaceState(null,'','#'+id);notice();await refresh(id)}
$('#home').onclick=()=>Promise.resolve(guardHome()).catch(x=>notice(x.message,true));$('#lang').onclick=()=>{en=!en;localStorage.pagosaLang=en?'en':'zh';if(listMode)home();else render()};
(location.hash.match(/^#[a-f0-9]{8}$/)?enter(location.hash.slice(1)):home()).catch(x=>notice(x.message,true));
