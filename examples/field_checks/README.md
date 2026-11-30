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
