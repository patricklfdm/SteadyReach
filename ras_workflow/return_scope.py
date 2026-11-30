"""Reuse confirmed hydraulic inputs from the exact parent of a field return."""
from .common import ROOT,digest,intact,read,safe_path
from .intake_register import refs


def signature(f,base):
    value=f.get('value');answer=f.get('answer') or {};source=answer.get('candidate_record') or {}
    if f['key'] in ('c.terrain.raster','c.terrain.provenance') and isinstance(value,str) and value:
        value=str(safe_path(base,value))
    return digest(dict(value=value,unit=f.get('unit'),evidence=f.get('evidence_class'),basis=f.get('basis'),
                       origins=sorted({r['sha256'] for r in refs(source)}),range=source.get('range'),
                       missing=f.get('missing'),basis_date=source.get('date')))


def legacy_normal_depth(summary_ref,prior_fields,current):
    """An older culvert review registered the slope before the type was a separate field."""
    from pathlib import Path
    import re
    from .common import finite
    key='g.boundary_slopes.downstream'
    slope=prior_fields.get(key,{}).get('value')
    if not finite(slope) or slope<=0 or current.get(key,{}).get('value')!=slope:
        return False
    hyd=read(ROOT/summary_ref['path']).get('hydraulics') or {}
    hdf=hyd.get('raw_hdf')
    if not hdf or not intact([hdf]):return False
    manifest_path=safe_path(ROOT,hdf['path']).parent.parent/'manifest.json'
    if not manifest_path.is_file():return False
    manifest=read(manifest_path)
    records=[r for r in manifest.get('native_before',[]) if re.fullmatch(r'.*\.f\d\d',r['path'],re.I)]
    if manifest.get('run_id')!=hyd.get('run_id') or len(records)!=1 or not intact(records):return False
    cards=(ROOT/records[0]['path']).read_text(encoding='latin1')
    blocks=cards.split('Boundary for River Rch & Prof#=')[1:]
    return len(blocks)==len(hyd.get('profiles',[])) and bool(blocks) and all(
        re.findall(r'^Dn Type=\s*(\d+)\s*$',block,re.M)==['3'] and
        re.findall(r'^Dn Slope=\s*([^\s]+)\s*$',block,re.M)==[f'{slope:.8f}'] for block in blocks)


def assess(m,fields):
    returned=m.get('intake_return')
    if not returned:return None
    ref=returned.get('confirmation');previous=returned.get('review');summary=returned.get('summary')
    if (not ref or not previous or not summary or (m.get('parent_revision') or {}).get('summary')!=summary
            or not intact([ref,previous,summary]) or read(ROOT/ref['path']).get('review')!=previous):
        return dict(mode='FULL_REVIEW',reason='PARENT_CONFIRMATION_UNAVAILABLE')
    original=read(ROOT/previous['path']);parent=(m.get('parent_revision') or {}).get('project_id')
    if (not parent or original.get('inputs',{}).get('project_id')!=parent or
        read(ROOT/ref['path']).get('reviewed_fingerprint')!=original.get('fingerprint')):
        return dict(mode='FULL_REVIEW',reason='PARENT_CONFIRMATION_UNAVAILABLE')
    old={f['key']:f for f in original['fields']}
    prior=safe_path(ROOT,returned['parent_project']).parent;current=safe_path(ROOT,m['project']).parent
    from .intake_register import field_kind
    def notes(sources):
        return {(tuple(r['source_key']),r['sha256']) for r in sources if r.get('role')=='source_metadata_note' and r.get('source_key')}
    updated={source for source,_ in notes(m.get('intake_source_notes',[])) ^ notes(original['inputs'].get('sources',[]))}
    parent_sources={r['sha256']:r['path'] for r in original['inputs'].get('sources',[])}
    terrain_hash=(m.get('terrain') or {}).get('raster',{}).get('sha256')
    def uses_source(row,h):
        if h in {r['sha256'] for r in refs(row.get('answer') or {})}:return True
        if h==terrain_hash and (field_kind(row['key'])=='terrain' or row.get('evidence_class')=='terrain_derived'):return True
        cited=parent_sources.get(h)
        return bool(cited and cited in str(row.get('basis') or ''))
    current_fields={f['key']:f for f in fields}
    direct=set(returned['fields']);changed=[];retained=[]
    for row in fields:
        k=row['key'];before=old.get(k);reason=None
        if k in direct:reason='RETURNED'
        elif (before is None and k=='g.boundaries.downstream.type' and m.get('model_type')=='culvert'
              and row.get('value')=='normal_depth' and not row.get('answer') and not row.get('missing')
              and legacy_normal_depth(summary,old,current_fields)):
            retained.append(k)
            continue
        elif before is None or signature(before,prior)!=signature(row,current):reason='VALUE_OR_SOURCE_CHANGED'
        elif any(uses_source(row,h) for _,h in updated):reason='SOURCE_METADATA_CHANGED'
        elif row.get('derived_update_available'):
            def alternatives(f):
                return {digest((c.get('value'),c.get('range'),c.get('evidence_class'),sorted({s['sha256'] for s in refs(c)})))
                        for c in f.get('parameter_candidates',[]) if c.get('automation_context')}
            if not before.get('derived_update_available') or alternatives(row)!=alternatives(before):reason='DERIVATION_CHANGED'
        if not reason and k.endswith('.bank_stations_ft') and k.rsplit('.',1)[0]+'.elevation_ft' in direct:reason='SECTION_PROFILE_CHANGED'
        if reason:changed.append(dict(key=k,reason=reason))
        else:retained.append(k)
    return dict(mode='CHANGES_ONLY',affected=changed,retained=retained,removed=sorted(set(old)-{r['key'] for r in fields}),
                mode_of_return=returned['mode'],sources=returned['sources'],parent_confirmation=ref['sha256'])
