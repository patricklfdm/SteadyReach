"""Operator-visible step contracts. Defaults follow the current session's evidence."""
from ras_workflow.common import finite

# Each entry is one explicit transition. The server executes only the requested entry.
STEPS = [
 ('scope','01','Define the Q100 screening reach','确定 Q100 初筛范围'),
 ('sources','01','Collect and verify public originals','收集并核验公开原件'),
 ('fis','01','Read discharge and roughness tables','解析流量和糙率原表'),
 ('reach','01','Locate the two crossing limits','定位两桥与建模端点'),
 ('terrain','02','Crop and inspect the elevation grid','裁切并检查地形'),
 ('trace','02','Trace the river between the bridges','追踪两桥间河线'),
 ('sections','02','Sample cross sections from the DEM','从 DEM 采样断面'),
 ('spatial','02','Resolve intersecting cutlines','复核并修正相交断面'),
 ('banks','02','Review bank stations and reach lengths','复核岸站与流程长度'),
 ('parameters','03','Set the flow, roughness and boundaries','确定流量、糙率与边界'),
 ('gate','03','Confirm the baseline input inventory','确认基准输入清单'),
 ('baseline','03','Compute baseline Q100','基准 Q100 实算'),
 ('qa','03','Inspect warnings and wet ends','检查原生警告与湿端'),
 ('repair','04','Preview floodplain extensions','预览漫滩延伸方案'),
 ('revision','04','Compute the reviewed revision','修订版实算'),
 ('repair2','04','Review remaining wet ends','复核剩余湿端'),
 ('revision2','04','Compute the second revision','第二轮修订实算'),
 ('rank','04','Compare versions at common stations','同断面比较并推荐版本'),
 ('up_low','05','Upstream slope · lower bound','上游坡降下限试算'),
 ('up_high','05','Upstream slope · upper bound','上游坡降上限试算'),
 ('down_low','05','Downstream slope · lower bound','下游坡降下限试算'),
 ('down_high','05','Downstream slope · upper bound','下游坡降上限试算'),
 ('intervals','05','Choose intervals for spacing checks','选择加密核验区间'),
 ('level1','05','Compute spacing level 1','一级断面加密实算'),
 ('level2','05','Compute spacing level 2','二级断面加密实算'),
 ('decision','06','Explain the selection and its limits','解释推荐版本与使用边界'),
 ('reports','06','Generate bilingual technical reports','生成中英文技术报告'),
 ('map_plan','06','Set exhibit contours and review the footprint','确定等高距并核对出图范围'),
 ('native_terrain','06','Build the native RAS terrain','构建 RAS 原生地形'),
 ('gis_export','06','Render QGIS layers and both exhibits','生成 QGIS 图层与中英文展示图'),
 ('mapper','06','Associate terrain and open the Mapper project','关联地形并生成 Mapper 工程'),
 ('delivery','06','Assemble the minimal and complete packages','组装最小包与完整包'),
 ('maps','06','Inspect native Mapper and QGIS exhibits','检查 Mapper 工程与两版 QGIS 展示图'),
 ('verify','06','Verify files and handoff evidence','核验文件与交接依据')]
IDS=[s[0] for s in STEPS]
def defaults(step, outputs):
    rough=outputs.get('fis',{}); banks=outputs.get('banks',{})
    if step=='scope':return dict(latitude=37.266639,longitude=-107.006556)
    if step=='sources':return dict(source_mode='verified_local_originals')
    if step=='fis':return dict(flow_page=30,roughness_page=38,location_row='North Pagosa Springs Corporate Limits')
    if step=='reach':return dict(inset_m=40)
    if step=='terrain':return dict(radius_m=750)
    if step=='trace':return dict(anchors_lonlat=outputs['reach']['anchors_lonlat'])
    if step=='sections':return dict(maximum_width_ft=800)
    if step=='spatial':return dict(allow_rotation=True)
    if step=='banks':return dict(bank_overrides_ft={},expansion=.3,contraction=.1)
    if step=='parameters':return dict(flow_cfs=rough['flow_cfs'],channel_n=rough['channel_n'],overbank_n=rough['overbank_n'],
        upstream_slope=banks['suggested_slopes']['upstream'],downstream_slope=banks['suggested_slopes']['downstream'],
        bed='conditional_surface_dem',regime='mixed')
    if step in ('repair','repair2'):return dict(maximum_width_ft=1800 if step=='repair' else 2400,allow_rotation=True)
    if step in ('up_low','down_low'):return dict(multiplier=.75)
    if step in ('up_high','down_high'):return dict(multiplier=1.25)
    if step=='intervals':return dict(interval_count=6,threshold_ft=.10)
    if step=='map_plan':return dict(contour_interval_ft=2.0,map_margin_fraction=.04)
    return dict(confirm=True)

def validate(step,v,expected):
    if not isinstance(v,dict) or set(v)!=set(expected):raise ValueError('Input fields changed. Reload this step. / 请重新加载本步输入。')
    limits=dict(latitude=(37.260,37.273),longitude=(-107.014,-107.),flow_page=(1,250),roughness_page=(1,250),
        inset_m=(15,90),radius_m=(500,1000),maximum_width_ft=(160,3200),expansion=(0,1),contraction=(0,1),
        flow_cfs=(1,100000),channel_n=(.005,.3),overbank_n=(.005,.5),upstream_slope=(.00001,.1),
        downstream_slope=(.00001,.1),interval_count=(1,20),threshold_ft=(.001,1),
        contour_interval_ft=(.5,20),map_margin_fraction=(0,.5),multiplier=(.1,.99) if step.endswith('_low') else (1.01,3))
    for k,x in v.items():
        if k in limits and (not finite(x) or not limits[k][0]<=x<=limits[k][1]):raise ValueError(f'{k}: {limits[k]}')
        if k in ('flow_page','roughness_page','interval_count') and type(x)!=int:raise ValueError(k+' requires an integer')
    for k in ('bed','regime','source_mode'):
        if k in v and v[k]!=expected[k]:raise ValueError(k+' is fixed for this demonstration')
    if 'confirm' in v and v['confirm'] is not True:raise ValueError('Confirm this step to continue.')
    if 'allow_rotation' in v and type(v['allow_rotation'])!=bool:raise ValueError('Choose true or false')
    if 'location_row' in v and (not isinstance(v['location_row'],str) or len(v['location_row'])>140):raise ValueError('Invalid FIS location')
    if 'anchors_lonlat' in v:
        a=v['anchors_lonlat']
        if not isinstance(a,list) or not 2<=len(a)<=48 or any(not isinstance(p,list) or len(p)!=2 or not all(finite(x) for x in p) or not (-107.02<p[0]<-106.995 and 37.256<p[1]<37.277) for p in a):raise ValueError('Supply 2–48 WGS84 longitude/latitude pairs within Pagosa.')
    if 'bank_overrides_ft' in v and not isinstance(v['bank_overrides_ft'],dict):raise ValueError('Expected an RS to [left, right] object.')
