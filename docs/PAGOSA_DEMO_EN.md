# Pagosa Springs enterprise demonstration

[简体中文](PAGOSA_DEMO_CN.md) · [Same-machine acceptance](PAGOSA_DEMO_ACCEPTANCE_EN.md)

Double-click **start_pagosa_demo.cmd** in SteadyReach. Select **New Pagosa demonstration** or open a completed session to present its evidence. Sessions live under runs/pg_demo. Each **Start this step** action performs one transition. The next action waits for the presenter. The site is the San Juan River between US 160 / First Street and Hot Springs Boulevard, at 37.266639° N, 107.006556° W. Both bridge structures are outside the model.

Use the configured Windows installation with HEC-RAS 7.0.1, QGIS and the PDF converter. Save and close other editable HEC-RAS projects before a live solve. The portable public-source kit contains the FEMA FIS, USGS elevation and hydrography, Census road features and acquired aerial imagery. On the presentation workstation it is in data/pagosa_demo_sources. To restore the frozen source edition, put Pagosa_public_inputs.zip under data. Step 2 checks the source inventory and fingerprints. Geometry, native solutions, exhibits and reports are generated during the demonstration.

## Operating the console

The upper panel shows the pending operation, its editable inputs and the upstream records it consumes. **Save draft** retains edits across refresh. **Start this step** applies the displayed inputs. The lower panel shows the preceding output. Use the navigation to open any completed step, inspect the exact inputs, expand station tables and view files. Opening completed steps does not trigger a calculation. **Reopen from here** preserves the previous receipts in history and starts a new branch at that step. Each dependent step then waits for a new instruction. A failure keeps the session at the affected step. The English / Chinese switch preserves current edits.

For a parameter-edit demonstration, change the first floodplain width cap from 1,800 to 2,000 ft, the high downstream slope multiplier from 1.25 to 1.30, and the exhibit contour interval from 2 to 3 ft. The map choice can be changed after all hydraulic trials.

## Presenter’s step card

| Step | Action or editable input | Inspect before proceeding |
|---|---|---|
| 01 | Confirm the address pin and Q100 screening purpose | River, upstream and downstream bridges, limits of use |
| 02 | Load the frozen public originals | Nine input files or source records and their fingerprints |
| 03 | Parse FEMA PDF pages 30 and 38 | Q100 at North Pagosa Springs Corporate Limits, 15,030 cfs, and roughness candidates |
| 04 | Intersect hydrography with roads and set the inward offset, initially 40 m | Bridge names, endpoint order, reach length and anchors |
| 05 | Clip the DEM, initially within a 750 m radius | Coverage, grid dimensions, projection, metres and NAVD88 |
| 06 | Inspect or edit internal anchors and trace the river | Channel alignment at bends and the two endpoints |
| 07 | Sample sections from terrain with an initial width cap of 800 ft | Section count, orientation and intersections |
| 08 | Allow or disable constrained section rotation | Geometric changes and unresolved conflicts |
| 09 | Review or override left/right banks by RS and specify transition coefficients | Bank table, reach lengths and proposed boundary slopes |
| 10 | Set Q, roughness and normal-depth slopes | Channel/overbank n of 0.0425/0.11 in the demonstration, assumed submerged bed |
| 11 | Freeze hydraulic inputs | Gate disposition and configuration/geometry receipts |
| 12 | Start the native baseline solve | Run ID, HDF, matched discharge, water levels |
| 13 | Inspect native diagnostics | Wet ends, critical sections, lateral-flow changes and warning export |
| 14 | Preview floodplain extensions; edit the width cap or rotation | Affected stations, sides and remaining restrictions |
| 15 | Compute the first revision | Warning and wet-end changes at the same discharge |
| 16 | Preview the next revision using the new water levels | Candidate extensions at remaining wet ends |
| 17 | Compute the second revision | Independent HDF, station stages and residual issues |
| 18 | Rank the three geometry editions | Stage and side-flow changes at common stations, recommendation |
| 19 | Reduce upstream normal-depth slope only | Applied slope and matched-station response |
| 20 | Increase upstream slope only | Maximum stage difference and affected stations |
| 21 | Reduce downstream slope only | Upstream extent of the tested tailwater response |
| 22 | Increase downstream slope only; edit the multiplier | Actual slope and common-station differences |
| 23 | Choose interval count and threshold | Included/skipped intervals, coverage and planned station counts |
| 24 | Compute the first spacing level | Common-station delta versus the recommended edition and wet ends |
| 25 | Compute the second level | Common-station delta versus level one and the 0.10 ft test |
| 26 | Explain the selection | Tested alternatives, unresolved evidence, locations for surveys |
| 27 | Generate the English and Chinese full reports and English summary | PDF/DOCX, run identity and edition comparisons |
| 28 | Set exhibit margin and contour interval | Coverage by the actual aerial image. Try 8%, then restore 4% |
| 29 | Create native RAS terrain | Terrain HDF, CRS, elevation conversion and source grid |
| 30 | Export QGIS layers and bilingual exhibits | Editable project, two layouts, PDFs and previews |
| 31 | Associate the terrain and write RAS Mapper | Model geometry, local relative references and Mapper configuration |
| 32 | Assemble Minimal and Complete | Same run and HDF, separate package manifests |
| 33 | Inspect map products | Two exhibits, editable layers, Mapper project |
| 34 | Verify and hand off | Verified files, run identity, remaining evidence and folder links |

## Handing the demonstration to an engineer

Open **Pagosa_review_EN.html** at the root of either package to explain the governing inputs, ranking, station changes, sensitivity, refinement, use limits and requested measurements. Open **HEC_RAS/Model.prj** for the native project, RAS Mapper for its spatial context, and **Graph/Exhibit_EN.pdf** for the map. **Complete** additionally contains **GIS_Project.qgz**, the bilingual exhibits, Reports and Evidence. Keep the package folder structure intact.

Terrain contours show ground elevation. Use the hydraulic section tables and profiles to discuss Q100 stage. Present the dry ends of the selected geometry alongside the wet ends and stage shifts in the refinement trials. Independent observations of bed, tailwater and floodplain behavior are still needed for hydraulic validation.
