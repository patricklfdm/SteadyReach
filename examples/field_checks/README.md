# Independent stage and barrel-depth checks

[简体中文](README.zh-CN.md) · [Field coverage](../../docs/FIELD_COVERAGE_EN.md)

## Same-season East Fork and native Mercer Creek replay

Download the three original PDFs in command-line order. The [1980 East Fork survey](https://pubs.usgs.gov/of/1982/0360/report.pdf) gives the bed at one-metre transverse intervals. The [1980 event tables](https://pubs.usgs.gov/of/1982/0359/report.pdf) give event flow and paired stage readings. The [USGS Mercer Creek crossing example](https://pubs.usgs.gov/wri/1998/4166/report.pdf) gives the 30-inch pipe, invert elevations, current-meter discharge and high-water marks.

In a checkout with HEC-RAS configured, use a new output directory for each registration. Supply paths to the downloaded PDFs under the names you used locally.

```powershell
python examples/field_checks/event_replay.py freeze status/event_trial EastForkSurvey.pdf EastForkEvents.pdf Mercer.pdf
python examples/field_checks/event_replay.py predict status/event_trial
python examples/field_checks/event_replay.py score status/event_trial
```

Registration fingerprints the inputs, original transcriptions and numerical limits. Predictions are sealed in five native projects before scoring. Residuals below are modeled minus observed. All elevations and residuals listed here are in feet.

| Case | Comparison | Evidence still needed |
| --- | --- | --- |
| East Fork, June 12, 1980, 30.6 m³/s | With the June 12 survey and fixed n = 0.035, RS 301 and 421 residuals are −0.010 and +0.162. All four measured sections have submerged ends. This event was previously exposed. | Extend the survey to flood limits and document the combined vertical uncertainty and timing of the flow and stages. |
| East Fork, June 20 evening, 24.5 m³/s | Reserved later pulse with the same bed and roughness. Residuals are −0.048 and −0.012. RS 301 and 421 still have submerged ends. Maximum spacing differences for 4 → 7 → 13 sections are 0.0254 and 0.0049. | The 0.30-ft station and 0.10-ft numerical limits are diagnostic. Intermediate sections are interpolated. A different event, Q100 and floodplain discharge each need their own support. |
| Mercer Creek, 21.5 cfs | Prescribe the 8.14-ft tailwater. Two plausible beveled entrances both yield 8.723 ft at the approach, compared with the 8.65-ft high-water mark, a +0.073-ft residual against a 0.15-ft diagnostic limit. | Tie approach, exit and road geometry to the event and quantify vertical uncertainty. The assumed 12-ft crest and transferred exit section are diagnostic. Road wetting, road discharge and flow-split balance are unresolved. The original publication's 8.68 ft is a separate CAP calculation. |

For a disposable saved Pagosa revision with all four endpoint trials, run `python scripts/missing_boundary_handoff.py PROJECT_ID status/single_boundary`. The release check adjusts one endpoint, authenticates three previously computed cases, computes the missing case and verifies a diagnostic handoff in both languages. It preserves the engineering recommendation to await field evidence.

## Earlier field comparisons

These are two historical field comparisons within the local 1D steady workflow. They answer different questions. The first uses a native HEC-RAS water-surface profile. The second tests partially full pipe hydraulics against measured interior depth. Its result has no headwater or roadway-flow rating.

| Record | Prediction inputs | Independent comparison |
| --- | --- | --- |
| East Fork River, Wyoming, 12 June 1980 | Four surveyed sections from 21 May 1979, the 1979 calibration n of 0.035, the published event discharge of 30.6 m³/s at station 0000 and the average of the two outlet gages at RS 220. | The two interior gage pairs at RS 301 and 421, tables 49–50. Exclude the forcing at RS 220 and report upstream RS 516 separately. Station labels here are source chainages in metres. Native elevations and residuals are in feet, NGVD29. [Event original](https://pubs.usgs.gov/of/1982/0359/report.pdf) · [Geometry original](https://pubs.usgs.gov/of/1980/1190/report.pdf) |
| Morrison Gulch, South Quarry Road, California, historical crossing | One 5 ft circular corrugated steel pipe, length 50 ft, 1% slope. Freeze n = 0.028 from the 6.7 cfs row of table 5-1. Apply the customary-unit Manning equation to the locally uniform portion of the barrel. | Report both higher discharges, 11.9 and 17.3 cfs. The depth at each higher discharge and its event-specific n stay out of prediction. Tables 3-2 and 5-1 identify the structure and measurements. [Field report](https://www.fs.usda.gov/biology/nsaec/fishxing/fplibrary/Lang_2004_Improving_stream_crossing_for_fish_passage_FINAL.pdf) |

### Reproduce on Windows

Use a checkout with a configured HEC-RAS solver. Download the three originals linked in the table. Replace the PDF paths below and use a new output directory for each independent prediction. A freeze checks the PDFs by SHA-256 and registers the protocol, station roles, tolerance, transcriptions and runner. Predict reads the outlet, geometry, discharge and frozen roughness. Score reads the withheld records, reopens the native HDF and cross-checks the predictions. The numeric observations are public, so the check is a preregistered replay of historical records.

```powershell
.\.venv\Scripts\python.exe examples/field_checks/check.py freeze status/field_trial "C:\Survey\EastFork1980.pdf" "C:\Survey\EastForkGeometry1979.pdf" "C:\Survey\Lang2004.pdf"
.\.venv\Scripts\python.exe examples/field_checks/check.py predict status/field_trial
.\.venv\Scripts\python.exe examples/field_checks/check.py score status/field_trial
```

### Read the result

Open `score.json` for station or flow, signed error (computed minus observed), threshold and status. `model/Model.prj` opens the river calculation. The local schematic grid supports a station-based comparison only. Preserve the registration, prediction, execution, native files and score together.

* **River.** RS 301 and 421 had signed errors of −0.022 and +0.125 ft against the frozen 0.30 ft threshold. Each of the four sections had at least one wet end. The high-flow result is diagnostic. The original event table gives no combined measurement uncertainty at these locations. The companion survey describes probable gage-datum accuracy of ±0.005 m and high-stage reading increments up to 0.01 m. These describe different error components. Also check the secondary channel reported at RS 301 and the 1980 survey before revising the historical bed or extending the transects. [Same-year survey, measurement methods](https://pubs.usgs.gov/of/1982/0360/report.pdf)
* **Pipe.** The predictions had signed depth errors of −0.071 and +0.078 ft against the frozen 0.15 ft threshold. The measurement uncertainty remains unspecified. Appendix A gives approach sections and profiles in figures. A full crossing check still needs consistent survey datums connecting the geometry, event water levels and road control. A road-flow claim also needs independent split discharge. The historical pipe was replaced in 2001. [Authors’ report, appendix A-22 to A-25](https://h2odesigns.com/wp-content/uploads/2014/11/NMFS_Final_Report_and_Appendices2004.pdf)

Both thresholds were selected for these replay questions. Meeting a numerical threshold leaves all independent field, coverage and intended-use conditions in effect.

## Replay the side-by-side field audit

After scoring the same-year event runs, execute the following in that checkout. The audit verifies the registered inputs and native results, then writes a 16-row bank worksheet and a crossing assessment. Preserve the source editions and the original score. See [Field coverage](../../docs/FIELD_COVERAGE_EN.md).

```powershell
.\.venv\Scripts\python.exe examples/field_checks/coverage_replay.py status/events C:\Survey\EastForkBed1980.pdf C:\Survey\Mercer.pdf C:\Survey\Wisconsin.pdf status/field_coverage
```

### Timed field review

Use the same sealed event directory and original PDFs as the preceding coverage replay. Run `examples/field_checks/bank_replay.py` with the same five arguments. It produces the original-axis input for the bank-survey panel, a per-bank task CSV and an auditable JSON comparison with the native section ends.

The same-host release check also takes a sealed New Madrid replay and the receipt of a paused and resumed four-case Pagosa boundary batch. In an isolated checkout run `python scripts/check_timed_field_release.py --help` for the file arguments. Keep the project paths and native-file fingerprints from those receipts. The command checks the blind stages, prepares one changed Pagosa trial when needed, verifies the remaining cached cases, and reads both packages and both report languages. Use the release output directory for retries. [Field review instructions](../../docs/FIELD_COVERAGE_EN.md)

## Historical originals and their limits

* **East Fork.** At RS 0301 the June 12 17:00 survey gives 25.08 m² in the main channel and 31.52 m² including the secondary channel. On June 20 at 15:35 those areas were 23.21 and 26.91 m². Table 13 excludes shallow overbank water. The differences identify a wetted secondary channel on both visits. Measuring the flow carried by either bank requires additional evidence. Table 3 gives a direct 33.22 m³/s at RS 0000 at 16:25 on June 12. Table 5 gives hourly rating-derived flows there. The frozen June 12 event used 30.6 m³/s at 12:30. Retain the measurement location, time and method with each value. To verify the full flood width, recover outer survey control, both wetted limits, measurement uncertainty and the flow during each occupation. [USGS OFR 82-359, tables 3, 5 and 13](https://pubs.usgs.gov/of/1982/0359/report.pdf)
* **Mercer Creek.** The printed North Branch Mercer Creek (Valley Creek) station inventory lists 21.5 cfs on February 2, 1951. For the same station and date the digital USGS record gives 22.0 cfs and one entry named “Imported Channel 1.” Neither establishes a physical match to the published culvert example or records a roadway share. Retain both originals. Seek the structure location, dated approach/tailwater readings with survey control, crest profile and directly measured road flow. [Station inventory, p. 121](https://pubs.usgs.gov/of/1989/0380/report.pdf) · [USGS visit](https://api.waterdata.usgs.gov/ogcapi/v0/collections/field-measurements/items?monitoring_location_id=USGS-12119800&datetime=1951-02-01%2F1951-02-04&limit=10&f=json) · [Channel detail](https://api.waterdata.usgs.gov/ogcapi/v0/collections/channel-measurements/items?monitoring_location_id=USGS-12119800&datetime=1951-02-01%2F1951-02-04&limit=10&f=json) · [Culvert example](https://pubs.usgs.gov/of/1995/0137/report.pdf)
* **New Madrid.** The two upper-breach measurements of 352,000 and 382,000 cfs document inflow at the breach. Table 4 gives no independent split for the reach between h17 and h21. The held-out stage score and engineering stop remain in effect. [USGS PP 1798-E, table 4](https://pubs.usgs.gov/pp/1798e/pdf/pp1798e.pdf)

**Elk Creek, South Dakota.** USGS visit 238 on May 28, 2019 records 1.54 cfs across the road by wading and point velocity. The same visit lists 16.2, 13.9 and 200 cfs for the north, middle and south culverts. The south measurement has method “Other”; the published total of 232 cfs has method “Mixed.” Recover the crossing survey and road uncertainty before comparing a registered model. Save these two additional originals as `Elk_channel-measurements.json` and `Elk_field-measurements.json` for the replay. [USGS channel measurements](https://api.waterdata.usgs.gov/ogcapi/v0/collections/channel-measurements/items?monitoring_location_id=USGS-06424000&datetime=2019-05-28T00%3A00%3A00Z%2F2019-05-28T23%3A59%3A59Z&limit=100&f=json) · [Visit totals and stages](https://api.waterdata.usgs.gov/ogcapi/v0/collections/field-measurements/items?monitoring_location_id=USGS-06424000&datetime=2019-05-28T00%3A00%3A00Z%2F2019-05-28T23%3A59%3A59Z&limit=100&f=json)

For an offline replay, save the four linked PDFs as `EastFork_82_359.pdf`, `WA_inventory_89_380.pdf`, `Mercer_OFR_95_137.pdf` and `NewMadrid_PP1798E.pdf`. Save the visit and channel downloads as `Valley_1951.json` and `Valley_channel-measurements.json` in the same directory. Run the following after the native coverage replay. The command checks PDF fingerprints and the digital visit, then pairs the eight survey occupations with the neighboring published hourly values for context.

```powershell
.\.venv\Scripts\python.exe examples/field_checks/originals_followup.py C:\Survey\originals status\field_coverage\originals.json
```
