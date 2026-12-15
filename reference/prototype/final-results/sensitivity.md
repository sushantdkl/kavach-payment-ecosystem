# Decision-weight sensitivity (open-loop replay)

40 KAVACH research runs, 4200 decisions replayed. Fidelity: the default policy reproduces 100.0% of recorded targets.

Inputs are held at what the default policy produced, so these are decision sensitivities, not measured outcomes.

| Factor | Setting | Effective deficit (s/run) | Change | Target pod-s/run | Change | Scaling actions/run | Reversals/run |
|---|---|---|---|---|---|---|---|
| Default policy | as deployed | 16.8 | +0% | 658 | +0% | 3.3 | 0.3 |
| Burst headroom | none (all ×1.00) | 20.6 | +23% | 605 | -8% | 3.0 | 0.3 |
| Burst headroom | half | 17.4 | +4% | 645 | -2% | 3.1 | 0.2 |
| Burst headroom | double | 17.1 | +2% | 719 | +9% | 3.5 | 0.3 |
| Planning capacity per pod | 40 req/s | 14.9 | -11% | 737 | +12% | 3.5 | 0.3 |
| Planning capacity per pod | 45 req/s | 15.8 | -6% | 720 | +10% | 3.5 | 0.2 |
| Planning capacity per pod | 55 req/s | 18.7 | +12% | 622 | -5% | 3.0 | 0.2 |
| Planning capacity per pod | 60 req/s | 22.4 | +33% | 590 | -10% | 3.0 | 0.3 |
| Forecast use | never (reactive only) | 20.4 | +22% | 630 | -4% | 3.1 | 0.3 |
| Forecast trust threshold | sMAPE < 20% | 18.4 | +10% | 647 | -2% | 3.3 | 0.4 |
| Forecast trust threshold | sMAPE < 60% | 16.1 | -4% | 675 | +3% | 3.4 | 0.3 |
| Forecast use | always trusted | 9.3 | -44% | 759 | +15% | 2.2 | 0.3 |
| Scale-up cooldown | 0 s | 12.1 | -28% | 686 | +4% | 3.5 | 0.4 |
| Scale-up cooldown | 30 s | 19.8 | +18% | 629 | -4% | 3.0 | 0.2 |
| Scale-down stabilisation | 30 s | 16.8 | +0% | 625 | -5% | 4.1 | 0.8 |
| Scale-down stabilisation | 120 s | 16.8 | +0% | 671 | +2% | 3.0 | 0.1 |
