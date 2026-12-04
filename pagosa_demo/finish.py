"""Traceable selection, bilingual explanation, engineering packages and independent checks."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from pypdf import PdfReader
from ras_workflow import automatic_decision,report,site_delivery,delivery_pair
from ras_workflow.common import ROOT, item, read, save
from .preparation import artifact,load,figure

BOUNDARIES=('up_low','up_high','down_low','down_high')

def decision(o,d):
    rank=load(o['rank']['ranking']);best=o[o['rank']['recommended']];threshold=o['intervals']['threshold_ft']
    priorities=[];extra=[]
    def finding(code,en,zh,details='',stations=()):
        extra.append(dict(code=code,en=en,zh=zh,details=details,stations=[str(x) for x in stations]))
    finding('SITE','Screening reach between the downstream face of US 160 and the upstream face of Hot Springs Boulevard. Bridge backwater and submerged bathymetry require field verification.',
            '范围从 US 160 桥下游侧至 Hot Springs Boulevard 桥上游侧。桥梁回水及水下床面需现场核实。')
    finding('FLOW','Selected discharge and FEMA FIS source row','采用流量与 FEMA 洪水保险研究报告原表行',
            f"{o['parameters']['flow_cfs']:g} cfs · {o['fis']['location_row']} · PDF p. {o['fis']['flow_page']}")
    for k in BOUNDARIES:
        r=o[k];delta=r['delta'];material=[s for s,z in delta['all_ft'].items() if abs(z)>threshold]
        priorities.append(dict(id=k,parameter_path=r['boundary'],priority='SENSITIVE_IN_TESTED_RANGE' if material else 'WITHIN_TESTED_RANGE',
                               max_abs_matched_xs_change_ft=delta['max_abs_ft']))
        finding('BOUNDARY','Boundary response at matching discharge','同流量边界响应',
                f"{k}: S {r['base_slope']:.6f} → {r['trial_slope']:.6f} | ΔWSE {delta['signed_ft']:+.3f} ft @ RS {delta['station']} | > {threshold:g} ft: {len(material)}/{r['sections']}",material)
    levels=[o[k]['delta']['max_abs_ft'] for k in ('level1','level2')]
    status='NOT_CONVERGED' if max(levels)>threshold else 'WITHIN_THRESHOLD'
    spacing=dict(status=status,end_coverage={'status':'PROVISIONAL_WET_SECTION_ENDS' if any(o[k]['metrics']['wet_ends'] for k in ('level1','level2')) else 'DRY'},
                 convergence=dict(rows=[dict(profile='Q100',last_two_max_xs_deltas_ft=levels)]))
    for k in ('level1','level2'):
        r=o[k];delta=r['delta']
        finding('INTERVAL','Nested spacing at the tested intervals only','仅对已试区间核验加密',
                f"{k}: {len(o['intervals']['selected'])}/{o['intervals']['total']} | {r['sections']} XS | ΔWSE {delta['signed_ft']:+.3f} ft | {threshold:g} ft | wet ends {r['metrics']['wet_ends']}",[delta['station']])
    finding('NEXT','For design decisions, obtain surveyed bed and banks at sensitive stations, high-water elevations with discharge and datum, and a downstream stage or rating. Rerun the affected tests.',
            '用于设计前，应补测敏感断面的水下河床与岸线、带流量和高程基准的洪痕及下游水位或关系曲线，再复算受影响工况。')
    cases={k:o[k]['hdf'] for k in ('baseline','revision','revision2',*BOUNDARIES,'level1','level2')}
    dec=automatic_decision.decide(o['baseline'],best,rank,None,dict(measurement_priorities=priorities),spacing,
                                  {'steps':list(cases)},artifact(d,'comparison_scope.json',dict(cases=cases,purpose='screening')))
    dec['findings'].extend(extra);dec.update(native_runs=cases,comparison_scope='Three geometry editions with the tested parameter set')
    from .brief import write
    briefs=write(d,o,dec)
    return dict(handoff_files=briefs,selected=dec['recommended'],grade=dec['grade'],reason=dec['reason'],findings=dec['findings'],spacing_status=status,
                selected_run_id=best['run_id'],decision=artifact(d,'decision.json',dec))

def finish(step,v,o,d):
    selected=o[o['rank']['recommended']];summary=ROOT/selected['summary']['path']
    if step=='decision':return decision(o,d)
    dec=o['decision']['decision']
    if step=='reports':
        report.generate(summary,d/'reports',automatic_decision=dec)
        mf=d/'reports/report_manifest.json';records=read(mf)['reports']
        return dict(manifest=item(mf),documents=[dict(language=r['language'],detail=r['detail'],pdf=r['pdf'],docx=r['docx']) for r in records])
    if step=='map_plan':
        g=load(selected['geometry'])
        from .sources import KIT
        from ras_workflow.map_raster import map_bounds
        from pyproj import CRS
        import rasterio
        native=site_delivery.spatial.extract(ROOT/selected['hdf']['path'],CRS.from_user_input(g['horizontal_crs']))
        bounds=map_bounds(native['bounds'],v['map_margin_fraction'])
        with rasterio.open(KIT/'aerial.tif') as src:
            b=src.bounds
            if not (b.left<=bounds[0] and b.bottom<=bounds[1] and b.right>=bounds[2] and b.top>=bounds[3]):raise ValueError('航片无法覆盖所选图幅。请减小留白比例或补充更大范围航片。 / Reduce the map margin or supply wider aerial imagery.')
        return dict(**v,extent=bounds,map=figure(d,g,bounds),sections=len(g['cross_sections']),crs=g['horizontal_crs'],native_hdf=selected['hdf'])
    if step in ('native_terrain','gis_export','mapper'):
        from .cartography import render
        return render(step,o,d,selected)
    if step=='delivery':
        cp=ROOT/selected['configuration']['path']
        settings=site_delivery.review_settings(cp,dict(contour_interval=o['map_plan']['contour_interval_ft']),'Pagosa demo operator / presentation controls')
        settings['map_margin_fraction']=o['map_plan']['map_margin_fraction']
        save(cp.parent/'delivery.settings.json',settings)
        dest=d/'packages'
        from .cartography import materialize
        def install(full,minimal,project,document,settings):
            if document['hydraulics']['raw_hdf']!=selected['hdf'] or settings['contour_interval']!=o['map_plan']['contour_interval_ft']:raise ValueError('Selected native inputs or map settings changed.')
            materialize(o['mapper']['assets'],full,selected,o['map_plan'],install=True)
            from ras_workflow.common import intact
            for name,ref in o['decision']['handoff_files'].items():
                if name not in ('Pagosa_review_EN.html','Pagosa_review_CN.html') or not intact([ref]):raise ValueError('Handoff brief changed.')
                for destination in (full,minimal):site_delivery.copy_file(ROOT/ref['path'],destination/name)
        pack=site_delivery.generate(summary,dest,automatic_decision=dec,selected_reports=o['reports']['manifest'],install_prepared_maps=install)
        if not pack.get('mapped') or pack.get('status')!='READY_FOR_REVIEW':raise ValueError(str(pack.get('issues') or pack))
        return dict(minimal=pack['minimal'],complete=pack['complete'],run_id=pack['run_id'],delivery=item(dest/'delivery.json'),contour_interval_ft=settings['contour_interval'])
    full=ROOT/o['delivery']['complete']['path'];mini=ROOT/o['delivery']['minimal']['path']
    if step=='maps':
        layout={}
        for k in ('EN','CN'):
            path=full/'Graph'/f'Exhibit_{k}.pdf'
            if not len(PdfReader(path).pages):raise ValueError('Empty exhibit '+k)
            layout[k]=dict(pdf=item(path),preview=item(path.with_suffix('.png')),template=item(full/'Layouts'/f'Exhibit_{k}.qpt'))
        mapper=next((mini/'HEC_RAS').glob('*.rasmap'));ET.parse(mapper)
        with ZipFile(full/'GIS_Project.qgz') as z:
            prj=next(n for n in z.namelist() if n.endswith('.qgs'));root=ET.fromstring(z.read(prj))
            layers=[n.text for n in root.findall('.//projectlayers/maplayer/layername')]
        return dict(layouts=layout,mapper=item(mapper),qgis=item(full/'GIS_Project.qgz'),layers=layers)
    if step=='verify':
        pair=delivery_pair.check(full,mini)
        if not pair['mapped'] or pair['run_id']!=selected['run_id'] or pair['native_hdf_sha256']!=selected['hdf']['sha256']:raise ValueError('Package does not match selected native edition.')
        docs=[]
        for entry in o['reports']['documents']:
            if entry['detail']!='full':continue
            path=full/'Reports'/Path(entry['pdf']['path']).name
            txt=' '.join(page.extract_text() or '' for page in PdfReader(path).pages)
            checks={key:key in txt for key in (o['decision']['selected'],'up_low','down_high','level1','level2',o['fis']['location_row'])}
            if not all(checks.values()):raise ValueError('Missing report decision evidence: '+str(checks))
            flat=''.join(txt.split());contradictions=('Sitesensitivityhasyettobequantified','本版尚无可量化','Noverifiedsensitivityorrefinementcomparisonisattached','本报告未附可核验的敏感性或加密对比')
            if any(s in flat for s in contradictions):raise ValueError('Report contradicts the completed edition trials.')
            docs.append(dict(language=entry['language'],pdf=item(path),checks=checks))
        if len(docs)!=2:raise ValueError('Both detailed reports are required')
        briefs={n:item(mini/n) for n in o['decision']['handoff_files']}
        if any(item(full/n)['sha256']!=r['sha256'] or o['decision']['handoff_files'][n]['sha256']!=r['sha256'] for n,r in briefs.items()):raise ValueError('Handoff brief identity mismatch.')
        return dict(handoff_files=briefs,status='VERIFIED_FOR_CONDITIONAL_HANDOFF',selected=o['decision']['selected'],grade=o['decision']['grade'],run_id=selected['run_id'],
                    minimal=str(mini),complete=str(full),verified_pair=pair,report_checks=docs,field_validation='PENDING',scope='Matching artifacts and tested alternatives; independent field confirmation remains open.')
    raise KeyError(step)
