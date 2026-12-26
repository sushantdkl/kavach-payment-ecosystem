# Literature Review

The review asks a practical question of each source: what would change in this project if its finding were true? Papers were found through scholarly search engines, through the references of surveys, and by following authors of systems close to this one. Every entry in the bibliography was checked against its publisher's record. Two limits must be named. The search was carried out by one person, and many papers were read through their abstracts and selected sections and not completely. [[To complete by the author: read in full every paper on which an argument depends.]]

!fig literature | Six themes of the literature

## Reactive Autoscaling

Autoscaling is usually classified by when it acts. Qu et al. (2019) survey methods for web applications and separate those that respond to measured load from those that anticipate it. Reactive methods dominate in practice because they are simple, need no history and cannot be wrong about the future. The HPA is the best-known example. Its rule multiplies the present number of pods by the ratio of the measured value to the target, and rounds up (Kubernetes, 2026).

Two details of this rule matter here. It ignores small deviations within a tolerance, and it treats pods that are not ready with caution, since their processor use says little. Nguyen et al. (2020) examined the HPA in detail and showed that its behaviour depends strongly on the metric that feeds it and on how often that metric is collected. The first study of this project met the second detail in an extreme form. A single saturated pod failed its readiness check, the HPA therefore set its processor use aside, and the service stayed at one pod while almost every request failed. The lesson is not that the HPA is bad. It is that a reactive controller is only as good as what it can see.

## Predictive Autoscaling

The idea of forecasting load is older than Kubernetes. Gong et al. (2010) predicted resource demand of cloud applications from recurring patterns, and Roy et al. (2011) combined a workload forecast with a search for the cheapest sufficient allocation. At Google, Autopilot adjusts jobs from their history, and Rzadca et al. (2020) report that it reduced the gap between reserved and used resources from 46% for manually managed jobs to 23%. They also describe something less technical: engineers accepted it after they could see its recommendations before these were applied. The Shadow mode of Kavach follows this observation.

Cloud providers sell predictive scaling as well. The services of Amazon Web Services (2026), Google Cloud (2026) and Microsoft (2026) learn daily and weekly cycles from at least a day to a week of history and prepare machines hours or minutes ahead. They address a different problem. A cycle repeats; a ticket sale may happen once. For sudden events the useful horizon is set by the time a pod needs to start, and is therefore measured in seconds.

More recent work uses recurrent and other deep networks (Dang-Quang & Yoo, 2021) or selects the metrics for each application before learning (Pintye et al., 2024). Kumar et al. (2026) organise this field and note that many methods are still tested only in simulation. Straesser et al. (2022) ask why so few of them reach production, and point to overloaded services that confuse the controller. Both observations shaped this project. It tests on a running system, and it includes overload on purpose.

## Scaling Under Uncertainty

A forecast without a margin is a bet. Shen et al. (2011) recognised that predictions are sometimes too low and corrected them with a small addition based on recent errors. Gandhi et al. (2012) showed another form of margin: capacity that is released slowly protects against changes that nobody predicted. Later systems derive the margin from the uncertainty of the forecast itself, for example MagicScaler (Pan et al., 2023) and RobustScaler (Qian et al., 2022).

The nearest relative of this project is BACC by Liu et al. (2026), a preprint that applies adaptive conformal inference to any forecaster and then steers how much of a reliability budget is used. Its existence means that adaptive headroom cannot be presented here as an invention. It can be examined under conditions that BACC did not include, such as a service with a transactional database, small models and a retraining step that is tested as a separate factor.

## Bursts and Attack-Like Traffic

Bursts are the hardest case for a forecaster because their beginning carries no warning. Abdullah et al. (2022) combined forecasting with burst detection and, in simulation, reduced violations considerably while spending more. Meng et al. (2026) distinguish bursts that were predicted from those that were not, and increase their estimate deliberately only for the second kind. The distinction is sensible: a peak that returns every hour is large, but it is no surprise.

On the hostile side, Xie and Yu (2009) studied how to notice application-layer attacks on popular websites, where each request looks legitimate. Ben David and Bremler-Barr (2021) showed the weakness of autoscaling itself, which is treated below as a case study. Taken together, this literature advises against asking an autoscaler to identify attackers. It can limit its own cost and its own oscillation, and leave judgement to systems that can see who is asking.

## Payment Platforms

The proposal assumed that payment interfaces had not been studied. They have, at Ant Group, which operates Alipay. DeepScaling (Wang et al., 2022, 2024) forecasts workload, estimates processor use and chooses a stable target, and the later paper reports deployment across more than 1,900 microservices. Xue et al. (2022) trained a policy by meta reinforcement learning on Alipay applications. OptScaler (Zou et al., 2024) joins a proactive and a reactive part in one optimisation and reports more than 36% fewer violations than the methods it was compared with.

These are strong results from real operations, and they are out of reach for anybody else. The traces are private, the models are large and the applications cannot be inspected. A student, or a small provider, cannot use them to find out what would happen in a small system with one database.

