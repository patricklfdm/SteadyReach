"""Exterior DEM alternatives on separate approach and exit reaches of a culvert."""
from copy import deepcopy
from .geometry_auto_qa import terrain_owned
from .geometry_qa import spatial_issues
from .warning_geometry import extend_ends, validate_layout


def reach_view(geometry, flowline):
    return dict(geometry, flowlines=[flowline],
                cross_sections=[r for r in geometry['cross_sections'] if r.get('reach_id')==flowline['id']])


def bend(geometry, envelope, sampler, maximum, protected):
    revised=deepcopy(geometry)
    changes,omitted=[],[]
    stages={float(k):v for k,v in envelope.items()}
    protected=set(protected)|{r['rs'] for r in geometry['cross_sections'] if not terrain_owned(r,sampler)}
    for line in geometry['flowlines']:
        subset=reach_view(revised,line)
        if len(subset['cross_sections'])<2:
            continue
        others=[r['cutline_xy'] for r in revised['cross_sections'] if r.get('reach_id')!=line['id']]
        others.extend(l['xy'] for l in geometry['flowlines'] if l['id']!=line['id'])
        after,added,skipped=extend_ends(subset,stages,sampler,maximum,.30,True,protected,others)
        updated={r['rs']:r for r in after['cross_sections']}
        for i,row in enumerate(revised['cross_sections']):
            if row['rs'] in updated:
                revised['cross_sections'][i]=updated[row['rs']]
        changes.extend(added)
        omitted.extend(skipped)
    return revised,changes,omitted


def valid(old,new):
    if ([r['rs'] for r in old['cross_sections']] != [r['rs'] for r in new['cross_sections']] or
            any(old.get(k)!=new.get(k) for k in set(old)|set(new) if k!='cross_sections')
            or spatial_issues(new['cross_sections'])):
        return False
    rows=old['cross_sections']
    ids=[r['rs'] for r in rows]
    us=ids.index(old['structure']['us_xs_rs'])
    ds=ids.index(old['structure']['ds_xs_rs'])
    if any(rows[i]!=new['cross_sections'][i] for i in (us-1,us,ds,ds+1)):
        return False
    for line in old['flowlines']:
        before,after=reach_view(old,line),reach_view(new,line)
        if before!=after and not validate_layout(before,after):
            return False
    return True
