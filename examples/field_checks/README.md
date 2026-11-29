# Independent stage and barrel-depth checks

[简体中文](README.zh-CN.md) · [Field coverage](../../docs/FIELD_COVERAGE_EN.md)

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
