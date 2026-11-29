"""Side-specific coverage from a sealed, single-reach steady result."""
import base64
import csv
import io
from .common import ROOT, finite, intact, read
from .result_atlas import native_rows
from .revision_inputs import station_key


def sides(hyd):
    hdf,controller=hyd['raw_hdf'],hyd['raw_controller']
    if not intact([hdf,controller]) or read(ROOT/controller['path']).get('hdf_sha256')!=hdf['sha256']:
        raise ValueError('Restore the matching native geometry, stages and controller')
    import h5py
    from .qa import BASE
    with h5py.File(ROOT/hdf['path']) as file:
        names=[v.decode().strip() for v in file[BASE+'/Profile Names']]
    if names!=[p['profile_id'] for p in hyd['profiles']]:
        raise ValueError('Native profile order differs from the registered flow profiles')
    result={}
    for r in native_rows(hyd):
        rows=result.setdefault(r['profile'],[])
        for side,z in [('left',r['elevation_ft'][0]),('right',r['elevation_ft'][-1])]:
            stage=r['wse_ft']
            stage=stage if finite(stage) and abs(stage)<1e20 else None
            z=z if finite(z) and abs(z)<1e20 else None
            depth=stage-z if stage is not None and z is not None else None
            state='UNKNOWN'
            if depth is not None:
                state='WET' if depth>0 else 'DRY' if depth<0 else 'AT_EDGE'
            rows.append(dict(rs=station_key(r['rs']),side=side,stage_ft=stage,end_ft=z,depth_ft=depth,status=state))
    return result


def worksheet(run,profile,rows):
    output=io.StringIO(newline='')
    writer=csv.writer(output)
    writer.writerow(['run','profile','RS','bank','native_stage_ft','endpoint_ft','water_depth_ft','status'])
    def cell(v):
        return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
    for r in rows:
        writer.writerow([cell(run),cell(profile),cell(r['rs']),r['side'],r['stage_ft'],r['end_ft'],r['depth_ft'],r['status']])
    return base64.b64encode(output.getvalue().encode('utf-8-sig')).decode('ascii')


def summary_row(hyd,profile,rows):
    if not rows:
        en='Endpoint elevations or source identity unavailable. Restore the native evidence before extending sections.'
        zh='端点高程或原生文件身份无法核实。请先恢复结果再延伸断面。'
    else:
        en=[];zh=[]
        for side,word in [('left','左'),('right','右')]:
            checks=[r for r in rows if r['side']==side and r['status']!='DRY']
            text=', '.join('RS '+r['rs']+' ('+(f"{r['depth_ft']:.2f} ft" if r['depth_ft'] is not None else '?')+')' for r in checks)
            en.append(side+' '+(text or 'clear'));zh.append(word+'侧'+(text or '均高于水位'))
        open_sides=any(r['status']!='DRY' for r in rows)
        en='; '.join(en)+('. Survey the listed sides to the flood edge and check the adjacent flow path.' if open_sides else '. Both modeled endpoints are dry at every section.')
        zh='；'.join(zh)+('。沿所列岸侧核实水边及相邻过流路径。' if open_sides else '。各断面的两个计算端点均未过水。')
    return dict(quantity='bank_coverage',profile=profile,run=hyd.get('run_id'),sides=rows,
                worksheet=worksheet(hyd.get('run_id'),profile,rows) if rows else None,
                heading=dict(en='Survey coverage by bank',zh='逐岸测量覆盖'),en=profile+' · '+en,zh=profile+' · '+zh)
