# Pagosa stepped demonstration acceptance

[简体中文](PAGOSA_DEMO_ACCEPTANCE_CN.md) · [Presenter’s guide](PAGOSA_DEMO_EN.md)

On 4 December 2026, a new Windows session, 9458df9b, was operated through all 34 browser checkpoints. Each explicit start produced one step and its receipt. Nine independent native HEC-RAS runs covered the baseline, two geometry revisions, four single-factor boundary trials and two nested spacing levels. The model was rebuilt from the FEMA tables, source hydrography, road crossings and actual USGS terrain. The previously acquired aerial mosaic was verified from its acquisition record.

| Operator experiment | Observed behavior |
|---|---|
| Increase the first width cap from 1,800 to 2,000 ft, save and reload | The cap survived reload and no calculation started |
| Increase the high downstream slope multiplier from 1.25 to 1.30 | The trial’s native Model.f01 contained Dn Slope=0.01720680 versus 0.01323600 in the recommended edition |
| Request an 8% map margin | The console stopped before cartography and explained the limit of the aerial coverage |
| Restore a 4% margin, set 3 ft source contours, switch languages | Both values survived the switch. QGIS exported the layouts, with scale-dependent contour thinning |
| Reopen at the report step | The first-page sensitivity interpretation was corrected. Reports and packages were rebuilt against the same native HDF |

## Native results

| Geometry | Sections | Native warnings | Wet ends |
|---|---:|---:|---:|
| Baseline | 32 | 98 | 56 |
| First revision | 32 | 23 | 8 |
| Second revision | 32 | 19 | 0 |

The second revision is the preferred conditional screening edition among the three tested. All 32 sections carried 15,030 cfs. Upstream and downstream stages were 7086.201 and 7071.740 ft NAVD88. The minimum dry-end margin was approximately 0.15 ft. Against the baseline, the largest matched stage change was −3.172 ft at RS 2400. The largest side-flow share shift was +23.20 percentage points on the right at RS 900. Independent lateral-flow evidence is pending.

The four tested normal-depth slope changes yielded identical stages at the 32 common stations. This finding applies to the tested slopes. Observed tailwater and bridge backwater remain unconstrained. Six of 31 intervals were refined, increasing the count from 32 to 38 to 50 sections. The first level produced a maximum signed difference of +0.330 ft at RS 700 and three wet ends. The second produced −1.274 ft at RS 600 and twelve wet ends. Both exceed the 0.10 ft screening threshold. The selected geometry also has critical-control messages at RS 700 and RS 100. Prioritize submerged bed surveys, paired event stage/discharge records, downstream water levels and observed floodplain conveyance before design use.

## Handoff checks

Both packages include a bilingual choice of short HTML explanations covering the adopted inputs, geometry comparisons, boundary response, refinement and next surveys. The English and Chinese detailed reports each contain 19 pages. Run identity, HDF fingerprints, report fingerprints, QGIS layout identity and native map references were checked. The Minimal package contains 26 files and Complete contains 103. The evidence grade remains EVIDENCE_REQUIRED. Field accuracy, independent human comprehension and deployment on a second workstation remain open.

The final folders are runs/pg_demo/9458df9b/32_41/packages/{Minimal,Complete}. The final receipt is 34_43/receipt.json within the session. The selected native run is 20261204T092418_aa61205fe8 with HDF SHA-256 5cbc3ea6b6536fdfb2c022b5dc3ff609bd803990348dcb140ff5abcba257f668.