## Correct Payments Under Load

Scaling adds copies, and copies act at the same time. The database literature explains what may go wrong. Berenson et al. (1995) showed that common isolation levels permit anomalies that surprise programmers, and Ports and Grittner (2012) describe how PostgreSQL offers a stricter level. Helland (2016) argues that systems which cannot use one large transaction must be built from messages that tolerate repetition. Payment companies apply the same ideas in public: Stripe documents keys that make a repeated request safe (Stripe, 2026) and describes an internal ledger for validating money movement (Stripe, n.d.).

Kavach Pay uses these lessons conservatively. One service writes money in one database transaction, and messages to shops are first stored together with the booking and sent afterwards. Microservices were considered and rejected. Their separation of data creates consistency problems that practitioners still struggle with (Laigner et al., 2021), and for a small system a single program can perform at least as well (Blinowski et al., 2022).

## Fair Evaluation

It is easier to make a controller look good than to make it good. Papadopoulos et al. (2021) propose principles for performance studies in clouds, among them repeated experiments, several workloads, a full description of the environment and open artefacts. Schroeder et al. (2006) show that the way load is generated can reverse conclusions. Bergmeir and Benítez (2012) discuss how forecasts should be validated when neighbouring observations depend on each other. For this reason the data here are divided by time and by complete runs. A random division would place neighbouring seconds of the same burst into both the training and the test part, and the result would flatter every model.

!table themes | What the literature changed in this project | 20,40,40
| Theme | Finding | Consequence here |
| Reactive scaling | Late by design, and blind to pods that are not ready | Own measurement of arrivals; health checks on a separate port |
| Predictive scaling | Useful with a reactive safety net and visible recommendations | Measured demand always counts; Shadow mode before Active |
| Uncertainty | Margins from recent errors work, and are not new | Adaptive headroom is tested, not claimed |
| Bursts and attacks | Rate alone does not reveal intention | "Unusual" limits the size of a step and accuses nobody |
| Payment platforms | Strong but closed evidence | The gap is stated as missing open evidence |
| Correct payments | Concurrency breaks careless code | One transaction, row locks, keys, a ledger that must be zero |
| Fair evaluation | Load, tuning and discarded runs decide results | Open load, tuned rival, every attempt stored |

# Case Study 1: Netflix Scryer and the Reactive Safety Net

## Introduction

Scryer was described by Netflix in an engineering article (Netflix Technology Blog, 2013). The company streamed video from rented machines and had used the reactive autoscaling of its provider. Three situations were handled badly: demand that rose faster than machines could start, outages after which customers returned all at once, and patterns that differed through the day. Scryer forecast demand from its history and prepared machines in advance.

## Ethical Issues

The case contains no personal scandal, and that is worth a remark. Its ethical side lies in what an operator tells others. The article explains what worked and says little that would allow a reader to test it. There is no controlled comparison and no public data. A reader who copied the idea would be acting on the reputation of a company. For a thesis the lesson is uncomfortable: a convincing story is not evidence, including one's own.

## Reasons for Success and Limitations

Scryer worked because video demand has a strong daily rhythm, because the company had years of history, and because the reactive mechanism stayed active underneath. The article calls it a safety net. The same features limit the transfer. A new wallet has no years of history, and a sale that is announced in the morning does not follow yesterday's curve.

## Conclusion

Prediction should be added to reaction and should not replace it. In Kavach the number of pods follows the larger of two values, the demand that is measured and the demand that is forecast. A bad forecast can therefore waste pods, but it can never take away one that is needed now.

# Case Study 2: Scaling Alipay at Ant Group

## Introduction

Ant Group operates Alipay, and its researchers have published several systems that scale its services. DeepScaling estimates how a forecast workload turns into processor use and aims for a stable level (Wang et al., 2022, 2024). OptScaler combines forecasts with an online correction in one optimisation (Zou et al., 2024). Xue et al. (2022) used reinforcement learning. For this thesis the case is the most important of the three, because the service is a payment service and the demand is real.

## Ethical Issues

Two issues stand out. The first is dependence. When decisions about essential infrastructure are made by deep networks, an operator must trust a recommendation that it cannot fully explain. The second is inequality of knowledge. The company can learn from its results, and the public can read them, but nobody else can verify them. Protecting customer data is a good reason for not publishing traces. The effect is still that small providers learn that such scaling is possible and not whether it would help them.

## Reasons for Success and Limitations

The systems succeed through scale. They have enormous data sets, many similar services, and engineers who can supervise them. Saving a few per cent of processor use is worth a research team when the fleet is large. The reported gains, including more than 100,000 processor cores saved per day in the later DeepScaling paper, do not translate to a system with two services and one database. There the cost of the model itself, its training and its supervision may exceed the saving.

## Conclusion

