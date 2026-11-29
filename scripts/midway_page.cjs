// Browser acceptance of the normal entry and recipient controls. Only the release machine needs Chromium.
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function main() {
  const input = JSON.parse(fs.readFileSync(0, 'utf8'));
  const {url, project, decision, run_id, mode} = input;
  const enteredFields=[];
  const executables = [process.env.STEADYREACH_RELEASE_BROWSER];
  for (const root of [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)']].filter(Boolean)) {
    executables.push(path.join(root, 'Microsoft/Edge/Application/msedge.exe'),
                     path.join(root, 'Google/Chrome/Application/chrome.exe'));
  }
  const executable = executables.find(p => p && fs.existsSync(p));
  if (!executable) throw Error('Set STEADYREACH_RELEASE_BROWSER to Chrome or Edge for page acceptance');
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'steadyreach-release-'));
  const child = spawn(executable, ['--headless=new','--no-first-run','--no-default-browser-check',
    '--disable-background-networking','--remote-debugging-pipe','--user-data-dir='+profile],
    {stdio:['ignore','ignore','ignore','pipe','pipe'],windowsHide:true});
  let n = 0, session, buffer = '';
  const requests = new Map();
  const closed = new Promise(resolve => child.once('close', resolve));
  child.stdio[4].setEncoding('utf8');
  child.stdio[4].on('data', chunk => {
    buffer += chunk;
    let end;
    while ((end=buffer.indexOf('\0'))>=0) {
      const message=JSON.parse(buffer.slice(0,end));
      buffer=buffer.slice(end+1);
      const pending=requests.get(message.id);
      if (!pending) continue;
      requests.delete(message.id);
      message.error ? pending.reject(Error(message.error.message)) : pending.resolve(message.result);
    }
  });
  function send(method,params={}) {
    const id=++n;
    return new Promise((resolve,reject)=>{
      requests.set(id,{resolve,reject});
      child.stdio[3].write(JSON.stringify({id,method,params,sessionId:session})+'\0');
    });
  }
  async function evaluate(expression) {
    const result=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
    if(result.exceptionDetails)throw Error(result.exceptionDetails.exception?.description||result.exceptionDetails.text);
    return result.result.value;
  }
  async function until(expression, attempts=240) {
    for(let step=0;step<attempts;step++){
      if(await evaluate(expression))return;
      await delay(250);
    }
    throw Error('Page did not reach '+expression+'; '+await evaluate('document.body.innerText.slice(-1200)'));
  }
  async function click(selector) {
    await until('!!document.querySelector('+JSON.stringify(selector)+')');
    await evaluate('document.querySelector('+JSON.stringify(selector)+').click()');
  }
  try {
    const tab=await send('Target.createTarget',{url:'about:blank'});
    session=(await send('Target.attachToTarget',{targetId:tab.targetId,flatten:true})).sessionId;
    await send('Page.enable');
    if(input.metrics)await send('Page.addScriptToEvaluateOnNewDocument',{source:`
      window.__p4={clicks:0,entries:[]};
      document.addEventListener('click',e=>{if(e.target.closest?.('button,a,input,select,summary'))window.__p4.clicks++;},true);
      for(const kind of ['change','input'])document.addEventListener(kind,e=>{
        const t=e.target;
        if(!t.id||!['INPUT','SELECT','TEXTAREA'].includes(t.tagName))return;
        if(kind===(t.type==='file'||t.type==='checkbox'||t.tagName==='SELECT'?'change':'input'))window.__p4.entries.push(t.id);
      },true);`});
    await send('Page.navigate',{url});
    if(mode==='p14-client-note'){
      await until('document.readyState==="complete" && document.body.innerText.includes('+JSON.stringify(run_id)+')');
      console.log(await evaluate('document.body.innerText'));return;
    }
    if(mode==='p8-offline-reply'){
      await until('!!document.querySelector("#request") && document.readyState==="complete"');
      await send('Page.setDownloadBehavior',{behavior:'allow',downloadPath:input.directory});
      await evaluate('document.getElementById("actor").value='+JSON.stringify(input.actor)+';document.getElementById("station").value='+JSON.stringify(input.station)+';document.getElementById("note").value='+JSON.stringify(input.note)+';document.getElementById("deps").value='+JSON.stringify(input.dep)+';document.querySelector("form button").click()');
      await until('document.getElementById("message").textContent.includes("saved reply")');
      const file=path.join(input.directory,'Reply_'+input.run_id+'.json');for(let i=0;i<100&&!fs.existsSync(file);i++)await delay(100);
      if(!fs.existsSync(file))throw Error('Offline reply was not saved');
      console.log(file);return;
    }
    if(mode==='recipient-copy'){
      await until('document.readyState==="complete" && document.querySelector("main")?.textContent.includes('+JSON.stringify(run_id)+')');
      if(input.folder){
        const {root}=await send('DOM.getDocument');
        const {nodeId}=await send('DOM.querySelector',{nodeId:root.nodeId,selector:'#verify-directory'});
        await send('DOM.setFileInputFiles',{nodeId,files:[input.folder]});
        await until('["failed","verified"].includes(document.querySelector("#verify-status")?.dataset.state)',1200);
        const state=await evaluate('document.querySelector("#verify-status").dataset.state');
        const message=await evaluate('document.querySelector("#verify-status").textContent');
        if(input.problem){
          if(state!=='failed'||!message.includes(input.problem))throw Error('Expected a named file check failure; '+message);
          console.log(message);return;
        }
        if(state!=='verified'||!message.includes(run_id))throw Error(message);
      }
      const links=await evaluate('Array.from(document.querySelectorAll("a")).map(a=>a.getAttribute("href"))');
      if(!links.some(v=>v.endsWith('Report_EN.pdf'))||!links.some(v=>v.startsWith('Minimal/HEC_RAS/')&&v.endsWith('.prj')))throw Error('Missing recipient shortcuts');
      await click('nav a');
      await until('location.pathname.endsWith("Start_zh-CN.html") && document.querySelector("main")?.textContent.includes('+JSON.stringify(run_id)+')');
      await until('!!document.querySelector(\'a[href="Complete/Reports/Report_CN.pdf"]\')');
      await click('nav a');
      await until('location.pathname.endsWith("Start_EN.html") && !!document.querySelector("main")');
      console.log('Offline recipient opened both local entry pages for '+run_id);return;
    }
    await until("!!document.querySelector('#accept-agreement')");
    await evaluate("document.querySelector('#accept-site').value='yes';document.querySelector('#accept-site').dispatchEvent(new Event('input',{bubbles:true}))");
    await until("document.querySelector('#accept-agreement').value==='yes'");
    const selector='[data-project-id="'+project+'"]';
    if(!mode.startsWith('home-')){
      await until('!!document.querySelector('+JSON.stringify(selector)+')');
      await evaluate('document.querySelector('+JSON.stringify(selector)+').closest("details").open=true');
      await click(selector+' button');
    }
    async function buttonByName(label, root='document') {
      const b='Array.from('+root+'.querySelectorAll("button")).find(b=>b.textContent.trim()==='+JSON.stringify(label)+' && !b.disabled)';
      await until('!busy && !!('+b+')');
      await evaluate('(()=>{const b='+b+';for(let p=b;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true;b.click()})()');
      await until('!busy',mode.startsWith('home-storage')?2000:240);
    }
    async function fieldValue(id,value){
      enteredFields.push(id);
      await until('!busy && !!document.getElementById('+JSON.stringify(id)+')');
      await evaluate('(()=>{const f=document.getElementById('+JSON.stringify(id)+');for(let p=f;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true; f.value='+JSON.stringify(String(value))+';f.dispatchEvent(new Event(f.tagName==="SELECT"?"change":"input",{bubbles:true}));})()');
      await until('!busy');
    }
    async function upload(files) {
      await until('!busy && !!document.querySelector("#attachments")');
      await evaluate('for(let p=document.querySelector("#attachments");p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true');
      const {root}=await send('DOM.getDocument');
      const {nodeId}=await send('DOM.querySelector',{nodeId:root.nodeId,selector:'#attachments'});
      await send('DOM.setFileInputFiles',{nodeId,files});
      await buttonByName('Save and extract selected files');
      await until('!busy && current?.acquisition?.documents?.some(d=>d.source.original_name==='+JSON.stringify(path.basename(files.at(-1)))+') && !!document.getElementById("attachments")',1400);
    }
    async function selectFiles(selector,files){
      enteredFields.push(selector);
      await until('!busy && !!document.querySelector('+JSON.stringify(selector)+')');
      await evaluate('(()=>{for(let p=document.querySelector('+JSON.stringify(selector)+');p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true;})()');
      const {root}=await send('DOM.getDocument');
      const {nodeId}=await send('DOM.querySelector',{nodeId:root.nodeId,selector});
      await send('DOM.setFileInputFiles',{nodeId,files});
    }
    if(mode==='mapped-field-request'){
      await click('#result-tab-review');
      await fieldValue('survey-start',input.start);
      await fieldValue('survey-end',input.end);
      await fieldValue('survey-rs',input.stations||'');
      await buttonByName('Download mapped field request');
      await until("document.querySelector('#qa-tool-return').textContent.includes('Download prepared')");
      console.log(project);return;
    }
    if(mode==='factor-trial'){
      await click('#result-tab-review');
      await until('!!document.querySelector("#qa-factor")');
      await fieldValue('factor-kind',input.factor);
      if(await evaluate('document.querySelector("#factor-append").checked'))await click('#factor-append');
      if(input.factor==='terrain'){
        await fieldValue('factor-unit','m');
        await fieldValue('factor-datum','NAVD88');
      }
      if(input.source)await selectFiles('#factor-file',[input.source]);
      if(input.checks)await selectFiles('#factor-checks',[input.checks]);
      if(input.value!=null)await fieldValue('factor-value',input.value);
      await fieldValue('factor-basis',input.basis);
      await buttonByName('Freeze inputs and preview trial');
      if(input.queue){
        await fieldValue('factor-kind',input.queue.kind);
        await fieldValue('factor-value',input.queue.value);
        await fieldValue('factor-basis',input.queue.basis);
        await buttonByName('Freeze inputs and preview trial');
      }
      const previous=await evaluate('current.latest_factor_diagnostic?.sha256||null');
      await buttonByName('Confirm trial queue and compute');
      await until('current.latest_factor_diagnostic?.sha256 && current.latest_factor_diagnostic.sha256!=='+JSON.stringify(previous)+' || (current.status==="FAILED" && current.errors?.length)',2000);
      if(!await evaluate('current.factor_diagnostic?.status==="DIAGNOSTIC_REVIEW"'))throw Error(await evaluate('JSON.stringify(current.factor_diagnostic?.comparisons?.map(r=>r.errors)||current.errors)'));
      console.log(await evaluate('JSON.stringify(current.factor_diagnostic.comparisons.map(r=>r.max_change))'));return;
    }
    if(mode==='p16-flood'){
      await buttonByName('Open flood evidence');
      await fieldValue('flood-year',input.year);
      await fieldValue('flood-river',input.river);
      await buttonByName('List USGS events');
      for(const id of input.ids)await click('#flood-event-'+id);
      await buttonByName('Download, locate and freeze selected marks');
      await until('document.querySelector("#flood-evidence")?.textContent.includes('+JSON.stringify(input.mark.toString())+')');
      const roles=await evaluate('Array.from(document.querySelectorAll("[id^=flood-role-]"),e=>e.id)');
      if(!roles.length)throw Error('No reviewable flood-mark groups');
      await fieldValue(roles[0],'context');
      await buttonByName('Save location roles');
      await until('!busy');
      await buttonByName('Open flood evidence');
      await buttonByName('Replay from local originals');
      await until('document.getElementById('+JSON.stringify(roles[0])+')?.value==="context"');
      console.log(JSON.stringify({groups:roles.length,contextSaved:true,mark:input.mark}));return;
    }
    if(mode==='p11-field-book'){
      await buttonByName('Start from my field table');
      if(input.inspectText){
        await until('document.getElementById("raw-measurements").textContent.includes('+JSON.stringify(input.inspectText)+')');
        if(!input.file){console.log('VERIFIED');return;}
      }
      await selectFiles('#raw-file',[input.file]);
      if(input.measurement)await fieldValue('raw-mode',input.measurement);
      await buttonByName('Read columns and suggest matches');
      await until('!!document.getElementById("raw-meta-unit")');
      for(const [key,value] of Object.entries(input.expectedDefaults||{})){
        if(await evaluate('document.getElementById('+JSON.stringify('raw-meta-'+key)+').value')!==value)throw Error('Unexpected source suggestion: '+key);
      }
      for(const [key,value] of Object.entries(input.metadata||{}))await fieldValue('raw-meta-'+key,value);
      await buttonByName('Locate and preview source rows');
      const count=await evaluate('document.querySelectorAll("[id^=raw-pick-]").length');
      if(count!==input.count)throw Error('Expected '+input.count+' selectable lines, got '+count+' '+await evaluate('document.getElementById("raw-measurements").innerText.slice(-1500)'));
      if(!count){console.log('BLOCKED');return;}
      await click('#raw-ack');
      if(input.conditional)await click('#raw-conditional');
      await buttonByName(input.child?'Create editable revision':'Save selected measurements');
      await until('!busy && document.getElementById("notice").textContent.includes("Measurements saved")');
      console.log(await evaluate('current.id'));return;
    }
    if(mode==='p6-evidence'){
      await buttonByName('Inspect hydraulic evidence');
      await until('document.body.textContent.includes("Current edition") && document.body.textContent.includes("Next request if needed")');
      await buttonByName('Freeze these sources');
      await buttonByName('Replay last frozen intake offline');
      await until('document.body.textContent.includes("Rebuilt from frozen files") && document.body.textContent.includes("source references verified")');
      console.log('VERIFIED');return;
    }
    if(mode==='p6-annotate'){
      await buttonByName('Inspect hydraulic evidence');
      const source=await evaluate('Array.from(document.querySelector("#evidence-original").options).find(o=>/\\.(pdf|docx|jpe?g)\\b/i.test(o.textContent))?.value');
      if(!source)throw Error('Missing original document to annotate');
      await fieldValue('evidence-original',source);
      await fieldValue('evidence-category','structure');
      await fieldValue('evidence-version','SHA-256 '+source);
      await buttonByName('Save source metadata');
      await buttonByName('Inspect hydraulic evidence');
      await until('document.body.textContent.includes('+JSON.stringify('SHA-256 '+source)+')');
      console.log(source);return;
    }
    if(mode.startsWith('p8-team-')){
      await click('#result-tab-delivery');await buttonByName('Open formal review');
      if(mode==='p8-team-form'){
        await send('Page.setDownloadBehavior',{behavior:'allow',downloadPath:input.directory});
        await buttonByName('Download offline review form');
        const file=path.join(input.directory,'Review_'+run_id+'.html');
        for(let i=0;i<100&&!fs.existsSync(file);i++)await delay(100);
        if(!fs.existsSync(file))throw Error('Offline form was not saved');
        console.log(file);return;
      }
      if(mode==='p8-team-import'){
        await selectFiles('#team-return-file',[input.file]);
        await buttonByName('Record this offline comment');
      }else{
        await fieldValue('team-operator',input.actor);await fieldValue('team-note',input.note);
        if(mode==='p8-team-review'){await fieldValue('team-station',input.station);await fieldValue('team-deps',input.dep);}
        if(mode==='p8-team-deliver'){
          await buttonByName('Preview client and internal files');
          const value=await evaluate('Array.from(document.querySelector("#team-preview-member").options).find(o=>o.textContent.endsWith("/ Reports/Report_EN.pdf")).value');
          await fieldValue('team-preview-member',value);await buttonByName('Preview selected file');
          await until('document.querySelector("#team-preview-member").parentElement.parentElement.querySelector("pre")?.textContent.length>10');
        }
        const names={'p8-team-submit':'Submit this edition','p8-team-review':'Record review','p8-team-deliver':'Issue client folders','p8-team-withdraw':'Withdraw formal issue'};
        await buttonByName(names[mode]);
      }
      await until('document.body.textContent.includes("Decision recorded for this run.")');
      console.log('RECORDED');return;
    }
    if(mode==='p7-reserve'){
      for(const [key,value] of Object.entries(input.event))await fieldValue('validation-'+key,value);
      await buttonByName('Add station event');
      await buttonByName('Save intended use and delivery conditions');
      await until('current.production_scope?.validation_plan?.length===1');
      console.log('RESERVED');return;
    }
    if(mode==='p7-map'){
      await click('#result-tab-review');
      await evaluate('(()=>{const s=Array.from(document.querySelectorAll("summary")).find(e=>e.textContent.includes("Computed section review"));if(!s)throw Error("Missing computed atlas");for(let p=s;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true;})()');
      await buttonByName('Check local evidence and alternatives');
      await until('!!document.querySelector("#confidence-profile") && !!document.querySelector("svg[aria-label*=evidence i],svg[aria-label*=Evidence]")');
      console.log('MAPPED');return;
    }
    if(mode==='p6-review-changes'){
      await buttonByName('Review calculation inputs →');
      await until('!!document.getElementById("return-scope") && !!document.getElementById("confirm-parameters")');
      if(enteredFields.length)throw Error('Previously confirmed fields re-entered');
      console.log(JSON.stringify({reentered:enteredFields.length,caption:await evaluate('document.getElementById("return-scope").textContent.slice(0,500)')}));return;
    }
    if(mode==='home-storage-retire'||mode==='home-storage-restore'){
      const scope='document.querySelector('+JSON.stringify(selector)+')';
      await until('!!'+scope);
      if(mode==='home-storage-restore'){
        await buttonByName('Restore this edition',scope);
        await until(scope+'?.textContent.includes("Open / continue")');
      }else{
        await buttonByName('Inspect edition storage',scope);
        await until(scope+'?.textContent.includes("Releasable")');
        await fieldValue('archive-dir-'+project,input.folder);
        await buttonByName('Create verified archive',scope);
        await buttonByName('Confirm cleanup of this edition',scope);
        await until(scope+'?.textContent.includes("Restore this edition")');
      }
      console.log('VERIFIED');return;
    }
    if(mode==='home-survey'||mode==='home-coordinates'||mode==='home-native'){
      await fieldValue('title',input.title);
      if(mode==='home-survey'){
        await fieldValue('route','survey');await fieldValue('project-purpose','review');
        if(input.rasters)await selectFiles('#survey-aerial',input.rasters);
        await selectFiles('#survey-directory',[input.folder]);
        await until('document.querySelector("#survey-files").nextElementSibling.textContent.includes("survey.json")');
        await buttonByName('Inspect survey sources and event criteria');
        if(input.protocol){
          await buttonByName('Use these event conditions');
          await until('document.querySelector("#accept-rs").value==="44056"');
        }else{
          await until('document.body.textContent.includes("Set project-specific limits")');
          for(const [id,value] of Object.entries(input.criteria||{}))await fieldValue(id,value);
        }
      }else if(mode==='home-coordinates'){
        await fieldValue('model-type','culvert');
        for(const [id,value] of Object.entries(input.fields))await fieldValue(id,value);
        await selectFiles('#local-rasters',input.rasters);
      }else{
        await fieldValue('route','native');
        await selectFiles('#native-files',input.files);
        await evaluate('document.querySelector("#new-gis").checked=false');
      }
      await buttonByName('Prepare project');
      if(!await evaluate('!!current?.id'))throw Error('Project preparation did not open the draft: '+await evaluate('document.body.innerText.slice(0,1200)'));
      await until('current?.id && current.status!=="PROCESSING"',1400);
      console.log(await evaluate('current.id'));return;
    }
    if(mode==='portal-request'){
      const folder=path.join(profile,'site-originals');fs.mkdirSync(folder);
      for(const file of input.files)fs.copyFileSync(file,path.join(folder,path.basename(file)));
      await selectFiles('#site-source-directory',[folder]);
      await buttonByName('Save and extract selected files');
      await until('document.querySelectorAll("#first-crossing a[href]").length>=6');
      await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:profile});
      await buttonByName('Download portal survey request');
      const request=path.join(profile,'portal-request.txt');
      for(let i=0;i<60&&!fs.existsSync(request);i++)await delay(100);
      if(!fs.readFileSync(request,'utf8').includes('horizontal CRS'))throw Error('Incomplete field return request');
      await until('!current?.summary && !!document.querySelector("#first-crossing")');
      console.log('Originals retained; request for both portals, flow direction and datum available.');return;
    }
    if(mode==='bounded-pagosa'){
      await click('#result-tab-review');
      const tool='document.querySelector("#qa-tool-check-batch")';
      await fieldValue('checks-question','roughness');
      await fieldValue('checks-budget','0');
      await fieldValue('checks-threshold','0.10');
      await fieldValue('checks-threshold-basis','Prespecified 0.10 ft Pagosa screening threshold');
      await buttonByName('Prepare checks and delivery preview',tool);
      await until('current.check_batch_preview?.plan.status==="BUDGET_EXCEEDED"');
      await fieldValue('checks-question','boundary');
      await buttonByName('Prepare checks and delivery preview',tool);
      await until('current.check_batch_preview?.plan.maximum_calculations===0 && current.check_batch_preview?.plan.status==="REVIEW_REQUIRED" && current.check_batch_preview.plan.options.threshold_ft===0.1 && current.check_batch_preview.plan.options.threshold_basis.includes("Pagosa")');
      await evaluate('Array.from('+tool+'.querySelectorAll("label")).find(l=>l.textContent.includes("I confirm these ranges")).querySelector("input").click()');
      await buttonByName('Confirm and run checks → deliverables',tool);
      await until('current.check_batch_progress?.question_result?.status==="FIELD_REVIEW_BEFORE_ANOTHER_BATCH"',2400);
      await click('#result-tab-review');
      await until(tool+'.textContent.includes("1400.00")');
      console.log(JSON.stringify(await evaluate('current.check_batch_progress.question_result')));return;
    }
    if(mode==='field-return'){
      await click('#result-tab-review');
      await fieldValue('return-mode',input.kind);
      await selectFiles('#return-csv',[input.file]);
      if(input.document)await selectFiles('#return-record',[input.document]);
      await buttonByName('Preview returned values');
      if(input.error){
        await until('document.body.textContent.includes('+JSON.stringify(input.error)+')');
        if(await evaluate('!!Array.from(document.querySelectorAll("button")).find(b=>b.textContent==="Confirm return and open revision")'))throw Error('Invalid return enabled confirmation');
        console.log('BLOCKED');return;
      }
      await until('document.querySelector("#qa-tool-return table")?.textContent.includes('+JSON.stringify(input.expect)+')');
      await buttonByName('Confirm return and open revision');
      await until('current?.parent_revision?.project_id==='+JSON.stringify(project));
      console.log(await evaluate('current.id'));return;
    }
    if(mode==='p15-capacity'){
      await click('#result-tab-delivery');
      await buttonByName('Inspect edition storage');
      const field='capacity-count-'+project,output='#capacity-estimate-'+project;
      const states=[];
      for(const [quantity,state] of [[1,'READY'],[10000,'LOW_SPACE']]){
        await fieldValue(field,String(quantity));
        await buttonByName('Estimate peak space');
        await until('document.querySelector('+JSON.stringify(output)+')?.dataset.state==='+JSON.stringify(state));
        states.push(await evaluate('document.querySelector('+JSON.stringify(output)+').innerText'));
      }
      console.log(JSON.stringify(states));return;
    }
    if(mode==='p14-read'){
      await until('document.querySelectorAll("#edition-brief dd").length===4');
      const lines=()=>evaluate('Array.from(document.querySelectorAll("#edition-brief dd"),e=>e.innerText)');
      const en=await lines();
      await buttonByName('简体中文');
      await until('document.querySelector("#edition-brief")?.textContent.includes("下一步由谁补什么")');
      console.log(JSON.stringify({en,zh:await lines()}));return;
    }
    if(mode==='priority-read'){
      await until('!!document.querySelector("#result-priorities")');
      const values=await evaluate('Array.from(document.querySelectorAll("#result-priorities>div>p"),r=>r.textContent)');
      if(values.length>3||!values.length)throw Error('Priority count differs');
      console.log(JSON.stringify(values));return;
    }
    if(mode==='transfer-current'){
      if(input.selection){
        await until('!!document.getElementById("edition-choice-note")');
        await fieldValue('edition-choice-note',input.selection);
        await buttonByName('Use this revision');
      }
      await click('#result-tab-delivery');
      await buttonByName('Verify packages and create recipient guide');
      await until('document.querySelector("#transfer-status code")?.textContent.includes("Handoff_")');
      console.log(await evaluate('document.querySelector("#transfer-status code").textContent'));return;
    }
    if(mode==='river-revision'){
      await click('#result-tab-review');
      await buttonByName('Create editable revision');
      await until('current?.parent_revision?.project_id==='+JSON.stringify(project));
      console.log(await evaluate('current.id'));return;
    }
    if(mode==='edition-evidence'){
      for(const language of ['en','zh']){
        if(await evaluate('lang')!==language)await click('#language');
        await until('!busy && !!document.querySelector("#edition-brief dd") && lang==='+JSON.stringify(language));
        const displayed=await evaluate('Array.from(document.querySelectorAll("#edition-brief dd"),e=>e.textContent)');
        for(const row of input.rows)if(!displayed.includes(row[language]))throw Error('Missing '+language+' result-page text: '+row[language]);
      }
      console.log('Verified both result-page languages');return;
    }
    if(mode==='edition-outcomes'){
      await until('document.querySelector("[data-review=endpoints]")?.textContent==='+JSON.stringify(input.caption));
      await until('document.querySelector(".result-assessment")?.textContent.includes('+JSON.stringify(input.metric)+')');
      if(input.map_case){
        const {state,profile,station,side}=input.map_case;
        await fieldValue('endpoint-status',state);
        const label=profile+' · RS '+station+' · '+(side==='left'?'Left':'Right');
        const option=await evaluate('Array.from(document.querySelector("#endpoint-map-station").options).find(o=>o.textContent==='+JSON.stringify(label)+')?.value');
        if(option==null)throw Error('Missing endpoint selection '+label);
        await fieldValue('endpoint-map-station',option);
        await buttonByName('Open current section on map');
        await until('Array.from(document.querySelectorAll("#qa-tool-atlas details[open] > summary")).some(s=>s.textContent.split(" · ")[0]==='+JSON.stringify(profile)+' && Number(s.textContent.split(" · ")[1]?.slice(3))==='+Number(station)+')');
      }
      await buttonByName('简体中文');
      await until('document.querySelector("[data-review=endpoints]")?.textContent==='+JSON.stringify(input.chinese));
      console.log('Matched the endpoint summary in both languages');return;
    }
    if(mode==='condition-review'||mode==='wet-revision'){
      await until('!!document.querySelector("[id^=qa-wet-]")');
      await buttonByName('Inspect computed section');
      await until('!!document.querySelector("#qa-tool-atlas details[open] svg image")');
      await until('Array.from(document.querySelectorAll("#qa-tool-atlas details[open] svg")).some(s=>s.textContent.includes("ft")||s.getAttribute("aria-label")?.includes("profile"))');
      if(mode==='wet-revision'){
        const station=await evaluate('document.querySelector("[id^=qa-wet-]").value');
        await buttonByName('Revise this wet section');
        await until('document.querySelector("#repair-section option:checked")?.textContent.includes("RS "+Number('+JSON.stringify(station)+'))');
        const width=Number(await evaluate('document.querySelector("#repair-width_ft").value'));
        await fieldValue('repair-width_ft',Math.ceil(width+10));
        await buttonByName('Preview DEM resampling');
        await buttonByName('Use this DEM preview');
        const bank=await evaluate('current.intake.fields.find(f=>f.missing && f.key.endsWith(".bank_stations_ft") && f.parameter_candidates.length===1)?.key');
        if(!bank)throw Error('Expected one reviewed bank candidate for the widened section');
        await buttonByName('Use this candidate','document.getElementById('+JSON.stringify('input-'+bank)+').closest("section.parameter")');
        console.log(await evaluate('current.id'));return;
      }
      await click('#result-tab-overview');
      await buttonByName('Inspect native roadway discharge');
      await until('document.querySelector("#qa-tool-native").innerText.includes("Unknown") && document.querySelector("#qa-tool-native").innerText.includes('+JSON.stringify(run_id)+')');
      await click('#result-tab-overview');
      await buttonByName('Request inlet and outlet elevations');
      await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:input.download});
      await buttonByName('Download invert survey worksheet');
      const file=path.join(input.download,'invert_'+run_id+'.csv');
      for(let i=0;i<80&&!fs.existsSync(file);i++)await delay(100);
      if(!fs.existsSync(file))throw Error('Worksheet was not downloaded');
      await buttonByName('Pause until survey returns');
      await until('current?.iteration_choice?.choice==="wait"');
      console.log(file);return;
    }
    if(mode==='survey-return'){
      await until('current?.iteration_choice?.choice==="wait"');
      await buttonByName('Request inlet and outlet elevations');
      await buttonByName('Import returned survey in a new revision');
      await upload(input.files);
      await until('!!document.querySelector("#returned-inverts")');
      await buttonByName('Adopt displayed survey returns');
      console.log(await evaluate('current.id'));return;
    }
    if(mode==='edition-transfer'){
      await until('current?.comparison?.status==="COMPARISON_NOT_ACCEPTANCE"');
      await until('document.querySelector(".result-assessment")?.textContent.includes("Midway_Channel_Bridge_Hydraulic_Analysis.docx")');
      await fieldValue('edition-choice-note','Retain original road width pending a field survey.');
      await buttonByName('Keep previous calculation');
      await buttonByName('Open selected baseline');
      await until('current?.id==='+JSON.stringify(input.parent));
      if(await evaluate('!!current.exports_need_refresh')){
        await buttonByName('Update reports and both packages');
        await until('!current.exports_need_refresh && !!current.delivery?.minimal');
      }
      await click('#result-tab-delivery');
      await buttonByName('Verify packages and create recipient guide');
      await until('document.querySelector("#transfer-status code")?.textContent.includes("Handoff_")');
      const original=await evaluate('document.querySelector("#transfer-status code").textContent');
      const note=fs.readFileSync(path.join(original,'Start_EN.html'),'utf8');
      if(!note.includes('Retain original road width pending a field survey.')||!note.includes('Original calculation'))throw Error('Baseline transfer reason missing');
      await buttonByName('← Projects');
      await until('!!document.querySelector('+JSON.stringify(selector)+')');
      await click(selector+' button');
      await buttonByName('Resume review of this edition');
      await fieldValue('edition-choice-note','Use the nominal width in the supplemental memo for conditional screening.');
      await buttonByName('Use this revision');
      if(await evaluate('!!current.exports_need_refresh')){
        await buttonByName('Update reports and both packages');
        await until('!current.exports_need_refresh && !!current.delivery?.minimal');
      }
      await buttonByName('Prepare handoff for the selected use');
      await until('document.querySelector("#transfer-status code")?.textContent.includes("Handoff_")');
      console.log(await evaluate('document.querySelector("#transfer-status code").textContent'));return;
    }
    if(mode==='prepare-crossing'||mode==='repair-layout'){
      if(mode==='prepare-crossing'){
      if(!input.resume)await upload(input.files);
      await until('document.querySelectorAll("#first-crossing a[href]").length>=6');
      const originals=await evaluate('Promise.all(Array.from(document.querySelectorAll("#first-crossing details:first-of-type a")).map(async a=>{const r=await fetch(a.href);return {name:a.textContent,ok:r.ok,bytes:(await r.arrayBuffer()).byteLength};}))');
      if(!input.files.every(f=>originals.some(r=>r.name===path.basename(f)&&r.ok&&r.bytes===fs.statSync(f).size)))throw Error('One or more original file links failed');
      for(const [key,value] of Object.entries(input.dimensions)){
        await fieldValue('input-'+key,value);
        await fieldValue('origin-'+key,key.endsWith('width_ft')?'assumed':'reported');
      }
      await buttonByName('Save all changes');
      await buttonByName('Locate inlet and outlet on the DEM');
      await until('!!document.querySelector("#crossing-map svg.interactive-map")');
      await fieldValue('wall-gap',input.gap);
      for(const [side,coords] of Object.entries(input.openings)){
        await buttonByName('Pick '+side+' center');
        await evaluate('(()=>{const svg=document.querySelector("#crossing-map svg.interactive-map");svg.scrollIntoView({block:"center",behavior:"instant"});const r=svg.getBoundingClientRect(),[x,y]='+JSON.stringify(coords)+',[x0,y0,x1,y1]=mapData.bounds;svg.dispatchEvent(new MouseEvent("click",{bubbles:true,clientX:r.left+(x-x0)/(x1-x0)*r.width,clientY:r.top+(y1-y)/(y1-y0)*r.height}));})()');
        await until('current.map_picks?.'+side+'?.length===1 && !mapDirty');
      }
      await buttonByName('Save opening picks and preview automatic layout');
      if(input.length)await fieldValue('auto-reach-length',input.length);
      if(input.maximum)await fieldValue('auto-width-limit',input.maximum);
      await buttonByName('Propose anchors and sections');
      }else{
        await buttonByName('Preview reach anchors and sections');
      }
      if(input.exterior){
        await buttonByName('Locate this pair on the DEM');
        await buttonByName('Mark exterior channels on the map');
        await until('!!document.querySelector("#crossing-map svg.interactive-map")');
        for(const [side,points] of Object.entries(input.exterior)){
          await buttonByName('Pick '+side+' reach');
          for(const [x,y] of points){
            await fieldValue('crossing-x',x);await fieldValue('crossing-y',y);
            await buttonByName('Add coordinate to the selected map tool');
          }
        }
        await buttonByName('Save opening picks and preview automatic layout');
        await buttonByName('Propose anchors and sections');
        await until('!document.querySelector("#conflict-pair")');
      }
      const approval='Array.from(document.querySelectorAll("#dem-layout label.check")).find(l=>l.textContent.includes("I checked direction"))?.querySelector("input")';
      await until('!!('+approval+')');
      await evaluate('('+approval+').click()');
      await buttonByName('Adopt and review calculation inputs');
      await until('current.intake.section_count>=4 && document.querySelector("#confirm-run")');
      console.log('Uploaded originals, identified opening centers on the map, previewed DEM reach anchors and adopted the layout through the page.');return;
    }
    if(mode==='supplement'){
      await until('!!document.querySelector("#result-tab-overview")');
      await click('#result-tab-review');
      await buttonByName('Create editable revision');
      await until('current?.id!=='+JSON.stringify(project)+' && !!document.querySelector("#road-supplement")');
      await upload(input.files);
      const option='Array.from(document.querySelector("#supplement-source")?.options||[]).find(o=>o.textContent.includes('+JSON.stringify(path.basename(input.files[0]))+'))';
      await until('!!('+option+')');
      await fieldValue('supplement-source',await evaluate('('+option+').value'));
      await buttonByName('Compare width and road profiles');
      await until('document.querySelectorAll("#road-supplement svg.chart").length===2 && !!document.querySelector("#adopt-road-supplement")');
      await until('Array.from(document.querySelectorAll("#road-supplement summary")).some(s=>s.textContent==="Inspect individual profile samples" && !s.parentElement.open)');
      await click('#adopt-road-supplement');
      await until('!busy && !document.querySelector("#adopt-road-supplement") && document.getElementById("input-g.structure.road.width_ft")?.value==="26"');
      console.log(await evaluate('current.id'));return;
    }
    if(mode==='solve'||mode==='survey-solve'){
      const review="Array.from(document.querySelectorAll('button')).find(b=>b.textContent.trim()==='Review calculation inputs →' && !b.disabled)";
      await until('!!('+review+')');
      await evaluate('('+review+').click()');
      await until("!busy && !!document.querySelector('#confirm-parameters') && !document.querySelector('#confirm-parameters').disabled && document.querySelector('#confirm-run').disabled");
      await until("document.body.textContent.includes('Delivery conditions for this run')");
      if(mode==='solve')await until("document.body.textContent.includes('Source required')");
      await click('#confirm-parameters');
      await until("!busy && document.querySelector('#confirm-run')?.disabled===false");
      await click('#confirm-run');
      await until("!!document.querySelector('#result-tab-overview') || (!busy && !!document.querySelector('#notice[role=alert]:not([hidden])'))",2400);
      if(!await evaluate("!!document.querySelector('#result-tab-overview')"))throw Error(await evaluate("document.querySelector('#notice').textContent"));
      console.log('Confirmed frozen inputs and opened native results through the calculation page.');
      return;
    }
    await until('document.querySelector(".result-assessment")?.innerText.includes('+JSON.stringify(decision.en)+')');
    await evaluate("Array.from(document.querySelectorAll('button')).find(b=>b.textContent.trim()==='简体中文').click()");
    await until('document.querySelector(".result-assessment")?.innerText.includes('+JSON.stringify(decision.zh)+')');
    await click('#result-tab-delivery');
    await until("Array.from(document.querySelectorAll('button')).some(b=>b.textContent.includes('校验双包并生成收件人说明'))");
    await evaluate("const b=Array.from(document.querySelectorAll('button')).find(b=>b.textContent.includes('校验双包并生成收件人说明'));for(let n=b.parentElement;n;n=n.parentElement)if(n.tagName==='DETAILS')n.open=true;b.click()");
    await until("document.body.innerText.includes('已保存中英文打开说明') && document.body.innerText.includes("+JSON.stringify(run_id)+")");
    console.log('Chromium page passed: purpose controls, selected edition, both verdicts and recipient export.');
  } finally {
    if(input.metrics&&session){
      const metrics=await evaluate('window.__p4');
      fs.writeFileSync(input.metrics,JSON.stringify({...metrics,enteredFields}));
    }
    if(child.exitCode===null && !child.killed){
      session=undefined;
      void send('Browser.close').catch(()=>{});
      const kill=setTimeout(()=>child.kill(),3000);
      await closed;
      clearTimeout(kill);
    }
    if(path.dirname(profile)===path.resolve(os.tmpdir()) && path.basename(profile).startsWith('steadyreach-release-'))
      fs.rmSync(profile,{recursive:true,force:true,maxRetries:6,retryDelay:200});
  }
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
