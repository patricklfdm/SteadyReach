"""Site evidence, terrain sampling and explicit section review."""
import math
from pathlib import Path
import numpy as np
import rasterio
from pyproj import Transformer
from pypdf import PdfReader
from rasterio.mask import mask
from rasterio.warp import transform_bounds
from ras_workflow.common import ROOT, item, read, save, intact, finite
from ras_workflow import banks, public_reach, river_layout, source_tables
from ras_workflow.geometry_qa import spatial_issues
from ras_workflow.section_direction import crossing_issues
from ras_workflow.section_joint import repair
from ras_workflow.terrain import bbox_for
from ras_workflow.terrain_auto import Sampler, adaptive_sections
from .sources import KIT,FIS,build

def artifact(folder,name,data):
    path=folder/name
    save(path,data)
    return item(path)

def load(ref):
    if not intact([ref]):raise ValueError('Input artifact changed. Repeat the step that produced '+ref['path'])
    return read(ROOT/ref['path'])

def sample(outputs):
    t=outputs['terrain']
    if not intact([t['dem'],t['provenance']]):raise ValueError('The terrain input changed. Reopen the terrain step.')
    return Sampler(dict(raster=t['dem']),'m','NAVD88')

def figure(folder,g,bounds=None):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from rasterio.plot import show
    f,ax=plt.subplots(figsize=(8,5))
    with rasterio.open(KIT/'aerial.tif') as src:
        if src.crs==rasterio.crs.CRS.from_user_input(g['horizontal_crs']):
            show(src,ax=ax)
    line=np.array(g['flowlines'][0]['xy'])
    ax.plot(*line.T,color='#12dcd1',lw=2)
    for r in g.get('cross_sections',[]):
        p=np.array(r['cutline_xy']);ax.plot(*p.T,color='#ffb63b',lw=.9)
    ax.set_aspect('equal');ax.set(xlabel='Easting (m)',ylabel='Northing (m)')
    if bounds is not None:
        ax.set_xlim(bounds[0],bounds[2]);ax.set_ylim(bounds[1],bounds[3])
    ax.ticklabel_format(style='plain',useOffset=False)
    f.tight_layout();p=folder/'plan.png';f.savefig(p,dpi=120);plt.close(f)
    return item(p)

def current_bank(r):
    ids=r.get('bank_candidates',{}).get('selected_indices')
    return [r['station_ft'][j] for j in ids] if ids else None