The chain used by these systems, from demand through processor use to capacity, is sound and is adopted here with simple parts. Demand is measured in standard requests, the processor cost of each request is measured directly, and capacity is the rate at which one pod still meets its objective. What is added is openness. The reader can repeat each of these measurements.

# Case Study 3: The YoYo Attack on Autoscaling

## Introduction

Ben David and Bremler-Barr (2021) studied an attack that turns the strength of autoscaling against its owner. The attacker sends a short burst and waits. The autoscaler adds capacity, the burst ends, and the capacity is slowly removed. Then the next burst comes. The service is slow during each rise, and the owner pays for capacity that serves nobody.

## Ethical Issues

Publishing an attack always raises the question whether it helps attackers more than defenders. The authors worked on their own installation and proposed a way to detect the pattern, which is the responsible form of such research. This project faces the same question in a smaller form, because it contains programs that create bursts. They are fixed to the local cluster, they have an upper limit, and the thesis describes shapes and rates and not methods for hiding an origin.

## Reasons for Success and Limitations

The attack succeeds because the autoscaler has no memory of having been fooled before, and because adding capacity takes time. In the published experiments much of the cost came from additional machines. This project has one machine and adds only pods, so its price is expressed in pod-seconds and not in money. Its results cannot be read as costs of a cloud bill.

## Conclusion

A controller must be judged on what it spends while it is being provoked. Recurring bursts are therefore one of the five kinds of demand in the main comparison, pod-seconds are printed beside every result, and a decision to remove capacity waits until the need has been lower for a full minute.

# Literature Synthesis: Lessons from the Case Studies and the Gap They Leave

The three cases describe the same mechanism under different light. Netflix shows that anticipation helps when the past repeats and when reaction remains underneath. Ant Group shows that it helps a payment platform, at a size at which almost any saving matters. The YoYo study shows that readiness to add capacity can be abused. None of them failed as engineering. What separates them is how much a stranger can learn from them.

!table lessons | Lessons of the case studies | 18,28,27,27
| Case | What it showed | What it left open | Mechanism it produced here |
| Netflix Scryer | Forecasts help with repeating demand | No controlled comparison; years of history needed | The larger of measured and forecast demand decides |
| Ant Group | Payment platforms gain from prediction | Closed systems; large models | The same chain with parts that can be checked by hand |
| YoYo attack | Elasticity can be exploited | Cost of additional machines dominates | Slow removal, limited steps, cost shown beside benefit |

On one side of the gap are real platforms with closed evidence. On the other are open studies whose services are simulated or store nothing. @fig:gapmap@ shows the space between them. The gap addressed by this thesis is stated as follows: existing payment-platform autoscalers are evaluated on closed production systems, while reproducible studies mostly use simulated or synthetic services. There is little open evidence, component by component, on whether light forecasting, adaptive headroom, safeguards for unusual demand and gated retraining improve reliability and efficiency for a working, database-backed payment application.

!fig gapmap | Where this project stands

The word *little* is chosen with care. It refers to the literature found by this search. Another search will be made before submission, because several of the closest works appeared in 2026.

# The First Study: Kavach AI and Why It Was Started Again

This chapter reports the first study because the second cannot be understood without it. The results below belong to that study alone. They were produced by another application, with other models and at another processor speed, so they must not be compared number by number with anything measured later.

## What Was Built

The first study consisted of a small stateless interface that imitated payment requests, a Kubernetes cluster on the same laptop, a load generator, a collector, a Random Forest forecaster, an XGBoost classifier for the shape of demand, and a controller with three modes. Its forecaster looked ten seconds ahead. Three strategies were compared: four fixed pods, an HPA whose settings had been tuned, and Kavach. Eight kinds of demand were repeated five times for each strategy, which makes 120 runs. Six further attempts were invalid because of the instruments, and were kept.

## What It Found

!fig old_p95 | First study: P95 latency of the three strategies

!table oldresults | First study: Kavach compared with the two other strategies, mean difference per run | 40,32,28
| Measure | Against the tuned HPA | Against four fixed pods |
| P95 latency | 1,139 ms lower (95% interval 403 to 2,012) | 348 ms higher |
| Time outside the objective | 22.6 s lower (7.9 to 39.7) | 4.75 s higher |
| Scaling delay | 31.7 s lower (17.5 to 47.9) | not applicable |
| Pod-seconds | 222 higher (140 to 314) | 82 lower, not significant |
| Share of errors | 0.114 lower, not significant after correction | no errors in either |

Against the HPA the result was clearly favourable for latency and unfavourable for cost. Much of the advantage came from a single situation. Under sustained overload the HPA stayed at one pod, 92.3% of requests failed and its P95 reached 9.1 seconds, because the saturated pod was no longer counted as ready. Kavach, which watched latency and errors directly, left the same situation with 1.9% errors. On the flash crowd the HPA was faster, with a median P95 of 325 ms against 435 ms, because Kavach paused for 15 seconds between two steps.

