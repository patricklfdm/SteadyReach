# From a model input to an engineering decision

[简体中文](ENGINEERING_DECISIONS_CN.md) · [Getting started](GETTING_STARTED_EN.md) · [Field coverage and survey priorities](FIELD_COVERAGE_EN.md) · [Operations](OPERATIONS_EN.md)

## Before a run

Open **Input decisions and field requests** in model preparation. Resolve contradictions first. Expand a group to inspect its fields and open the underlying input, source and candidate values. If a field needs a site record, export its request list. Opening the editor keeps the selected candidate pending. Save the intended values and explicitly confirm the run on the review page.

A field-return edition compares each input with its confirmed parent. The decision list shows affected fields and the number of confirmations carried forward. A return that adds evidence can leave every hydraulic value unchanged. If the parent confirmation cannot be verified, the workflow opens a full review.

## Follow the main issue to an edition decision

After a boundary batch, open **Choose an edition or pause this review**. The recommendation identifies the run, tested boundary, peak stage change and stations exceeding the project threshold. Choose **Wait for field records** if the intended use depends on those stages. For internal diagnosis you can explicitly retain this run and pass on its limitations. An outlet record should identify the event flow, section and vertical datum before the affected stages are reassessed.

When comparable runs give materially different overbank flow shares, read the shares and water levels at the same section. Keep the previous geometry as a working reference while checking the floodplain opening, adjacent sections and any measured event flow split. Open the selected edition and refresh reports and delivery. Both full reports and the recipient guides identify the chosen run and carry the evidence behind the choice. Review the selection again when the boundary trial evidence changes.

Under **Hydraulic review → Original calculation and revision tools**, read **Working edition and next action**. It identifies the first task, its location, and any endpoint checks that can proceed while waiting for records. Expand **Run evidence and remaining conditions** for the parent investigation and current controls. When keeping the baseline, select **Open selected baseline** in the revision before refreshing its reports and handoff.

For an invert, outlet control or overbank opening, select **Download survey task**. Read `Read_me.txt` and open `Survey_locations.geojson` in GIS to locate the search area. Fill the available rows in `Field_values.csv` using the listed station or profile order. Keep the edition identifiers. Include the original record, date, datum, method and available accuracy for measurements. Mark trial values `assumed`. Choose **Import returned measurements**, preview the changes, then confirm them in a separate edition. A changed section can reopen its banks. A known outlet stage can reopen its boundary type. Verified parent confirmations carry forward. The offline handoff offers the same download for the survey team.

In Results, expand **Follow this issue through edition selection** and choose **Track this issue** to bind the question to the source run. Request evidence or pause. Review the returned worksheet and original records, check the affected inputs in a separate revision, then confirm the calculation. Preparation, confirmation and reporting retain the original question and run ID. Identify an unmeasured perturbation as an assumption.

Compare the affected controls and explicitly choose the working revision, retain the previous run or wait for records. Refresh reports and delivery from the existing calculation after choosing a working edition. Open a selected baseline through the edition choice to transfer its files. Quote revision differences only at listed common centers. Added, removed, shifted and unverified stations limit reach-wide comparisons. Engineering review of a mixed-flow reach requires separate upstream and downstream perturbations covering the native sections for each requested profile. Results and the section atlas identify affected locations. Verify the event boundary before citing a sensitive stage.

## After a run

**Next step** on Summary follows the automatic recommendation. To investigate the original run, read **Do this first** under **Hydraulic review → Original calculation and revision tools**. The bilingual technical reports and offline handoff include the same advice for the selected evidence snapshot. Refresh the reports and delivery after adding observations or a study. Compare the run identifiers before sending a package.

| What the evidence shows | What to do |
| --- | --- |
| Fewer warnings but a larger absolute error against the same independent reading | Retain the reference for that observation. Verify the datum, geometry and boundary control before selecting the revision. |
| A section-spacing series meets its threshold while an observed stage exceeds the project limit | Check the event time, datum tie and outlet level. Obtain local underwater geometry or flow-split evidence where it can distinguish competing explanations. |
| A revision moves appreciable discharge onto a floodplain and changes water levels | Trace the route across adjacent sections and openings. Check the banks or survey the controlling section before adopting it. |
| Numerical criteria look satisfactory but observations have undocumented accuracy | Limit screening to the registered flows, locations and reach. Request the measurement accuracy before field validation. |

The responsible engineer sets the intended use and its thresholds. Release for design requires a separate engineering decision.

## Workload and support

Under **Reports and maps**, open the pilot timing panel and choose **Show measured workload**. Successful action receipts describe interactions. Repeated confirmations refer to the same recorded confirmation identity. Machine-task time, solver compute time, engineering time and external wait are separate measurements and can overlap. Unrecorded times and historical confirmation identities appear as unmeasured.

Open **Project diagnostics**, or use the button beside a failed request. Preview the category, edition, software fingerprint and registered result identity, then download the JSON if you want to share it. If a returned worksheet belongs to another calculation, download the current worksheet and reconcile the source against its station order and datum. For a QGIS timeout, open **Reports and maps** and regenerate the delivery from the saved hydraulic result. Verify both package manifests and the selected run before transfer.

An administrator can inspect an existing signed upgrade or rollback by running `python scripts/deployment.py support --control <control-folder> --token <migration-token>` with the environment for SteadyReach. This checks the active checkout, registered project inventory and retained backup. Use the [operations guide](OPERATIONS_EN.md) for the actual switch and rollback commands.