def stage(step,v,o,d):
    if step=='scope':
        return dict(**v,river='San Juan River',upstream='US 160 / First Street',downstream='Hot Springs Boulevard',
            purpose='Q100 conditional screening; bridge structures excluded; no design acceptance.')
    if step=='sources':
        records=build()['files']
        return dict(mode='Frozen public observations and map inputs',files=records,manifest=item(KIT/'sources.json'))
    if step=='fis':
        pdf=PdfReader(KIT/FIS); tables=[]
        for page in dict.fromkeys([v['flow_page'],v['roughness_page']]):
            tables.extend(source_tables.parse(pdf.pages[page-1].extract_text(extraction_mode='layout'),page))
        rows=[r for r in source_tables.candidates(tables) if r['hydrologic_context']['stream']=='San Juan River']
        result={}
        for field in ('flow_cfs','channel_n','overbank_n'):
            eligible=[r for r in rows if r['field'].endswith('.'+field) and (field!='flow_cfs' or r['hydrologic_context']['location']==v['location_row'])]
            if len(eligible)!=1:raise ValueError('Select a unique San Juan River FIS location and PDF pages: '+str([r['hydrologic_context'].get('location') for r in rows if r['field'].endswith('flow_cfs')]))
            result[field]=eligible[0]['value']
        return dict(**result,location_row=v['location_row'],flow_page=v['flow_page'],roughness_page=v['roughness_page'],rows=rows,pdf=item(KIT/FIS))
    if step=='reach':
        geometry=read(KIT/'flowlines.json')['features'];roads=[]
        for layer in (2,6,8):roads+=read(KIT/f'roads_{layer}.json')['features']
        scope=o['scope']
        rec=public_reach.propose(scope['latitude'],scope['longitude'],geometry,roads,inset_m=v['inset_m'])
        candidates=rec.get('options') or [rec]
        found=[r for r in candidates if '160' in str(r.get('upstream_crossing')) and 'Hot Springs' in str(r.get('downstream_crossing'))]
        if len(found)!=1:raise ValueError('The source maps do not uniquely identify the intended two bridges at this pin.')
        r=found[0]
        return dict(upstream=r['upstream_crossing'],downstream=r['downstream_crossing'],anchors_lonlat=r['anchor_lonlat'],inset_m=r['inset_m'],length_m=r['length_m'],record=artifact(d,'reach.json',r))
    if step=='terrain':
        site=o['scope'];bbox=bbox_for(site['latitude'],site['longitude'],v['radius_m'])
        with rasterio.open(KIT/'elevation.tif') as src:
            l,b,r,t=transform_bounds(4326,src.crs,*bbox)
            if not (src.bounds.left<=l<r<=src.bounds.right and src.bounds.bottom<=b<t<=src.bounds.top):raise ValueError('AOI exceeds frozen source coverage; reduce the radius.')
            poly=dict(type='Polygon',coordinates=[[(l,b),(r,b),(r,t),(l,t),(l,b)]])
            data,tf=mask(src,[poly],crop=True);profile=src.profile.copy()
            profile.update(width=data.shape[2],height=data.shape[1],transform=tf)
            target=d/'terrain.tif'
            with rasterio.open(target,'w',**profile) as dst:dst.write(data)
            crs=src.crs.to_string()
        provenance=artifact(d,'terrain.json',dict(source=read(KIT/'sources.json')['files']['elevation.tif'],bbox_lonlat=bbox,vertical_unit='m',datum='NAVD88',crs=crs))
        return dict(dem=item(target),provenance=provenance,bounds_lonlat=bbox,crs=crs,vertical_unit='m',datum='NAVD88',cells=[data.shape[2],data.shape[1]])
    if step=='trace':
        s=sample(o);a=np.array(v['anchors_lonlat'])
        ends=np.array(o['reach']['anchors_lonlat'])[[0,-1]]
        if not np.allclose(a[[0,-1]],ends,rtol=0,atol=.00002):raise ValueError('Keep the verified bridge endpoints and their upstream/downstream order. Edit interior bends or revisit crossing limits.')
        xy=np.array(Transformer.from_crs(4326,s.crs,always_xy=True).transform(*a.T)).T
        line,_,ev=river_layout.trace(xy,s)
        if (ev.get('endpoint_search') or {}).get('needs_bend_anchor'):raise ValueError('Ambiguous centerline; add interior bend anchors.')
        chain=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))*s.factor]
        at=np.r_[np.arange(0,chain[-1],max(15,s.cell_ft*3)),chain[-1]]
        points=np.column_stack([np.interp(at,chain,line[:,k]) for k in (0,1)]).tolist()
        g=dict(schema_version='1.0',model_type='river',hydraulic_unit='international_ft',horizontal_crs=s.crs.to_string(),vertical_datum='NAVD88',
            river='San Juan',reach='Pagosa',flowlines=[dict(id='river',xy=points)],structure={},cross_sections=[],terrain_review_required=True)
        return dict(length_ft=float(chain[-1]),vertices=len(points),geometry=artifact(d,'river.json',g),map=figure(d,g))
    if step=='sections':
        s=sample(o);g=load(o['trace']['geometry']);rows,spacing=adaptive_sections(s,g['flowlines'][0]['xy'],'river',v['maximum_width_ft'])
        for i,r in enumerate(rows):r['rs']=float((len(rows)-i)*100)
        g['cross_sections']=rows
        return dict(count=len(rows),width_limit=v['maximum_width_ft'],spacing_ft=spacing,intersections=spatial_issues(rows),geometry=artifact(d,'sections.json',g),map=figure(d,g))
    if step in ('spatial','repair','repair2'):
        initial=step=='spatial'
        parent={'spatial':'sections','repair':'baseline','repair2':'revision'}[step]
        g=load(o[parent]['geometry']);s=sample(o)
        water={} if initial else {float(k):value for k,value in o[parent]['stages_ft'].items()}
        result=repair(g,s,water,v.get('maximum_width_ft',o['sections']['width_limit'] if 'width_limit' in o['sections'] else 800),
                      allow_rotation=v['allow_rotation'])
        g=result['geometry']
        banks.annotate(g)
        for r in g['cross_sections']:
            if not r.get('bank_stations_ft'):r['bank_stations_ft']=current_bank(r)
        issues=spatial_issues(g['cross_sections'])+crossing_issues(g)
        if issues:raise ValueError('Geometry conflicts remain; adjust the section width or centerline and retry: '+str(issues[:2]))
        return dict(changes=result['changes'],unresolved=result['unresolved'],count=len(g['cross_sections']),geometry=artifact(d,'geometry.json',g),map=figure(d,g))
    if step=='banks':
        from .hydraulics import slopes
        g=load(o['spatial']['geometry']);s=sample(o);rows=g['cross_sections'];table=[]
        lookup={str(int(r['rs'])):r for r in rows}
        if set(v['bank_overrides_ft'])-set(lookup):raise ValueError('Bank override RS is absent.')
        for i,r in enumerate(rows):
            key=str(int(r['rs']));pair=v['bank_overrides_ft'].get(key,r.get('bank_stations_ft'))
            if not isinstance(pair,list) or len(pair)!=2 or not all(finite(x) for x in pair) or not r['station_ft'][0]<pair[0]<pair[1]<r['station_ft'][-1]:raise ValueError('Supply two interior bank stations for RS '+key)
            pair=[min(r['station_ft'],key=lambda x:abs(x-b)) for b in pair]
            if not r['station_ft'][0]<pair[0]<pair[1]<r['station_ft'][-1]:raise ValueError('Bank positions snap to the same or exterior sample at RS '+key)
            length=0 if i==len(rows)-1 else round(math.dist(r['center_xy'],rows[i+1]['center_xy'])*s.factor,3)
            r.update(bank_stations_ft=pair,reach_lengths_ft=[length]*3,expansion_contraction=[v['expansion'],v['contraction']])
            table.append(dict(rs=r['rs'],left_ft=round(pair[0],2),right_ft=round(pair[1],2),length_ft=length,confidence=r['bank_candidates'].get('confidence')))
        return dict(count=len(rows),banks=table,suggested_slopes=slopes(rows,s.factor),geometry=artifact(d,'reviewed_banks.json',g))
    raise KeyError(step)
