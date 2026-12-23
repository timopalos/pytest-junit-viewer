# Changes

## 0.2.75

Histograms can compare runs by a cutoff date.

- Compare still offers suite-property comparison.
- Compare by Date lets the user select a cutoff date between A and B.
- Each run is split by its timestamp. Runs before the cutoff date go to A. Runs on the cutoff date and after go to B.
- The same stacked half-height A and B histograms apply.
- Comparison off restores the single full-height histogram.

### Regression

- None found after the build. Suite-property comparison still split `SN-A` and `SN-B`, and comparison off still drew one full-height histogram.

### Verification

- `python -m pytest`: 60 passed.
- Runs on 2026-12-21, 2026-12-22, and 2026-12-23 with cutoff 2026-12-22 put `run-before` in A and `run-on` plus `run-after` in B. The `measured` histogram showed A count 1 value 10 above B count 2 values 20 and 30, each chart at half height. Comparison off restored one chart at viewBox height 300.

## 0.2.74

Histograms can compare two groups of runs by a suite property.

- Compare lists suite properties found across the loaded runs, such as `serial_number`.
- After a property is selected, the tool lists that property's distinct values. Each value can be assigned to A or B.
- A includes only runs whose selected suite property has a value assigned to A. B includes only runs assigned to B.
- Each histogram draws A above B. Each of those charts is half the height of the single chart used when comparison is off.
- The split applies to shown-property histograms, custom histograms, and the `ipmi_sel` boot-step histogram, on Across runs and This run.
- Collapse, metrics, linear/log, quick query, colors, and the legend stay on the card.
- Comparison off restores the single full-height histogram.

### Regression

- None found after the build. Comparison off still drew one `measured` histogram at viewBox height 300.

### Verification

- `python -m pytest`: 59 passed.
- Two runs with `serial_number` `SN-A` and `SN-B` were assigned to A and B. The `measured` histogram showed A count 1 value 10 above B count 1 value 20. Each chart used viewBox height 150 and drew at half the previous pixel height. The `ipmi_sel` boot histogram split 22s into A and 5s into B. Comparison off restored one chart at viewBox height 300.

## 0.2.73

Each ipmi_sel property keeps its own Boot State counts.

- Properties that end in `ipmi_sel` with different prefixes, such as `H1_13.ipmi_sel` and `pcbu63-s1-mgmt.postboot.PH1_13.ipmi_sel`, are counted separately.
- A series count uses only that property's Boot State times. It does not add the other prefix.
- The shown-property histogram and the custom histogram, on Across runs and This run, use the separate counts.

### Regression

- 0.2.72 named boot series only by the transition, so two `ipmi_sel` prefixes that shared a transition were combined into one series. A sample with gaps 22s and 5s became one series with both values.

### Verification

- `python -m pytest`: 58 passed.
- Before the fix, `H1_13.ipmi_sel` held both 22 and 5, and the other prefix had no series. After the fix, each prefix showed count 1: 22s for `H1_13.ipmi_sel` and 5s for `pcbu63-s1-mgmt.postboot.PH1_13.ipmi_sel`, on the shown-property and custom histograms, Across runs and This run.

## 0.2.72

Boot State series measure each consecutive step.

- Each series is the seconds from one Boot State to the next: 2 to 3, 3 to 4, 4 to 5, 5 to 6, and any further consecutive states in the log.
- The series name shows the transition and the hex values, for example `2 -> 3 (0x0002 -> 0x0003)`.
- BIST State lines are still ignored. This still applies only to `ipmi_sel` and prefixed names.
- The shown-property histogram and the custom histogram, on Across runs and This run, use these step times, colors, and the legend.
- A saved custom histogram that already selected `ipmi_sel` uses the new step times.

### Regression

- 0.2.69 through 0.2.71 timed each later Boot State from the first Boot State, so the series showed cumulative times such as 22, 25, 26, and 28 instead of the gaps between consecutive states.

### Verification

- `python -m pytest`: 57 passed.
- The sample produced `2 -> 3 (0x0002 -> 0x0003)` 22s, `3 -> 4 (0x0003 -> 0x0004)` 3s, `4 -> 5 (0x0004 -> 0x0005)` 1s, and `5 -> 6 (0x0005 -> 0x0006)` 2s on the shown-property and custom histograms, Across runs and This run.

## 0.2.71

A custom histogram separates ipmi_sel Boot State series.

- The shown-property histogram already drew each hex series in its own color with a legend.
- A custom histogram that included `pcbu63-s1-mgmt.postboot.PH1_13.ipmi_sel` still drew one blue series named by the property, with no hex legend.
- That custom histogram now uses the same hex series, colors, and legend on Across runs and This run.
- A saved custom histogram that already selected the property draws the separated series.

### Regression

- 0.2.70 colored the shown-property ipmi_sel histogram, but the custom histogram path still plotted the property as one series and gave every boot series the same color.

### Verification

- `python -m pytest`: 57 passed.
- For `pcbu63-s1-mgmt.postboot.PH1_13.ipmi_sel`, Across runs, This run, the shown-property histogram, and the custom histogram all listed `0x0003`, `0x0004`, `0x0005`, and `0x0006`. The custom chart bars used four colors.

## 0.2.70

Boot State series share one colored ipmi_sel histogram.

- The step series stay the same: first Boot State is the origin, each later Boot State is seconds until asserted, named by hex.
- Those series are drawn on one histogram, each in a different color.
- A legend lists the color and hex name for each series, with that series metrics.
- Across runs and This run keep collapse, linear/log, and quick query.
- Other properties keep their current histogram colors.

### Regression

- 0.2.69 drew each Boot State as its own card, and an earlier build drew every step in one blue series. The steps were not shown together in different colors.

### Verification

- `python -m pytest`: 57 passed.
- The sample legend listed `0x0003`, `0x0004`, `0x0005`, and `0x0006`, each with its own color. The expanded chart used those four colors.

## 0.2.69

Each following Boot State has its own ipmi_sel histogram series.

- The first Boot State in the log is the origin. Each later Boot State is the seconds from that origin until it is asserted.
- Each later Boot State is its own series, named by the hex value, such as `0x0003`.
- BIST State lines are still ignored. Prefixed names such as `H1_13.ipmi_sel` and `PH1_13.ipmi_sel` still use this handling.
- Each series keeps its own metrics, collapse, linear/log, and quick query on Across runs and This run.
- Other properties keep their current histogram behavior.

### Regression

- 0.2.68 put every Boot State gap into one series named by the property, so the steps could not be compared separately.

### Verification

- `python -m pytest`: 57 passed.
- The sample produced series `0x0003` 22s, `0x0004` 25s, `0x0005` 26s, and `0x0006` 28s. The browser showed those four cards with their own metrics.

## 0.2.68

The ipmi_sel histogram shows Boot State step times.

- This applies only to `ipmi_sel` and a prefixed name such as `H1_13.ipmi_sel`.
- When that property is shown, Boot State lines are read and BIST State lines are ignored.
- Each step time is the seconds from one Boot State timestamp to the next.
- Those step times use the existing histogram cards on Across runs and This run.
- Other properties keep their current histogram behavior. Showing or hiding `ipmi_sel` still uses the saved view.

### Regression

- A shown `ipmi_sel` value is a SEL log, not a single number, so the histogram previously drew no step times for it.

