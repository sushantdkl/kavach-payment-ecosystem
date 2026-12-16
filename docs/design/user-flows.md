# Using the sandbox

## Start and sign in

From the repository root with Docker Desktop running, use the following commands for a normal Kubernetes deployment.

```powershell
npm run cluster:up
python scripts/sandbox.py
$accounts = Get-Content -Raw data/sandbox-accounts.json | ConvertFrom-Json
```

Open [the sign-in page](http://localhost:8080/sign-in). Use the matching entry’s email and password. Inspect one entry locally in PowerShell, for example `$accounts.merchant`. Keep the file and terminal output private. Existing sessions can switch areas where authorised. Use separate browser profiles or sign out to change accounts.

| Local entry | Destination | Typical task |
|---|---|---|
| `$accounts.customer` | [Personal](http://localhost:8080/customer) | Add sandbox funds, send or receive |
| `$accounts.merchant` | [Business](http://localhost:8080/merchant) | Himal Books, request a payment, inspect a refund |
| `$accounts.administrator` | [Administration](http://localhost:8080/admin) | Review accounts, shops, ledger and audit log |
| `$accounts.administrator` | [Kavach AI](http://localhost:8080/kavach) | Inspect operations, models and experiments |

For a new account choose Create account, set the password and four-digit MPIN twice, and save the recovery code privately. Existing accounts use Personal → Account and security → Set up MPIN. Enter the account password and confirm a new MPIN. There is no default MPIN. Use the same screen to reset it, generate a recovery code or trust a private browser. The password recovery page needs the saved one-time code. A new code replaces the previous one.

## Make and receive payments

1. Add sandbox money. Choose Send money, enter an email or payment ID and enter rupees. Check the resolved person or shop and the amount.
2. Choose Change to correct the details or enter the payment MPIN and submit once. Check the confirmed receipt and open History to find it again. If the result is uncertain, check history before starting a new payment.
3. For a personal QR open Receive money or My QR. Optionally specify a requested amount. Download the PNG, share it or copy the ID. The newest incoming list checks the server every ten seconds while visible. Generating a QR moves no money.
4. Scan & pay accepts camera access on localhost or HTTPS, an uploaded image or a manual Kavach reference. A personal or reusable shop code leads to amount review. A fixed request opens checkout with its stored amount. Other networks are unsupported.
5. In Business use Shop QR for repeated collections or New payment for a specific amount. Find the payment to refund all or part, review the confirmation and check both histories.

## Inspect operations

Use an administrator profile to open Kavach AI while a customer uses another profile. Expand API arrivals to see the latest window. Inspect the service for a longer interval. Read Changes for operator and Kubernetes events. Use Models for training outcomes and Decisions for replica recommendations. Experiments needs valid matched plans before a comparison can be interpreted. The payment sandbox remains usable when the AI API is down.
