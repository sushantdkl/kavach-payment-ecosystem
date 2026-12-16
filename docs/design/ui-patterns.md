# Reusable interaction patterns

## References and adaptations

| Product guidance consulted | Kavach application |
|---|---|
| [eSewa transfers](https://blog.esewa.com.np/send-money-to-your-friends-and-family-easily/) | Put the transfer action on the wallet and confirm the recipient before paying. |
| [Khalti business tools](https://khalti.com/business-solutions/) | Separate shop collection, payment records and reporting. |
| [Stripe dashboard search](https://docs.stripe.com/dashboard/search) | Keep search and filters next to operational lists. |
| [Wise transfer confirmation](https://wise.com/help/articles/2977946/how-do-i-download-a-transfer-confirmation) | Return to a payment through history and print its receipt. |
| [Revolut payment links](https://help.revolut.com/en-PL/help/more/revolut-pro/accepting-customer-payments/payment-links-and-how-to-use-them-for-pro/) | Give a shop a distinct request link and show its state. |
| [PayPal QR payments](https://securepayments.paypal.com/tw/cshelp/article/how-can-i-use-paypal-qr-code-to-send-or-receive-payments--help1113?locale.x=en_TW) | Offer receiving and scanning from the wallet. Kavach accepts its own IDs and references only. |

## Payment and account states

Use labelled fields and put corrective text beside the field. A password or MPIN starts concealed. Keep the toggle accessible by keyboard. Never return secrets in validation state. Password sign-in, device enrolment and payment approval are separate actions. See [OWASP authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [password recovery](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

For transfers and shop checkout the server signs the reviewed payment, including the recipient or immutable request reference, amount, note, time and a unique key. The same access session must submit within five minutes. A changed review fails before the API call. After a session refresh, review again. The payment service verifies the MPIN with the financial request and enforces idempotency and ledger rules. Retrying the same approved form uses its original key. See [OWASP transaction authorisation](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) and [ADR 0015](../adr/0015-payment-pin.md).

The dialog shows a confirmation question and available amount, role or reference. Escape or Go back cancels. Pending forms disable the submit button. Use explicit empty states for a new wallet, missing models and unmatched experiments. Use cursor links to reach older receipts or decisions.

## Monitoring

The controller collects request durations from the backend observation buffers and resource measurements from Prometheus. The UI reads the AI API via the authenticated website. Five-second overview polling is separate from the length of a measured window. Samples older than 30 seconds are marked stale. A missing sample or forecast has an explicit unavailable state. Time gaps break chart lines. Small samples carry a percentile warning. A payment produces observations and leaves the trainer and scaling policy in control of any subsequent action.
