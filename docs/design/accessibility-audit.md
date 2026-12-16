# Accessibility audit, 16 December 2026

The target is [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). The following is a record of checks, with the limits of the evidence.

| Check | Evidence |
|---|---|
| Reflow and size | In Edge the portal test visits 28 routes at 360, 390, 768, 1024 and 1440 CSS px. The document stayed within the viewport. Wide tables have local scrolling. Payment and receipt pages also have separate workflow tests. |
| Keyboard | On a loaded wallet page, Tab focused Skip to content with a solid outline. Opening Sign out on every device with Enter focused Go back. Escape closed the dialog and restored focus to its trigger. |
| Charts | ArrowLeft on the overview chart updated the status text with a time and rate. Show as a table exposed the underlying values. Charts have units and series labels. |
| Inputs and feedback | Password visibility was toggled in the registration test. Labels, descriptions and errors are associated by generated element IDs. Submit buttons disable while pending. The amount review precedes an MPIN. |
| Alternatives | QR upload and manual entry remain available if camera access fails. The QR test used a 360 px sender and 390 px receiver. The balance can be concealed. |
| Motion and timing | Reduced-motion CSS suppresses transitions. Overview, service, receive and change views have update controls. Polling skips hidden tabs. |

## Automated sampling

A temporary axe-core installation outside the application ran in Microsoft Edge with tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa` and `wcag22aa`. It reported zero violations in 22 sampled page and width combinations on the local build. The sample covered the following routes.

- 360 px — landing, credits, registration, sign-in and recovery.
- 390 px — wallet, security, send, scanner, receive, administration, ledger, AI overview, payments service, models and changes.
- 768 px — shop overview, new payment, shop QR and payments.
- 1440 px — wallet and AI overview.

No formal conformance claim follows from these checks. Physical cameras, touch devices, screen readers, alternate browsers, zoom and high-contrast modes still need human testing. The overflow check measures the document width. It cannot detect every overlap inside a component. Screenshots are from sandbox accounts.