### Verification

- `python -m pytest`: 57 passed.
- The sample SEL log produced step times 22, 3, 1, and 2 seconds. The Across runs card showed count 4, min 1, max 22, and expanded to bars.

## 0.2.67

Several custom histograms can be saved.

- Each custom histogram has its own property selection and its own +. Adding a property to one histogram does not change the others.
- Add histogram creates another custom histogram. Popup, collapse, removal ×, and Across runs / This run stay the same for each one.
- The saved view file stores the set in `customHistograms`, a list of property lists. `histogramProperties` stays as the first histogram so an older single list still loads as one custom histogram.
- Saves merge and do not clobber shown properties or favourites.

### Regression

- The page kept one shared `histogramProperties` list, so a second custom histogram could not keep its own selection, and the saved file could not restore a set of histograms.

### Verification

- `python -m pytest`: 56 passed.
- An old view file with `histogramProperties` `measured` and `target` loaded as one custom histogram. Saving two histograms, `measured` and `target`, kept shown properties and favourites. In the browser, the first histogram showed `measured` and the second showed `target`, and the saved file stored both lists.

## 0.2.66

Testcases after an iteration property count as that iteration.

- Testcases are walked in document order. A property whose name ends in `iteration`, such as `coldstart_iteration`, starts an iteration. A name such as `iterations` does not.
- Following testcases with no iteration property belong to the current iteration and are not counted separately.
- A later testcase with an iteration value starts the next iteration. The same iteration value counts once.
- The iteration uses the worst status: failed, else error, else skipped, else passed only when every testcase in it passed.
- Testcases before any iteration property still count as their own result.
- Status buttons, Total, summary cards, and the runs popup counts use this rule.

### Regression

- 0.2.64 counted a testcase with no iteration property as its own result even when it followed a testcase that started an iteration. In Timo's report, `test_fan_tray_after_coldstart` cases after `coldstart_iteration` were counted separately.

### Verification

- `python -m pytest`: 54 passed.
- A sample with one earlier testcase, then `coldstart_iteration` 1, then FAN1 through FAN4 with FAN2 failed, counted Passed 1, Failed 1, Total 2.

## 0.2.65

The runs popup has an XML icon and a folder icon beside the star.

- The XML recreation tool uses a document icon with angle brackets. It rebuilds that run's JUnit XML from the loaded report and opens the XML in a new tab.
- The folder opening tool keeps the folder icon. It opens the original run subfolder in the file manager.
- Both icons sit beside the star. A click on either icon does not select the run, toggle the star, or close the popup.
- The runs popup does not show the evidence folder path line. If the folder cannot be opened, the popup shows the reason. The yellow Choose evidence folder button stays as it is.

### Regression

- 0.2.63 replaced folder opening with XML recreation and used the folder icon for that XML tool. The runs popup then had no way to open the run folder.

### Verification

- `python -m pytest`: 53 passed.
- The runs popup showed the XML icon, then the folder icon, then the star. The XML icon opened a new tab with the rebuilt JUnit XML for `chat.da54.fullcoldstart-20261218T132231-329d7b`. The folder icon requested that same original run folder under the evidence folder and the popup showed the opened path. The path line stayed absent. The yellow button still opened the browser picker. Windows File Explorer was not checked on this machine.

## 0.2.64

Status counts count each iteration once.

- A testcase property whose name ends in `iteration` marks the iteration. Several testcases can share that iteration value.
- The iteration counts as failed if any of its testcases failed, as an error if any errored and none failed, as skipped if any were skipped and none failed or errored, and as passed only when every testcase in it passed.
- A testcase with no such property still counts as its own single result.
- The summary cards, the status button suffix counts, the runs popup counts, and Total all use this iteration count.

### Regression

- Counting each testcase as 1, or adding an iteration value once per testcase, would count one shared iteration more than once.

### Verification

- `python -m pytest`: 52 passed.
- A sample with `loop_iteration` 1 on two passed tests, `iteration` 2 on one passed test and one failed test, and one test with no iteration property showed Passed 2, Failed 1, Total 3. A run with no iteration property still counted one result per testcase.

## 0.2.63

The runs popup tool opens the rebuilt JUnit XML for that run.

- Folder opening did not work. The path line at the top of the runs popup is removed, including the text that the path is not known.
- The tool icon stays left of the star. A click rebuilds that run's JUnit XML from the report already loaded and opens the XML in a new browser tab.
- The click uses the original run name, and it does not select the run, toggle the star, close the popup, open a folder, or ask for the evidence folder again.
- The yellow Choose evidence folder button stays as it is.

### Regression

- 0.2.57 through 0.2.62 tried to open the run folder from the runs popup. That path lookup did not work on the Windows install, and the popup showed a debug path line instead of the run report.

### Verification

- `python -m pytest`: 51 passed.
- After loading an evidence folder, the runs popup had no path line. The tool click opened a new tab with the rebuilt JUnit XML for `chat.da54.fullcoldstart-20261218T132231-329d7b`, including `test_voltage`. The popup stayed open, the selected run did not change, and no folder lookup was requested. The yellow button still opened the browser picker.

## 0.2.62

The runs popup shows the full path of the uploaded evidence folder.

- The browser picker does not expose that path. `file.path` is empty, `input.value` is `C:\fakepath\...`, and `webkitRelativePath` starts with the folder name only. The page stored the folder label `evidence`, and locate often returned no path, so the popup said the path was not known yet.
- After the yellow picker loads the folder, the helper reads recent Windows shortcuts directly, without PowerShell, and matches the uploaded report files. The popup then shows the full evidence folder path, not the folder name alone.
- If more than one folder matches and the recent shortcut does not identify the upload, the path stays unknown rather than showing a different folder.
- The yellow Choose evidence folder button still opens the browser picker directly. The folder icon still opens the original run subfolder.

### Regression

- 0.2.61 added a path line, but the upload never recorded the original folder path. The picker hid it, and locate could miss the folder, so the popup did not show the uploaded path.

### Verification

- `python -m pytest`: 50 passed.
- Upload recorded `file.path` as empty, `webkitRelativePath` as `evidence/chat.da54.fullcoldstart-20261218T132231-329d7b/results.xml`, and the folder label as `evidence`. After loading `/home/ubuntu/upload-evidence/evidence`, the runs popup showed that full path. A deep folder outside the helper search still left the path unknown on this Linux machine, where Windows Recent shortcuts are not present. The yellow button still opened the browser picker. Windows Edge was not checked on this machine.

## 0.2.61

The runs popup shows the evidence folder path, and a folder icon click shows a result.

- A folder icon click could highlight the button and show nothing else. When the path was known, opening the run folder cleared the popup note. When the path was not known, the click waited on the folder dialog with no message in the popup.
- The top of the runs popup now shows the full evidence folder path. If that path is not known yet, the popup says so.
- A folder icon click opens the original run subfolder and shows the opened path in the popup. If the evidence path is not known, the popup says to choose the same evidence folder before the dialog returns.
- The yellow Choose evidence folder button still opens the browser picker directly.

### Regression

- 0.2.60 finished the lookup, but a folder icon click could leave only the button highlight. A successful open cleared the note, and a missing path started the folder dialog with no visible popup message.

### Verification

