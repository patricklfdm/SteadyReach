"""Independently resumable native terrain, QGIS export and Mapper association."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from pyproj import CRS
from ras_workflow import native,site_delivery as delivery,qgis_runtime
from ras_workflow.common import ROOT,item,read,save,intact,sha
from .preparation import load,artifact
from .sources import KIT

def manifest(root,d,best,plan):
    members={p.relative_to(root).as_posix():item(p) for p in sorted(root.rglob('*')) if p.is_file()}
    return artifact(d,'assets.json',dict(hdf=best['hdf'],extent=plan['extent'],interval=plan['contour_interval_ft'],members=members))

def materialize(ref,destination,best,plan,*,install=False):
    assets=load(ref)
    if (assets['hdf']!=best['hdf'] or assets['extent']!=plan['extent'] or assets['interval']!=plan['contour_interval_ft']):
        raise ValueError('Prepared cartography belongs to another case or display settings.')
    for name,entry in assets['members'].items():
        target=(destination/name).resolve()
        if not target.is_relative_to(destination.resolve()) or not intact([entry]):raise ValueError('Changed map asset: '+name)
        if install and target.exists() and name!='HEC_RAS/Model.g01.hdf':
            if sha(target)!=entry['sha256']:raise ValueError('Map and native package disagree: '+name)
            continue
        delivery.copy_file(ROOT/entry['path'],target)

def render(step,o,d,best):
    plan=o['map_plan'];g=load(best['geometry']);crs=CRS.from_user_input(g['horizontal_crs'])
    bounds=plan['extent'];interval=plan['contour_interval_ft']
    work=d/'map';work.mkdir();engine=native.discover()
    if engine['status']!='READY':raise ValueError('HEC-RAS is unavailable.')
    engine['native_length_unit']='international ft'
    if step=='native_terrain':
        for sub in ['GIS','Evidence']:(work/sub).mkdir()
        t=o['terrain']
        terrain,dem,projection,receipt=delivery.prepare_terrain(ROOT/t['dem']['path'],crs,bounds,t['vertical_unit'],t['datum'],engine,work)
        save(work/'Evidence/terrain.json',receipt)
        return dict(terrain=item(terrain),dem=item(dem),projection=item(projection),datum=t['datum'],vertical_unit='international ft',assets=manifest(work,d,best,plan))
    prior=o['native_terrain' if step=='gis_export' else 'gis_export']
    materialize(prior['assets'],work,best,plan)
    image=work/'GIS/Aerial.tif';terrain=work/'HEC_RAS/Terrain/Terrain.hdf';projection=work/'CRS/Projection.prj'
    if step=='gis_export':
        source=KIT/'aerial.tif';delivery.copy_file(source,image)
        label=read(KIT/'sources.json')['files']['aerial.tif']['origin']
        data=delivery.spatial.extract(ROOT/best['hdf']['path'],crs)
        save(work/'Evidence/imagery.json',dict(source=item(source),attribution=label,acquisition=read(KIT/'aerial_source.json')))
        save(work/'Evidence/native_spatial.json',data)
        cfg=load(best['configuration'])
        req=dict(output=str(work),title=cfg['title'],crs=crs.to_wkt(),crs_label=':'.join(crs.to_authority()) if crs.to_authority() else crs.name,
                 dem=str(work/'GIS/Terrain_source.tif'),imagery=str(image),spatial=data,bounds=bounds,contour_interval=interval,
                 horizontal_unit_label='m',vertical_unit_label='ft',vertical_datum=o['terrain']['datum'],terrain_label='USGS 3DEP, NAVD88',
                 imagery_label=label,flow_label=f"Q100: {best['flow_cfs']:g} cfs",run_id=best['run_id'],
                 date=datetime.now(ZoneInfo('America/Los_Angeles')).strftime('%d %b %Y').upper())
        save(d/'qgis_request.json',req);qgis_runtime.run(d/'qgis_request.json',d)
        layouts={k:dict(pdf=item(work/'Graph'/f'Exhibit_{k}.pdf'),preview=item(work/'Graph'/f'Exhibit_{k}.png')) for k in ('EN','CN')}
        return dict(qgis=item(work/'GIS_Project.qgz'),layouts=layouts,export=item(work/'Evidence/qgis_export.json'),assets=manifest(work,d,best,plan))
    native_dir=(ROOT/best['hdf']['path']).parent;project=work/'HEC_RAS/Model.prj'
    for ext in ['.prj','.g01','.f01','.p01','.g01.hdf','.p01.hdf','.O01']:
        delivery.copy_file(native_dir/('Model'+ext),project.with_suffix(ext))
    delivery.associate(project,terrain,engine,work/'Evidence/terrain_association.log')
    delivery.spatial.mapper(project,terrain,projection,bounds,interval,image,work/'GIS/Contours.shp')
    resolved=delivery.spatial.check_references(work)
    return dict(mapper=item(project.with_suffix('.rasmap')),resolved=resolved,run_id=best['run_id'],assets=manifest(work,d,best,plan))
