#- Ethical Approval

!box This page is reserved for the official certificate of ethical approval.

[[To complete by the author: insert the certificate issued by Coventry University, with its project reference, title, name and date.]]

The proposal described a simulated payment interface. This project now contains a complete sandbox payment platform, a database and a larger set of planned workloads. It still involves no human participants, no personal data and no real money, and all traffic stays on one computer. Even so, the change is large enough that the author must not decide alone whether the earlier approval still covers it. The question has been put on the list for the review meeting, and the answer will be recorded on this page: [[approval confirmed, or amendment submitted, with date]].

## Declaration on the Use of AI Tools

[[To complete by the author according to the module's policy on generative AI. The statement below is true on 16 December 2026 and must be checked before submission.]]

An AI coding assistant (Claude Code, Anthropic) was used throughout the second study. It searched and summarised literature, wrote and tested large parts of the software, operated experiments on the author's computer, drew the figures and prepared this draft. OpenAI Codex subsequently revised the website and dashboard, tested the payment flows, checked the training pipeline on a restored copy and prepared this review revision. A dated log of this help is kept with the project in docs/ethics/ai-use-log.md. The author decided the topic and the direction, and is responsible for checking every source, repeating the checks, being able to explain the code, and rewriting this text in the author's own words before submission. No measurement in this thesis was produced by a language model. Every figure in the findings was recorded by the running system or calculated from those records.

#- AI Model Card

The model card describes the forecasting part of Kavach in the state it had on 16 December 2026. The promotion rule was fixed before evaluating candidates. The initial training attempts did not produce a trusted forecast.

!table card | Model card of the Kavach demand forecaster | 26,74
| Item | Description |
| Name and version | Kavach demand forecaster, feature schema 1. **No forecast has been promoted.** |
| Developer | Sushant Dhakal (240005), Softwarica College of IT and E-Commerce, in collaboration with Coventry University |
| Purpose | Forecast the demand for one payment service 20 seconds ahead, so that new pods can start before they are needed |
| Intended users | Students, researchers and engineers who study autoscaling in a closed environment |
| Out of scope | Real customers, real money, detection of attackers, credit or fraud decisions, forecasts over hours or days |
| Inputs | Demand of the last three minutes in standard requests, its slope, spread and recent averages, the share of refused requests, the share of the most frequent endpoint |
| Left out on purpose | Latency and processor use, because they depend on earlier scaling decisions; names, accounts, amounts and addresses, because they are not needed |
| Output | Expected demand in standard requests per second, compared later with what happened |
| Candidate methods | Last value, moving average, EWMA, Random Forest, XGBoost |
| Training data | Only windows recorded from the running platform. No generated, purchased or external data set |
| Split | By time and by whole runs: 70% to learn, 15% to choose, 15% to judge |
| Measures | MAE, RMSE, sMAPE, and the shortfall while demand rises |
| Rule for use | At least 3% lower error than the model in use, better than the best simple rule, and no kind of demand made more than 5% worse |
| Results | Random Forest had 16.5% (sign-in) and 10.1% (payment) lower error than EWMA 20 seconds ahead, but was more than 5% worse on slow daily demand (and, for payments, on a credential attack), so the rule rejected both forecasts on 22 December 2026. Kavach scales on measured demand until a later training passes the same rule |
| Human control | Off, Shadow and Active modes; return to the previous model with one action; every decision stored with its reasons |
| Known risks | Learns from demand planned by the author; one computer; cannot foresee a burst before its first sign |
| Safe failure | If the forecast is missing or has been wrong lately, Kavach ignores it and uses measured demand |

#- Acknowledgement

I would like to thank my supervisor, Manoj Shrestha, for the guidance given to this project, and for feedback that made me look again at work I had already considered finished. That second look is the reason this thesis describes two studies and not one.

I also thank Softwarica College of IT and E-Commerce and Coventry University for the opportunity to carry out this work, and the many people who maintain the open-source software on which every part of it depends.

[[To complete by the author: personal thanks to family, friends and teachers, in the author's own words.]]

Sushant Dhakal

#- Concept Page

!fig concept1 | Concept of the technical question
!page
!fig concept2 | Concept of the ethical question

The two concept pages show the same project from two sides. The first follows a rush of customers into a decision about capacity. The second follows the harm that such an experiment could cause into the controls that were built against it. They are kept apart because a system can be good at the first and careless about the second.

#- Abstract

Digital wallets are used by many people at the same moment: on salary days, before bill deadlines and during ticket sales. The usual autoscaler of Kubernetes adds capacity after the load has been measured, and new copies of a service need several seconds before they can help. This thesis examines whether a short forecast, combined with a measured safety margin, can keep a payment service within its latency objective, and what that costs.

The work consists of two studies. The first, called Kavach AI, was finished in autumn 2026. In 120 valid runs on a small synthetic service, its predictive controller reduced P95 latency against a tuned Horizontal Pod Autoscaler by 1,139 ms and time outside the objective by 22.6 s, at a price of 222 additional pod-seconds per run. Four fixed pods were nevertheless faster than both. A critical review then found that the processor load was artificial, that no money was stored, that the forecaster had learnt from simulated measurements, and that refitted models had no skill on real ones. It was decided to begin again.

The second study is the subject of this thesis. A working sandbox payment platform was built with accounts, wallets, transfers, merchant payments, refunds and a double-entry ledger in PostgreSQL. Kavach measures its demand in standard requests every five seconds, forecasts 20 seconds ahead when a trusted model exists, adds a margin that follows its own errors, and records a reason for every decision. The design follows design science research in agile stages, and the comparison protocol was fixed before the first comparison.

Measurements so far show that a sign-in costs about eight times as much processor time as reading a wallet, that one pod safely serves 5.2 sign-in or 17.7 payment requests per second, and that a new pod needs a median of 8.4 to 9.2 seconds to become useful. They also revealed that the laptop's processor slowed itself down under load, which would have invalidated every comparison. Training data are being collected. **The forecasting results and the main comparison are pending, and this draft does not anticipate them.**

#- Keywords

!fig keywords | Keywords

#- Table of Contents
!toc

#- Table of Figures
!lof

#- Table of Tables
!lot

# Introduction

A payment is a small promise. The person who presses the button expects that the money leaves once, that it arrives, and that the telephone says so before the shopkeeper looks up. Behind that moment several programs check a password, read a balance, write two sides of a booking and inform a shop. When they answer in a fraction of a second, nobody thinks about them. When they do not, the person holding the telephone has no way of knowing whether the money has moved.

The difficulty is that people do not pay at random moments. They pay on the day the salary arrives, in the last hour before a bill is due, and in the minute in which tickets go on sale. A service that is comfortable during most of the month is therefore tested hardest exactly when it matters most. Adding capacity permanently would solve this, and would also mean paying for idle computers almost all of the time. Adding it automatically is the obvious compromise, and it is what cloud platforms offer.

Kubernetes, the platform on which many such services run, includes a Horizontal Pod Autoscaler (HPA). It compares a measured value, commonly processor use, with a target and changes the number of copies of a service, called pods (Kubernetes, 2026). It is dependable and it is late by design, because it can only react to load that has already arrived. The new pod must then be scheduled, started and declared ready. In the system studied here that takes between eight and twelve seconds.

This thesis asks whether looking a little ahead is better. It describes Kavach, a controller that forecasts the demand for a payment service 20 seconds into the future, adds a safety margin based on its own recent mistakes, and starts pods before they are needed. The name is the Nepali word for armour. @fig:overview@ shows where it sits: between a payment platform that does real work and the cluster that runs it.

!fig overview | System overview of Kavach Payment Ecosystem

It is important to be exact about what this thesis does and does not claim. It does not claim to be the first to forecast demand, nor the first to scale a payment system. Both have been done, at a size that no student can reproduce. Its subject is narrower. It asks how much each part of such a controller contributes when the application is a real, database-backed payment service, when anybody can inspect and repeat the experiment, and when cost is always reported beside the benefit.

## Two Studies and One New Beginning

This project did not follow a straight line, and the thesis says so openly. A first study, referred to here as the first study or as the old Kavach AI, was proposed in August, built in September and evaluated with 126 runs at the end of that month. It had an application, a forecaster, a controller, a dashboard and a complete set of statistics. Measured by its own plan it was finished.

It was then read again with a different question: if somebody challenged each sentence of it, which sentences would survive? The statistics did. The service underneath did not. The processor load came from a loop that calculated hashes for no purpose, the waiting time included two milliseconds that had been inserted by hand, and no payment was ever stored. The forecaster had learnt from simulated measurements, because recorded ones did not contain enough bursts. None of this had been hidden, and each point was listed among the limitations. Together, however, they meant that the study answered a question about an invented service.

It was therefore decided to start again in a new project, and to leave the first one exactly as it was. @fig:restart@ shows how each weakness of the first study became a requirement of the second. The first study is reported in this thesis as background and as a source of method. Its numbers are never mixed with those of the second.

!fig restart | From the first study to the second

## State of This Draft

This document is a draft for review with the supervisor, written on 16 December 2026. The payment platform, the controller, the training program and the experiment programs are built and tested. The cost of each request, the capacity of a pod, the time until a pod is ready and the accuracy of the measuring have been recorded. The collection of training data has begun. An initial candidate was rejected. No valid comparison is available. The operating measurements predate MPIN verification and must be repeated. Wherever a result is missing, the text says *pending* and describes how it will be obtained. Passages in yellow must be completed by the author.

# Problem Context and Motivation

The problem is not that autoscaling is missing. It is that the moment at which help is requested and the moment at which it arrives are different, and a payment service feels the time between them. Three delays add up. The load must first become visible in a measurement. The controller must then notice it at its next check. Finally the new pod must start, connect to its database and report that it is ready. Every request that arrives meanwhile is served by the old pods, or waits for them.

Waiting is not neutral in a payment system. A customer who receives no answer does what anybody would do and presses the button again. That second press is an additional request in the middle of the rush. If the system is careless it is also a second payment. Slow service therefore produces more load, and more load produces slower service. The measures that matter are for that reason not averages. If 19 of 20 customers are served quickly and one waits for three seconds, the average looks acceptable and the one customer does not. Dean and Barroso (2013) show that large systems are governed by this tail of slow requests, and this thesis follows them in judging a service by its 95th percentile.

!fig gap | The gap between a rush and the help that arrives

The second half of the problem is that a rush does not explain itself. A popular sale and an abusive script can look the same to a controller that sees only numbers. Jung et al. (2002) describe how crowds of honest visitors differ from denial-of-service traffic, and the differences lie in who the clients are and what they ask for, not in the rate alone. Ben David and Bremler-Barr (2021) go further and show that an autoscaler can itself be used as a weapon: short bursts, repeated at the right rhythm, make it start and stop copies without end while the owner pays. A controller that answers every rise with more capacity is thus generous to the wrong party. A controller that refuses suspicious load, on the other hand, may refuse honest people on a salary day.

Financial services have particular reason to care. A joint report by an industry association and a security company describes the financial sector as the most frequent target of volumetric denial-of-service attacks in 2024 (FS-ISAC & Akamai, 2025), and a later report describes such attacks as larger, longer and more complex (Akamai, 2026). These sources sell protection and are not independent research, so they are used here only to show that the concern is real.

## Motivation

The proposal for this project began with an ordinary observation: wallet applications in Nepal sometimes become slow on exactly the days on which people need them most. [[To complete by the author: one or two sentences of personal experience, in the author's own words.]] The observation is not evidence, and this thesis does not present it as such. It explains the choice of subject.

There was a second motivation after the first study. Its controller had performed well against the tuned HPA, and it would have been comfortable to stop there. Yet the results had been obtained from a service in which nothing could go wrong except speed. In a real payment service money can be booked twice, a database can become the narrowest point, and a password check can cost more than everything else together. Whether forecasting still helps under those conditions was simply not known. Finding out seemed more useful than polishing what existed.

# Theories Behind the Design

The design rests on ideas from queueing, control, statistics and bookkeeping. They are introduced here because each of them decided something in the system, and because each can be checked: if the idea is wrong in this setting, one recorded number will show it. @fig:theories@ groups them by the question they answer.

!fig theories | The theories and the decisions they support

**Little's law.** The number of requests in a system equals the rate at which they arrive multiplied by the time each one stays (Little, 1961). If arrivals continue at the same rate while answers become slower, more and more requests are inside at once. This is why Kavach measures arrivals and not completions. A service that is overloaded completes fewer requests, so a controller that counts completions would see demand falling at the worst moment. The first study made this mistake.

**The tail at scale.** In a system that answers many people, rare slowness becomes common experience (Dean & Barroso, 2013). The consequence here is the choice of objective: 95% of answers within 300 ms, judged in windows of five seconds. The payment service first had 200 ms. Since the PIN was added it hashes a secret in about a third of its requests, like the sign-in service, so it was given the same objective before any comparison run. It also explains why percentiles of several pods are never averaged. All individual durations are combined first, and the percentile is taken from the whole list.

**Feedback control.** A controller that acts on old measurements tends to overshoot, and then to swing between too much and too little (Hellerstein et al., 2004). Forecasting shortens the effective delay, but it does not remove the danger. Kavach therefore adds pods at once and removes them slowly, one at a time, and only after the need has been lower for a whole minute.

**Autonomic computing.** Kephart and Chess (2003) describe self-managing systems as a loop of monitoring, analysing, planning and executing around shared knowledge. Kavach follows this loop literally, and the shared knowledge is a database in which every measurement and every decision remains readable afterwards.

**Staffing under uncertainty.** Work on queues with many servers shows that a busy system needs spare servers in proportion to the uncertainty of its load, and that relatively less is needed as it grows (Halfin & Whitt, 1981). This justifies a margin, here called headroom, and warns against a margin that is the same on every day.

**Adaptive conformal inference.** Gibbs and Candès (2021) show how to keep a promised rate of error when the world changes: after each miss the method becomes more careful, and after each success a little less. Kavach uses the idea to set its headroom. The rule contains no assumption about the shape of the errors and its whole state is one number, which makes it easy to explain.

**Double-entry bookkeeping.** Every movement of money has two sides that cancel each other, and the mathematics of that is older than computing (Ellerman, 1985). In this project it is also a measuring instrument. If any experiment, however violent, leaves a ledger that does not add up to zero, the platform has failed, regardless of how fast it was.

**Idempotence.** In distributed systems a message may arrive twice, and a reliable system must tolerate that (Helland, 2012). Each payment therefore carries a key chosen by the sender. Repeating the request with the same key returns the first answer and moves no money.

# The Role of Machine Learning in Autoscaling

Machine learning is easily given more credit than it has earned, so it is worth stating what it does in this project. It answers one question in the main loop, namely how much demand will arrive in 20 seconds, and it supports one safeguard, namely whether the present mixture of requests is unusual. The number of pods is not predicted. It is calculated from demand, measured capacity and headroom by a formula that can be checked with a pocket calculator. If every model were deleted, the platform would continue to scale by measured demand.

## Forecasting

Forecasting research has repeatedly shown that complicated methods do not automatically beat simple ones. Makridakis et al. (2018) compared machine learning with statistical methods and found the simpler methods more accurate on their data. A forecast in this project is therefore always judged against the simplest possible rival, the assumption that nothing will change. Over 20 seconds that rival is strong, because demand usually does not change much. It fails precisely when demand begins to rise, which is the only moment at which scaling needs help.

Two tree-based methods are compared with three simple ones. A Random Forest averages many decision trees that were each grown on a different sample (Breiman, 2001). XGBoost grows trees one after another, each correcting the errors of those before it (Chen & Guestrin, 2016). Tree ensembles remain competitive with deep learning on tables of ordinary size (Grinsztajn et al., 2022), train in seconds on a laptop, and can be inspected. The proposal had also mentioned recurrent neural networks. They were removed, because the amount of recorded data will be small and because nobody could explain their decisions in a review.

One property of trees shaped the target. A tree can only answer with averages of values it has seen. A model trained on rates up to 30 requests per second would never predict 60. Kavach therefore predicts the relative change of demand and not its level. "Twice as much as now" can be learnt at one level and used at another.

## Recognising Unusual Demand

A second, smaller task is to notice when the mixture of requests is unlike anything seen in normal operation, for instance many sign-ins with wrong passwords. Two methods compete: a robust distance from the usual values, and an Isolation Forest, which isolates points that are easy to separate from the rest (Liu et al., 2008). Both learn only from normal windows. The result changes one thing: Kavach then adds at most two pods at a time and not four.

The word attack is avoided throughout the system. Chandola et al. (2009) remind their readers that an anomaly is a deviation from expected behaviour, and nothing in a count of requests reveals an intention. A festival can be more unusual than a fraud.

## Learning Again

Demand changes, and a model trained in December may be wrong in March. The field calls this concept drift (Gama et al., 2014). Retraining is the natural answer and has risks of its own, since a newer model is not necessarily a better one. Lyu et al. (2024) compare strategies for updating models in the operation of large systems and find that frequency, cost and stability must be weighed against each other. Kavach trains automatically, but a new model is only a challenger. It replaces the model in use only after beating it on data that neither has seen. @fig:training@ shows the path.

!fig training | How a model earns its place

# Research Aim

The aim of this research is to find out whether short-term forecasting with adaptive headroom can keep a working digital payment service within its latency objective during sudden and unusual demand, and whether the improvement justifies its cost.

Four activities follow from this aim:

- **Build** a payment platform whose load is real work and whose books must balance.
- **Prepare** capacity before it is needed, with a controller that can explain itself.
- **Compare** the controller with fixed capacity and with the best reactive alternative, under identical demand.
- **Report** benefit, price, failures and limits together.

!fig aim | Research aim

# Research Objectives

1. To **learn and understand** how payment services behave during sudden demand, including why latency rises, how retries add to it, and how legitimate crowds differ from attack-like traffic.
2. To **learn, understand and evaluate** reactive and predictive autoscaling methods, including those used by large payment platforms, and to identify what their published evidence leaves open.
3. To **review** the first study critically and to derive requirements from its weaknesses.
4. To **design and develop** a sandbox payment platform and a controller that measures, forecasts, decides and records, and to **evaluate** it against static allocation and a tuned Horizontal Pod Autoscaler.
5. To **document** the process, including failed runs, changes of plan, ethical questions and limits, so that another student could repeat or contradict the work.

!table objectives | Objectives and where they are answered | 8,44,22,26
| No. | What the objective requires | Kind of work | State |
| 1 | Demand, latency, retries and abuse | Learn and understand | Done |
| 2 | Autoscaling methods and their evidence | Learn and evaluate | Done; the search will be repeated before submission |
| 3 | Review of the first study | Reflect | Done |
| 4 | Platform and controller | Design and develop | PIN and QR flows tested locally in Edge |
| 4 | Comparison with static allocation and HPA | Evaluate | **Pending** |
| 5 | Thesis, records and reflections | Document | In progress |

# Contribution and Significance of the Study

The intended contribution is empirical. No new algorithm is proposed. Forecasts, safety margins and reactive fallbacks are all known, and the literature review names those who introduced them. What is offered is a place in which they can be examined together and one by one.

First, the project provides an **open payment testbed**. Its requests hash real passwords, read real rows and write real bookings in a closed system. A reader can start it on a laptop, see a payment arrive in a wallet, and then look at the same moment in the measurements.

Second, it plans a **component-by-component comparison**. If the complete controller is better than the HPA, the next question is why. Perhaps the forecast helps. Perhaps the margin does, and a simple rule with the same margin would be just as good. Perhaps it merely uses more pods. The protocol separates these explanations by running the controller without headroom, with 5%, with 10%, with adaptive headroom, and with and without the safeguard for unusual demand.

Third, it offers a **record of what goes wrong** in small experiments. The slowing processor, the misleading count of requests and the cost that came out as almost zero are described in the findings, because others who measure on ordinary computers will meet them too.

The significance is practical for small providers. A large company can keep a team for this question. A young company in Kathmandu cannot, and needs to know whether a simple method is enough. A clear negative result would serve it as well as a positive one. If four fixed pods are cheaper than all cleverness, as the first study partly suggested, then that is the advice it should receive.

# Justification of the Study

Five reasons justify the study, and @fig:reasons@ summarises them.

The first is **simultaneous use**. Payment demand is tied to the calendar and to events, so its peaks are sharp and socially important. The second is the **closed nature of existing evidence**. Systems have been described that scale one of the world's largest payment platforms (Wang et al., 2024; Xue et al., 2022; Zou et al., 2024), but their traces, models and applications are private. The third is the **simplification of open studies**. Work that can be repeated usually relies on a simulator or on a service that burns processor time on command. Liu et al. (2026), whose idea of adaptive margins is closest to this project, use such a service. The fourth is **cost**. Papers differ in how they report the price of reliability, and Zhang et al. (2025) show why this matters: their method halved violations in the best case and used two to eight times the resources under spikes. The fifth is the **unfinished first study**, whose honest limitations amount to a list of work to be done.

!fig reasons | Five reasons for the study

One claim of the original proposal has to be withdrawn at this point. It stated that earlier work had not addressed autoscaling for digital payment interfaces. The wider search for the second study found at least three systems from the group that operates Alipay. The gap was therefore described again, more modestly and more accurately. It concerns open evidence about the parts of such a system, not the absence of such systems.

# Research Questions

!rq1 RQ1: How far can short-term forecasting and adaptive headroom keep a working payment API within its latency objective, compared with static allocation and a tuned reactive autoscaler, and at what cost in pods?

The first question is technical. It has three parts that are answered in order. How accurately can demand be forecast 20 seconds ahead from recorded measurements? Does the complete controller serve customers better than its rivals? And which component is responsible for the difference?

!rq2 RQ2: How can attack-like traffic and automated scaling decisions be designed, tested and reported so that nobody is harmed or misled?

The second question is ethical. It is not an appendix to the first. A workload generator is a tool that could be pointed at somebody else, a controller is a machine that changes a running service without asking, and a laptop experiment can be presented as more than it is. The question asks what has to be built into the system so that these possibilities are closed, and which of them remain open.

Compared with the proposal, the wording has been sharpened. The proposal listed many outcomes side by side. Here one outcome and one price are named, and everything else is secondary. The change is recorded for discussion with the supervisor.

# Research Hypotheses

!fig questions | Research questions and hypotheses

**H1, forecast.** On complete runs that it has not seen, at least one tree-based model has a lower mean absolute error at the operating horizon than the assumption that demand stays as it is.

**H2, service.** While demand rises, predictive scaling has a smaller share of failed windows than the tuned HPA. A window fails when its P95 exceeds the objective or more than 1% of its requests receive no answer or a server error.

**H3, margin.** For a similar number of pod-seconds, adaptive headroom has no more failed windows than the best fixed headroom.

**H4, renewal.** After the pattern of demand has changed, retraining with a gate lowers the forecast error compared with a model that is left unchanged.

Each hypothesis can fail. H1 failed in the first study for models that were refitted on real measurements, and H2 was only partly supported there, because the fixed allocation remained faster. These results are a reason for caution and were one of the reasons to fix the protocol before the comparison.

# Research Methodology: Design Science in Agile Stages

The project follows design science research. Hevner et al. (2004) describe it as the creation and evaluation of an artefact that addresses a real problem, where both the artefact and the knowledge gained from its evaluation count as results. This suits the question, because whether early scaling helps cannot be answered by reading or by asking people. Something must be built, loaded and measured.

The work is organised in short stages with a check at the end of each. A stage is not finished when its code is written. It is finished when a named test or measurement shows that it works. @fig:cycle@ shows the cycle.

!fig cycle | The working cycle

## Stages of the Work

The first stage collected requirements from three sources: the proposal, the literature and the review of the first study. Decisions with consequences were written down as short records that name the alternatives and why they were rejected. There are fourteen of them so far, from the choice of a separate project to the choice of counting demand in standard requests.

The second stage built the payment platform, beginning with the rules of money and ending with the website. The third built the controller in the same order, beginning with pure calculations that can be tested without a cluster. The fourth deployed both to Kubernetes and wrote the programs that create load and judge whether a run was valid. The fifth, which is under way, measures.

## Data Collection

All data come from the running platform. No artificial data set is used for training, no external data set replaces measurements, and no missing value is filled with an invented one. This rule was strict from the beginning of the second study, because the weakness of the first lay exactly there.

Scripted customers create the demand. Each has an account, signs in, keeps a session, looks at a wallet, sends money and pays shops. Their requests are planned in advance, from nine kinds of demand: steady, ramp, spike, flash crowd, recurring bursts, oscillation, a compressed day, wrong passwords and requests for payment links that do not exist. A plan is fully determined by its kind and a number, so it can be repeated exactly.

The load is open, which means that a request is sent at its planned time even when earlier ones are still waiting. Schroeder et al. (2006) showed that a closed generator, which waits for answers, hides overload by slowing down together with the system. Latency is counted from the planned moment, so that waiting is never lost.

## The Order of Measurements

The experiments follow nine steps, each of which needs the one before it. @fig:protocol@ lists them with their present state.

!fig protocol | The nine steps of the experiment protocol and their state

The first four steps establish units and trust. The fifth collects training data while an ordinary HPA does the scaling, so that the data are not shaped by Kavach's own decisions. The sixth compares methods offline. The seventh gives the HPA its best chance by testing four targets. This step is important for fairness. An autoscaler left at a poor setting is an easy opponent, and Papadopoulos et al. (2021) list this kind of unequal treatment among the problems of performance studies in the cloud. The eighth step is the main comparison, and the ninth takes the controller apart.

## Analysis

The unit of analysis is a run and not a request, because requests within one run depend on each other. All strategies in a block receive the same plan, request by request, in random order. Differences are paired within blocks. The thesis will report the mean difference with a bootstrap interval, the exact Wilcoxon signed-rank test (Wilcoxon, 1945) and Holm's correction for several tests (Holm, 1979).

With five blocks per kind of demand, the smallest possible p-value for one kind is 0.0625. A single kind can therefore never be significant by itself, and no such claim will be made. The main test combines 25 pairs per service. This was calculated before any comparison, not discovered afterwards.

## Validity Rules

A run is invalid when the measuring failed, never when a strategy failed. If the scripted customers were late, could not send, or more than 5% of the windows are missing, the run is repeated at most twice. Slow answers and errors are results. Every attempt is stored with its reason. The first study had learnt this the hard way: an early rule removed exactly the runs in which one strategy collapsed, and so made it look better than it was.

## Changes After the Protocol Was Fixed

Three changes were made before any tuning or comparison run. The processor's turbo mode was switched off, and the first four steps were measured again. Invalid collection runs may be repeated under the same rule as comparison runs. The forecast horizon became 20 seconds and not 15, because at the lower speed the slowest pod needed 11.5 seconds to start. A fourth change is expected. The introduction of a four-digit payment PIN adds processor work to each payment, so costs and capacity must be measured once more before training data are collected.

# Ethical Considerations

An experiment about payment services under attack-like traffic touches several sensitive matters at once. The first duty is not to harm systems that belong to others. Sending disruptive traffic without permission is an offence under the Computer Misuse Act 1990 in the United Kingdom, and Nepal's Electronic Transactions Act, 2063 (2008) also covers unauthorised damage to computer systems. All load in this project is addressed to a cluster on the author's own computer. This is not only a promise. The programs that create load contain two addresses, and both are names that exist only inside that cluster. There is no setting through which another address could be given.

!fig ethics | Ethical exposures and what remains of each

The second duty concerns money. The platform uses sandbox rupees that have no value outside it. It is connected to no bank, wallet or card network, and it shows the word *Sandbox* wherever an amount appears. It accepts only its own payment codes and refuses those of real payment networks, so that nobody can believe that it would work with a real shop. Operating a wallet for the public would need a licence, which this project neither has nor seeks.

The third duty concerns people. There are none in the data. The customers are scripted and their names are invented. Even so, the system is built as if they were real, because a design that is careless with invented people would be copied for real ones. Passwords are hashed with Argon2id, following OWASP (n.d.) and RFC 9106 (2021). Measurements contain counts and durations only. The database of the controller holds no name, no address, no token and no amount of money, and the controller has no right to open the other one.

The fourth duty concerns honesty about machines. Kavach changes the number of pods without asking anybody, so a person must always be able to see why and to stop it. Professional codes ask for exactly this: the ACM code requires a thorough evaluation of computer systems and their risks (Association for Computing Machinery, 2018), and the BCS code places the public interest first (BCS, n.d.).

At the close of every stage three questions were asked. Could this be used against somebody? Would a reader misunderstand it? Is there a result we would rather not show? The last question proved the most useful.