- `python -m pytest`: 48 passed.
- After loading `/home/ubuntu/silent-evidence/evidence`, the runs popup showed that full path. The folder icon opened `chat.da54.fullcoldstart-20261218T132231-329d7b` and the popup showed the opened path. With the path unknown, the popup said the path is not known yet, and the click showed the choose-folder message while the runs popup stayed open. The yellow button still opened the browser picker. Windows File Explorer was not checked on this machine.

## 0.2.60

The folder icon click finishes and opens the original run subfolder.

- Locate stayed pending on Windows because it ran a Windows search query and then one PowerShell lookup for each of up to 40 recent shortcuts before it checked any folder. A folder icon click during that wait showed "The evidence folder is still being located."
- Locate now checks the last browser folder and a shallow set of parents, and it stops. The page also ends a lookup that does not return.
- When the evidence path is known, the folder icon opens that run's original subfolder, such as `evidence/chat.da54.fullcoldstart-20261218T132231-329d7b`. The popup label is not used as the folder name.
- If the path is still not known, the click asks for the same evidence folder instead of staying on the pending message.
- The yellow Choose evidence folder button still opens the browser picker directly.

### Regression

- 0.2.58 and 0.2.59 collected Windows search results and recent shortcuts with sequential PowerShell calls. That lookup could stay unfinished, so the runs popup kept showing "The evidence folder is still being located."

### Verification

- `python -m pytest`: 48 passed.
- Locate of `/workspace/opened-evidence/evidence` with run subfolder `chat.da54.fullcoldstart-20261218T132231-329d7b` returned in 0.02s and no longer waits on shortcut PowerShell calls. After the picker load, the folder icon opened that original run folder. A lookup that never returned no longer left the popup on "The evidence folder is still being located." The yellow button still opened the browser picker. Windows File Explorer was not checked on this machine.

## 0.2.59

The folder icon asks for the evidence folder when the path is not known.

- The browser picker still does not give the absolute path. The earlier locate guesses can miss the folder, and then the popup said the evidence folder could not be located.
- A folder icon click now asks for that same evidence folder when the path is not known, checks that it matches the loaded reports, and opens the original run folder.
- If that choice is cancelled or does not match, the popup says the path is not known and to choose the same evidence folder.
- The yellow Choose evidence folder button still opens the browser picker directly. Starting the viewer replaces a helper from an older build.

### Regression

- 0.2.58 guessed the evidence path from Edge preferences, the Windows search index, recent shortcuts, and a shallow set of parents. Those guesses were not checked on Windows, and a miss still showed "The evidence folder could not be located."

### Verification

- `python -m pytest`: 47 passed. Locate still missed `/tmp/deep/place/bench-evidence`. After the picker load, the folder icon click showed "The evidence folder path is not known. Choose the same evidence folder to open this run." because this machine has no folder dialog. Confirming that same folder returned its path, and opening the original run folder `chat.da54.fullcoldstart-20261218T132231-329d7b` succeeded. The yellow button still opened the browser picker. Windows File Explorer and the Windows folder dialog were not checked on this machine.

## 0.2.58

The folder icon opens the original run folder after the evidence path is found.

- The runs popup still prints the altered run name. The folder icon opens the original folder name on disk.
- Locate uses the original evidence folder name from the picker, not the altered popup label.
- After the browser picker, the helper also checks the last folder Edge or Chrome recorded, and the Windows search index. It still does not walk every drive.
- A failed lookup still shows "The evidence folder could not be located." in the runs popup. The yellow Choose evidence folder button still opens the browser picker directly.

### Regression

- 0.2.57 only looked in recent shortcuts and a shallow set of parents. An evidence folder outside those places made the folder icon say the evidence folder could not be located.

### Verification

- `python -m pytest`: 46 passed. The popup label `13:22:31 chat.da54.fullcoldstart bench` kept the original folder name `chat.da54.fullcoldstart-20261218T132231-329d7b`. After the picker load, the folder icon click sent that original folder name and opened it. Locate still uses the original evidence folder name. A folder outside the shallow parents is found when the browser's last directory or the Windows search index points at it. Windows File Explorer, Edge preferences, and the Windows search index were not available on this machine.

## 0.2.57

The evidence path is found without walking every drive.

- After the browser folder picker, the helper checks recent Windows folders and a shallow set of likely parents. It does not walk home or every drive.
- A folder icon click while the path is still being located waits, then opens the run folder. If the lookup fails, the runs popup says the evidence folder could not be located.
- The yellow Choose evidence folder button still opens the browser folder picker directly. The folder icon stays immediately left of the star.

### Regression

- 0.2.56 walked the working directory, the home folder, and every Windows drive. A click before that lookup finished showed "The run folder could not be opened." A failed lookup showed nothing.

### Verification

- `python -m pytest`: 46 passed. In the browser, the yellow button opened the picker and loaded the sample evidence. The helper found `/workspace/samples/evidence` without walking drives. The folder icon sat immediately left of the star. A click while the lookup was still running showed "The evidence folder is still being located." and then opened `2026-01-12`. Windows File Explorer and the Windows Recent folder list were not available on this machine.

## 0.2.56

The runs popup can open a run folder after the browser folder picker.

- The yellow Choose evidence folder button still opens the browser folder picker directly.
- After that load, the helper finds the absolute evidence path from the folder name and the report file sizes.
- Each runs popup row shows the folder icon immediately left of the star. A click opens that run folder, or the popup shows an error if it cannot.

### Regression

- After the picker was restored, the browser did not expose the absolute path, so the runs popup folder icon stayed hidden.

### Verification

- `python -m pytest`: 46 passed. In the browser, the yellow Choose evidence folder button opened the picker and loaded the sample evidence. The helper then found `/workspace/samples/evidence` from the folder name and report file sizes. Each runs popup row showed the folder icon immediately left of the star. A click on `2026-01-12` left the popup open, kept the selected run, and left the star unchanged. Windows File Explorer itself was not available on this machine.

## 0.2.55

The yellow Choose evidence folder button opens the folder picker again.

- A click on that button opens the browser folder picker directly. The page no longer cancels the click and waits for the helper.
- The helper dialog returning cancelled, or a later `input.click()` that Edge blocks, no longer leaves the click doing nothing.
- The runs popup folder icon still opens a run folder when the absolute path is known.

### Regression

- After 0.2.52, the yellow Choose evidence folder button called `preventDefault` and asked the helper first. A cancelled helper dialog opened nothing. A failed helper response tried to open the picker later, which Edge can block because it is no longer the user click. The click then did nothing and showed no error.

### Verification

- `python -m pytest`: 45 passed. In the browser, a click on the yellow Choose evidence folder button opened the folder picker and loaded the sample evidence, without asking the helper first. The runs popup folder icon still opened `2026-01-12` when the absolute path was known.

## 0.2.54

A failed run-folder open is shown in the runs popup.

- The error banner sits behind the runs popup, so a failed folder click looked like nothing happened.
- The runs popup now shows "The run folder could not be opened." when the helper cannot open the folder.
- On Windows the helper opens the folder with Explorer. A launch failure is returned to the page.
- A folder dialog that cannot be opened is treated as a failure, so choosing the evidence folder falls back to the old picker.

### Regression

