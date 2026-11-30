"""Check archived public originals and relate their quantities to the existing frozen events."""
import argparse
from datetime import time
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PDFS = {
    'EastFork_82_359.pdf': 'd0489f340921a87db7d290d4a4cea61a0c1c30b9afa4638dabb7869f333f0ab7',
    'WA_inventory_89_380.pdf': '088abc32c5f46f8d56242d447b8066e177b0bbeebd602eb3f75b9b197d749305',
    'Mercer_OFR_95_137.pdf': '088197da75c2acb30a6f0329e237d65e9f3c07881e326c49a6ab713b8af67165',
    'NewMadrid_PP1798E.pdf': 'f64a2a999dd815ca1bd115c649234618f46f8b006a95c69afed254d01a505b80',
}
# Visually transcribed from OFR 82-359 tables 5 and 13. Axes use publication local time.
HOURLY = {'JUN12': (12, [30.4, 30.6, 30.7, 30.7, 30.6, 30.4, 30.1]),
          'JUN20PM': (14, [24.5, 25.0, 25.4, 25.6, 25.4, 25.0, 24.4])}
AREAS = {'JUN12': ('17:00', 25.08, 31.52), 'JUN20PM': ('15:35', 23.21, 26.91)}


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def visit(source):
    collection = load(source)
    if len(collection['features']) != 1 or collection['numberReturned'] != 1:
        raise ValueError(f'Check the dated USGS query in {source.name}')
    row = collection['features'][0]['properties']
    if (row['monitoring_location_id'] != 'USGS-12119800' or
            row['field_visit_id'] != '4aa596fd-ed50-e0ac-e053-0100007fd917' or
            not row['time'].startswith('1951-02-02T')):
        raise ValueError('Unexpected historical station, visit or date')
    return row


def elk_visit(folder):
    visit_id = '8a6c1b28-0e98-7412-e053-0100007fbdf2'
    def rows(collection):
        data = load(folder / f'Elk_{collection}.json')
        if any(link.get('rel') == 'next' for link in data.get('links', [])):
            raise ValueError('Retrieve the complete visit before checking channel coverage')
        return [f['properties'] for f in data['features'] if
                f['properties']['field_visit_id'] == visit_id and
                f['properties']['monitoring_location_id'] == 'USGS-06424000']
    totals = [r for r in rows('field-measurements') if r['reading_type'] == 'Discharge' and r['parameter_code'] == '00060']
    channels = rows('channel-measurements')
    names = {r['channel_name'] for r in channels}
    if (len(totals) != 1 or names != {'North Culvert','Middle Culvert','South Culvert','Road Overflow'}
            or len(channels) != len(names)):
        raise ValueError('Review the visit and each component before comparing the records')
    total = totals[0]
    if (total['unit_of_measure'] != 'ft^3/s' or float(total['value']) != 232 or
            total['observing_procedure'] != 'Mixed' or not total['time'].startswith('2019-05-28T')):
        raise ValueError('The total measurement or its method changed')
    components = {}
    for r in channels:
        if r['channel_flow_unit'] != 'ft^3/s' or r['time'] != total['time'] or r['measurement_number'] != '238':
            raise ValueError('Verify local units, timestamp and measurement number')
        components[r['channel_name']] = dict(cfs=float(r['channel_flow']), method=r['channel_measurement_type'],
                                              deployment=r['measurement_type'])
    road = components['Road Overflow']
    if road != {'cfs':1.54,'method':'point_velocity','deployment':'Wading'}:
        raise ValueError('Recheck the direct road measurement in the original visit')
    return dict(site='USGS-06424000', visit=visit_id, time=total['time'], reported_total_cfs=float(total['value']),
                reported_total_method=total['observing_procedure'],components=components,road_uncertainty_cfs=None,
                status='DIRECT_ROAD_MEASUREMENT_FOUND', model_validation='PENDING_GEOMETRY_TOTAL_AND_UNCERTAINTY')


def review(folder):
    hashes = {name: digest(folder / name) for name in PDFS}
    if hashes != PDFS:
        raise ValueError('Historical PDF edition changed. Check the printed tables again.')
    surveys = load(HERE / 'event_edges.json')['data']
    events = {r['id']: r for r in load(HERE / 'event_geometry.json')['events']}
    checks = []
    for row in surveys:
        event = row['event']
        start, series = HOURLY[event]
        clock = time.fromisoformat(row['time'])
        hours = [clock.hour] if not clock.minute else [clock.hour, clock.hour + 1]
        if min(hours) < start or max(hours) >= start + len(series):
            raise ValueError('Survey time outside the transcribed hourly series')
        item = dict(event=event, rs=row['rs'], local_time=row['time'], survey_page=row['page'],
                    modeled_q_m3s=events[event]['q_m3s'], registered_flow_time=events[event]['flow_time'],
                    rated_q_at_rs0000=[{'hour': h, 'm3s': series[h-start]} for h in hours])
        if row['rs'] == '301':
            occupation, main, total = AREAS[event]
            if occupation != row['time']:
                raise ValueError('Section 0301 occupation changed')
            item.update(main_area_m2=main, combined_area_m2=total, secondary_area_m2=round(total-main, 2))
        checks.append(item)
    station_file = folder / 'Valley_1951.json'
    channel_file = folder / 'Valley_channel-measurements.json'
    station, channel = visit(station_file), visit(channel_file)
    if (station['parameter_code'] != '00060' or station['unit_of_measure'] != 'ft^3/s' or
            channel['channel_flow_unit'] != 'ft^3/s' or channel['channel_name'] != 'Imported Channel 1' or
            float(channel['channel_flow']) != 22 or float(station['value']) != 22):
        raise ValueError('Recheck the electronic record and its channel attribution')
    hashes.update({p.name: digest(p) for p in (station_file, channel_file)})
    elk=elk_visit(folder)
    for name in ('Elk_channel-measurements.json','Elk_field-measurements.json'):
        hashes[name]=digest(folder / name)
    return dict(source_sha256=hashes, elk_creek=elk, east_fork=dict(occupations=checks,
                june12_direct=dict(rs='0000', local_time='16:25', whole_q_m3s=33.22,
                                   sampling_subwidth_q_m3s=30.04, source='OFR 82-359, table 3'),
                status='PENDING_LOCAL_EVENT_CONTROL_AND_COVERAGE'),
                mercer=dict(historical_station=station['monitoring_location_id'], visit=station['field_visit_id'],
                            printed_station_cfs=21.5, digital_station_cfs=float(station['value']),
                            digital_channel=channel['channel_name'], status='CROSSING_IDENTITY_UNCONFIRMED',
                            independent_road_cfs=None),
                new_madrid=dict(source='PP 1798-E, table 4', upper_breach_measurements_cfs=[352000,382000],
                                interior_split_cfs=None, status='NO_INTERIOR_FLOW_PAIR'),
                solver_runs=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('originals', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = review(args.originals)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