The comparison with four fixed pods was sobering. They kept the median P95 below ten milliseconds in every kind of demand. Over all runs they were faster than both autoscalers, and Kavach did not save a significant number of pod-seconds against them. @fig:old_pods@ shows the price side.

!fig old_pods | First study: pod-seconds of the three strategies

## What Its Model Could and Could Not Do

The forecaster had been trained on simulated measurements of generated workloads. On such measurements it beat the last-value rule by 42.2% at ten seconds, and the advantage shrank to 7.3% at thirty. On real measurements the advantage was 33.6% in a first check and 20.7% in a later, larger one. Models that were trained again on real measurements had no skill at all, between 6.9% worse and 1.0% better than the simplest rule. The reason was found quickly: the recorded training runs contained no bursts.

!fig old_skill | First study: forecast skill on simulated and on real measurements

A replay of 4,200 recorded decisions showed which settings mattered. Ignoring every forecast increased the time with too little planned capacity by 22%. Trusting every forecast reduced it by 44% for 15% more pod-seconds. Removing the headroom increased it by 23%. The forecast and the margin were therefore of similar weight, which is one reason why the second study separates them.

!fig old_sensitivity | First study: effect of single settings in a replay of recorded decisions

## Why It Was Not Enough

A review of the code and results listed the weaknesses without defending them. @tab:review@ contains the list and the answer given to each in the second study.

!table review | Weaknesses of the first study and the answer of the second | 34,33,33
| Weakness | Why it matters | Answer |
| Processor load came from a hashing loop | The cost per request was chosen, not measured | Real password hashing, real transactions, cost measured for ten kinds of request |
| A wait of 2 ms was inserted | Part of the latency was invented | No inserted delays anywhere |
| Nothing was stored | A database can be the true limit of a payment service | PostgreSQL with a double-entry ledger |
| The forecaster learnt from simulated measurements | The skill of the model depended on the simulator | Only recorded windows are accepted for training |
| Training runs had no bursts | Refitted models had nothing to learn | Nine kinds of demand, present in every part of the split |
| Completed requests were counted as demand | Overload looked like falling demand | Arrivals are counted, weighted by cost |
| Health checks shared the worker with the business | A busy pod looked broken | Separate port and thread |
| The margin was fixed | Its value was never questioned | Fixed and adaptive margins are compared |

One further correction concerns a belief and not the code. The first study's plan described its data collection as mainly computer-level measurement. The review found that it had already recorded requests, latency and pods. The real problem was not what it measured but what there was to measure.

## The Decision to Begin Again

Two ways were possible. The old application could have been extended, or a new project could be started. Extending seemed faster. It would also have mixed two sets of rules and two kinds of evidence in one place, and sooner or later a number from one would have appeared beside a number from the other. The second study was therefore given its own project, its own cluster and its own database. The first one remains unchanged, so that its results can still be reproduced.

What was carried over is method and not code: a protocol fixed in advance, random order within blocks, invalid runs kept with their reasons, Shadow before Active, exactly one program that may scale a service, a reason for every decision, and a quiet computer during measurements. Starting again cost several months of finished software. It was the right decision, because the first study had shown how well a controller can manage a service that does not exist.

# Integration of Tools and Technologies

The second system has six layers. @fig:layers@ gives their names and @tab:tools@ the tools. Each tool was chosen for a stated reason, and several popular ones were left out for reasons that are equally stated.

!fig layers | Layers of the second system

!table tools | Main tools and the reason for each | 22,28,50
| Part | Tool | Reason |
| Website | Next.js, React, TypeScript | Its server can keep sessions, so a script in the browser can never read a token |
| Services | Python, FastAPI | The same language as the machine learning, with types checked at the border |
| Database | PostgreSQL 17 in Docker | Transactions, constraints and triggers that can enforce the rules of money |
| Cluster | Kubernetes with kind | A complete cluster on one laptop, free of cost |
| Independent measuring | Prometheus | A second opinion about Kavach's own numbers |
| Models | scikit-learn, XGBoost | Tested implementations (Chen & Guestrin, 2016; Pedregosa et al., 2011) that train in seconds |
| Screens for operators | Own pages in the website | One access control and one design, no additional platform |

## The Payment Platform

Kavach Pay is a small but complete payment service. A customer can register, receive sandbox money, send it, pay a shop by link and read the history. A merchant can ask for a payment, return part of it, read a report and receive signed messages. An administrator can look at customers, shops and payments, approve a shop and check the ledger. @fig:home@ to @fig:ledger@ show the running system on 16 December 2026. The wallet and sending screens use a separate sandbox database. The shop, staff and operations screens show the revised site running on the local Kubernetes cluster.

!shot home | Public page of Kavach Pay
!shot wallet | Customer wallet with recent activity
!shot merchant | Merchant area

The inner structure follows four rings: domain, application, infrastructure and presentation. The rules of money are in the innermost ring and know nothing about the web or the database. A test reads all imports and fails if a ring depends on one outside it. This was introduced after the first version of the backend had mixed everything in one place and had to be rebuilt.