- 0.2.53 wrote the open error to the page banner. The runs popup covers that banner, so the click still looked silent. The helper also reported success after asking Windows to open the folder, without the page checking that an opened path came back.

### Verification

- `python -m pytest`: 45 passed. In the browser, a folder click for `2026-01-12` left the popup open and showed no error. A run id that does not match showed "The run folder could not be opened." inside the runs popup, where it was visible. Choose evidence folder still opened the old picker when the helper could not supply a path. Windows File Explorer itself was not available on this machine.

## 0.2.53

The runs popup folder icon opens the run folder or shows an error.

- A click sends the run folder name and the evidence path the helper already returned.
- The helper can open that run folder even after the helper has restarted, as long as the page still has the path.
- If the folder cannot be opened, the page shows "The run folder could not be opened."
- Choosing the evidence folder, including the fallback picker, stays as it was.

### Regression

- The folder icon click ignored the helper response. After a helper restart, `/open-folder` failed and the page showed no error and opened nothing.

### Verification

- `python -m pytest`: 45 passed. After the helper was restarted, a folder icon click still opened `/workspace/samples/evidence/2026-01-12` and showed no error. A run id that does not match showed "The run folder could not be opened." A helper with no chosen folder and no path still returns 409. Windows File Explorer itself was not available on this machine. Choosing the evidence folder still falls back to the old picker when the helper cannot supply a path.

## 0.2.52

Choosing the evidence folder works again when the helper cannot return a path.

- Choose evidence folder still asks the helper first, so the runs popup can open a run folder when the absolute path is known.
- If the helper is missing, returns an error, or is an older helper that does not know `/choose-folder`, the page opens the old folder picker and loads the evidence. It does not stop on "The evidence folder path could not be read."
- Starting `pytest-junit-viewer` replaces an older helper that is still listening on the view port.

### Regression

- 0.2.51 asked the helper for the evidence folder and showed "The evidence folder path could not be read." when that request was not successful. The old folder picker ran only when the request itself failed, so a 404 from an older helper, a failed folder dialog, or a `file://` status other than 200 blocked the upload.

### Verification

- `python -m pytest`: 44 passed. With the current helper returning an error, with an older helper returning 404, and with no helper running, Choose evidence folder opened the old folder picker and showed no path error. The fallback picker loaded the sample evidence. When the helper returned the absolute path, the evidence loaded and the runs popup showed the folder icon.

## 0.2.51

Each runs popup row can open that run's folder.

- A folder icon sits immediately left of the star. A click opens that run's folder and does not select the run, toggle the star, or close the popup.
- The browser folder picker does not expose an absolute path. Choose evidence folder asks the local helper for the folder, and the helper returns the absolute path with the report files.
- The helper opens the run folder. On Windows that is File Explorer. The icon is shown only after the helper has returned the absolute path.

### Regression

- The runs popup used to have only the run name and the star, so the run folder had to be found by hand.

### Verification

- `python -m pytest`: 43 passed. The browser folder picker exposed only a relative path. The helper returned `/workspace/samples/evidence`, and the runs popup showed the folder icon left of the star. A click left the popup open, kept the selected run, and left the star unchanged. The helper opened `/workspace/samples/evidence/2026-01-12`. Windows File Explorer itself was not available on this machine.

## 0.2.50

Each test card can copy a syslog range command.

- A new button sits immediately left of Show properties. The first click highlights that card's start time. The second click highlights the end time of the same card or another card, then copies the awk command.
- Times are converted to `Jan 12 08:00:00`, dropping milliseconds. The day is zero-padded so it matches the awk `sprintf` comparison. If the second time is earlier, the earlier time becomes `start_time`.
- The clipboard write falls back to `execCommand("copy")` so it works when the page is opened as `file://` in Edge. The yellow highlights stay until the next first click. The copy button does not toggle properties.

### Regression

- Test cards used to offer only the properties eye, so a syslog range had to be typed by hand from the card times.

### Verification

- `python -m pytest`: 42 passed. In the browser with the sample evidence, the first click highlighted `test_voltage` start in yellow. The second click on `test_current` highlighted that card's end in yellow. The clipboard held `awk -v start_time="Jan 12 08:00:00" -v end_time="Jan 12 08:00:00" '{t=sprintf("%s %02d %s",$1,$2,$3); if(t>start_time && t<=end_time) print}' /var/log/syslog`. The copy button sits left of the properties eye and did not toggle properties.

## 0.2.49

Each test card shows the calculated start and end time.

- The first test starts at the testsuite timestamp. Each later test starts after the sum of the earlier testcase times. The end time is that start plus this testcase's time.
- Start and end sit below the test name and include seconds. A fractional testcase time keeps enough fraction that a short test does not show the same start and end.
- A filtered-out test still counts in the sum. If the suite has no timestamp, the cards omit the times.

### Regression

- Test cards used to show only the duration, so the clock time of a test inside the run was not visible.

### Verification

- `python -m pytest`: 41 passed. In the browser with the sample evidence, `test_voltage` showed Start 2026-01-12 08:00:00.000 and End 2026-01-12 08:00:00.012. `test_current` started at that end, 2026-01-12 08:00:00.012, and ended at 2026-01-12 08:00:00.020. Both times sat below the test name. The Failed filter kept the same times on `test_voltage`.

## 0.2.48

Failed, Errors, and Skipped summary cards jump to the matching tests filter.

- A click on Failed, Errors, or Skipped selects that filter and scrolls to the tests section.
- Passed, Total, and Duration stay as they are.
- The test-number filter and the property query still combine with the selected status. The status button counts stay in sync.

### Regression

- Those summary cards used to be display only, so reaching the matching tests meant scrolling to the status buttons by hand.

### Verification

- `python -m pytest`: 40 passed. In the browser with the sample evidence, Failed jumped to tests and selected Failed 1, showing `test_voltage`. Errors jumped to tests and selected Errors 1, showing `test_setup`. On `2026-01-10`, Skipped jumped to tests and selected Skipped 1, showing `test_warmup`. A property query still combined with the selected filter, and the status counts stayed in sync.

## 0.2.47

The runs popup shows each run's passed and non-passed test counts.

- After the bench name, the passed test count is green. A passed count of 0 still shows.
- When failed + errors + skipped is greater than 0, that sum follows in red. A zero non-passed count is omitted.
- A click on the counts still selects the run. The star, the bold selected row, the day dividers, and the bench suffix stay.

### Regression

- The popup row used to show only the time, name, and bench. The outcome counts were visible only after the run was opened.

### Verification

- `python -m pytest`: 39 passed. In the browser with the sample evidence, `2026-01-12 bench` showed green 1 and red 2. `2026-01-11 bench` showed only green 2. A click on the green count selected that run.

## 0.2.46

Starred runs and the custom histogram selection survive a reload.

- `view.json` already stored favourite run ids. It now also stores the properties on the custom histogram, shared by Across runs and This run.
- A page reload and a regenerated HTML page restore both the stars and the custom histogram.
- Saves merge. Property visibility, favourites, and the histogram selection stay when a save omits them. Removing a star or a histogram property updates the file.

### Regression

- The custom histogram selection lived only in the page, so a reload or a regenerated HTML page cleared it. Starred runs were already saved in 0.2.44.

### Verification

