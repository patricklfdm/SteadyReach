"""Match field readings against a predeclared steady-event time window."""
from datetime import datetime

FIELDS=('observed_at','flow_at','total_method','measurement_method')


def instant(value):
    if not isinstance(value,str) or 'T' not in value:
        raise ValueError('Use an ISO date and time with UTC offset / 请填写带时差的 ISO 日期时间')
    try:
        stamp=datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError('Invalid field timestamp / 观测日期时间无效') from error
    if stamp.utcoffset() is None:
        raise ValueError('Include the UTC offset / 请注明 UTC 时差')
    return stamp


def window(row):
    if not row.get('window_start') and not row.get('window_end'):
        return {}
    start,end=instant(row.get('window_start')),instant(row.get('window_end'))
    if end<start or start.date().isoformat()!=row['date']:
        raise ValueError('Check the event date and window order / 请核对事件日期和时段先后')
    return dict(window_start=start.isoformat(),window_end=end.isoformat())


def register(scope, previous):
    """Existing date-only rows retain their historical scores. New rows must use timed evidence."""
    old=previous.get('validation_plan',[])
    rows=scope.get('validation_plan',[])
    result=dict(scope)
    if rows:
        result['validation_plan']=[dict(r,timing_required=True,series_required=True)
                                   if r.get('role')=='holdout' and r not in old else r for r in rows]
    quantity=scope.get('quantity_protocol')
    if quantity and quantity!=previous.get('quantity_protocol'):
        result['quantity_protocol']=dict(quantity,series_required=True)
    return result


def matched(spec,row):
    return row.get('total_method')=='independent_measurement' and within_window(spec,row)


def within_window(spec,row):
    if not spec.get('window_start'):
        return False
    try:
        start,end=instant(spec['window_start']),instant(spec['window_end'])
        return all(start<=instant(row.get(k))<=end for k in ('observed_at','flow_at'))
    except (KeyError,ValueError):
        return False
