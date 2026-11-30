# Match a measurement to a steady event

[简体中文](FIELD_QUALIFICATION_CN.md)

1. Before computing, register the event and profile, interior section or crossing, purpose, observation window with UTC offsets, tolerance and its basis. Keep boundary observations and calibration events distinct from independent checks.
2. Save the registration. In the feasibility panel, expand the discharge record control and select the saved event. Upload one complete approved USGS discharge GeoJSON or an original UTF-8 CSV with the columns `station,time,discharge,unit`. Supply one station, timestamps with UTC offsets and cfs or m3/s.
3. Specify the signed gauge-to-section lag (positive for downstream propagation), reach travel time, largest acceptable sample gap, permitted percentage deviation from the profile flow, and the transfer basis. Use a representative gauge. A lag alone cannot account for a major tributary, diversion or storage.
4. The software looks back one reach travel time from the start of the observation window, after translating it to gauge time. It includes the samples bracketing both ends. Inspect the station, interval and discharge range. A gap or rising/falling flow beyond the declared limits leaves the comparison pending.
5. Stage comparisons still require an interior reading, common datum, measurement uncertainty and separate measured discharge at the registered times. A photographed wet road can document occurrence. For a discharge in cfs, supply a direct, independently measured roadway share. Legacy sealed scores retain their original protocol.

Before solving, the feasibility panel uses the planned profile discharge. After solving, read the comparison station in the results and reports. Stage and overbank checks use the registered cross section. Road flow and overtopping use total discharge at the culvert approach. A missing native section discharge leaves the check pending even when the planned value agrees with the gauge.

## Same-machine software release

Use a clean isolated checkout. Create a private JSON object with exactly six keys: `events` (registered East Fork score.json), `bed` (East Fork survey), `mercer` and `wisconsin` (published crossing originals), `new_madrid` (sealed native and stage manifest), and `pagosa_resume` (interrupted/resumed boundary run). Each value contains `path` relative to the manifest or absolute and `sha256` from the frozen original. Restore the corresponding project and native files at their registered checkout-relative paths. If the engine has changed since the original forecast, place the original engine files in `registered_code/ras_workflow/` beside the East Fork score.json. Replay verifies those historical bytes and reads the native result with the current software.

Run `python scripts/release_check.py --midway-fixture PRIVATE.json --edition-fixtures EDITIONS.json --field-fixture FIELD.json`. The standard release verifies paired packages, native identities, both report languages and historical field decisions. `--field-only --field-fixture FIELD.json` runs the field subset. For signed distribution, pass the complete release.json to `software_release.py build --qualification` and use `verify --require-qualification` at receipt. The attestation identifies the software commit, measured tool versions and evidence fingerprints. Engineering approval, human acceptance and cross-machine acceptance are separate.

## Two field leads

The Colorado River 1996 controlled release has stage, flow, dye-tracer travel and surveyed bed records. Verify event-specific left/right water-edge positions and survey uncertainty before awarding floodplain coverage. [USGS original](https://pubs.usgs.gov/of/1997/0224/report.pdf)

The 2021 canyon survey includes 578 total-station water-edge positions and reports accuracy, but it describes the 2021 survey discharge. Keep those observations associated with their own event. [USGS survey](https://pubs.usgs.gov/publication/sir20265010/full)

Table 10 of the FHWA low-water crossing guide uses hydraulic calculations for over-road flow. A field measurement of the roadway component, with the independent total and timing, remains outstanding. [Transportation research report](https://rosap.ntl.bts.gov/view/dot/74710/dot_74710_DS1.pdf)