- `python -m pytest`: 39 passed. In the browser with the sample evidence, starring `2026-01-12` and adding `measured` to the custom histogram wrote both into `view.json` and kept `measured` and `target` shown. A reload and a regenerated HTML page restored the star and the custom histogram. Removing the star and the histogram property cleared those lists and left the visibility choices.

## 0.2.45

The status buttons show how many tests each tab would list.

- All, Passed, Failed, Errors, and Skipped keep those labels and add a suffix count, for example All 12.
- The counts are for the selected run. A test-number filter or a property query limits the counts to the tests that also match those filters. A zero count still shows.
- The counts update when the run or those filters change.

### Regression

- The status buttons used to show only the label, so the number of tests in each category was visible only after opening that tab.

### Verification

- `python -m pytest`: 38 passed. In the browser with the sample evidence, the newest run showed All 3, Passed 1, Failed 1, Errors 1, Skipped 0. Switching to 2026-01-10 changed those to All 3, Passed 2, Failed 0, Errors 0, Skipped 1. The property query `measured = 3.30` changed them to All 1, Passed 1, Failed 0, Errors 0, Skipped 0. A test-number filter of 1 changed them to All 0, Passed 0, Failed 0, Errors 0, Skipped 0.

## 0.2.44

The runs menu can mark a favourite with a yellow star.

- Each row in the runs popup has a star control. A click marks or unmarks that run and does not select the run or close the popup.
- When the selected run is a favourite, the run selection button shows the yellow star at its right edge. Otherwise the button shows no star.
- Favourites are stored by run id in `%USERPROFILE%\.pytest-junit-viewer\view.json`. A save merges them with the existing property visibility choices.

### Regression

- Saving property visibility used to rewrite `view.json` with only the shown or hidden flags. Favourite ids are kept when a property save omits them, and property choices stay when a favourite save omits them.

### Verification

- `python -m pytest`: 38 passed. In the browser with the sample evidence, a runs-menu star marked a favourite without selecting the run or closing the popup. The selection button showed the yellow star at the right edge, unstar removed it, and a reload kept the favourite.

## 0.2.43

Added properties are listed on their metrics lines, not beside +.

- The + button stays on the custom histogram. Property names no longer sit next to it.
- Each added property's metrics line ends with that property's ×. A click on × removes only that property and does not toggle the card.
- + stays visible while the custom histogram is collapsed. The other tools stay hidden until the card is expanded. The same selection applies to Across runs and This run.

### Regression

- The removal × used to sit beside +, next to the property name. That row is now only the + button.

### Verification

- `python -m pytest`: 37 passed. In the browser with the sample evidence, Across runs and This run showed no property names beside +, both collapsed and expanded. Each metrics line ended with that property's ×. Clicking × removed only that series and left the card collapsed or expanded. + stayed visible on a collapsed custom histogram, and the other tools stayed hidden until the card was expanded.

## 0.2.42

A collapsed custom histogram still shows +.

- The + button stays visible while the custom histogram is collapsed, on Across runs and This run.
- Quick query, the log/lin button, Zoom, and Remove stay hidden until the card is expanded.
- A click on + opens the property popup and does not toggle the card. Adding a property still leaves the popup open. Close, a click outside, and Escape still close it.

### Regression

- The previous fix showed + only after the custom histogram was expanded. A collapsed custom histogram still hid +, so the add control was easy to miss.

### Verification

- `python -m pytest`: 37 passed. A collapsed card still hides the other tools. In the browser, a collapsed custom histogram shows + on Across runs and This run, + opens the popup without expanding the card, and adding a property leaves the popup open.

## 0.2.41

The + button is available again on an expanded custom histogram.

- An empty custom histogram can be expanded even before any property is added. Expanding it shows the + button on Across runs and This run.
- A collapsed card still hides +. Adding a property still leaves the popup open. Close, a click outside, and Escape still close it.

### Regression

- After collapsed cards started hiding tools, an empty custom histogram never received the expand handler. The card stayed collapsed, so + stayed hidden and a custom histogram could not be started.

### Verification

- `python -m pytest`: 37 passed. The custom histogram card is bound for expand even when it has no chart yet. In the browser, + is hidden while that card is collapsed, appears after the card is expanded on Across runs and This run, and adding a property leaves the popup open. No other regression found.

## 0.2.40

Adding a property leaves the + popup open.

- Choosing a property adds it to the histogram and refreshes the popup. A property already added is no longer offered.
- The popup closes with Close, a click outside the popup, or Escape.

### Verification

- `python -m pytest`: 37 passed. Adding a property reopens the popup instead of closing it. No regression in the earlier tests.

## 0.2.39

Histogram tools share one row and hide while the card is collapsed.

- Quick query and the log/lin square sit on the same row, with the same height and the same top and bottom edges.
- While a histogram card is collapsed, Quick query, the log/lin button, Zoom, Add, and Remove are hidden. They show again when the card is expanded.
- A collapsed card still shows the property name and the metrics.

### Verification

- `python -m pytest`: 37 passed. The tool buttons share the same height, and a collapsed card hides the tool row. No regression in the earlier tests.

## 0.2.38

The y-axis button is a square that shows the scale a click will switch to.

- The button is square and the same height as the other tool icons.
- The label is two lines: the scale name, then `y-axis`.
- While the chart is linear, the button shows `LOG` over `y-axis`. While the chart is log, it shows `LIN` over `y-axis`.
- The accessible name and title stay `Log y-axis` or `Linear y-axis`. A click still toggles the shared scale and does not collapse the card.

### Verification

- `python -m pytest`: 37 passed. The button shows the scale a click will switch to, on two lines, in a square the same height as the other tool icons. No regression in the earlier tests.

## 0.2.37

Tool buttons are rectangular icons, and Zoom appears only after a range is selected.

- Theme, Choose evidence folder, Properties visibility, Quick query, Add, Remove, Show, Hide, Show properties, Hide properties, and All tests use rectangular icons. The old label stays as the aria-label and title. The button height stays the same.
- The y-axis button shows `LIN y` on a linear scale and `LOG y` on a log scale.
- The Zoom icon is shown only after a quick query range is selected for that histogram. Zoom still zooms on the first click and restores the full range on the second.
- Run selection, Close, histogram tabs, and status filters stay as text.

### Verification

- `python -m pytest`: 37 passed. The y-axis button shows `LIN y` or `LOG y`, and Zoom stays hidden until a range is selected. No regression in the earlier tests.

## 0.2.36

Each histogram has a Zoom button.

- The rectangular Zoom icon sits next to Quick query and the y-axis button. The button height stays the same as the other buttons. The accessible name and tooltip are Zoom.
- The first click zooms that histogram's x-axis to its quick query range. An unbounded side uses the data minimum or maximum. A second click restores the full range.
- If there is no quick query range yet, Zoom does nothing. A click on Zoom does not expand or collapse the card.

### Verification

- `python -m pytest`: 37 passed. Zoom sets the axis to the query range, an unbounded side uses the data min or max, Zoom does nothing without a range, and a second click restores the full range. No regression in the earlier tests.

## 0.2.35

Quick query keeps the dashed line on the min or max outside the graph.

- While Quick query is on, a pointer outside the left edge keeps the dashed line and the hover value on the minimum. Outside the right edge, both stay on the maximum.
- A click outside the left or right edge still means an unbounded lower or upper limit.

### Verification

