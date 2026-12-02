"""Nearby published flood-frequency estimates and historical gauge crests."""
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode

from .common import ROOT, finite, intact, item, read, utc
from .source_extract import distance_m
from .terrain import bbox_for

GAGESTATS = 'https://streamstats.usgs.gov/gagestatsservices/stations/'
NWPS = 'https://api.water.noaa.gov/nwps/v1/gauges'
RADIUS_M = 2000
STATION_LIMIT = 2
PERIODS = {'1': 100, '0_5': 200, '0_2': 500}


def retain_failed_search(attempt, previous, saved_at):
    if (attempt['route'] not in ('USGS_GageStats','NOAA_NWPS_crests') or attempt['status'] != 'LOOKUP_FAILED'
            or not previous or not (previous.get('matches') or any(s.get('events') for s in previous.get('stations',[])))
            or not intact(previous['sources'])):
        return attempt
    return dict(previous, status='SAVED_EVIDENCE', saved_at=previous.get('retrieved_utc') or previous.get('saved_at') or saved_at,
                failures=attempt['failures'], retry_sources=attempt['sources'])


def replay_search(attempt, location):
    route=attempt['route']
    if route not in ('USGS_GageStats','NOAA_NWPS_crests') or not attempt.get('sources'):
        return attempt
    state=attempt.get('last_search',dict(status=attempt.get('status'),failures=attempt.get('failures',[])))
    key = 'matches' if route == 'USGS_GageStats' else 'stations'
    if not intact(attempt['sources']):
        return {**attempt, key: [], 'status': 'SOURCE_CHANGED', 'last_search': state,
                'failures': ['Restore the saved raw response or retry this public search.']}
    result=dict(attempt,**state)
    result.pop('last_search',None)
    if not location or state['status']=='LOOKUP_FAILED':
        return result
    result[key]=[]
    for source in attempt['sources']:
        url=source.get('url','')
        station=url.removeprefix(GAGESTATS) if route=='USGS_GageStats' else url.removeprefix(NWPS+'/')
        pattern=r'\d{8,15}' if route=='USGS_GageStats' else r'[A-Za-z0-9]{3,10}'
        if not re.fullmatch(pattern,station):
            continue  # The NOAA bounding-box index is provenance, not an event table.
        try:
            record=read(ROOT/source['path'])
            if route=='USGS_GageStats':
                result[key].extend(dict(**row,source=source) for row in frequency_rows(record,station,location))
            else:
                row=crest_station(record,station,location,source)
                if row is not None:
                    result[key].append(row)
        except (ValueError,KeyError,TypeError,AttributeError) as error:
            message=f'{station}: {error}'
            result['failures']=list(dict.fromkeys([*result['failures'],message]))
            result['status']='PARTIAL'
    return result


def get_record(download, out, name, url, attempt):
    raw = download.get(url, 2_000_000)
    path = out / name
    path.write_bytes(raw)
    source = dict(**item(path), url=url)
    attempt['sources'].append(source)
    record = json.loads(raw)
    if not isinstance(record, dict):
        raise ValueError('Expected a JSON object from the source')
    return record, source


def separation(location, lon, lat):
    if not finite(lon) or not finite(lat) or abs(lon) > 180 or abs(lat) > 90:
        raise ValueError('Missing or invalid gauge coordinates')
    return distance_m(location['latitude'], location['longitude'], lat, lon)


def frequency_rows(record, station, location):
    if record.get('code') != station or record.get('agencyID') != 1:
        raise ValueError('GageStats station or agency does not match the requested USGS station')
    if not isinstance(record.get('statistics'), list):
        raise ValueError('GageStats statistics table is unavailable')
    geometry = record.get('location') or {}
    if geometry.get('type') != 'Point':
        raise ValueError('GageStats station location is not a point')
    lon, lat = geometry['coordinates'][:2]
    distance = separation(location, lon, lat)
    if distance > RADIUS_M:
        return []
    rows = []
    for statistic in record['statistics']:
        if not isinstance(statistic, dict):
            raise ValueError('Unexpected GageStats statistic row')
        group = statistic.get('statisticGroupType') or {}
        kind = statistic.get('regressionType') or {}
        match = re.fullmatch(r'(WPK|PK|RPK)(1|0_5|0_2)AEP', kind.get('code') or '')
        if group.get('code') != 'PFS' or not match:
            continue
        unit = (statistic.get('unitType') or {}).get('abbreviation')
        factor = {'ft^3/s': 1, 'm^3/s': 1/.3048**3}.get(unit)
        value = statistic.get('value')
        citation = statistic.get('citation') or {}
        if not factor or not finite(value) or value <= 0 or not citation.get('title'):
            continue
        rows.append(dict(period=PERIODS[match[2]], value=value*factor, raw_value=value, unit=unit,
                         method=match[1], statistic_id=statistic.get('id'), code=kind['code'],
                         station=station, name=record.get('name'), distance_m=round(distance, 1),
                         citation_id=statistic.get('citationID'), citation=citation['title'],
                         comments=statistic.get('comments'), preferred=statistic.get('isPreferred'),
                         regulated=record.get('isRegulated')))
    return rows


