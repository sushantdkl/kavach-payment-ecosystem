# Interface decisions

These are implementation choices guided by [Laws of UX](https://lawsofux.com/). A study with participants would be needed to measure their effects.

| Principle | Where to see it |
|---|---|
| Jakob’s law | Send follows recipient, amount, review, MPIN and receipt. Business and Personal share the same portal selector. |
| Fitts’s law | The four wallet shortcuts use the whole tile as the target. Primary buttons have a 48 px minimum height. |
| Hick’s law | The send form asks for a recipient, amount and optional note. It asks for an MPIN only after validation. |
| Miller’s law | The wallet requests six recent movements and links to full history. Service details separate charts by subject. |
| Proximity | The input label, hint and error stay together in Field. The payment ID sits beside the receiving identity. |
| Similarity | Buttons use the same primary, quiet and danger styles for equivalent actions in each portal. |
| Common region | One wallet panel groups balance, visibility, funding and My QR. Each service groups its own measurements. |
| Prägnanz | A sidebar or wrapping row shows one current page. Each service chart uses at most two series. |
| Aesthetic-usability effect | Tabular figures, aligned amounts and repeated receipt labels make monetary values easier to compare. |
| Von Restorff effect | A filled button names the final payment amount. Change has a quieter outline. |
| Serial position | Available balance comes first. The review ends with the amount on the submission control. |
| Doherty threshold | Pending buttons report Working and block repeated presses. Route transitions show a loading state. No elapsed-time guarantee is implied. |
| Tesler’s law | The server resolves IDs, converts rupees to integer paisa, verifies the review and reuses a payment key on retry. |
| Peak-end rule | A successful payment opens a stored receipt. On failure, the review stays available with a reason and a path to correct it. |

## Nielsen’s ten heuristics

Applied using [Nielsen Norman Group’s heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/).

| Heuristic | Concrete application |
|---|---|
| Visibility of system status | Busy forms, last sample time, stale indicators and paused updates. |
| Match with the real world | Rupees, shop names, incoming transfers and Nepal time. |
| Control and freedom | Change before paying, cancel a dialog, stop the camera, forget a browser. |
| Consistency and standards | One set of input, navigation, status and table components. |
| Error prevention | Resolve the name, compare the balance and check both MPIN entries. Confirm refunds and operator changes. |
| Recognition over recall | Show the recipient and reviewed amount again at authorisation. |
| Flexibility and efficiency | Quick sign-in on trusted devices and QR camera, upload or manual entry. |
| Minimalist design | Technical measurements live in staff views. Detailed arrivals expand on demand. |
| Error recognition and recovery | A camera error offers an upload. A low balance prevents submission. A changed review requires a fresh review. |
| Help and documentation | Inline hints explain the receiving amount, trusted devices, recovery code, limited samples and missing training data. See [user flows](user-flows.md). |