- `python -m pytest`: 36 passed. A pointer outside the left edge reads the minimum and a pointer outside the right edge reads the maximum, and the dashed line stays on that value. No regression in the earlier tests.

## 0.2.34

The test numbers box starts empty.

- An empty box shows every test. Lists, ranges, clearing the box, All tests, and the status tabs still work.
- `1` and `01` still match `run-01` inside the brackets.

### Verification

- `python -m pytest`: 36 passed. The default box is empty and an empty selection shows every test. No regression in the earlier tests.

## 0.2.33

Shown properties are bold in the Properties visibility popup.

- A property that is shown has a bold name. A hidden property stays in the normal weight.
- Show and Hide still work, and the saved view merge is unchanged.

### Verification

- `python -m pytest`: 36 passed. A shown property is bold and a hidden property is not. No regression in the earlier tests.

## 0.2.32

The y-axis button sits next to Quick query on each histogram.

- Each histogram card has **Log y-axis** beside **Quick query**. The button above the tabs is gone.
- The scale stays shared. Changing it on one card updates every histogram.
- **Properties visibility** stays above the tabs. A click on the y-axis button does not expand or collapse the card.

### Verification

- `python -m pytest`: 35 passed. The y-axis button is created next to Quick query and is no longer above the tabs. No regression in the earlier tests.

## 0.2.31

Quick query shows the range on the histogram and then turns itself off.

- While Quick query is on, a click on the card does not collapse the graph.
- Hover still uses the bar's discrete value. A dashed line follows the pointer, and a click fixes a dashed line on that value.
- A yellow bar on the x-axis marks the range between the lines. An unbounded side runs to that end of the axis.
- The range rules are unchanged. After the second click that completes the range, Quick query turns off. The query stays in the property query box and stays applied to the tests list.

### Verification

- `python -m pytest`: 35 passed. A card click leaves the graph open while Quick query is on, the live range marks follow the hover value, and the completed query still filters the tests. No regression in the earlier tests.

## 0.2.30

The runs popup bolds the run that is open.

- The bold row and the selected highlight follow the opened run, including when the popup is opened again after a different run was selected.
- The newest run stays at the top of the list. Day dividers, the time plus name label, and the bench suffix are unchanged.

### Verification

- `python -m pytest`: 35 passed. The opened run is marked selected and the top row is not, when those are different runs. No regression in the earlier tests.

## 0.2.29

Each histogram has a Quick query button.

- **Quick query** turns click selection on for that histogram. Hover still shows the bar's discrete value.
- Two bar clicks write `property >= first AND property <= second` into the property query and filter the test list. The lower value is the smaller of the two clicks.
- A bar click and a click outside the graph on the right write `property >= value`. A click outside the graph on the left and a bar click write `property <= value`.
- The query box shows the result. Status tabs and the test-number filter still combine with it.
- A click inside the graph still does not collapse the card. On a dynamic histogram, the query uses the series bar that was clicked. If the click is not on a series bar, it uses the first selected series.

### Verification

- `python -m pytest`: 35 passed. Two bar clicks write the range, a right-side click leaves the upper limit open, a left-side click leaves the lower limit open, and the range query filters the test list. No regression in the earlier tests.

## 0.2.28

Histogram hover shows the bar's discrete value.

- The label under the x-axis is the value of the bar under the pointer, not a value interpolated across the axis.
- Non-integer histograms use the 0.1 bin. Whole-number histograms use a whole number. The same rule applies to the dynamic multi-property histograms on both tabs.
- The label still hides when the pointer leaves. A click inside the graph still does not collapse the card.

### Verification

- `python -m pytest`: 34 passed. A pointer halfway across a 0.1 histogram reads the bar value 132.5, not the interpolated midpoint, and the rightmost bar reads 172.5. No regression in the earlier tests.

## 0.2.27

Histogram cards start collapsed and open on a card click.

- Each histogram on Across runs and This run, including the dynamic multi-property histograms, starts with the property name and the count, min, max, stdev, and average. The bar graph is hidden.
- Clicking the card shows the bar graph. Clicking the card again hides it.
- A click inside the bar graph does not expand or collapse the card. Hover and the rest of the graph behavior stay as they were.

### Verification

- `python -m pytest`: 34 passed. The metrics line includes count, min, max, stdev, and average. A card click expands and collapses, and a click inside the graph leaves the card as it is. No regression in the earlier tests.

## 0.2.26

The runs popup bolds the active run and suffixes the bench.

- The selected run in the popup is bold. The highlight, day dividers, newest-first order, and the `hh:mm:ss` plus name label stay.
- The displayed run name ends with the bench value, on the popup rows and on the trigger. A property named `bench` is used when the run has one, on the suite first and then on a testcase. Otherwise the bench comes from the testsuite `hostname` attribute, which the sample evidence sets to `bench`. A run with neither keeps the name it had.

### Verification

- `python -m pytest`: 33 passed. The selected row is bold, hostname `bench` is suffixed, a `bench` property wins over hostname, and a run with no bench value keeps its name. No regression in the earlier tests.

## 0.2.25

The histogram sections are tabs. Across runs is open first.

- Across runs and This run share one tab view where the across-runs section was. Only the selected tab is visible.
- Each tab keeps its own charts and its own dynamic multi-property histogram. The selected properties still apply to both.
- Properties visibility and Log y-axis stay above the tabs, so they work for whichever tab is visible. Stats, bins, hover, and the log scale are unchanged.

### Verification

- `python -m pytest`: 33 passed. Across runs is selected by default, the This run panel starts hidden, and switching selects This run. No regression in the earlier tests.

## 0.2.24

Long property values are cropped, and `&#10;` is shown as a line break.

- Testcase properties and suite properties show the first 61 characters and `...` when the displayed value is longer than 64 characters.
- Clicking a cropped value shows the full value. Clicking again crops it.
- `&#10;` and a bare `&#10` are shown as a line feed. A newline already decoded from the XML stays a line break. The 64-character limit is counted after that interpretation.

### Verification

- `python -m pytest`: 32 passed. A 64-character value stays whole, a 65-character value is cropped at 61, `&#10;` and bare `&#10` become line feeds, the length is counted after that, and a click expands and collapses. No regression in the earlier tests.

## 0.2.23

The property query fills the page width, and comparison values accept wildcards.

- The property query input stretches across the page.
- In a comparison value, `*` matches any run of characters and `?` matches one character. `status = P*` matches `PASS`, and `status = P?SS` matches `PASS`.
- When both sides are numbers, `= != < <= > >=` still compare numerically. `odf_seconds >= 95` matches `95.2`.

### Verification

- `python -m pytest`: 31 passed. `P*` and `P?SS` match `PASS`, `F*` does not, and `>= 95` matches `95.2` while `>= 100` does not.

## 0.2.22

Across runs and This run each have one shared histogram.

- **Add** opens a popup of properties that are currently shown. The same selection is drawn on both dynamic histograms, each property in its own color, on one x-axis.
- An **×** after a selected property removes it from both histograms.

### Verification

- `python -m pytest`: 31 passed. Two series at 1–2 and 10 share an axis from 1 to 10 in `#79b8ff` and `#3ddc97`. A hidden property is not offered, and a property already selected is left out of the picker.

## 0.2.21

Accepting a property name in the query offers a comparator next.

