'use strict';
function tracePlot(points,xLabel,yLabel,marks=[]){
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
 svg.setAttribute('viewBox','0 0 680 230');svg.setAttribute('role','img');svg.setAttribute('aria-label',xLabel+' / '+yLabel);
 const node=(tag,attrs,txt)=>{const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(txt!==undefined)n.textContent=txt;svg.append(n);return n};
 const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]),lo=Math.min(...xs),hi=Math.max(...xs),low=Math.min(...ys),high=Math.max(...ys);
 const xx=x=>62+(x-lo)*594/(hi-lo||1),yy=y=>182-(y-low)*148/(high-low||1);
 for(let i=0;i<=4;i++){let x=lo+(hi-lo)*i/4,y=low+(high-low)*i/4;node('line',{x1:xx(x),x2:xx(x),y1:25,y2:182,stroke:'#dbe4de'});node('line',{x1:62,x2:656,y1:yy(y),y2:yy(y),stroke:'#dbe4de'});node('text',{x:xx(x),y:199,'text-anchor':'middle','font-size':12},+x.toFixed(1));node('text',{x:56,y:yy(y)+4,'text-anchor':'end','font-size':12},y.toFixed(1))}
 node('text',{x:10,y:18,'font-size':14},yLabel);node('text',{x:358,y:222,'text-anchor':'middle','font-size':14},xLabel);
 node('polyline',{points:points.map(([x,y])=>xx(x)+','+yy(y)).join(' '),fill:'none',stroke:'#00665f','stroke-width':2.4});
 for(const [i,m] of marks.entries()){const p=points.reduce((a,b)=>Math.abs(a[0]-m)<Math.abs(b[0]-m)?a:b);node('circle',{cx:xx(p[0]),cy:yy(p[1]),r:5,fill:'#ad4b17'});node('text',{x:xx(p[0]),y:yy(p[1])-9,'text-anchor':'middle','font-size':12},i?'RB':'LB')}
 return svg
}
function stationPanel(obj){const wrap=e('div');if(obj.stages_ft){const pts=Object.entries(obj.stages_ft).map(([rs,z])=>[+rs,z]).sort((a,b)=>a[0]-b[0]);wrap.append(tracePlot(pts,tr('断面编号 RS','River station (identifier)'),tr('水位 (ft NAVD88)','Stage (ft NAVD88)')))}
 if(!obj.geometry||!obj.geometry.path)return wrap;
 const p=e('div'),area=detail(tr('查看单个断面剖面与岸站','Inspect section profiles and bank stations'),p);
 let loaded=false;
 area.ontoggle=async()=>{if(!area.open||loaded)return;loaded=true;p.textContent=tr('正在读取本步的几何…','Loading this step’s geometry…');try{
 const res=await fetch(link(obj.geometry).href);if(!res.ok)throw Error(res.statusText);const g=await res.json(),rows=g.cross_sections||[];p.replaceChildren();if(!rows.length){p.textContent=tr('本步尚未生成断面。','Sections have not been generated at this step.');return}
 const lbl=e('label',tr('选择断面 ','Choose a section ')),sel=e('select'),plot=e('div');for(const r of rows){let option=e('option','RS '+r.rs);option.value=String(r.rs);sel.append(option)}lbl.append(sel);p.append(lbl,plot);const draw=()=>{const r=rows.find(x=>String(x.rs)===sel.value);plot.replaceChildren(tracePlot(r.station_ft.map((x,i)=>[x,r.elevation_ft[i]]),tr('横向站距 (ft)','Cross-section station (ft)'),tr('地面高程 (ft NAVD88)','Ground (ft NAVD88)'),r.bank_stations_ft||[]))};sel.onchange=draw;draw()
 }catch(x){loaded=false;p.textContent=x.message}};wrap.append(area);return wrap
}
