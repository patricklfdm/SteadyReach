"""Compare native editions at matching discharge, stations and lateral flow paths."""
from .common import ROOT, intact, read
from .lateral_coverage import SHARE_CHANGE, SIGNIFICANT_SHARE, hydraulic_context
from .qa import THRESHOLDS
from .revision_inputs import station_key
from .warning_study import CRITICAL, NUMERICAL, assessment


def native_edition(name, entry):
    if not intact([entry]):
        raise ValueError('Restore the original sealed result summary before comparing editions.')
    summary = read(ROOT / entry['path'])
    audit = assessment(summary, entry)
    hydraulic = summary['hydraulics']
    shares, jumps, absent = {}, [], []
    flows = {}
    for profile in hydraulic['profiles']:
        label = profile['profile_id']
        flows[label] = profile['flow_cfs']
        readings = hydraulic_context(summary, label, partial_sides=True)
        shares[label] = {station_key(rs): [left, right] for rs, (_, left, right) in readings.items()}
        if set(shares[label]) != set(audit['stages'][label]) or any(None in v for v in shares[label].values()):
            absent.append(label)
        ordered = sorted(audit['stages'][label], key=float, reverse=True)
        for up, down in zip(ordered, ordered[1:]):
            if up not in shares[label] or down not in shares[label]:
                continue
            for index, side in enumerate(('left', 'right')):
                a, b = shares[label][up][index], shares[label][down][index]
                if a is None or b is None:
                    continue
                if max(a, b) >= SIGNIFICANT_SHARE and abs(a - b) >= SHARE_CHANGE:
                    jumps.append(dict(profile=label, upstream=up, downstream=down, side=side,
                                      upstream_percent=100*a, downstream_percent=100*b))
    groups = {}
    for row in audit['records']:
        if row['severity'] != 'WARNING':
            continue
        code = row['category']
        group = ('control' if code in CRITICAL else 'spacing' if code in NUMERICAL else
                 'divided' if code == 'NATIVE_DIVIDED_FLOW' else
                 'edge' if code == 'NATIVE_WET_SECTION_EDGE' else 'other')
        groups.setdefault(group, []).append(dict(profile=row['profile'], rs=row['station'],
                                                code=code, text=row['text']))
    return dict(id=name, summary=entry, hdf=audit['hdf'], native_file=audit['native_file'],
                metrics=audit['metrics'], flows=flows, stages=audit['stages'], shares=shares,
                jumps=jumps, missing_shares=absent, messages=groups,
                bed=hydraulic.get('channel_geometry_basis'), scope=summary['configuration'].get('production_scope') or {},
                model_type=hydraulic.get('model_type', 'culvert'))


def differences(base, candidate):
    if candidate['flows'] != base['flows'] or candidate['scope'] != base['scope'] or candidate['model_type'] != base['model_type']:
        raise ValueError('Compared editions must have identical flows, intended use and model type.')
    stage, split = None, None
    for profile, stations in base['stages'].items():
        for rs, value in stations.items():
            if rs not in candidate['stages'][profile]:
                raise ValueError('An original station is missing from the trial: '+rs)
            dz = candidate['stages'][profile][rs] - value
            if stage is None or abs(dz) > abs(stage['delta_ft']):
                stage = dict(profile=profile, rs=rs, delta_ft=dz)
            old = base['shares'][profile].get(rs)
            new = candidate['shares'][profile].get(rs)
            if old is None or new is None:
                continue
            for side, previous, current in zip(('left', 'right'), old, new):
                if previous is None or current is None:
                    continue
                change = 100*(current-previous)
                if split is None or abs(change) > abs(split['delta_points']):
                    split = dict(profile=profile, rs=rs, side=side, delta_points=change)
    return stage, split


def rank_versions(editions):
    """The caller supplies only geometric alternatives from the same bound study."""
    base = editions[0]
    if base['id'] != 'baseline' or len({e['id'] for e in editions}) != len(editions):
        raise ValueError('A unique baseline and distinct trial identifiers are required.')
    rows = []
    for edition in editions:
        m = edition['metrics']
        stage, split = differences(base, edition)
        material_stage = abs(stage['delta_ft']) > THRESHOLDS['sensitivity_hw_ft']
        material_split = split is not None and abs(split['delta_points']) >= 100*SHARE_CHANGE
        # Wet endpoints can truncate flow. In dry alternatives preserve the reference
        # when fewer warnings accompany a material, independently unverified shift.
        score = (bool(m['errors']), m['wet_ends'] > 0, m['wet_ends'],
                 bool(edition['missing_shares']), material_stage or material_split,
                 m['affected_locations'], m['critical'], bool(edition['messages'].get('other')),
                 m['numerical'], m['warnings'], m['low_ends'], edition['id'] != 'baseline')
        rows.append(dict(id=edition['id'], score=list(score), summary=edition['summary'], hdf=edition['hdf'],
                         native_file=edition['native_file'], metrics=m, stage_difference=stage, split_difference=split,
                         stage_sensitive=material_stage, split_sensitive=material_split, jumps=edition['jumps'],
                         missing_shares=edition['missing_shares'], messages=edition['messages']))
    rows.sort(key=lambda row: tuple(row['score']))
    for idx, row in enumerate(rows, 1):
        row['position'] = idx
        row['recommended'] = idx == 1 and not row['metrics']['errors']
    return rows
