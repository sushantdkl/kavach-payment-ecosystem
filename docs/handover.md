# What is done, what is left, and how to continue

Updated after every stage. If work stops, start here. Evidence for single items is in the
[verification checklist](audit/verification-checklist.md).

## Product refinement, 16 December 2026

| Stage | Evidence |
|---|---|
| Landing, sign-in, password recovery, MPIN and device trust | [User flows](design/user-flows.md) and [security decision](adr/0015-payment-pin.md) |
| Scan, upload, receive, transfer, shop payment, refunds and administration | [Browser verification](audit/functionality-verification.md) |
| Kavach AI, Grafana retirement, optional pgAdmin | [Frontend and runtime audit](audit/frontend-audit.md) |
| Reflow, keyboard, dialogs and accessibility sampling | [Accessibility audit](design/accessibility-audit.md) |
| Design and research | [System](design/design-system.md), [principles](design/ux-laws.md) and [patterns](design/ui-patterns.md) |

## Thesis review

The earlier draft is preserved. The [revised review](thesis/report/README.md) includes 11 current screenshots and the diagnostic model outcomes. The author must finish the highlighted passages, confirm ethics status, check the declaration and reconcile any separate Word edits. The protocol results remain open.

## Remaining research

An MPIN check costs processor time, so payments cost more than when they were measured on 2026-12-15.
1. Deployment completed on 16 December. Both migrations succeeded. The website runs at [localhost:8080](http://localhost:8080), with the controller in Shadow mode.
2. Repeat the measurements: costs per endpoint, then capacity, pod start and the comparison with Prometheus
   (commands in [the protocol](experiments/protocol.md)).
3. Collect training data with the laptop on mains power and otherwise unused, about 19 hours.
4. Training runs by itself. Then the studies: tuning about 6 hours, comparison about 35, components about 9.
5. Export the results, write them down with the negative ones, and fill in the last checklist items.
6. Restore the processor settings of Windows, see [limitations](limitations.md).
