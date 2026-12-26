# What is left

Ordered as the audit brief asks: research validity, then money, then model training and scaling, then the interface.
Updated 23 December 2026. Evidence for what is done is in the [system audit](SYSTEM_AUDIT.md).

## Research results (blocking the thesis)

| # | Task | Why it matters | How | Time |
|---|---|---|---|---|
| R1 | ~~Offline study of the collection~~ **Done 22 December** | Random Forest beats the simple rules on average at every horizon but fails the per-kind rule at all but one ([training status](ML_TRAINING_STATUS.md#offline-study-of-the-collection)) | `start study` | 12 min |
| R2 | Tuning of the HPA on tuning seeds (**15 of 24 runs valid**; on 23 December the watcher stopped two restarts because other programs were busy, runs 422 and 425 interrupted and not counted) | Picks the HPA target that the final comparison uses, on other seeds | `start tune` again, under the watcher, on mains with the laptop idle: 9 runs left | ~2 h |
| R3 | Final comparison of strategies | The main result: Kavach against static and HPA on the final seeds | `start compare`, with the protocol's 5 blocks, **when the owner says** | ~35 h |
| R4 | Component study | Which part of Kavach (forecast, headroom, guard) makes the difference | `start components`, 5 blocks, **when the owner says** | ~9 h |
| R5 | Write the results, including the negative ones | A simple rule that wins is a result | from `start export` | – |

R2 to R4 need a quiet laptop on mains power, like the collection.

## Model training and scaling

| # | Task | State |
|---|---|---|
| M1 | Training on the collection of 20–22 December | **Done.** Both forecasts rejected by the frozen rule (worse on "day" demand); see [training status](ML_TRAINING_STATUS.md). A forecast can be used only if a later training passes the same rule |
| M2 | Real scaling by Kavach in ACTIVE mode | **Done once, reactively**: the `demo` of 22 December started real pods ([system audit](SYSTEM_AUDIT.md#verdict)). Predictive scaling needs a forecast that passes the rule first |
| M3 | Live forecast health with a promoted model | possible only after a model is promoted |
| M4 | Unusual-workload detector | **Done.** In use for both services since 22 December |

## Data and measurement

| # | Task | Why |
|---|---|---|
| D1 | Measure the cost of endpoints outside the mix (registration, MPIN setup, code reading, counter payment, refund, top-up) | They count as one standard request each; harmless at 0.01% of demand, wrong if they grow |
| D2 | Repeat costs and capacity on a second machine or container size | Needed before any claim beyond this laptop |
| D3 | Restore the Windows processor settings after the experiments | Turbo was switched off for the measurements ([limitations](../limitations.md)) |
| D4 | Keep the laptop plugged in, open and its power button untouched during campaigns (on battery, closing the lid sleeps it: this stopped tuning on 22 December at 13:50 UTC); after the last one, set the lid on mains back to sleep (`powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 1`, then `powercfg /setactive SCHEME_CURRENT`) | The collection's two sleeps came from the lid or power button and from an empty battery, not from idle sleep, which was already off ([provenance](DATA_PROVENANCE_AUDIT.md#interruptions-during-the-campaign)). Lid on mains set to do nothing on 22 December |
| D5 | Indexes for the staff overview and shop search, after the experiments | 0.58 s and 1.15 s at 514,000 entries ([API audit](API_AUDIT.md) A5). An index now would change the measured write costs |
| D6 | After each campaign, read the Windows System log and mark runs on battery, across a sleep or during an update invalid, then start the same command again (protocol deviation 15) | Neither the client's check nor the cluster sees the power source |
| D7 | Optional: retrain without the six collection runs measured on battery, to see whether the forecasts change | They are kept; demand is unaffected, latency and processor use may not be |
| D8 | Before each campaign, shut down VMware virtual machines and exit Razer Cortex from its tray icon | Razer Cortex runs with administrator rights, so this audit could not close it; once it used 1.4 cores. On 23 December a VMware virtual machine used about 27% of the processor when tuning was due to go on |

## Money

None open. See the [API audit](API_AUDIT.md).

## Interface

| # | Task |
|---|---|
| U7 | Serve the website over HTTPS for phone demonstrations: phones open the camera, and keep the secure sign-in cookies, only on HTTPS or `localhost`, and the cluster publishes the site on 127.0.0.1 only. A proxy is written (`npm run demo:https`, [script](../../scripts/https-demo.mjs)) but **not yet tried**: it serves the site to every device on the network, so it waits for the owner's go-ahead |
| – | Screen reader, real phone, zoom and contrast checks ([interface audit](UI_UX_AUDIT.md#not-checked)) |

## Housekeeping

| # | Task |
|---|---|
| H1 | Commit the work of 22 December (nothing was committed by the audit) |
| H2 | Close the thesis passages marked in the [revised review](../thesis/report/README.md). Done on 23 December: the objective (300 ms for both services), the forecast result and the table of missing results. Left: the measurement chapter still shows the values of 15 December, before the PIN; the costs and capacity of 20 December are in the database, but the pod-start and agreement checks of that day are still on the experiments disk and have to be exported first. The yellow passages are the author's. The Word file was not rebuilt |
