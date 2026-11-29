"""Describe one calculated crossing revision using its frozen controls and native outputs."""
from .common import ROOT, finite, intact, read


def guidance(summary, comparison):
    from .edition_advice import row
    hydraulics = summary['hydraulics']
    config = summary.get('configuration') or {}
    crossing = (config.get('acceptance_geometry') or {}).get('crossing') or {}
    missing = crossing.get('missing')
    gaps = []
    for index in range(crossing.get('groups', 0)):
        for field, en, zh in [('us_invert_ft', 'inlet', '进口'), ('ds_invert_ft', 'outlet', '出口')]:
            if missing is None or f'g.structure.groups.{index}.{field}' in missing:
                gaps.append((f'group {index + 1} {en}', f'第 {index + 1} 组{zh}'))
    rows = []
    if gaps:
        rows.append(row('Invert records still needed', '尚缺涵底原件',
                        'Survey on the model datum: ' + ', '.join(en for en, _ in gaps) + '.',
                        '请按模型基准补测' + '、'.join(zh for _, zh in gaps) + '涵底。'))
    elif crossing.get('groups') and isinstance(missing, list):
        rows.append(row('Invert evidence', '涵底依据', 'Both invert elevations have source records for every group.',
                        '每组涵孔两端涵底均已关联来源记录。'))
    else:
        rows.append(row('Invert records still needed', '尚缺涵底原件', 'Verify both inverts for every group on the model datum.',
                        '请按模型基准核对各组进出口涵底。'))
    if missing:
        controls = [k for k in missing if not k.endswith(('us_invert_ft', 'ds_invert_ft'))]
        if controls:
            names = {'shape':('shape','形状'), 'count':('barrel count','孔数'), 'span_ft':('span','净宽'),
                     'rise_ft':('rise','净高'), 'length_ft':('length','涵长'),
                     'station_ft':('upstream crest stations','上游侧路面站距'), 'elevation_ft':('upstream crest elevations','上游侧路面高程'),
                     'downstream_station_ft':('downstream crest stations','下游侧路面站距'),
                     'downstream_elevation_ft':('downstream crest elevations','下游侧路面高程')}
            labels=[]
            for key in controls:
                parts=key.split('.')
                en, zh=names.get(parts[-1],(key,key))
                if 'groups' in parts:
                    index=int(parts[3])+1
                    en, zh=f'group {index} {en}', f'第 {index} 组{zh}'
                labels.append((en,zh))
            rows.append(row('Other unverified controls', '其余待核控制量',
                            ', '.join(en for en,_ in labels), '、'.join(zh for _,zh in labels)))

    def value(n, digits=3):
        return f'{n:.{digits}f}' if finite(n) else '—'

    comparable = comparison.get('status') == 'COMPARISON_NOT_ACCEPTANCE'
    parent_ref=(comparison.get('parent') or {}).get('summary')
    previous={}
    if comparable and parent_ref and intact([parent_ref]):
        original=read(ROOT/parent_ref['path'])['hydraulics']
        previous={p['profile_id']:p for p in original['profiles']}
    incomplete = not comparable or not hydraulics.get('profiles')
    for profile in hydraulics.get('profiles', []):
        name = profile['profile_id']
        pairs = {r['metric']: r for r in comparison.get('rows', []) if r['profile'] == name}
        metrics = profile.get('metrics', {})
        head = pairs.get('headwater_wse_ft', {})
        road = pairs.get('roadway_flow_software_cfs', {})
        paired_head = comparable and head.get('location_status') == 'SAME_CENTER' and finite(head.get('change'))
        paired_road = comparable and finite(road.get('change'))
        stage = (value(head['previous']) + ' → ' if paired_head else '') + value(metrics.get('headwater_wse_ft'))
        flow = (value(road['previous']) + ' → ' if paired_road else '') + value(metrics.get('roadway_flow_software_cfs'))
        tag = f"{name} ({profile['flow_cfs']:g} cfs)"
        rows.append(row('Crossing results', '过水设施结果',
                        f'{tag}. Headwater {stage} ft. Road flow {flow} cfs. An arrow compares the reference with this run. A dash means unavailable.',
                        f'{tag}。涵前水位 {stage} ft，道路越流 {flow} cfs。箭头连接参考版和本版，横线表示缺值。'))
        incomplete |= not (paired_head and paired_road)
        for group in profile.get('culvert_groups', []):
            group_flow = group.get('flow_cfs')
            index = group['group_id'] + 1
            prior = previous.get(name, {})
            match = [g for g in prior.get('culvert_groups',[]) if all(
                g.get(k)==group.get(k) for k in ('name','group_id','shape','barrel_count'))]
            old = match[0] if len(match)==1 and prior.get('flow_cfs')==profile['flow_cfs'] else {}
            def group_pair(key):
                before, after=old.get(key),group.get(key)
                return (value(before)+' → ' if finite(before) and finite(after) else '')+value(after)
            rows.append(row('Flow by opening group', '涵孔组过流',
                            f'{name}, group {index} ({group["barrel_count"]} barrels). Group {group_pair("flow_cfs")} cfs, representative barrel {group_pair("representative_barrel_flow_cfs")} cfs.',
                            f'{name}，第 {index} 组（{group["barrel_count"]} 孔）。组流量 {group_pair("flow_cfs")} cfs，代表单孔 {group_pair("representative_barrel_flow_cfs")} cfs。'))
            incomplete |= not (old and finite(group_flow) and finite(old.get('flow_cfs')))
        incomplete |= not profile.get('culvert_groups')
    wait = not crossing.get('documented') or incomplete
    if wait:
        rows.insert(0, row('Recommended working choice', '建议选用版本',
                           'Use this run for conditional screening. Defer crossing-capacity and overtopping decisions pending documented controls and comparable native outputs.',
                           '本版可作条件性初筛。涵洞能力和道路漫顶判断须待控制量有原件且原生结果可比。'))
    else:
        rows.insert(0, row('Recommended working choice', '建议选用版本',
                           'Use this revision as the working reference for the listed flows, subject to its registered purpose and remaining QA.',
                           '可在所列流量下采用修订版作工作参考，须同时满足登记用途及其余水力复核条件。'))
    return 'wait' if wait else 'current', rows
