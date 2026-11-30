"""Read event water edges on the survey's left-to-right station axis."""
import base64
import csv
from datetime import date, time
import hashlib
import io
import math
import re
from . import common as c
from .bank_coverage import sides
from .revision_inputs import bound_inputs, indexed, station_key

COLUMNS=('profile','event','date','rs','side','edge','axis_unit','left_end','survey_time','flow_time',
         'clock_basis','source','crs','left_x','left_y','right_x','right_y','accuracy_m',
         'role','measurement_method','total_method','edge_uncertainty','flow','flow_unit')
ACTIONS={
    'LOCATE':('Obtain survey control for both ends','补两端平面定位依据'),
    'TIME':('Recover the event hydrograph and survey time','查事件过程线及测量时刻'),
    'PAIR':('Check the registered event, observation method and uncertainty','核对登记事件、观测方法及精度'),
    'SURVEY':('Obtain outer ground and adjoining flow paths','补外侧地形和相邻过流路径'),
    'REVIEW':('Review this section and its neighbors','复核本断面及相邻断面'),
}
NUMBER=r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)'
UNITS={'m':1/.3048,'ft':1.,'us_survey_ft':(1200/3937)/.3048}


def map_control(row,geometry,xs):
    if not all(row.get(k) for k in ('crs','left_x','left_y','right_x','right_y','accuracy_m')) or not xs:
        return False
    from pyproj import CRS,Transformer
    from pyproj.exceptions import ProjError
    try:
        target=CRS.from_user_input(geometry['horizontal_crs'])
        if not target.is_projected:return False
        transform=Transformer.from_crs(row['crs'],target,always_xy=True)
        precision=float(row['accuracy_m'])
        line=xs['cutline_xy']
        return 0<precision<=5 and all(
            math.dist(transform.transform(float(row[side+'_x']),float(row[side+'_y']),errcheck=True),end)
            *target.axis_info[0].unit_conversion_factor+precision<=5
            for side,end in [('left',line[0]),('right',line[-1])])
    except (KeyError,IndexError,ValueError,TypeError,ProjError):
        return False


def inspect(text,native,geometry,protocol=(),flows=None):
    if not isinstance(text,str) or len(text.encode('utf8'))>2_000_000:raise ValueError('Use a UTF-8 bank survey CSV up to 2 MB')
    reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    if set(reader.fieldnames or [])!=set(COLUMNS) or len(reader.fieldnames)!=len(COLUMNS):
        raise ValueError('Use the bank survey template / 请使用逐岸调查模板')
    sections=indexed(geometry.get('cross_sections',[]))
    by_bank={(profile,r['rs'],r['side']):r for profile,rows in native.items() for r in rows}
    result=[];seen=set()
    for i,raw in enumerate(reader,2):
        if i>2001 or None in raw or None in raw.values():raise ValueError('Invalid bank survey CSV row '+str(i))
        r={k:v.strip() for k,v in raw.items()}
        rs=station_key(r['rs']);side=r['side'];key=(r['profile'],rs,side)
        edge=by_bank.get(key);xs=sections.get(rs)
        if not edge or not xs or not r['event'] or not r['source'] or not r['clock_basis']:
            raise ValueError('Identify the native profile, section, bank, event, source and clock at row '+str(i))
        date.fromisoformat(r['date'])
        clocks=[time.fromisoformat(r[k]) if r[k] else None for k in ('survey_time','flow_time')]
        identity=(*key,r['event'],r['date'],clocks[0])
        if identity in seen:raise ValueError('Duplicate bank observation / 重复岸侧观测')
        seen.add(identity)
        match=re.fullmatch('([<>]?)('+NUMBER+')',r['edge'])
        if not match or r['axis_unit'] not in UNITS:raise ValueError('Expected a position or a bounded position with units / 请提供有单位的水边位置或上下限')
        sign,value=match.groups();factor=UNITS[r['axis_unit']]
        width=xs['station_ft'][-1]-xs['station_ft'][0]
        limit=(float(r['left_end'])+(width/factor if side=='right' else 0)) if r['left_end'] else None
        if limit is not None and not math.isfinite(limit):raise ValueError('Invalid survey axis origin')
        fraction=(float(value)-limit)*(1 if side=='right' else -1) if limit is not None else None
        if fraction is None:extent='UNKNOWN_AXIS'
        elif sign:
            outward=sign==('>' if side=='right' else '<')
            extent='OUTSIDE_UNBOUNDED' if outward and fraction>=-0.001/factor else 'BOUND_ONLY'
        elif abs(fraction)*factor<=.001:extent='AT_SURVEY_END'
        else:extent='OUTSIDE_LOCATED' if fraction>0 else 'WITHIN_SURVEY'
        timing='UNKNOWN' if None in clocks else 'SAME_TIME' if clocks[0]==clocks[1] else 'DIFFERENT_TIME'
        from .event_timing import matched
        offset=r['clock_basis'] if re.fullmatch(r'[+-]\d\d:\d\d',r['clock_basis']) else ''
        stamps={k:r['date']+'T'+v+(offset if clock and clock.tzinfo is None else '') for k,v,clock in
                zip(('observed_at','flow_at'),(r['survey_time'],r['flow_time']),clocks)}
        precision=float(r['edge_uncertainty']) if r['edge_uncertainty'] else None
        if precision is not None and (not math.isfinite(precision) or precision<=0):raise ValueError('Invalid water-edge measurement uncertainty')
        if not sign and fraction is not None and precision and abs(fraction)<=precision:
            extent='AT_SURVEY_END' if abs(fraction)*factor<=.001 else 'UNCERTAIN_EDGE'
        from .river_observations import FLOWS
        measured=None
        if r['flow']:
            if r['flow_unit'] not in FLOWS:raise ValueError('Use cfs or m3/s / 请指定测流单位')
            measured=float(r['flow'])*FLOWS[r['flow_unit']]
            if not math.isfinite(measured) or measured<=0:raise ValueError('Invalid measured discharge / 实测流量无效')
        native_q=(flows or {}).get((r['profile'],rs))
        same_flow=c.finite(native_q) and measured is not None and abs(native_q-measured)<=max(.002,measured*1e-7)
        paired=bool(same_flow and r['role']=='holdout' and r['measurement_method']=='surveyed_edge' and precision and any(
            spec.get('role')=='holdout' and all(spec.get(k)==r[k] for k in ('event','date','profile')) and spec.get('rs')==rs
            and matched(spec,dict(stamps,total_method=r['total_method'])) for spec in protocol))
        located=map_control(r,geometry,xs)
        actions=[]
        if not located:actions.append('LOCATE')
        if timing!='SAME_TIME' and not paired:actions.append('TIME')
        if not paired:actions.append('PAIR')
        if extent!='WITHIN_SURVEY' or edge['status']!='DRY':actions.append('SURVEY')
        result.append(dict(**{**r,'rs':rs},native_status=edge['status'],native_depth_ft=edge['depth_ft'],extent=extent,
                           timing=timing,paired=paired,located=located,actions=actions or ['REVIEW']))
    if not result:raise ValueError('Add at least one bank observation / 至少需要一条岸侧观测')
    return result


