# Known limitations

## Of the study

1. **One laptop.** Platform, database, Kavach and scripted customers share 12 processor threads. Results compare
   strategies on this computer. They are not production capacity.
2. **Scripted customers.** Their requests are real work for the system, but the researcher designed when they
   arrive. This is not evidence of how people in Nepal pay.
3. **Compressed time.** "Recurring" demand returns after minutes. Daily and weekly patterns are not tested.
4. **Fast pod starts.** Images are already on the machine. This helps every strategy that only reacts, and makes
   an advantage of forecasting harder to show.
5. **One database.** It is not scaled, and shares the computer with the pods.
6. **Whole pods.** Small differences in headroom often round to the same number.
7. **Five repetitions.** One kind of demand alone cannot show significance ([protocol](experiments/protocol.md)).
8. **The service objective and the families of demand are our choice.** Others could favour another strategy.
9. **Unusual is not malicious.** The detector is judged on planned attack-like requests sent to our own cluster.
10. **The processor runs at its base speed.** With turbo on it sometimes fell from about 3.6 to 0.4 GHz for a few
    seconds under load, which stopped everything. Turbo is off for all recorded runs, so absolute capacities are lower
    than this laptop could reach. Pauses of two to four seconds still happen now and then.
    Windows was short of memory and once its disk needed 100 ms instead of 1 ms per write for five seconds. That is
    the likely cause, but it was not proven. They can meet any strategy, and random order and repetition spread them.
11. **Literature review by one person**, mostly from abstracts and selected passages.

## Of the payment platform

1. No real money, identity checks, email or text messages. A forgotten password needs the recovery code
   that was shown once at registration. Without it the account cannot be opened again.
2. Registration tells whether an email already has an account. Hiding that needs email verification.
3. Somebody who guesses passwords can lock an account for 15 minutes. Allowing endless guesses would be worse.
4. The client address comes from a header that the website sets. A public installation needs a proxy in front that
   overwrites it.
5. The website runs once, because renewals of a session are shared in its memory.
6. Payment links and QR codes point to the configured address, `localhost` by default. A phone cannot open that.
7. Payments to one shop wait for each other, because they change the same balance. A very busy shop would be slow.
8. Webhooks may arrive twice. Receivers must use the event number.
9. The website allows its own inline scripts, which Next.js needs.

## Of Kavach

1. It must be the only one that scales a service. It checks for an HPA, not for every other possible tool.
2. It serves two services with one copy each of controller and trainer. There is no standby.
3. Pods that use the same connection for long would keep their customers after scaling. Scripted customers open a
   new connection for each request; a customer behind a shared proxy would not.
4. The measuring port is reachable from every pod of the namespace.
5. Weights of requests must be measured again when the code of an endpoint changes.