- The accepted name is followed by a space, and the suggestions become `= != < <= > >=`.
- Accepting a comparator inserts it and another space, so the value can be typed. Click, Tab, and Enter still accept the highlighted suggestion.

### Verification

- `python -m pytest`: 30 passed. Accepting `status` yields `status `, then the six comparators, and accepting `>=` yields `status >= `.

## 0.2.20

The page drops the intro lines and opens property visibility from a button.

- The lines that started with "This is the installed..." and "Open this file..." are gone. So is "No evidence folder...".
- **Choose evidence folder** is yellow until a folder is loaded. The highlight goes away after the folder loads.
- **Properties visibility** sits to the left of **Log y-axis**. It opens the show/hide list in a popup. Close, Escape, or the backdrop closes it.

### Verification

- `python -m pytest`: 30 passed. The page no longer contains those three lines, the folder button starts with the yellow highlight, and the visibility button comes before Log y-axis.

## 0.2.19

The Tests section filters sit on separate rows, and a property query can narrow the list.

- Test numbers are on their own row under All, Passed, Failed, Errors, and Skipped.
- The next row is a property query, for example `odf_seconds >= 95 AND status = PASS`. Operators are `= != < <= > >=`. Both sides are compared as numbers when they are numbers, and as strings otherwise. `AND` and `OR` combine comparisons. The query applies together with the status tab and the test numbers.
- A query that cannot be parsed shows an inline hint and leaves the list on the status tab and test numbers.
- Typing a property name, at the start or after `AND` / `OR`, suggests names from the current run's testcase properties. Click, Tab, or Enter accepts a suggestion.

### Verification

- `python -m pytest`: 29 passed. It covers `odf_seconds >= 95 AND status = PASS` together with the Passed tab and test `01`, a string mismatch, `OR` with `AND` precedence, an invalid query that still shows the test, and suggestions for `od` and for `sta` after `AND`.

## 0.2.18

The run control is a popup, with the newest run first.

- Runs are grouped by day. The divider is `dd.mm.yyyy`, for example `18.12.2026`.
- `chat.da54.fullcoldstart-20261218T132231-329d7b` is shown as `13:22:31 chat.da54.fullcoldstart`. An id that is not `name-YYYYMMDDTHHMMSS-hash` stays as the raw id.
- The selected run is highlighted. The popup closes on pick, Escape, backdrop click, or Close. The trigger still shows the selected run.

### Verification

- `python -m pytest`: 28 passed. It uses `chat.da54.fullcoldstart-20261218T132231-329d7b`, checks newest-first grouping, and checks a non-matching id is left raw.

## 0.2.17

Installing, upgrading, or running `pytest-junit-viewer` does not overwrite `view.json`.

- The package does not ship that file. The command prints `%USERPROFILE%\.pytest-junit-viewer\view.json` and starts the writer. Neither step creates or rewrites an existing file.
- A save merges into the file. Keys you do not send stay as they were. `merge_defaults` adds only missing names and does not replace a saved `shown` or `hidden` choice.

### Verification

- `python -m pytest`: 27 passed. It writes `requirement: shown` and `component: hidden`, starts the writer, checks the bytes are unchanged after a read, then adds `odf_seconds: shown` and a default `gbup.hostname: hidden` without flipping `requirement`.

## 0.2.16

Suite properties are listed under the summary cards for the selected run.

- Every `<property>` under `<testsuite><properties>` is parsed, including generic names such as `gbup.hostname`, `gbup.board_product`, and `gbup.serial_number`.
- They appear in their own section directly under Passed, Failed, Errors, Skipped, Total, and Duration. Testcase properties stay on the test cards.
- If the selected run has no suite properties, that section is omitted.

### Verification

- `python -m pytest`: 26 passed. It parses `gbup.hostname`, `gbup.board_product`, and `gbup.serial_number` from `testsuite/properties` and checks they are not mixed into the testcase property list.

## 0.2.15

Each histogram shows its summary and can use a logarithmic y-axis. The pointer's x value follows the cursor.

- Count, min, max, standard deviation, and average are printed on the histogram.
- **Log y-axis** switches the scale. Empty bins stay at zero height, and a count of 1 stays visible beside a tall spike such as `odf_seconds` clustered near 92.5 with an outlier at 172.578.
- Moving the pointer over a histogram shows that x value under the axis. It follows the pointer and disappears when the pointer leaves.

### Verification

- `python -m pytest`: 25 passed. Eighty values at 92.5, 20 at 92.6, and one at 172.578. The log fraction for a count of 1 is above 0.05, a count of 0 is 0, and the pointer maps the plot edges to 92.5 and 172.578.

## 0.2.14

The button on each property row uses the same show/hide state as the Properties list.

- A hidden property is labeled Show. A shown property is labeled Hide. Clicking it writes the same saved view as the Properties list, so both controls stay in sync.

### Verification

- `python -m pytest`: 24 passed. An empty or hidden view labels `requirement` Show, and a shown view labels it Hide and toggles back to hidden.

## 0.2.13

The Show properties / Hide properties button sits in the top right of each test card.

- The title stays on the left and the button stays on the right of that row. The toggle behavior is unchanged.

### Verification

- `python -m pytest`: 23 passed. The card header places the button with space between the title and the control.

## 0.2.12

Each test card can show its properties without changing the hide list.

- **Show properties** on a card lists that card’s property names and values even when those properties are hidden in the Properties list.
- **Hide properties** turns that bypass off. Other cards stay hidden. The saved view file is unchanged.

### Verification

- `python -m pytest`: 23 passed. Revealing one card returns `requirement` and `component`, and the other card stays empty while the view is still hidden.

## 0.2.11

Histograms separate decimal clusters, and the y-axis labels no longer pile up.

- Values that are not whole numbers use bins of 0.1, so 95.093 and 95.21 are different bars. The x-axis still starts at the smallest plotted value and ends at the largest.
- Y-axis ticks use a step that fits the bar height. Large counts are not labeled at every integer.

### Verification

- `python -m pytest`: 22 passed. Values including 95.093 use a 0.1 bin, and the y-step is greater than 1 when the tallest bar is 40.

## 0.2.10

Test numbers match `run-01` inside brackets, not only at the end of the name.

- `test_reboot_sequence[pcbu63-s1-mgmt-run-01]` is test 1. `01` and `1` both select it. `run-02` stays hidden on the default load.
- Lists and ranges still work, including `1, 3-5, 10` and `01-05`.

### Verification

- `python -m pytest`: 21 passed, including `test_reboot_sequence[pcbu63-s1-mgmt-run-01]` for `01`, `1`, `1, 3-5, 10`, and `01-05`.

## 0.2.9

Showing or hiding a property saves the view file without a second command.

- `pytest-junit-viewer` starts the local writer when it writes or opens the page. The page no longer says to run `pytest-junit-viewer helper`.
- The writer still stores only `shown` or `hidden` in `%USERPROFILE%\.pytest-junit-viewer\view.json`.

### Verification

- `python -m pytest`: 21 passed. The page does not mention a helper command, and the writer started with the page saves `requirement: hidden` without storing `REQ-15`.

## 0.2.8

The property section is a show/hide list, and properties start hidden.