The same program is started in three roles, for sign-ins, for payments and for messages to shops. Sign-ins and payments can therefore be scaled separately although there is only one code base. Fowler (2015) recommends beginning with a monolith, and here the experiment itself supplied the argument. Two services with very different costs are needed for the study, but separate databases would add failures that have nothing to do with the question.

## Money That Must Balance

Each amount is a whole number of paisa, because decimal fractions in a computer are not exact. A transfer writes two entries, one negative and one positive, in one database transaction. A trigger calculates their sum at the end and refuses anything but zero. Another refuses to change or delete an entry, and a constraint refuses a negative balance. These rules are enforced by the database and not only by the program, so that a programming error cannot bypass them.

!fig transfer | The path of a transfer

The platform had processed 100,048 ledger transactions with 200,096 entries by 16 December 2026, almost all of them created by the measurements described below. Their sum is zero. The last full check by an administrator, on the evening of 15 December, compared 87,495 transactions with all payments, refunds and transfers and found no disagreement.

!shot ledger | The ledger check in the administrator area

## Signing In and Paying Safely

Passwords are hashed with Argon2id, a method that is deliberately expensive in memory and time. This has a consequence for scaling that the first study could not show: the most expensive request of the platform is the one that protects it. A session lives on the server of the website, the browser holds only a cookie that scripts cannot read, and a stolen renewal token betrays itself, because each one can be used only once.

The National Institute of Standards and Technology (2025) recommends at least fifteen characters for a password that is the only factor. The platform currently accepts six, a decision made for convenience in a sandbox and recorded together with its cost. It would not be acceptable with real money. A four-digit PIN for confirming payments, a recovery code and payments by QR code were added to the services on 16 December. Wrong PINs lock the payment function for fifteen minutes after five attempts, and block it after ten. Browser checks covered an incorrect MPIN, a changed payment amount, a successful transfer and a shop refund. The camera test used generated QR frames in a browser video stream. Physical phone tests remain open.

## Kavach AI

The controller repeats the loop of @fig:loop@ every five seconds. It reads the observations directly from each pod, because the interval at which Prometheus collects was too slow for this purpose. Prometheus remains in place as an independent witness.

!fig loop | The control loop of Kavach

The decision begins with one formula. The demand is divided by the rate that one pod can serve safely, reduced by the headroom, and the result is rounded up. @fig:pods@ works through an example.

!fig pods | From demand to pods

Safety rules then limit the result. Pods may be added at once, but at most four at a time, or two while demand is unusual. They are removed one at a time after a minute of lower need. If the database is the narrowest point, no pods are added, because more pods would only press harder on it. If the measurements are old, nothing changes.

The headroom follows adaptive conformal inference. After each forecast the controller calculates by how much the real demand exceeded it. The margin is chosen so that about 95% of recent shortfalls would have been covered, and the level is corrected after every miss. It may move between 5% and 30%. With a shortfall of 12%, for example, the margin becomes 0.12 / 1.12, or 10.7%.

!fig modes | Three modes of the controller

Every decision is stored with its inputs and reasons, including the decision to do nothing. An operator can read them, as @fig:decisions@ shows. The overview in @fig:kavach@ shows real requests on the local Kubernetes cluster during browser checks. Each service reported its own request rate and latency. In Shadow mode the controller recorded its recommendations while the Kubernetes autoscaler controlled the replica counts.

!shot kavach | Kubernetes service overview during browser checks
!shot decisions | Recorded decisions with their reasons

## Two Databases

Payments and measurements are stored separately. The program that decides about pods cannot read a customer, even by mistake, because its database role has no right to open the other database. The only number the two share is the measured rate of requests. This separation was the simplest way to make a promise about privacy that can be verified.

## Technical Challenges Encountered

The difficulties below took more time than the models, and they are reported because similar projects will meet them.

**The processor slowed itself down.** During the first collection of data everything stopped for some seconds at irregular intervals. Memory, disk, database and programs were excluded one after the other. The counters of the operating system finally showed that the processor had fallen from about 171% to 19% of its base speed. Laptops do this to protect themselves. Switching off the turbo mode kept the speed at 98.8% of 2.1 GHz during a test of ten minutes, and the delay of the load generator at P99 fell from more than two seconds to ten milliseconds. The price was a lower capacity, and all earlier measurements had to be repeated. One pause of about two seconds remained.

**Counting requests was misleading.** A sign-in costs about eight times as much as reading a wallet. Ten requests per second can therefore be a small or a large load. Demand is now expressed in standard requests, in which each kind counts according to its measured cost.

**One cost was impossible.** The first value for signing out was 0.05 ms. The program had subtracted the cost of 907 sign-ins that belonged to the preparation of the run. Accounts and sessions are now prepared before the measurement begins, and the value is 10.9 ms.

**The check of the ledger would have stopped working.** With 175,000 entries it needed seven seconds, and requests ended after ten. A browser test found this before a user did.

