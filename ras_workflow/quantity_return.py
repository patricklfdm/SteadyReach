"""Compare a declared field quantity with the same event, section and native profile."""
from datetime import date
from pathlib import Path
import base64
import hashlib
from . import common as c
from .revision_inputs import station_key, bound_inputs
from .qa import verified_profiles
from .validation_plan import station_flows
from . import event_timing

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
    data.update(event_timing.window(raw))
    if raw.get('series_required') is True:data['series_required']=True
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
    if any(form.get(k)!=spec.get(k) for k in ('profile','event','date','side')) or station_key(form.get('rs'))!=spec['rs']:
        raise ValueError('The return must match the frozen event, profile, station and side / 回传须与冻结事件、工况和位置一致')
    if spec['date'] in scope.get('calibration_dates',[]):raise ValueError('Reserve a new event after calibration')
    if form.get('role','holdout')!='holdout':raise ValueError('A boundary or calibration observation cannot serve as an independent check / 边界或率定记录不能同时作为独立核验')
    hyd=summary['hydraulics'];profiles=verified_profiles(hyd)
    p=next((v for v in hyd['profiles'] if v['profile_id']==spec['profile']),None)
    unit=form.get('unit');factor={'cfs':1.,'m3/s':1/.3048**3}.get(unit)
    total=form.get('total')
    basis=form.get('total_method')
    if basis not in (None,'independent_measurement','reconstruction','unknown'):
        raise ValueError('Identify the event discharge source / 请说明事件流量来源')
    paired=event_timing.matched(spec,form)
    if not p or factor is None or (total is not None and (not c.finite(total) or total<0)):
        raise ValueError('Check the observed total flow, unit and modeled profile / 请核对实测总流量、单位与工况')
    flows=station_flows(hyd)
    compare_rs=spec['rs'] if target=='overbank_split' else p.get('headwater_rs')
    modeled_total=flows.get((spec['profile'],station_key(compare_rs))) if compare_rs is not None else None
    from .steady_window import assessment
    window=assessment(scope,spec,modeled_total)
    if window and window['code']!='SUPPORTED':paired=False
    if target=='overbank_split':
        if spec['rs'] not in {station_key(r) for r in profiles[spec['profile']]}:raise ValueError('Unmatched field section')
        from .lateral_coverage import hydraulic_context
        record=hydraulic_context(summary,spec['profile']).get(float(spec['rs']))
        value=record[1 if spec['side']=='left' else 2]*modeled_total if record and c.finite(modeled_total) else None
    else:
        _,geometry,_=bound_inputs(summary)
        if spec['rs']!=station_key(geometry['structure']['rs']):raise ValueError('Use the surveyed crossing station')
        value=p['metrics'].get('roadway_flow_software_cfs')
    if not c.finite(value) or value<0 or value>=1e20:value=None
    paired=bool(paired and total is not None and c.finite(modeled_total) and
                abs(total*factor-modeled_total)<=max(.002,modeled_total*1e-7))
    if target=='overtopping':
        if form.get('method')!='timed_field_observation' or type(form.get('wet')) is not bool:
            raise ValueError('Use a direct dated observation of the road crest')
        state,en,zh=road_occurrence(form['wet'],value,paired and total is not None)
    else:
        if (form.get('method')!='direct_discharge' or not c.finite(form.get('observed')) or form['observed']<0 or
                (total is not None and form['observed']>total)):
            raise ValueError('Supply independently measured flow; reconstructed values are contextual / 请提供独立测流原件，反算值仅作背景')
        u=form.get('uncertainty')
        if u is not None and (not c.finite(u) or u<=0):raise ValueError('Uncertainty must be positive or unknown')
        delta=None if value is None else value-form['observed']*factor
        limit=spec['tolerance_cfs']
        state='missing' if delta is None else 'exceeded' if abs(delta)>limit else 'met' if u is not None and abs(delta)+u*factor<=limit else 'missing'
        en=f'Measured {form["observed"]*factor:g} cfs; limit {limit:g} cfs.'
        zh=f'实测 {form["observed"]*factor:g} cfs，门槛 {limit:g} cfs。'
        if paired and delta is not None:en+=f' Residual {delta:+.3f} cfs.';zh+=f' 偏差 {delta:+.3f} cfs。'
    if not paired:
        state='missing'
        en+=' Match the measured total to the native flow at this section or crossing approach, and both times to the registered window.'
        zh+=' 请核对独立实测总流量和该断面或涵前断面的原生流量，两项观测时刻均须落在算前登记时段内。'
    if window:en+=' '+window['en'];zh+=' '+window['zh']
    return dict(steady_window=window,profile=spec['profile'],event=spec['event'],date=spec['date'],kind=target,role='quantity_check',
                location=dict(rs=spec['rs']),state=state,modeled_cfs=value,observed_wet=form.get('wet') if target=='overtopping' else None,
                total_method=basis,observed_at=form.get('observed_at'),flow_at=form.get('flow_at'),en=en,zh=zh)


