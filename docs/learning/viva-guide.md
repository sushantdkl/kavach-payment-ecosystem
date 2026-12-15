# Viva guide

Aim to answer each question aloud, without notes.

## The project in four sentences

We built a small but genuine wallet and shop payment platform that moves sandbox money. Kavach measures it every five
seconds and learns how demand develops. It forecasts demand for the moment when a new pod would be ready, and adds or
removes pods with a safety margin. We compare it fairly with fixed pods and a tuned Kubernetes autoscaler, and report
whatever we find.

## Show it in ten minutes

1. Open <http://localhost:8080>, sign in as a customer, send money, show the receipt.
2. Sign in as the shop, create a payment request, pay it as the customer, refund it.
3. Sign in as the administrator. Open *Ledger*: all debits equal all credits.
4. Open *Kavach AI* → *Sign-in service*: demand, forecast, pods, latency.
5. Open *Decisions* and read one reason aloud.
6. Open *Models*: which method won, and which were rejected and why.
7. Run `kubectl -n kavach-pay get pods -w` in a terminal while a run is going.
8. Open *Experiments*: the comparison, including runs that failed.

## Follow one payment through the code

Browser → [website server](../../frontend/src/services/payment-api.ts) (adds the token from a cookie scripts cannot
read) → [HTTP layer](../../backend/src/kavach_pay/presentation) (checks form and role) →
[use case](../../backend/src/kavach_pay/application) → [rules](../../backend/src/kavach_pay/domain) →
[PostgreSQL](../../backend/src/kavach_pay/infrastructure): one transaction books debit, credit, payment and the message
for the shop. Either all of it happens, or nothing.

## Follow one decision

[control.py](../../ai/src/kavach_ai/application/use_cases/control.py) reads all pods → merges histograms → demand →
features → model → [decision.py](../../ai/src/kavach_ai/domain/policies/decision.py) → Kubernetes `scale` → database.

## Questions to expect

**What is new here?** The evidence, not the algorithm. There is little open, component-by-component evidence for a
payment application with a real database. See [research-gap.md](../research/research-gap.md).

**Your proposal said nobody studied this.** It was wrong. I found the Alipay systems and corrected it.

**Isn't your traffic fake?** The customers are scripted, and I say so. Hashing, transactions, latency and processor time
are real measurements. I do not claim that arrivals look like those of Nepali users.

**Why not average the P95 of all pods?** Pod A answers 1,000 requests with P95 100 ms, pod B 10 requests with 900 ms. The
average says 500 ms, but nearly all customers saw 100. I add the histograms and take the percentile of the sum.

**Why forecast demand and not pods?** Demand is a fact about customers. Pods follow with arithmetic that I can check by
hand, and a wrong model can be switched off without losing the rules.

**Why is latency not a feature?** It depends on the pods. The model would learn my old decisions.

**Why this horizon?** It is the measured time that a pod needs, plus one measurement. Further is harder and useless.

**Why not an LSTM?** I have hours of data, not months. Trees can be inspected and train in seconds.

**How do you know that nothing leaks from the future?** Runs are split by time, stay whole, and examples are built after
the split. Plans used for tuning and judging have different numbers.

**What is headroom?** Capacity kept free. At 10%, a pod that can serve 50 is planned for 45. Adaptive headroom grows when
forecasts were recently too low.

**What if the model is wrong?** It may only add pods, never argue away real demand. When it is worse than "nothing
changes" for five minutes, it is ignored. Without it, Kavach reacts.

**What if Kavach crashes?** Pods stay as they are and payments go on.

**Can Kavach see customer data?** No. It has another database, another role without the right to connect, and
measurements without addresses, accounts or bodies.

**Is an unusual workload an attack?** No. It says that the mix of requests is different. It cannot know intentions.

**Why one program and not ten microservices?** A payment must be booked in one transaction. I split where scaling differs.

**Why can one kind of demand not be significant?** With five pairs the smallest possible p-value is 0.0625.

**Why whole paisa and not decimals?** 0.1 + 0.2 is not 0.3 in floating point. Whole numbers are exact.

**What if a customer clicks twice?** The request carries a key. The same key gives the same payment, never a second one.

**What if Kavach loses?** Then I explain why. A negative result that was measured fairly is a result.

## Before the viva

- Repeat one capacity measurement yourself and compare it with the stored one.
- Change one rule, see which test fails, and change it back.
- Read in full: BACC, OptScaler, Straesser et al. (2022), Papadopoulos et al. (2021).
- Know the [limitations](../limitations.md) better than the examiner does.

## Watch

Titles and channels were checked on 15 December 2026. The videos were not watched for this guide.

- [Horizontal Pod Autoscaler Reloaded](https://www.youtube.com/watch?v=1xm_ccAYO90), CNCF
- [Concurrency Control Theory](https://www.youtube.com/watch?v=W5FFiI5ALTc), CMU Database Group
- [Distributed Systems 1.1](https://www.youtube.com/watch?v=UEAMfLPZZhE), Martin Kleppmann
- [Random Forests Part 1](https://www.youtube.com/watch?v=J4Wdy0Wc_xQ), StatQuest
