"""Export the measurements needed for the first action on a verified calculation."""
from pyproj import Transformer
from pyproj.exceptions import ProjError

from . import field_packet, field_return
from .revision_inputs import station_key


def issue(key, body, assessment=None):
    from .result_guidance import collect
    if assessment is None:
        assessment = collect(key, dict(body, include_assessment=True))['assessment']
    brief = assessment.get('edition_brief') or {}
    task = brief.get('survey_task')
    if not task or not assessment.get('level') or body.get('issue_token') != brief['issue_token']:
        raise ValueError('Reopen the current survey task / 请重新打开本版的测量任务')
    model, summary, geometry, fields = field_return.context(key, body)
    if assessment.get('summary') != model['summary'] or brief['run_id'] != summary['hydraulics']['run_id']:
        raise ValueError('Reopen the selected calculation / 请重新打开所选计算版本')
    sections = geometry['cross_sections']
    ordered = sorted(enumerate(sections), key=lambda pair:float(pair[1]['rs']))
    station_ids = [station_key(s['rs']) for _,s in ordered]
    try:
        transform = Transformer.from_crs(geometry.get('horizontal_crs'),4326,always_xy=True)
    except ProjError:
        transform = None
    features, selected = [], {}
    instructions = '\n'.join(row[lang] for row in brief['rows'][:brief['first_row_count']]
                             for lang in ('en','zh'))

    def include(field, section, location, line=False, xy=None):
        selected[field] = fields[field]
        def point(coord):
            return list(transform.transform(*coord, errcheck=True))
        shape = None
        coords = xy or section.get('center_xy')
        try:
            if transform and line and len(section.get('cutline_xy') or [])>=2:
                shape = dict(type='LineString',coordinates=[point(p) for p in section['cutline_xy']])
            elif transform and coords:
                shape = dict(type='Point',coordinates=point(coords))
        except ProjError:
            pass  # The field identifier still locates the requested measurement in the model.
        features.append(dict(type='Feature',geometry=shape,properties=dict(
            location=location, rs=station_key(section['rs']) if section else None, field=field, datum=geometry['vertical_datum'],
            unit='ft', topic=task['kind'], side=task.get('side'), search_location=True)))

    if task['kind']=='inverts':
        crossing = (summary['configuration'].get('acceptance_geometry') or {}).get('crossing') or {}
        for i, group in enumerate(geometry['structure']['groups']):
            picks = (model.get('group_map_picks') or {}).get(str(i),{})
            if not picks and len(geometry['structure']['groups'])==1:
                picks = model.get('map_picks') or {}
            for side, end in [('us','inlet'),('ds','outlet')]:
                field = f'g.structure.groups.{i}.{side}_invert_ft'
                if 'missing' in crossing and field not in crossing['missing']:
                    continue
                rs = geometry['structure'].get(side+'_xs_rs')
                section = next((s for _,s in ordered if s['rs']==rs),{})
                pins = picks.get(end) or []
                include(field, section, f'Group {i+1} · {end} · {group.get("name") or ""}', xy=pins[0] if len(pins)==1 else None)
        instructions += '\nRecord the inside bottom at each requested end. Record the group and survey benchmark.\n逐组记录所列端的涵内底高程及联测水准点。'
    if task['kind'] in ('inverts','road'):
        missing=(summary['configuration'].get('acceptance_geometry') or {}).get('crossing',{}).get('missing')
        for field in fields:
            if field.startswith('g.structure.road.') and (missing is None or field in missing or field.replace('elevation_ft','station_ft') in missing):
                include(field,{},fields[field]['location'])
        if any(k.startswith('g.structure.road.') for k in selected):
            instructions += '\nReturn the road profile on the listed station axis. Attach a changed alignment for review.\n按列出的站距回传路面剖面；测线有变化请附原件复核。'
    elif task['kind']=='outlet':
        field = 'g.boundaries.downstream.stages_ft'
        if field not in fields:
            raise ValueError('Check the active outlet boundary / 请核实本版下游控制')
        include(field,ordered[0][1],fields[field]['location'])
        instructions += ('\nInclude event time, flow and local datum tie for each listed profile. Document any transfer from a remote gage. '
                         'Keep unmatched gage readings as background. Enter stages as an array in the listed profile order.'
                         '\n每个工况须给出水位观测时刻、流量和场地基准联测。异地水尺须附传递依据；无法对应的读数作为背景资料。按工况顺序用数组填写水位。')
    elif task['kind']=='opening':
        rs = station_key(task['station'])
        if rs not in station_ids:
            raise ValueError('Locate the opening on this edition before requesting a transect / 请先在本版定位漫滩开口')
        center = station_ids.index(rs)
        for i, section in ordered[max(0,center-1):center+2]:
            field = f'g.cross_sections.{i}.elevation_ft'
            include(field,section,fields[field]['location'],line=True)
        instructions += ('\nDocument the opening limits, crest or sill and continuity on the indicated side. Return elevations in the original station order. '
                         'If the surveyed alignment differs, attach it for geometry review before transcribing values.'
                         '\n记录指定一侧的开口边界、堤顶或底槛与通道连通性。按原站距顺序回填高程；测线有变动时先附原测线复核。')
    else:
        raise ValueError('Unknown survey task')
    if not selected:
        raise ValueError('Refresh the result to check remaining survey needs / 请刷新本版结果核对剩余补测项')
    if any(f['geometry'] is None for f in features):
        instructions += '\nLocations without mapped coordinates require a site plan or field positioning.\n缺少地图坐标的位置请用场地图或现场定位。'
    profiles = [dict(profile=p['profile_id'],flow_cfs=p['flow_cfs']) for p in summary['hydraulics']['profiles']]
    instructions += '\n'+' · '.join(f"{p['profile']} ({p['flow_cfs']:g} cfs)" for p in profiles)
    instructions += ('\nUnits: ft · '+geometry['vertical_datum']+'\nAttach the original, survey date, method and known accuracy. '
                     'Label any trial value assumed. Leave other rows blank.\n请附测量原件、日期、方法及已知精度。试算值标为 assumed，未回传的行留空。')
    manifest = dict(project=key, title=model['title'], summary=model['summary'], run_id=brief['run_id'],
                    profiles=profiles, datum=geometry['vertical_datum'], fields=list(selected), features=features,
                    issue_token=brief['issue_token'], task=task, priorities=brief.get('survey_priorities',[]), instructions=instructions)
    return field_packet.pack(key,model,geometry,selected,manifest,instructions)
