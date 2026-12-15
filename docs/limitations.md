# Known limitations

Started in Phase 0 and extended as work continues.

1. **One laptop.** Platform, database, monitoring, controller and load generator share a CPU. Results show
   comparisons on this machine, not production capacity.
2. **Scripted customers.** Operations are real but arrival patterns are designed by the researcher. They are
   not evidence of how Nepali wallet users behave.
3. **Compressed time.** "Recurring" demand will repeat over minutes, not days. Daily and weekly learning is
   not tested.
4. **Fast pod starts.** Images are cached locally, so start-up is quicker than in many clouds. This favours
   *reactive* scaling and makes a predictive advantage harder to show.
5. **One database, not scaled.**
6. **Whole-number replicas.** Small headroom differences may vanish through rounding.
7. **Literature review.** One reviewer; most papers read at abstract or selected-passage level.
8. **Unusual is not malicious.** The anomaly component is evaluated on scheduled conditions only.
