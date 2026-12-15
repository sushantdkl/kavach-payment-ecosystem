# Phase 0 study guide

Read this before your supervisor meeting. Aim to answer each question aloud without notes.

## The project in four sentences

We build a small but genuine wallet and merchant payment platform that moves sandbox money. We measure how
each service behaves under load. Kavach learns from those measurements, forecasts demand a few seconds
ahead and adds or removes pods, keeping a margin for error. We compare it fairly with simpler approaches
and report whatever we find.

## Five ideas to own

1. **Why prediction can help.** Reaction time = notice + decide + start a pod + become ready. If demand rises
   faster than that, users wait. A forecast starts the clock earlier.
2. **Why it may not help.** If pods start in 4 seconds, reacting may be fast enough. If the database is the
   limit, more pods do nothing.
3. **Why headroom is a trade.** Spare capacity buys time and costs resources. Always ask "at equal cost?"
4. **Why money needs one transaction.** If a debit commits and its credit does not, money disappears.
5. **Why the novelty claim is modest.** Alipay has done this at scale, and BACC has adaptive margins. We
   offer open, component-by-component evidence on a stateful application.

## Likely viva questions

**"What is new here?"** The evidence, not the algorithm. See [research-gap.md](../research/research-gap.md).

**"Isn't your traffic fake?"** The customers are scripted and I say so. The hashing, transactions, latency
and CPU are real measurements. I do not claim the arrival patterns represent Nepali users.

**"Why not microservices?"** Money must commit together, and one machine pays for every extra hop. I split
where scaling behaviour differs.

**"Why not an LSTM?"** Hours of data, not months; trees can be inspected. The literature review cites the
systems that do use deep models, and what data they have.

**"What if Kavach loses?"** Then I explain why. My prototype already lost to four static pods on latency.

**"Your proposal said nobody studied payments."** It was wrong. I found the Alipay systems and corrected it.

**"Why can't five repetitions show significance per workload?"** With five pairs the smallest possible
two-sided Wilcoxon p-value is 0.0625.

## Watch and read

Titles and channels were checked on 15 December 2026; the videos were not watched for this guide.

- [Horizontal Pod Autoscaler Reloaded](https://www.youtube.com/watch?v=1xm_ccAYO90), CNCF
- [Concurrency Control Theory](https://www.youtube.com/watch?v=W5FFiI5ALTc), CMU Database Group
- [Distributed Systems 1.1](https://www.youtube.com/watch?v=UEAMfLPZZhE), Martin Kleppmann
- [Random Forests Part 1](https://www.youtube.com/watch?v=J4Wdy0Wc_xQ), StatQuest

**Papers to read fully, in order:** BACC, OptScaler, Straesser et al. (2022), Papadopoulos et al. (2021).