**Two controllers must never share a service.** When an HPA and Kavach act at the same time, each corrects the other. Kavach therefore refuses to act while an HPA exists for the same service.

# Ethical Reflection in Development

Ethical decisions in software rarely arrive with a label. They appear as ordinary choices about a default value or a word. This chapter describes some that changed the system.

The word *attack* was the first. Early drafts of the interface announced suspicious traffic, and it would have looked impressive. But the detector counts requests and has never seen an attacker, and a family business that sells tickets would have been marked as a criminal. The label became *unusual*, the customers are still served, and the only consequence is a smaller step.

The empty chart was the second. The model page now separates rejected candidates from any forecast approved for use. It would have been easy to fill it with an example, and somebody would eventually have taken the example for a result. A missing measurement is shown as missing and never as zero, since zero is also a measurement.

The third concerned invalid runs. Of 123 labelled entries in the record on 16 December, 24 are marked invalid: some because the load generator was late, some because the author interrupted them, some because the processor had slowed down. Most of the attempts at collecting training data belong to this group. The number is not flattering. It is given here because a reader who saw only the valid runs would believe that measuring on a laptop is easy.

The fourth is the help of artificial intelligence in writing software and text. It made a project of this size possible for one person. It also makes it possible to submit something that one does not understand. The log of this help, the tests and the decision records exist so that the author can check and explain each part, and the responsibility for doing so cannot be given away.

# Findings for Research Question 1: Technical Results So Far

!rq1 RQ1: How far can short-term forecasting and adaptive headroom keep a working payment API within its latency objective, compared with static allocation and a tuned reactive autoscaler, and at what cost in pods?

!box The main answer to this question is pending. This chapter reports the measurements that had to come first, and marks clearly what is still missing.

## Overview

Four measurements were needed before any comparison could be fair: what a request costs, what a pod can serve, how long a pod needs to start, and whether the measuring itself can be trusted. All values were recorded on 15 December 2026 with the processor at its base speed, before the payment PIN was added. @tab:measured@ summarises them.

!table measured | Measurements of the two services at base speed | 40,30,30
| Measure | Sign-in service | Payment service |
| Latency objective (P95) | 300 ms | 200 ms |
| Highest safe rate of one pod, three repetitions | 5.8, 7.7 and 6.5 per second | 22.1, 22.1 and 26.2 per second |
| Rate used for planning, 80% of the median | 5.2 per second | 17.7 per second |
| Start of a pod, median | 8.4 s quiet, 8.8 s busy | 9.2 s quiet, 8.4 s busy |
| Start of a pod, slowest of 20 | 11.5 s | 10.3 s |
| P95 by Kavach and by Prometheus | 208.5 and 201.9 ms | 103.3 and 99.7 ms |
| P99 by Kavach and by Prometheus | 382.5 and 322.1 ms | 282.9 and 269.2 ms |

## The Cost of a Request

Each kind of request was sent alone to one pod, three times, and the processor time per request was calculated. One of 32 runs was invalid and was repeated.

!fig costs | Processor time of each kind of request

The picture is dominated by one bar. Checking a password takes 74.4 ms of processor time, while reading a wallet takes 9.3 ms and sending money 16.3 ms. The security of the password hash is bought with exactly this time, so it is a property of the service and not an error. It has two consequences. A rush of sign-ins is far heavier than a rush of balance checks, and any controller that counts requests alone will misjudge one of them.

## The Capacity of a Pod

The rate of standard requests was then raised step by step on a single pod until the objective was missed, again three times.

!fig capacity | P95 of one pod at rising demand, at two processor speeds

Both services show the same behaviour, which queueing theory predicts. Latency hardly changes over a wide range and then rises steeply within one or two steps. A controller that waits for latency to rise has therefore very little time. The right-hand picture shows the payment service at base speed remaining near 110 ms at 22 requests per second and reaching 244 and 317 ms at 26 in two of the three repetitions.

The figure also shows the effect of the turbo mode. In the first attempt, at the higher and unstable speed, one pod appeared to serve 45 payment requests per second for planning. At base speed the value is 17.7. Had the first value been used later, when the processor slowed down, Kavach would have planned less than half of the pods that were needed, and the fault would have looked like a bad forecast.

The sign-in service has an uncomfortable property. Even at low load its P95 is about 240 ms, because the password hash dominates, and its objective is 300 ms. The objective had been fixed earlier and was not moved. Little room is left, and it is possible that no strategy will keep it during a rush.

## The Time Until Help Arrives

Forty pods were started, half of them while the service was busy, and the time until each served requests was recorded.

!fig podstart | Time until a new pod serves requests

The median lies between 8.4 and 9.2 seconds, and the slowest start took 11.5 seconds. Adding one measurement interval of five seconds gives 16.5 seconds, which rounds up to four windows. This is why the forecast looks 20 seconds ahead. A shorter horizon would deliver pods too late. A longer one would be less accurate without any benefit. The images were already on the computer, and in a cloud they might first have to be downloaded. Start times there would be longer, which would favour prediction.

