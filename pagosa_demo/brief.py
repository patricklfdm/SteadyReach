"""Self-contained, bilingual executive handoff from the actual native comparisons."""
from html import escape
from ras_workflow.common import item

def write(d,o,dec):
    best=o[dec['recommended']];interval=o['intervals'];docs={}
    for en in (True,False):
        tr=lambda a,b:a if en else b
        def h(x):return escape(str(x))
        def table(cols,rows):
            return '<table><thead><tr>'+''.join('<th>'+h(x)+'</th>' for x in cols)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+h(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table>'
        def heading(a,b):return '<h2>'+h(tr(a,b))+'</h2>'
        def paragraph(s):return '<p>'+h(s)+'</p>'
        title=tr('Pagosa Springs · Q100 handoff','Pagosa Springs · Q100 交接说明')
        parts=['<!doctype html><html lang="'+tr('en','zh-CN')+'"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title>',
               '<style>body{font:16px/1.6 system-ui,sans-serif;color:#153730;background:#f3f6f2;margin:0}main{background:white;max-width:1000px;margin:auto;padding:4vw}h1{font-size:2.2rem}h2{margin-top:1.7em;font-size:1.32rem;border-bottom:2px solid #bcd6c8}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:.45em;border-bottom:1px solid #dae3dd}th{color:#356155}small{overflow-wrap:anywhere}a{color:#006452}@media print{main{padding:0}h2{break-after:avoid}tr{break-inside:avoid}}</style><main>',
               '<h1>'+title+'</h1>',paragraph(tr('San Juan River from US 160 / First Street to Hot Springs Boulevard. Both bridges are outside the hydraulic geometry.',
                                                 'San Juan River 河段从 US 160／First Street 至 Hot Springs Boulevard，两座桥位于水力几何范围之外。')),
               '<strong>'+h(dec['recommended'])+' · '+h(dec['label']['en' if en else 'zh'])+'</strong>',paragraph(dec['reason']['en' if en else 'zh']),
               paragraph(tr('Use the recommended edition to demonstrate the model, discuss reach-scale behavior, and target surveys. Design elevations, flood zoning and floodplain flow shares require independent field checks.',
                            '推荐版可用于模型展示、河段趋势讨论和安排补测。设计水位、洪泛区划和漫滩分流比例仍需独立实测验证。')),
               heading('What governs the result','结果取决于哪些输入')]
        p=o['parameters'];fis=o['fis']
        parts.append(table([tr('Input','输入'),tr('Adopted value','采用值'),tr('Basis','依据')],[
            ['Q100',f"{p['flow_cfs']:g} cfs",f"FEMA FIS 08007CV000B · PDF p. {fis['flow_page']} · {fis['location_row']}"],
            ["Manning n",f"{p['channel_n']:g} / {p['overbank_n']:g}",tr('Channel / overbank, chosen from FIS ranges','主槽／两侧漫滩，取自 FIS 范围')+f" · PDF p. {fis['roughness_page']}"],
            [tr('Normal-depth slopes','正常水深坡降'),f"{p['upstream_slope']:.6f} / {p['downstream_slope']:.6f}",tr('Upstream / downstream, terrain proxies','上游／下游，地形代理值')],
            [tr('Submerged bed','水下河床'),'NAVD88',tr('USGS surface DEM, no underwater survey in this demonstration','USGS 地表 DEM，本次缺水下断面实测')]]))
        parts.extend([heading('Why this edition was selected','为什么选这版'),table(['Edition',tr('Warnings','警告'),tr('Wet ends','湿端'),tr('Critical messages','临界控制提示'),'Max ΔWSE vs baseline (ft)'],[
            [r['id'],r['metrics']['warnings'],r['metrics']['wet_ends'],r['metrics']['critical'],f"{r['stage_difference']['delta_ft']:+.3f} @ RS {r['stage_difference']['rs']}"] for r in dec['ranking']]),
            paragraph(tr('The ranking compares three geometries at the same flow and original stations. An independent observation is needed to establish the most accurate elevation.',
                         '本次排序比较同流量、同原始断面的三种几何。判断哪版最接近真实水位，还需独立观测。')),
            paragraph(tr('Selected upstream / downstream water-surface elevations','推荐版上／下游水位')+f" {best['upstream_wse_ft']:.3f} / {best['downstream_wse_ft']:.3f} ft NAVD88 · Q100 {best['flow_cfs']:g} cfs"),
            heading('How much can the answer move?','水位对哪些变化敏感？')])
        rows=[]
        for k in ('up_low','up_high','down_low','down_high'):
            r=o[k];x=r['delta'];rows.append([k,f"{r['trial_slope']:.7f}",f"{x['max_abs_ft']:.3f}",x['station'] if x['max_abs_ft'] else '—'])
        parts.append(table([tr('Single factor','单因素工况'),'S (ft/ft)','Max |ΔWSE| (ft)','RS'],rows))
        parts.append(paragraph(tr('Values refer to the tested normal-depth slopes at common sections. A different observed tailwater or bridge backwater can produce a different response.',
                                  '这些数值只覆盖所试正常水深坡降与共同断面。实测尾水条件或桥梁回水可能产生不同响应。')))
        parts.append(table([tr('Spacing check','加密检查'),'XS','Max |ΔWSE| (ft)','RS',tr('Wet ends','湿端')],[
            [k,o[k]['sections'],f"{o[k]['delta']['max_abs_ft']:.3f}",o[k]['delta']['station'],o[k]['metrics']['wet_ends']] for k in ('level1','level2')]))
        parts.append(paragraph(tr('Tested intervals / available: ','已测区间／可用区间 ')+f"{len(interval['selected'])}/{interval['total']} · {interval['threshold_ft']:g} ft · {o['level1']['sections']} → {o['level2']['sections']} XS"))
        parts.append(heading('Where to investigate next','下一步该在哪里补测'))
        for finding in dec['findings']:
            if finding['code'] not in ('CONTROL','SPLIT','ENDS','COVERAGE','SHIFT','NEXT'):continue
            parts.append(paragraph(finding['en' if en else 'zh']+' '+(', '.join('RS '+x for x in finding['stations']))))
        parts.extend([heading('Open the package','如何打开交付包'),paragraph(tr('In either folder, open HEC_RAS/Model.prj with HEC-RAS, then open RAS Mapper. Graph/Exhibit_EN.pdf is the map for presentation. Complete also includes GIS_Project.qgz and Reports/Report_EN.pdf and Report_CN.pdf.',
                              '任一包都可用 HEC-RAS 打开 HEC_RAS/Model.prj 并进入 RAS Mapper。Graph/Exhibit_EN.pdf 可用于展示。完整包另含 GIS_Project.qgz 和 Reports 下的中英文报告。')),
            '<small>'+h(best['run_id'])+' · HDF SHA-256 '+h(best['hdf']['sha256'])+'</small></main></html>'])
        name='Pagosa_review_'+('EN' if en else 'CN')+'.html';path=d/name;path.write_text('\n'.join(parts),encoding='utf-8');docs[name]=item(path)
    return docs
