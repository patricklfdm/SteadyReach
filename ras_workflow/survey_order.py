"""Prioritize field work that could change the current edition decision."""
from .common import finite


def build(task, summary, decision):
    if not task:
        return []
    config=summary.get('configuration') or {}
    hyd=summary['hydraulics']
    crossing=(config.get('acceptance_geometry') or {}).get('crossing') or {}
    rows=[]
    profiles=[p for p in hyd.get('profiles',[]) if finite(p.get('flow_cfs')) and
              (not task.get('profile') or task['profile']==p.get('profile_id'))]
    scope=', '.join(f"{p['profile_id']} ({p['flow_cfs']:g} cfs)" for p in profiles)
    def add(key,en,zh):
        rank=len(rows)+1
        rows.append(dict(rank=rank,kind=key,run=hyd.get('run_id'),purpose=decision.get('purpose'),profiles=scope,
                    heading=dict(en=f'Survey priority {rank}',zh=f'补测优先级 {rank}'),
                    en=(scope+' · ' if scope else '')+en,zh=(scope+' · ' if scope else '')+zh))
    if task['kind']=='inverts':
        add('inverts','Tie the unverified barrel ends to the site datum. Recompute headwater and road freeboard on the returned geometry.',
            '在场地基准联测尚未核实的涵底。用回传几何重算涵前水位和路面净空。')
    road_unverified='missing' not in crossing or any(k.startswith('g.structure.road.') for k in crossing['missing'])
    if task['kind'] in ('inverts','road') and road_unverified:
        add('road','Survey the low road crest and its approaches during the same visit. Recheck overtopping at the returned crest.',
            '同次外业补测路面控制低点及两侧路面。按回传路面复核是否漫顶。')
    if task['kind']=='outlet':
        add('outlet','Obtain event stage, discharge and datum at the downstream control. Repeat the downstream single-factor trial on this edition.',
            '在下游控制点补同期水位、流量和基准。用本版几何复验下游单因素边界。')
    if task['kind']=='opening':
        rs=f"RS {task['station']:g}"
        side=task.get('side')
        bank={'left':('left overbank','左漫滩'),'right':('right overbank','右漫滩')}.get(side,('floodplain','漫滩'))
        add('opening',f'{rs} · Survey the {bank[0]} connection and neighboring transects. Recompute at the same flow and compare editions.',
            f'{rs} · 测量{bank[1]}连通性及相邻断面。相同流量下重算并对比版本。')
        add('split',f'{rs} · Before quoting a flow share, seek a same-event discharge transect across the {bank[0]} and the total channel.',
            f'{rs} · 引用分流比例前补同事件{bank[1]}和整个断面的流量测线。')
    if task['kind']=='outlet' and not any(r.get('state')=='WITHIN' for r in decision.get('evidence_extent',[])):
        add('stage','Reserve an interior stage for an independent check after the outlet is updated. Record event time and vertical accuracy.',
            '预留一处河段内点水位，在更新出口后作独立检验。记录事件时间及垂直精度。')
    return rows