## Whether the Measuring Can Be Trusted

Kavach keeps the duration of every request, whereas Prometheus sorts durations into ranges and estimates within them (Prometheus, 2026). If both see the same traffic they should agree approximately.

!fig agreement | Percentiles by Kavach and by Prometheus for the same requests

The number of requests differed by less than 1%, with 1,756 against 1,761 for sign-ins and 5,882 against 5,928 for payments. P95 differed by about 3% for both services. The largest difference was P99 of the sign-in service with 16%, which is expected where few requests fall into a wide range. The agreement is good enough to rely on Kavach's numbers, and the difference at P99 is a reason to prefer them for that percentile.

## First Recorded Demand

Collection began after these checks. By 16 December two runs were valid, one of recurring bursts and one of a compressed day. @fig:recorded@ shows the second. The HPA that does the scaling during collection added its second payment pod after about two and a half minutes, shortly before the first peak of payments, and the second sign-in pod some seconds later, when sign-ins had already passed their peak.

!fig recorded | One recorded run of the compressed day

A separate check used a restored copy of these records. The saved XGBoost candidate produced predictions for 290 payment examples. When the trainer ran again, it selected XGBoost for sign-in and Random Forest for payments on the validation split. Both had higher mean absolute errors on the test split than simply repeating the latest value. The validation and test splits lacked both planned workload families. Neither candidate was promoted. This check establishes that the pipeline ran and rejected weak candidates. The planned test of H1 still requires the complete collection.

One run proves nothing, and the figure is shown only to make clear what a training example looks like. The demand comes from scripted customers, but the latency, the processor use and the pods are the real reaction of the platform.

## What Is Still Missing

!table pending | Results to be added | 30,44,26
| Result | How it will be obtained | Expected effort |
| Costs and capacity with the PIN | Steps 1 to 4 repeated on 20 December 2026 | Measured; still to be written into this chapter |
| Forecast error of five methods | Trained on the collection of 20 to 22 December, 104 valid runs, judged once on unseen runs (H1) | Done 22 December: both forecasts rejected by the rule |
| Best setting of the HPA | Four targets on separate demand | 15 of 24 runs valid, about 2 hours left |
| Main comparison | Three strategies, five kinds of demand, five blocks, two services (H2) | About 35 hours, **pending** |
| Contribution of each part | No, fixed and adaptive headroom; with and without the safeguard (H3) | About 9 hours, **pending** |
| Effect of retraining | Replay of recorded data with and without renewal (H4) | Done 22 December: renewal better in all 8 blocks where it differed |

## Limitations and Summary

The measurements have limits that no repetition will remove. Everything runs on one laptop, so the load generator, the database and the services share one processor. The demand is planned by the author and is no evidence of how people in Nepal pay. Daily cycles are compressed into minutes. The database is not scaled. Short pauses of the computer still occur, and the random order of runs spreads them over all strategies without removing them.

What can be said today is limited and useful. The platform does real work, and its requests differ in cost by a factor of eight. A pod is comfortable until shortly before it fails. Help needs about nine seconds. The measuring agrees with an independent instrument. Whether anticipation is worth its price is the question these facts prepare, and it remains open.

# Findings for Research Question 2: Ethical Results

!rq2 RQ2: How can attack-like traffic and automated scaling decisions be designed, tested and reported so that nobody is harmed or misled?

The second question can be answered further than the first, because much of the answer lies in how the system was built. The finding can be put in one sentence: a promise that the system enforces is worth more than a promise that the author makes.

## Risks That Were Found

Four risks were present from the beginning. Planned load could reach a system that belongs to others. Records of payments could expose people. An automatic controller could act wrongly and quickly. And the results could be believed beyond their worth. The work itself added three more. A platform that looks professional could be mistaken for a real wallet. A dashboard could present an example as a result. And the label of a detector could harm an honest customer.

## From Principle to Mechanism

!table principles | Principles and the mechanisms that enforce them | 22,44,34
| Principle | Mechanism in the system | How it can be checked |
| Do no harm | Load programs contain only names inside the local cluster; every plan has a highest rate | Read the two addresses in the code; there is no setting for others |
| No real money | Sandbox rupees, own payment codes, no outside connection | Scan a code of a real network; it is refused |
| Privacy | Measurements without names, addresses, tokens or amounts; two databases with separate rights | Read the tables; open the other database with the controller's role |
| Human control | Off, Shadow, Active; limits; return to the former model | Switch to Off; the number of pods no longer changes |
| Explanation | Inputs and reasons stored with every decision | Open any decision on the decisions page |
| Fairness to customers | Unusual demand limits a step and blocks nobody | Run the wrong-password demand and watch ordinary customers |
| Honest reporting | Invalid runs kept; pending results named as pending | Count the runs in the database and compare with this text |