def published_frequency(location, out, download, inventory):
    attempt = dict(route='USGS_GageStats', url='https://streamstats.usgs.gov/docs/gagestatsservices/', status='NO_RECORDS', retrieved_utc=utc(),
                   sources=[], matches=[], failures=[])
    if inventory['status']=='UNAVAILABLE':
        attempt.update(status='LOOKUP_FAILED', failures=list(inventory['failures']))
        return attempt
    stations = inventory['stations'][:STATION_LIMIT]
    for row in stations:
        site = row['station']
        if not re.fullmatch(r'\d{8,15}', site):
            continue
        url = GAGESTATS + site
        try:
            record, source = get_record(download, out, 'gagestats_'+site+'.json', url, attempt)
            for stat in frequency_rows(record, site, location):
                attempt['matches'].append(dict(**stat, source=source))
        except HTTPError as error:
            if error.code != 404:
                attempt['failures'].append(f'{site}: {error}')
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            attempt['failures'].append(f'{site}: {error}')
    if attempt['failures']:
        attempt['status'] = 'PARTIAL' if attempt['matches'] else 'LOOKUP_FAILED'
    else:
        attempt['status'] = 'MATCH_CANDIDATE' if attempt['matches'] else 'NO_PUBLISHED_ESTIMATE'
    return attempt


def frequency_choices(rows):
    """Keep each publication and station distinct; expose all methods in the source panel."""
    groups = {}
    for row in rows:
        key = (row['station'], row['period'], row['citation'], row.get('citation_id'))
        groups.setdefault(key, []).append(row)
    for options in groups.values():
        for method in ('WPK','PK','RPK'):
            found = [r for r in options if r['method']==method]
            if found:
                yield from found
                break


def crest_rows(record):
    flood = record.get('flood') or {}
    crests = flood.get('crests') or {}
    if not isinstance(crests, dict):
        raise ValueError('Unexpected NOAA crest table')
    events = []
    seen = set()
    for category in ('historic','recent'):
        records = crests.get(category) or []
        if not isinstance(records, list):
            raise ValueError('Unexpected NOAA crest series')
        for row in records:
            if not isinstance(row, dict):
                raise ValueError('Unexpected NOAA crest row')
            when = row.get('occurredTime')
            if not isinstance(when, str) or not re.match(r'^(?:18|19|20)\d\d-\d\d-\d\d', when):
                continue
            stage, flow = row.get('stage'), row.get('flow')
            stage = stage if finite(stage) and stage > -999 and flood.get('stageUnits') else None
            flow = flow if finite(flow) and flow >= 0 and flood.get('flowUnits') else None
            if stage is None and flow is None:
                continue
            event = dict(date=when, stage=stage, stage_unit=flood.get('stageUnits'),
                         flow=flow, flow_unit=flood.get('flowUnits'), old_datum=row.get('olddatum'),
                         qualifier=row.get('preliminary'))
            key = tuple(event.values())
            if key not in seen:
                events.append(event)
                seen.add(key)
    return sorted(events, key=lambda event:event['date'], reverse=True)


def crest_station(record, lid, location, source):
    if record.get('lid') != lid:
        raise ValueError('NOAA gauge identifier changed')
    distance=separation(location,record.get('longitude'),record.get('latitude'))
    if distance<=RADIUS_M:
        return dict(lid=lid,name=record.get('name'),usgs_id=record.get('usgsId'),
                    distance_m=round(distance,1),events=crest_rows(record),source=source)


def historic_crests(location, out, download):
    bounds = bbox_for(location['latitude'], location['longitude'], RADIUS_M)
    url = NWPS+'?'+urlencode(dict(zip(('bbox.xmin','bbox.ymin','bbox.xmax','bbox.ymax'), bounds), srid='EPSG_4326'))
    attempt = dict(route='NOAA_NWPS_crests', url=url, retrieved_utc=utc(), status='NO_RECORDS', stations=[], sources=[], failures=[])
    try:
        data, _ = get_record(download, out, 'nwps_gauges.json', url, attempt)
        if not isinstance(data.get('gauges'), list):
            raise ValueError('Missing NOAA gauges list')
        nearby = {}
        for row in data['gauges']:
            lid = row.get('lid') or ''
            if re.fullmatch(r'[A-Za-z0-9]{3,10}', lid):
                try:
                    distance = separation(location, row.get('longitude'), row.get('latitude'))
                except ValueError as error:
                    attempt['failures'].append(f'{lid}: {error}')
                    continue
                if distance <= RADIUS_M:
                    nearby[lid] = distance
    except (OSError, TypeError, KeyError, ValueError, AttributeError) as error:
        attempt.update(status='LOOKUP_FAILED', failures=[str(error)])
        return attempt
    for lid in sorted(nearby, key=nearby.get)[:STATION_LIMIT]:
        try:
            record, source = get_record(download, out, 'nwps_'+lid+'.json', NWPS+'/'+lid, attempt)
            row=crest_station(record,lid,location,source)
            if row is not None:
                attempt['stations'].append(row)
        except (OSError, TypeError, KeyError, ValueError, AttributeError) as error:
            attempt['failures'].append(f'{lid}: {error}')
    has_events = any(row['events'] for row in attempt['stations'])
    if attempt['failures']:
        attempt['status'] = 'PARTIAL' if attempt['stations'] else 'LOOKUP_FAILED'
    else:
        attempt['status'] = 'CANDIDATES' if has_events else 'NO_RECORDS'
    return attempt