def brief(rows):
    entries=[]
    for profile in dict.fromkeys(r['profile'] for r in rows):
        group=[r for r in rows if r['profile']==profile]
        open_rows=[r for r in group if r['actions']!=['REVIEW']]
        item=dict(profile=profile,quantity='surveyed_edges',heading=dict(en='Event water edges',zh='事件实测水边'),
                  pending=bool(open_rows),dates=sorted({r['date'] for r in group}),stations=sorted({r['rs'] for r in open_rows},key=float))
        for lang,idx in [('en',0),('zh',1)]:
            detail=[]
            for code in ACTIONS:
                locations=', '.join(dict.fromkeys(r['rs']+(' '+r['side'] if lang=='en' else (' 左岸' if r['side']=='left' else ' 右岸'))
                                                   for r in group if code in r['actions']))
                if locations:detail.append(ACTIONS[code][idx]+' · RS '+locations)
            item[lang]=profile+' · '+' / '.join(detail)
        entries.append(item)
    return entries


def worksheet(rows):
    buf=io.StringIO(newline='');keys=[*COLUMNS,'native_status','native_depth_ft','extent','timing','paired','located','actions']
    w=csv.DictWriter(buf,fieldnames=keys);w.writeheader()
    for row in rows:
        data=dict(row,actions=' / '.join(row['actions']))
        w.writerow({k:"'"+s if isinstance(s,str) and s.lstrip().startswith(('=','+','-','@')) else s for k,s in data.items()})
    return base64.b64encode(buf.getvalue().encode('utf-8-sig')).decode('ascii')


def selected(rows,bank):
    keys=('profile','rs','side','event','date','survey_time')
    matches=[r for r in rows if all(r[k]==bank.get(k) for k in keys)]
    if (len(matches)!=1 or not matches[0]['located'] or not matches[0]['paired'] or
            matches[0]['extent'] not in ('OUTSIDE_UNBOUNDED','OUTSIDE_LOCATED','AT_SURVEY_END') or matches[0]['native_status']!='WET'):
        raise ValueError('A side-specific preview requires a saved, located, time-matched wet bank / 单侧预览须有已保存、已定位、对时的湿端记录')
    return {k:matches[0][k] for k in keys}