Several of these mechanisms cost something. Keeping invalid runs makes the record look untidy. Refusing real payment codes makes the platform less impressive in a demonstration. Starting in Shadow delays every result. They were kept because their absence would have been noticed only after it had caused harm.

## What Cannot Be Solved by Design

Three matters remain with people. The first is approval. The platform grew beyond the one described in the proposal, and whether the earlier approval is sufficient must be decided by the university. The second is interpretation. A reader can still take a result from one laptop and apply it to a bank. This text repeats its limits for that reason, but a repeated warning is not a mechanism. The third is the dual use of knowledge. A description of how an autoscaler reacts to bursts helps the person who tunes it and, slightly, the person who wants to abuse it. The descriptions here stay at the level that published work has already reached (Ben David & Bremler-Barr, 2021).

## Summary

Responsible design, in this project, meant making the harmful action impossible where that could be done, making it visible where it could not, and naming it where neither was possible. The evaluation of the detector and of the controller under attack-like demand is part of the pending comparison, so the statement that ordinary customers are still served well during such demand is an intention that has not yet been shown by measurement.

# Conclusion and Future Works

This thesis set out to examine whether a payment service benefits from capacity that is prepared a little before it is needed. The first study gave an encouraging answer about a service that did not exist. Its controller was clearly better than a tuned reactive autoscaler in latency, clearly more expensive, and slower than four fixed pods. A review then showed that the answer depended on artificial work and on a model that had learnt from a simulator. The more important result of that study was the list of reasons not to trust it too far.

The second study has so far produced a foundation. There is a payment platform whose books have balanced through more than a hundred thousand transactions. There is a controller that measures demand by its real cost, knows how long help takes to arrive, protects itself with a margin, and explains itself. There is a protocol that was fixed before anybody could know the outcome. The measurements show why each of these was necessary. They also changed the design several times: the unit of demand, the forecast horizon and even the speed of the processor are different from what was planned.

What cannot yet be concluded is the main point. It is not known whether the forecast will beat the assumption that nothing changes, whether the complete controller will serve customers better than a well-tuned HPA, or whether the advantage, if there is one, comes from the forecast or only from more pods. The sign-in service may turn out to be too close to its objective for any strategy. All of these outcomes would be worth reporting.

!fig future | Work ahead

The next steps are fixed by the protocol. The next deployment needs fresh endpoint costs, capacity, pod start times and a check against Prometheus. Collection, training, tuning and comparison then follow in that order. @tab:futurework@ lists what lies beyond this thesis.

!table futurework | Future work and its value | 28,42,30
| Direction | What it would answer | Why not now |
| Several machines | Does the result hold when pods are far apart and machines must be added? | One laptop available |
| Scaling the database | When do more pods stop helping? | Needs a separate design and protocol |
| Longer records | Do daily and weekly cycles make forecasting easier? | Needs weeks of measurement |
| Other objectives | Would another limit favour another strategy? | One set of objectives was fixed in advance |
| Trial with a licensed provider | Does real demand behave like the planned kinds? | Requires a partner, consent and approval |

If one sentence should remain from the work so far, it concerns method and not machines. Beginning again was expensive, and it was cheaper than defending a result that had been measured in the wrong place.

#- Bibliography
!refs

#- Appendices

## Appendix A: Project Files and Video

!table links | Where the project can be found | 30,70
| Item | Location |
| Source code of the second study | https://github.com/sushantdkl/kavach-payment-ecosystem |
| Source code of the first study | https://github.com/sushantdkl/Kavach-Ai |
| Video of the running system | [[link to be added]] |
| Plagiarism report | [[to be added after the final version]] |

## Appendix B: SWOT Analysis
!fig swot | SWOT analysis

## Appendix C: PESTLE Analysis
!fig pestle | PESTLE analysis

## Appendix D: Risk Log

!table risks | Risks, their state and the response | 26,12,12,50
| Risk | Likelihood | Effect | Response |
| Processor slows down during runs | High | High | Base speed fixed, mains power, speed recorded with each run; a late load generator makes the run invalid |
| Not enough time for the full comparison | Medium | High | Order of steps fixed; components after the main comparison; reduced scope to be agreed with the supervisor |
| Forecast has no skill | Medium | Medium | Report it; the controller works without a forecast |
| Approval does not cover the new platform | Medium | High | Ask before the comparison; stop runs if required |
| Ledger disagrees after a run | Low | High | Database rules, automatic check, run stopped and examined |
| Loss of data | Low | High | Backups of both databases, exported results, versioned code |
| Results overstated | Medium | High | Limits beside each result; pending results named |
| Author cannot explain generated code | Medium | High | Decision records, tests, learning notes and practice before the viva |

## Appendix E: Project Plan
!fig gantt | Project plan

## Appendix F: Further Screens of the System
!shot signin | Sign-in page
!shot send | Sending money
!shot history | Transaction history
!shot admin | Administrator overview
!shot models | Rejected forecasts in the verification database
