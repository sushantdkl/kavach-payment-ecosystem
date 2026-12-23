# What is done, what is left, and how to continue

Updated after every stage. If work stops, start here. Evidence for single items is in the
[verification checklist](audit/verification-checklist.md).

## Product refinement, 16 December 2026

| Stage | Evidence |
|---|---|
| Landing, sign-in, password recovery, MPIN and device trust | [User flows](design/user-flows.md) and [security decision](adr/0015-payment-pin.md) |
| Scan, upload, receive, transfer, shop payment, refunds and administration | [Browser verification](audit/functionality-verification.md) |
| Kavach AI, Grafana retirement, pgAdmin (removed 22 December) | [Frontend and runtime audit](audit/frontend-audit.md) |
| Reflow, keyboard, dialogs and accessibility sampling | [Accessibility audit](design/accessibility-audit.md) |
| Design and research | [System](design/design-system.md), [principles](design/ux-laws.md) and [patterns](design/ui-patterns.md) |

## Thesis review

The earlier draft is preserved. The [revised review](thesis/report/README.md) includes 11 current screenshots and the diagnostic model outcomes. The author must finish the highlighted passages, confirm ethics status, check the declaration and reconcile any separate Word edits. The protocol results remain open.

## Audit, 22 December 2026

The whole system was checked against an audit brief after the collection: [system audit](audit/SYSTEM_AUDIT.md),
with [provenance](audit/DATA_PROVENANCE_AUDIT.md), [payment API](audit/API_AUDIT.md),
[training](audit/ML_TRAINING_STATUS.md), [interface](audit/UI_UX_AUDIT.md) and [what is left](audit/REMAINING_TASKS.md).
Its corrections are protocol deviations 12 to 14. **Nothing of 22 December is committed yet**; a patch of the changes
is in `data/results/code/`.

## Remaining research

1. Done: costs, capacity, pod start and agreement with the MPIN (20 December), and the collection: 104 valid runs,
   20 to 22 December ([journal](progress.md)).
2. Done: training on the collection ran by itself. Both forecasts were rejected by the frozen rule, the detectors are
   in use. The offline study ran too, and the ACTIVE `demo` showed Kavach starting real pods, reactively
   ([training status](audit/ML_TRAINING_STATUS.md), [system audit](audit/SYSTEM_AUDIT.md#verdict)).
3. Tuning (`start tune`) stopped on 23 December at 01:48 UTC with 15 of 24 runs valid; the same start runs the
   9 that are left (about 2 hours). Then the comparison, about 35 hours (`start compare`), and components, about 9
   (`start components`). Each needs mains power the whole time (never unplug or close the laptop: on battery the
   lid puts it to sleep), nothing else running (no virtual machine), and Razer Cortex exited from its tray icon. Afterwards apply
   protocol deviation 15: runs on battery, across a sleep or during a Windows update are marked invalid, then the
   same start repeats them. `python scripts/campaign.py stop` pauses; the same
   start goes on where it stopped.
4. Export the results (`python scripts/campaign.py export`), write them down with the negative ones, and fill in the
   last checklist items.
5. Restore the processor settings of Windows ([limitations](limitations.md)) and set the lid on mains back to sleep
   ([what is left](audit/REMAINING_TASKS.md), D4).
