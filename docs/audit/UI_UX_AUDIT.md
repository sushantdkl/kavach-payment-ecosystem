# Interface audit

Audited on 22 December 2026 against the website running in the kind cluster (`http://localhost:8080`), in Chrome,
with real data: the collection of 20 to 22 December and the sandbox accounts. Browser checks ran inside pause run 394,
so their requests never become training data. Earlier records: [frontend audit, 16 December](frontend-audit.md),
[accessibility audit, 16 December](../design/accessibility-audit.md), [UX decisions](../design/ux-laws.md).

## What was checked

| Check | How | Result |
|---|---|---|
| Every page opens | Playwright opens all 28 pages of the customer, shop, staff and Kavach portals ([portals.spec.ts](../../frontend/tests/browser/portals.spec.ts)) | status 200, one `h1`, no error page, no console or page error |
| Fits the screen | each page at 360, 390, 768, 1024 and 1440 CSS px | no horizontal scrolling of the page |
| Money flows | 17 browser tests: add money with a receipt, send after a name check, overdraft refused, shop request, payment and partial refund, QR by upload and by camera, MPIN and edited-review refusal, trusted sign-in and one-time recovery | all passed (see the runs below) |
| Access | a customer tries another person's receipt, the staff pages and a shop's address | refused |
| Honest empty states | a new account | "Rs. 0.00" and "No activity yet", no sample data |
| No invented content | source search and screenshots | no testimonials, user counts or sample transactions. The landing page says "Research sandbox. No real money moves." |
| By eye | full-page screenshots at 1440 px from the same run, in `frontend/test-results/pages/` (not committed): landing, wallet, send, Kavach overview, payment service, models | findings below |

## Browser runs

| Time (UTC) | Website version | Result |
|---|---|---|
| 02:11 | before the wording and chart fixes | 17 passed, 3.0 min |
| 02:41 | with the fixes, started right after deploying them | 11 passed, 2 failed, 4 not run, 5.6 min |
| 02:49 | the same, on a quiet machine | 17 passed, 2.5 min |
| 02:58 | the last wording change (models page), deployed at 02:56 | only the test that opens every page: passed, 1.4 min |

The run at 02:41 failed because of the laptop, not the website. Loading the new images into the cluster and then the
browser itself kept the processor so busy that both backend pods missed their liveness checks for 30 seconds and
were restarted (payments at 02:38, sign-in at 02:43). Pages that needed them then reported "We cannot reach the
payment service", and the QR test timed out. The pods themselves used less than one core in total (Prometheus). The
same tests passed on the quiet machine. This is one more reason why nothing else may run during a measurement.

## Findings

| # | Finding | Effect | State |
|---|---|---|---|
| U1 | A new customer's wallet page did not load after the campaign ("This page did not load"). The history query read the whole ledger | customers with few payments could not see their wallet | **Fixed** ([API audit](API_AUDIT.md) A4). All 17 tests passed afterwards |
| U2 | Charts drew counts known to be wrong. One window after a controller restart showed 20,151 requests/s on the overview and the payment service page, flattening every other point for a day | a spike that never happened | **Fixed** at the cause ([deviation 14](../experiments/protocol.md#deviations)) and in the charts: request figures come only from complete windows, so an incomplete window leaves a gap. The number left out is stated under the chart |
| U3 | Pauses were shaded as "Planned workload" | idle time looked like an experiment | **Fixed**: only scripted runs are shaded |
| U4 | The models page said "The experiments paused training" for any pause, "0 new windows are ready", "Last successful forecast training" after a rejected model, and "Ewma: worse on day" | the state of training was misread | **Fixed**: "Training has been paused since …", "No new windows were measured since the last training", "Last completed forecast training", "Worse than EWMA on day". Trainings say "Forecast rejected" or "Forecast promoted" |
| U5 | "Kavach recommends 1 pods" | grammar | **Fixed** |
| U6 | Nothing said why training was not happening | training looked broken for 29 hours | **Fixed**: status on the models page ([system audit](SYSTEM_AUDIT.md) finding 4) |
| U7 | A phone browser opens the camera only on HTTPS or `localhost` | scanning with a phone at the laptop's network address fails. Upload and manual entry still work | Open: needs HTTPS for phone demonstrations |
| U8 | The overview's "Above P95 target" can rest on two requests | an alarm from a tiny sample | Kept: the card says "2 completed. P95 and P99 are the slowest request in this sample." |
| U9 | "No detector score" did not say why: no detector, or too little traffic to judge | vague | **Fixed**: "No score: no detector, or too little traffic" |

## Heuristics, for the screens reviewed

| Heuristic (Nielsen) | Seen | Gap |
|---|---|---|
| Status is visible | sample time and mode on every Kavach page, training status, "Pause updates" | – |
| The user's language | rupees, shop names, "Send money", "Add money" | Kavach pages use P95 and sMAPE: they are for staff |
| Control and freedom | review before the MPIN, sign-out asks first, updates can be paused | – |
| Error prevention | name check before sending; an edited review is refused; overdraft refused before money moves | – |
| Recognition, not recall | four wallet shortcuts; recent activity on the wallet | – |
| Flexibility | QR by camera, by image or by typing the ID | camera needs HTTPS on phones (U7) |
| Minimal design | the send form has three fields and one button | the payment service page is long: 11 charts, a table and settings |
| Recovery from errors | a wrong sign-in says "The email or password is not right." without revealing which | – |
| Help | every chart has a one-line explanation and a table view | – |

## Accessibility (WCAG 2.2 AA)

Not repeated today: the axe-core sample of 16 December (zero violations in 22 page and width combinations) and the
keyboard walk. Checked today: no page needs sideways scrolling at 360 px, and every chart can be read as a table.
WCAG reflow is defined at 320 CSS px, which was not tested.

## Not checked

Screen readers, real phones and touch, zoom to 200% and 400%, high-contrast mode, browsers other than Chrome (Edge on
16 December), and colour contrast by measurement. No conformance claim is made.