def extend_one(geometry,sampler,maximum,bank,hydraulic_rows):
    from copy import deepcopy
    from .geometry_auto_qa import extend,terrain_owned
    from .geometry_qa import spatial_issues
    result=deepcopy(geometry);sections=result['cross_sections']
    i=next(i for i,s in enumerate(sections) if station_key(s['rs'])==bank['rs'])
    row=sections[i];side=bank['side']
    neighbors=[s['rs'] for s in sections[max(i-1,0):i+2] if s is not row]
    info=dict(geometry=result,changes=[],unresolved=[],checked_neighbors=neighbors,survey_bank=bank,
              search=dict(method='fixed_direction_surveyed_bank',rs=bank['rs'],side=side,
                          maximum_width_ft=maximum,checked_neighbors=neighbors))
    wet=next((r for r in hydraulic_rows if station_key(r['rs'])==bank['rs'] and r['profile']==bank['profile'] and r[side+'_excess_ft']>0),None)
    if not wet:return dict(info,reason='SELECTED_END_DRY')
    if not terrain_owned(row,sampler) or len(row['cutline_xy'])!=2:
        return dict(info,reason='REQUIRE_VERIFIED_DEM_ALIGNMENT')
    after,details=extend(row,sampler,wet['wse_ft'],maximum,only_side=side)
    if after is None:return dict(info,reason=details['status'])
    sections[i]=after
    if spatial_issues(sections):
        sections[i]=row
        return dict(info,reason='SECTION_INTERSECTION')
    info['changes'].append(dict(details,rs=row['rs'],action='EXTEND_WET_ENDS',rotation_deg=0.))
    return info


def review(summary,text):
    hyd=summary['hydraulics']
    if hyd.get('model_type')!='river' or hyd.get('unit')!='international ft':
        raise ValueError('Use a single-reach river result in feet')
    _,geometry,_=bound_inputs(summary)
    scope=summary['configuration'].get('production_scope') or {}
    protocol=[p for p in scope.get('validation_plan',[]) if p['date'] not in scope.get('calibration_dates',[])]
    from .validation_plan import end_stations,station_flows
    flows=station_flows(hyd)
    controls={p['profile_id']:end_stations(hyd,p,flows) for p in hyd['profiles']}
    from .steady_window import assessment
    eligible=[p for p in protocol if p['rs'] not in controls.get(p['profile'],set()) and
              (assessment(scope,p,flows.get((p['profile'],p['rs']))) or {'code':'SUPPORTED'})['code']=='SUPPORTED']
    return inspect(text,sides(hyd),geometry,eligible,flows)


def current(model,summary,ref):
    sources=[];rows=[]
    for record in model.get('bank_survey_returns',[]):
        if record['summary']!=ref or not c.intact([record['csv']]):raise ValueError('Restore the matching bank survey source')
        sources.append(record['csv'])
        rows.extend(review(summary,(c.ROOT/record['csv']['path']).read_text('utf-8-sig')))
    return rows,sources


def submit(key,body):
    from . import app_core as core
    model=core.model(key);core.require_idle(model);ref=model.get('summary')
    if not ref or ref['sha256']!=body.get('summary_hash') or body.get('revision')!=model['revision'] or not c.intact([ref]):
        raise ValueError('Reopen this result / 请重新打开当前结果')
    summary=c.read(c.ROOT/ref['path'])
    if body.get('history'):
        rows,_=current(model,summary,ref)
        return dict(rows=rows,worksheet=worksheet(rows),saved=True)
    text=body['csv']
    incoming=review(summary,text);digest=hashlib.sha256(text.encode('utf8')).hexdigest()
    receipt=c.digest([ref['sha256'],digest,model['revision']])
    prior,sources=current(model,summary,ref)
    duplicate=any(e['sha256']==digest for e in sources)
    def identity(r):
        clock=time.fromisoformat(r['survey_time']) if r['survey_time'] else None
        return (r['profile'],r['event'],r['date'],r['rs'],r['side'],clock)
    if not duplicate and {identity(r) for r in prior}&{identity(r) for r in incoming}:
        raise ValueError('Keep the original observation. Submit a corrected sheet on a separate edition / 更正记录请另建修订版')
    if body.get('save'):
        if body.get('token')!=receipt:raise ValueError('Review this version of the worksheet first / 请先预览本版表格')
        if not duplicate:
            path=core.folder(key)/'observations'/digest/'bank_survey.csv';path.parent.mkdir(parents=True,exist_ok=True)
            if not path.exists():path.write_bytes(text.encode('utf8'))
            if c.sha(path)!=digest:raise ValueError('Original bank worksheet changed')
            model.setdefault('bank_survey_returns',[]).append(dict(summary=ref,csv=c.item(path,'field_original')))
            model['exports_need_refresh']=True;model['revision']+=1;core.persist(model,'RETURN_BANK_SURVEY')
    return dict(rows=incoming,token=receipt,worksheet=worksheet(incoming),saved=bool(body.get('save')),solver_runs=0)