def road_occurrence(wet,native_cfs,matched_flow):
    if type(wet) is not bool:
        raise ValueError('A dated observation must identify a wet or dry road')
    en='Field record: road '+('wet.' if wet else 'dry.')
    zh='现场记录：路面'+('过水。' if wet else '未过水。')
    if not matched_flow or not c.finite(native_cfs) or not 0<=native_cfs<1e20:
        return 'missing',en+' Model comparison awaits independently matched flow and native road output.',zh+' 模型对比待取得独立匹配流量和原生道路输出。'
    return ('met' if (native_cfs>0)==wet else 'exceeded'),en,zh


def load(model,ref,summary):
    rec=model['verified_quantity_return']
    if rec['summary']!=ref or not c.intact([rec['source'],rec['form']]):raise ValueError('Restore the matching field original')
    result=compare(summary,c.read(c.ROOT/rec['form']['path']))
    result['source']=rec['source']
    chain=[]
    for prior in model.get('quantity_supplements',[]):
        if prior['summary']!=ref or not c.intact([prior['form'],prior['source']]):raise ValueError('Restore previous field evidence / 请恢复先前回传的实测原件')
        chain.extend([prior['form'],prior['source']])
    return result,[*chain,rec['form'],rec['source']]


def supplements(old,new):
    fillable={'total_method','observed_at','flow_at','total','uncertainty'}
    changed={k for k in old.keys()|new.keys() if old.get(k)!=new.get(k)}
    return bool(changed) and changed<=fillable and all(old.get(k) in (None,'','unknown') and
                                                    new.get(k) not in (None,'','unknown') for k in changed)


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
    changed=not prior or prior.get('token')!=token
    if prior and changed:
        before,_=load(m,ref,c.read(c.ROOT/ref['path']))
        if before['state']!='missing' or not supplements(c.read(c.ROOT/prior['form']['path']),form):
            raise ValueError('Keep the scored original. Use a separate review edition for a different return.')
    folder.mkdir(exist_ok=True,parents=True)
    if not path.exists():path.write_bytes(data)
    if c.sha(path)!=hashlib.sha256(data).hexdigest():raise ValueError('Field original changed')
    fp=folder/'observation.json'
    if not fp.exists():c.save(fp,form)
    if c.read(fp)!=form:raise ValueError('Field return changed')
    if changed:
        if prior:m.setdefault('quantity_supplements',[]).append(prior)
        m['verified_quantity_return']=dict(token=token,summary=ref,form=c.item(fp),source=c.item(path,'field_original'))
        m['exports_need_refresh']=True;m['revision']+=1;core.persist(m,'VERIFY_FIELD_QUANTITY')
    return dict(result,run=c.read(c.ROOT/ref['path'])['hydraulics']['run_id'],solver_runs=0,
                changed=changed,exports_need_refresh=bool(m.get('exports_need_refresh')))