- The section no longer lays property values out with one column per run.
- Each property name has Show or Hide. That choice still controls the histograms and the property values under each test.
- A property is hidden until the saved view says `shown`. The view file still stores only `shown` or `hidden` for each name, under the user profile, and it does not store property values.

### Verification

- `python -m pytest`: 20 passed. An empty view hides `requirement`, `shown` reveals it, and the name list for `bench.power` does not include run labels.

## 0.2.7

The Tests list starts on test 01 and can be narrowed by number.

- By default only the test whose name ends like `run-01` is listed. `1` and `01` are the same number.
- The test-number box accepts one number, a comma-separated list (`1, 3, 5`), a dash range (`1-5`), and mixes (`1, 3-5, 10`).
- Clearing the box, or **All tests**, lists every test. The All / Passed / Failed / Errors / Skipped tabs still apply on top of that.

### Verification

- `python -m pytest`: 19 passed. `run-01` is the default match, the mixed query `1, 3-5, 10` parses, and a Passed tab hides a failed test inside the number range.

## 0.2.6

The six summary cards sit on one row and wrap on a narrow window.

- Passed, failed, errors, skipped, total, and duration use the row layout again. A rule that made every box in that section full width was stacking them.
- Suite property tables under the cards still use the full width. The rest of the page is unchanged.

### Verification

- `python -m pytest`: 18 passed. The summary cards keep a 140px flex basis and are allowed to wrap. Only non-card blocks in that section are forced to full width.

## 0.2.5

Property-value charts are histograms, and each x-axis fits its own values.

- For the selected classname, each numeric property is a histogram of its values from every run that has that classname. The selected run has the same histograms for its own values.
- The x-axis minimum is the smallest plotted value and the maximum is the largest. A voltage series and a current series do not share an axis.
- The dark theme, in-page folder load, classname dropdown, shown-or-hidden view file, and installed package build are unchanged.

### Verification

- `python -m pytest`: 17 passed. `bench.power` measured values across the sample runs set the histogram ends, and 3.30–3.48 does not include 0.47.

## 0.2.4

The build number at the top is the installed package, not a JUnit property.

- The page shows the installed version, and a git commit when the install recorded one or the code is a checkout. `pytest-junit-viewer helper` serves the same identity at `/build`, so a newer install changes the line after the helper is restarted.
- Suite property `BUILD_ID` is no longer used for that line. It still appears with the other suite properties.

### Verification

- `python -m pytest`: 16 passed. The page text starts with the package version and does not use `88421` or a `BUILD_ID` lookup for the header.

## 0.2.3

The page shows the build number, lists classnames for the selected run, and remembers which properties are shown.

- The build number at the top is the suite property `BUILD_ID`. The label stays visible when a run has no `BUILD_ID`.
- The test type dropdown lists only testcase classnames that appear on the selected run.
- The property table and the comparison chart always cover the selected classname, including every run that has it. Hide and Unhide change whether a property is shown. All properties start shown.
- The view file stores `shown` or `hidden` for each property name. It does not store property values. On Windows it is `%USERPROFILE%\.pytest-junit-viewer\view.json`. `pytest-junit-viewer helper` reads and writes that file on `127.0.0.1:8766`. The evidence folder is still chosen in the page.

### Verification

- `python -m pytest`: 15 passed. A posted view keeps `requirement: hidden` and drops a property value such as `REQ-15`. The file is under the user profile, not the package directory.

## 0.2.2

JUnit properties are listed on each test, and property values are compared across runs.

- Each testcase shows its property names and values above the captured output. Extra testcase attributes such as `requirement` are included. Suite properties such as `BUILD_ID` and `BRANCH` are shown for the selected run.
- Next to the measured-value chart, a table lists every property on the selected test type and the value in each run that has that type. A row is marked when the value changes. The chart still includes every such run.
- The shapes come from `output-and-properties.xml` (requirement, component, escaped `REQ-22 <tax>`, suite `BRANCH`) and from `samples/evidence`. There, the `measured` property is 3.30, then 3.36, and is absent on the last run because 3.48 is only in the failure message. `lower_limit` appears on only one run. The measured-value chart still plots 3.30, 3.36, and 3.48.

### Verification

- `python -m pytest`: 13 passed, including `output-and-properties.xml` and `samples/evidence`.

## 0.2.1

A test type that appears in more than one run keeps its measured values on the across-runs chart.

- The old filter kept only the selected run and earlier runs. A type that lived in later runs, or that the page matched too narrowly, produced "No measured values for this test type in the selected run or earlier runs."
- The chart now includes every run that has the selected measurement, test name, or classname, with the measured value, target, and limits. Matching ignores case and surrounding spaces.
- The type control stores the kind and the name on the option itself, so the choice does not depend on a newline inside the option value.

### Verification

- `python -m pytest`: 12 passed. The new regression loads `samples/evidence` and expects voltage 3.30, 3.36, and 3.48 with target 3.30 and limits 3.20 to 3.40. A second case has voltage only in later run folders and still returns those points.

## 0.2.0

The evidence folder is chosen in the HTML page.

- `pytest-junit-viewer` writes one self-contained HTML file and prints its path. Optional `--output` and `--open`. It does not take a folder or a JUnit file.
- The page has the directory picker, the run selector, the test type selector, and the comparison charts. Microsoft Edge on Windows 10 can use that picker from `file://`. The page reads the chosen files in the browser.
- There is no local server and no CLI path for the evidence folder.
- The default theme is still dark. Light theme remains a button on the page.
- The page still searches each run subfolder, recursively and without case sensitivity, for `junit.xml`, `pytest.xml`, and `results.xml`.

### Verification

- `python -m pytest`: 11 passed.
- The page script, run without a server, loads `samples/evidence` and reports voltage 3.48 on 2026-01-12 as outside the 3.40 limit.

## 0.1.0

First version of pytest-junit-viewer.

- Python package in a `src` layout, MIT license, Python 3.10+, no runtime dependencies, not published to PyPI.
- `pytest-junit-viewer FILE` writes one self-contained HTML report and prints its path. Optional `--output` and `--open`.
- The report parses pytest `--junitxml` output: testsuites, testsuite, testcase, failure, error, skipped, time, classname, system-out, system-err, and properties.
- Summary counts are passed, failed, errors, skipped, total, and duration. Tests can be filtered by status. Each test shows its message and captured output.
- `pytest-junit-viewer serve EVIDENCE_FOLDER` starts a loopback server for a folder of run subfolders. It searches each run, recursively and without case sensitivity, for `junit.xml`, `pytest.xml`, and `results.xml`. The page can also pick a folder in Edge. `file://` cannot do that.
- Measured values, targets, and min/max limits are read from JUnit properties and from `key=value` text. The page compares one measurement or classname across the selected run and earlier runs, and charts the whole run. Charts are inline SVG. Stats are count, mean, sample standard deviation, min, max, and points outside the limits.
- The default theme is dark for the single-file report and the server page. Light theme is a button, not the default.
- `samples/junit.xml` and `samples/evidence/` are checked in. Tests cover parsing, discovery, charts, the HTML report, the CLI, and the local server.

### Verification

- `python -m pytest`: 11 passed.
- `pip install .` installs the `pytest-junit-viewer` command. `pytest-junit-viewer samples/junit.xml` writes an HTML file and prints its path.
- No regression recorded against an earlier version; this is the first commit of the package.
