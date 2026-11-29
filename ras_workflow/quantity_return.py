"""Compare a declared field quantity with the same event, section and native profile."""
from datetime import date
from pathlib import Path
import base64
import hashlib
from . import common as c
from .revision_inputs import station_key, bound_inputs
from .qa import verified_profiles

FLOW_TARGETS=('overbank_split','road_flow')
TARGETS=(*FLOW_TARGETS,'overtopping')


def requirement(raw,target):
    if not isinstance(raw,dict) or target not in TARGETS:raise ValueError('Choose a flow or road observation first')
    data={}
    for k in ('profile','event','date','rs','basis'):
        v=raw.get(k)
        if not isinstance(v,str) or not v.strip() or len(v)>150:raise ValueError('Missing field / 缺少 '+k)
        data[k]=v.strip()
    data['date']=date.fromisoformat(data['date']).isoformat()
    if not c.finite(float(data['rs'])):raise ValueError('Invalid RS')
    data['rs']=station_key(data['rs'])
    if target=='overbank_split':
        if raw.get('side') not in ('left','right'):raise ValueError('Choose the measured bank / 请选择所测漫滩侧')
        data['side']=raw['side']
    if target in FLOW_TARGETS:
        v=raw.get('tolerance_cfs')
        if not c.finite(v) or v<=0:raise ValueError('Specify a positive discharge tolerance in cfs / 请指定正流量容差')
        data['tolerance_cfs']=v
    return data


def compare(summary,form):
    scope=summary['configuration']['production_scope'];target=scope['delivery_quantity']
    spec=requirement(scope.get('quantity_protocol'),target)
    if any(form.get(k)!=v for k,v in spec.items() if k not in ('rs','tolerance_cfs','basis')) or station_key(form.get('rs'))!=spec['rs']:
        raise ValueError('The return must match the frozen event, profile, station and side / 回传须与冻结事件、工况和位置一致')
    if spec['date'] in scope.get('calibration_dates',[]):raise ValueError('Reserve a new event after calibration')
    hyd=summary['hydraulics'];profiles=verified_profiles(hyd)
    p=next((v for v in hyd['profiles'] if v['profile_id']==spec['profile']),None)
    unit=form.get('unit');factor={'cfs':1.,'m3/s':1/.3048**3}.get(unit)
    if not p or factor is None or not c.finite(form.get('total')) or abs(form['total']*factor-p['flow_cfs'])>max(.002,p['flow_cfs']*1e-7):
        raise ValueError('Check the observed total flow, unit and modeled profile / 请核对实测总流量、单位与工况')
    if target=='overbank_split':
        if spec['rs'] not in {station_key(r) for r in profiles[spec['profile']]}:raise ValueError('Unmatched field section')
        from .lateral_coverage import hydraulic_context
        record=hydraulic_context(summary,spec['profile']).get(float(spec['rs']))
        value=record[1 if spec['side']=='left' else 2]*p['flow_cfs'] if record else None
    else:
        _,geometry,_=bound_inputs(summary)
        if spec['rs']!=station_key(geometry['structure']['rs']):raise ValueError('Use the surveyed crossing station')
        value=p['metrics'].get('roadway_flow_software_cfs')
    if not c.finite(value) or value<0 or value>=1e20:value=None
    if target=='overtopping':
        if form.get('method')!='timed_field_observation' or type(form.get('wet')) is not bool:
            raise ValueError('Use a direct dated observation of the road crest')
        state='missing' if value is None else 'met' if (value>0)==form['wet'] else 'exceeded'
        note=('wet','过水') if form['wet'] else ('dry','未过水')
        en,zh='Observed road '+note[0]+'.','现场路面'+note[1]+'。'
    else:
        if form.get('method')!='direct_discharge' or not c.finite(form.get('observed')) or not 0<=form['observed']<=form['total']:
            raise ValueError('Supply independently measured flow; reconstructed values are contextual / 请提供独立测流原件，反算值仅作背景')
        u=form.get('uncertainty')
        if u is not None and (not c.finite(u) or u<=0):raise ValueError('Uncertainty must be positive or unknown')
        delta=None if value is None else value-form['observed']*factor
        limit=spec['tolerance_cfs']
        state='missing' if delta is None else 'exceeded' if abs(delta)>limit else 'met' if u is not None and abs(delta)+u*factor<=limit else 'missing'
        en=f'Measured {form["observed"]*factor:g} cfs; limit {limit:g} cfs.'
        zh=f'实测 {form["observed"]*factor:g} cfs，门槛 {limit:g} cfs。'
        if delta is not None:en+=f' Residual {delta:+.3f} cfs.';zh+=f' 偏差 {delta:+.3f} cfs。'
    return dict(profile=spec['profile'],event=spec['event'],date=spec['date'],kind=target,role='quantity_check',
                location=dict(rs=spec['rs']),state=state,modeled_cfs=value,en=en,zh=zh)


def load(model,ref,summary):
    rec=model['verified_quantity_return']
    if rec['summary']!=ref or not c.intact([rec['source'],rec['form']]):raise ValueError('Restore the matching field original')
    return compare(summary,c.read(c.ROOT/rec['form']['path'])),[rec['form'],rec['source']]


def attach(key,body):
    from . import app_core as core
    m=core.model(key);core.require_idle(m)
    ref=m.get('summary')
    if not ref or ref['sha256']!=body.get('summary_hash') or m['revision']!=body.get('revision') or not c.intact([ref]):
        raise ValueError('Reopen the current result')
    form=body['observation'];result=compare(c.read(c.ROOT/ref['path']),form)
    original=body['original'];ext=Path(original['name']).suffix.lower()
    if ext not in ('.pdf','.csv','.txt','.png','.jpg','.jpeg','.xlsx'):raise ValueError('Attach a field record or survey sheet')
    data=base64.b64decode(original['content'],validate=True)
    if not 0<len(data)<=15_000_000:raise ValueError('Attach a field record up to 15 MB')
    token=c.digest([hashlib.sha256(data).hexdigest(),form,ref['sha256']])
    folder=core.folder(key)/'observations'/token;path=folder/('field'+ext)
    prior=m.get('verified_quantity_return')
    if prior and prior.get('token')!=token:raise ValueError('Keep the scored original. Use a separate review edition for a different return.')
    folder.mkdir(exist_ok=True,parents=True)
    if not path.exists():path.write_bytes(data)
    if c.sha(path)!=hashlib.sha256(data).hexdigest():raise ValueError('Field original changed')
    fp=folder/'observation.json'
    if not fp.exists():c.save(fp,form)
    if c.read(fp)!=form:raise ValueError('Field return changed')
    if not prior:
        m['verified_quantity_return']=dict(token=token,summary=ref,form=c.item(fp),source=c.item(path,'field_original'))
        m['exports_need_refresh']=True;m['revision']+=1;core.persist(m,'VERIFY_FIELD_QUANTITY')
    return result
