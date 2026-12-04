"""Prepare a portable, original-data-only source kit for the Pagosa demonstration."""
import hashlib
import os
import shutil
import zipfile
from pathlib import Path
import rasterio
from rasterio.windows import Window, from_bounds
from rasterio.warp import transform_bounds
from ras_workflow.common import ROOT, read, save, sha

KIT = ROOT/'data/pagosa_demo_sources'
SOURCE_HASH = '6d3b1ef15cf6c7954271ec12449dcae6a983ca474a5abe972d4611a2f1a0e532'
SITE = 'working/site_20261201t190258_6a2e2f5f70/'
BBOX = (-107.019,37.256,-106.995,37.277)
FIS = '08007CV000B.pdf'

def verify():
    manifest = read(KIT/'sources.json')
    expected=read(Path(__file__).with_name('source_inventory.json'))
    if manifest!=expected:raise ValueError('Public source inventory differs from the packaged Pagosa source edition.')
    for name, record in manifest['files'].items():
        if Path(name).name != name or sha(KIT/name) != record['sha256']:
            raise ValueError('Source kit checksum mismatch: '+name)
    return manifest

def build():
    if (KIT/'sources.json').exists():
        return verify()
    archive_file=KIT.parent/'Pagosa_public_inputs.zip'
    if archive_file.is_file():
        inventory=read(Path(__file__).with_name('source_inventory.json'))
        KIT.mkdir(parents=True,exist_ok=True)
        from ras_workflow.common import lock
        with lock(KIT.parent/'pagosa_source_restore.lock'):
            if not (KIT/'sources.json').exists():restore_members(archive_file,inventory)
        return verify()
    import json
    from tempfile import TemporaryDirectory
    archive = Path(os.environ.get('STEADYREACH_ARCHIVE','D:/SteadyReach_Archive'))
    cold = Path(os.environ.get('STEADYREACH_REPRODUCTION','D:/projects/HecRas/storage_review_20261130/reproduction'))
    if not (archive/'Originals_20261203/Inputs_and_review.zip').is_file() or not (cold/'inputs.zip').is_file():
        raise FileNotFoundError('请把现场资料包 Pagosa_public_inputs.zip 放在 SteadyReach/data 下，再重试本步。 / Place Pagosa_public_inputs.zip in SteadyReach/data and retry.')
    KIT.mkdir(parents=True,exist_ok=True)
    files = {}
    def register(n, origin):
        files[n] = dict(origin=origin,sha256=sha(KIT/n),bytes=(KIT/n).stat().st_size)
    with zipfile.ZipFile(archive/'Originals_20261203/Inputs_and_review.zip') as source:
        index=json.loads(source.read('paths.json'))
        names=[*index['originals'],*index['identical_files']]
        def original(suffix):
            match=[n for n in names if n.startswith(SITE) and n.endswith(suffix)]
            if not match:raise ValueError('Missing frozen original '+suffix)
            n=index['identical_files'].get(match[0],match[0])
            raw=source.read(n)
            if hashlib.sha256(raw).hexdigest()!=index['originals'][n]: raise ValueError(n)
            return raw
        reach_info=json.loads(original('/public_reach/candidate.json'))
        urls={Path(v['path']).name:v.get('url') for v in reach_info['sources']}
        for name in ('flowlines.json','roads_2.json','roads_6.json','roads_8.json'):
            (KIT/name).write_bytes(original('/public_reach/'+name))
            register(name,urls[name])
        (KIT/FIS).write_bytes(original('/'+FIS))
        register(FIS,'https://msc.fema.gov/portal/downloadProduct?productID=08007CV000B')
        catalog=json.loads(original('/catalog/products_0.json'))
        (KIT/'catalog.json').write_bytes(original('/catalog/products_0.json'))
        register('catalog.json','https://tnmaccess.nationalmap.gov/api/v1/products')
        tile=next(x for x in catalog['items'] if x['sourceId']=='60c8364dd34e86b9389c8054')
    with TemporaryDirectory(dir=KIT) as tmp, zipfile.ZipFile(cold/'inputs.zip') as store:
        raw=Path(tmp)/'tile.tif'
        with store.open(SOURCE_HASH) as fp, raw.open('wb') as out:shutil.copyfileobj(fp,out)
        if sha(raw)!=SOURCE_HASH:raise ValueError('Original USGS DEM hash mismatch')
        with rasterio.open(raw) as ds:
            bounds=transform_bounds('EPSG:4326',ds.crs,*BBOX)
            win=from_bounds(*bounds,transform=ds.transform).round_offsets().round_lengths().intersection(Window(0,0,ds.width,ds.height))
            profile=ds.profile.copy()
            profile.update(width=int(win.width),height=int(win.height),transform=ds.window_transform(win),compress='deflate')
            with rasterio.open(KIT/'elevation.tif','w',**profile) as out:out.write(ds.read(window=win))
    register('elevation.tif',tile['downloadURL'])
    files['elevation.tif'].update(parent_sha256=SOURCE_HASH,product=tile['title'],processing='Native grid window, no resampling',unit='m',datum='NAVD88')
    # Reuse only the archived aerial acquisition and its provenance. Never read a plan, geometry or hydraulic result.
    editions=read(archive/'Deliveries_20261203/index.json')['editions']
    choices=sorted((r for r in editions if r['package'].startswith('Pagosa/')),key=lambda r:r['package'],reverse=True)
    with zipfile.ZipFile(archive/'Deliveries_20261203'/choices[0]['package']) as z:
        aerial=z.read('Complete/GIS/Aerial.tif')
        evidence=json.loads(z.read('Complete/Evidence/imagery.json'))
        if hashlib.sha256(aerial).hexdigest()!=evidence['raster']['sha256']:raise ValueError('Imagery receipt mismatch')
        (KIT/'aerial.tif').write_bytes(aerial)
        save(KIT/'aerial_source.json',evidence)
        register('aerial.tif',evidence.get('source','USGS NAIP'))
        register('aerial_source.json','Archived imagery acquisition receipt')
    save(KIT/'sources.json',dict(schema=1,files=files,bounds_lonlat=BBOX))
    return verify()

def restore_members(archive_file,inventory):
    from tempfile import TemporaryDirectory
    expected=inventory['files']
    with TemporaryDirectory(dir=KIT.parent) as tmp, zipfile.ZipFile(archive_file) as z:
        if sorted(z.namelist())!=sorted([*expected,'sources.json']):raise ValueError('Unexpected public-input archive members.')
        import json
        if json.loads(z.read('sources.json'))!=inventory:raise ValueError('Unknown public-input edition.')
        for n,entry in expected.items():
            if z.getinfo(n).file_size!=entry['bytes']:raise ValueError('Unexpected source size: '+n)
            p=Path(tmp)/n
            with z.open(n) as src,p.open('wb') as dst:shutil.copyfileobj(src,dst)
            if sha(p)!=entry['sha256']:raise ValueError('Source hash mismatch: '+n)
        for n in expected:os.replace(Path(tmp)/n,KIT/n)
        save(KIT/'sources.json',inventory)
