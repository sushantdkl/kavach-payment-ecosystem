"""Diagrams of the thesis, drawn as HTML. shoot.mjs turns each one into a picture."""
from pathlib import Path

C = {"blue": ("#EAF1FB", "#3B67B5"), "teal": ("#E6F4F1", "#1B7F6E"), "orange": ("#FDF1E7", "#B8560F"),
     "gold": ("#FBF5E3", "#8A6410"), "purple": ("#F0ECF8", "#6248A0"), "red": ("#FCECEA", "#B03A2E"),
     "grey": ("#F4F5F7", "#4B5563"), "green": ("#EAF5EA", "#2E7D32"), "navy": ("#1F3864", "#1F3864")}

CSS = """*{box-sizing:border-box;margin:0}body{font:17px/1.42 'Segoe UI',Arial;color:#1f2937;background:#fff}
.f{width:1100px;padding:26px;background:#fff;margin:0 0 30px}
.r{display:flex;gap:16px;align-items:stretch}.r>*{flex:1}.f>*+*{margin-top:14px}
.c{border:1.5px solid;border-radius:12px;padding:15px 17px}.c h4{font-size:18px;margin-bottom:5px;color:#111827}
.c p{color:#374151}.c ul{padding-left:19px;color:#374151}.c small{display:block;font:600 12.5px Consolas,monospace;letter-spacing:.07em;text-transform:uppercase;margin-bottom:5px}
.n{font-weight:600;font-size:18px;display:flex;align-items:center;gap:11px}.f>.n{margin-top:20px}.n b{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:50%;background:#1F3864;color:#fff;font-size:15px}
.a{text-align:center;color:#6b7280;font-size:22px;line-height:1}.a span{font-size:14.5px;vertical-align:3px;margin-left:8px}
.r>.h{flex:0 0 20px;display:grid;place-items:center;color:#6b7280;font-size:24px}
.s{border:1.5px solid #cbd5e1;border-radius:12px;padding:13px 17px;background:#f8fafc;text-align:center}
.k{background:#1F3864;border-color:#1F3864;text-align:center}.k h4,.k p,.k small,.k ul{color:#fff}
.t{display:inline-block;border:1.5px solid;border-radius:99px;padding:2px 12px;font-size:14px;font-weight:600;margin:3px}
table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #e5e7eb;padding:9px 10px;text-align:left}th{font-size:14px;color:#4b5563}
.cl{display:flex;flex-wrap:wrap;gap:6px 22px;justify-content:center;align-items:center;padding:14px 30px;line-height:1.15}"""

figs = {}


def card(colour, title, body="", tag=""):
    bg, fg = C[colour]
    if isinstance(body, list):
        body = "<ul>" + "".join(f"<li>{b}</li>" for b in body) + "</ul>"
    elif body:
        body = f"<p>{body}</p>"
    navy = colour == "navy"
    style = "" if navy else f'style="background:{bg};border-color:{fg}"'
    tag = f'<small style="color:{"#fff" if navy else fg}">{tag}</small>' if tag else ""
    return f'<div class="c{" k" if navy else ""}" {style}>{tag}<h4>{title}</h4>{body}</div>'


def row(*items, arrows=False):
    inner = '<div class="h">&#8594;</div>'.join(items) if arrows else "".join(items)
    return f'<div class="r">{inner}</div>'


def num(i, text):
    return f'<div class="n"><b>{i}</b>{text}</div>'


def down(text=""):
    return f'<div class="a">&#8595;<span>{text}</span></div>'


def strip(text):
    return f'<div class="s">{text}</div>'


def pill(colour, text):
    return f'<span class="t" style="color:{C[colour][1]};background:{C[colour][0]}">{text}</span>'


def fig(name, *parts):
    figs[name] = "".join(parts)


fig("overview",
    row(card("blue", "People and shops", "Customers send money and pay; merchants ask for money and return it", "Who uses it"),
        card("blue", "Kavach Pay website", "Customer, merchant, administrator and monitoring areas", "What they see")),
    down("requests"),
    row(card("teal", "Sign-in service", "Password hashing, sessions, tokens", "Scaled by Kavach"),
        card("teal", "Payment service", "Wallet, transfers, payments, refunds, ledger", "Scaled by Kavach"),
        card("grey", "Notice service", "Sends signed messages to shops", "One copy")),
    down("a measurement every five seconds, without names or amounts"),
    card("navy", "Kavach AI", "Measures demand &#8594; forecasts it 20 seconds ahead &#8594; adds headroom &#8594; decides the number of pods &#8594; records the reason", "The artefact under study"),
    down("more or fewer pods"),
    row(card("purple", "Kubernetes", "Starts and stops copies of the two services"),
        card("purple", "Two PostgreSQL databases", "Money in one, measurements in the other"),
        card("purple", "Prometheus", "Keeps an independent record of the same numbers")))

fig("gap",
    num(1, "What happens in the first half minute of a rush"),
    row(card("blue", "Demand rises", "Everybody opens the wallet at once", "Second 0"),
        card("gold", "The metric reacts", "Processor use is averaged before it crosses a target", "Seconds later"),
        card("orange", "New copies start", "Measured here: 8.4 s for a typical copy, 11.5 s for the slowest", "Then"),
        card("red", "People waited", "Requests that arrived in between queued on the old copies", "The result"), arrows=True),
    num(2, "Why a late answer is expensive in payments"),
    row(card("red", "The payer is unsure", "Did the money leave or not?"),
        card("red", "The payer tries again", "A retry is a second request in the middle of the rush"),
        card("red", "The shop waits", "No confirmation, no goods")),
    num(3, "Why simply adding more is not an answer"),
    row(card("grey", "Pay for spare copies all day", ["Safe and simple", "Idle most of the time", "Grows with the largest rush"], "Static allocation"),
        card("grey", "React when it is already slow", ["Cheap when quiet", "Late by design", "Can be fooled by repeated bursts"], "Reactive autoscaling"),
        card("teal", "Prepare a little earlier", ["A short forecast", "A measured safety margin", "A reason for every step"], "What this project tests")))

fig("restart",
    card("grey", "First study: Kavach AI", "September to November 2026. A small synthetic API, a forecaster, a controller and 126 comparison runs", "Finished and kept unchanged"),
    down("what its own results and a review of it showed"),
    row(card("orange", "The work was not real", "Processor use came from a hashing loop and an injected wait of 2 ms"),
        card("orange", "No money was stored", "Nothing had to balance, so no database could become the limit"),
        card("orange", "The model learnt from a simulation", "Refitted on measurements without bursts, it had no skill"),
        card("orange", "Demand was undercounted", "Only completed requests counted, so overload looked like falling demand")),
    down("each finding became a requirement"),
    row(card("teal", "Real password hashing and real transactions"), card("teal", "A ledger in PostgreSQL that must add up to zero"),
        card("teal", "Measured data only, with every kind of demand"), card("teal", "Arrivals are counted, finished or not")),
    down(),
    card("navy", "Second study: Kavach Payment Ecosystem", "Since December 2026. A working sandbox wallet, a new control loop, and a protocol fixed before the first comparison", "The subject of this thesis"))

fig("theories",
    row(card("blue", "Queueing", "Waiting grows with the number of requests in the system", "Little, 1961"),
        card("blue", "The tail at scale", "The slowest requests are what people remember", "Dean and Barroso, 2013"),
        card("blue", "Feedback control", "Delay inside a loop causes lag and overshoot", "Hellerstein et al., 2004")),
    down("theories about load: they decide <b>when</b> to scale"),
    row(card("purple", "Staffing with a margin", "Busy servers need spare capacity in proportion to uncertainty", "Halfin and Whitt, 1981"),
        card("purple", "Adaptive conformal inference", "Correct the margin by how often it was missed", "Gibbs and Candès, 2021")),
    down("theories about uncertainty: they decide <b>how much to add</b>"),
    row(card("green", "Double-entry bookkeeping", "Every movement has two sides that cancel", "Ellerman, 1985"),
        card("green", "Idempotence", "Asking twice must not pay twice", "Helland, 2012"),
        card("green", "Autonomic computing", "Monitor, analyse, plan, execute, with shared knowledge", "Kephart and Chess, 2003")),
    down("theories about trust: they decide <b>what may never go wrong</b>"),
    strip("Each theory is tied to one mechanism in the system and to one number that can show it failing"))

fig("concept1",
    card("navy", "AI-Powered Predictive Autoscaling for Resilient Digital Payment APIs", "Can a short forecast keep a payment service fast in a rush, and what does it cost?", "Concept page 1: the technical question"),
    down(),
    row(card("red", "Problem", ["Copies arrive after the rush has started", "Retries add to the load", "Spare copies cost money all day"]),
        card("blue", "Idea", ["Count demand in standard requests", "Look 20 seconds ahead", "Add a margin that learns from its misses"]),
        card("teal", "Artefact", ["A working sandbox wallet", "A controller with three modes", "A record of every decision"])),
    num(1, "Compared under identical demand"),
    row(card("grey", "Static", "A fixed number of copies"), card("grey", "Tuned HPA", "The standard reactive method, at its best setting"),
        card("teal", "Kavach", "Forecast, headroom, policy and safeguards")),
    num(2, "Judged on both sides of the trade"),
    row(card("blue", "Service", "Share of five-second windows that miss the objective"), card("gold", "Price", "Pod-seconds, including copies that are still starting")),
    num(3, "State on 16 December 2026"),
    strip(pill("green", "platform built") + pill("green", "controller built") + pill("green", "costs and capacity measured") + pill("gold", "data collection under way") + pill("red", "training pending") + pill("red", "comparison pending")))

fig("concept2",
    card("navy", "Attack-like traffic, machine decisions and money", "How can such a system be built and tested without harming or misleading anyone?", "Concept page 2: the ethical question"),
    down(),
    row(card("red", "Could harm others", "Load that looks like an attack"), card("orange", "Could expose people", "Payment records describe lives"),
        card("gold", "Could mislead", "A laptop result sold as a production result"), card("purple", "Could act alone", "A machine that changes a running service")),
    down("answered by design, not by promise"),
    row(card("teal", "Closed environment", "Every request goes to the same computer"), card("teal", "No people, no real money", "Invented accounts and sandbox rupees"),
        card("teal", "Every run is kept", "Invalid and unwelcome results included"), card("teal", "Three modes and an off switch", "Watch first, act later, stop at any time")),
    num("?", "What stays open"),
    strip("The approval must be confirmed for the new platform. One laptop cannot speak for a bank. Unusual demand is a signal, not proof of an attack."))

words = [("predictive autoscaling", 44, "blue"), ("digital payments", 36, "teal"), ("Kubernetes", 40, "purple"), ("workload forecasting", 30, "orange"), ("flash crowd", 31, "red"),
         ("tail latency", 29, "blue"), ("double-entry ledger", 27, "green"), ("adaptive headroom", 30, "gold"), ("XGBoost", 25, "purple"), ("Random Forest", 25, "teal"),
         ("attack-like traffic", 25, "red"), ("PostgreSQL", 24, "blue"), ("design science", 23, "orange"), ("service-level objective", 24, "green"), ("reproducibility", 23, "gold"),
         ("Nepal", 27, "red"), ("unusual demand", 22, "purple"), ("shadow mode", 21, "teal"), ("pod-seconds", 20, "blue"), ("responsible research", 22, "green")]
fig("keywords", '<div class="cl">' + "".join(f'<span style="font-size:{s * 1.15:.0f}px;font-weight:700;color:{C[c][1]}">{w}</span>' for w, s, c in words) + "</div>")

fig("aim",
    row(card("blue", "Build", "A payment platform whose load is real work and whose books must balance", "01"),
        card("teal", "Prepare", "A controller that forecasts demand and starts copies before they are needed", "02"),
        card("purple", "Compare", "Static allocation, a tuned HPA and Kavach under the same demand", "03"),
        card("gold", "Report", "Benefit, cost, failures and limits together", "04")),
    down(), card("navy", "Does preparing early keep payments fast, and is it worth its price?"))

fig("reasons",
    row(card("blue", "Payments are used at the same time", "Salary days, bill deadlines and ticket sales put everyone in one queue", "1"),
        card("teal", "Public evidence is closed", "Large payment companies publish results, but not systems that others can run", "2"),
        card("purple", "Open studies are simplified", "Most use a simulator or an invented processor load", "3")),
    row(card("gold", "Small providers have small budgets", "They need to know the price of each improvement", "4"),
        card("orange", "The first study left honest questions", "Its model learnt from a simulation, and its service stored nothing", "5")))

fig("cycle",
    row(card("blue", "Understand", "Read, review the first study, state requirements"), card("teal", "Design", "Decision records with the alternatives"),
        card("purple", "Build", "One layer at a time, tested on a real database"), card("gold", "Measure", "Costs, capacity, start-up time"),
        card("orange", "Judge", "Does the evidence allow the next stage?"), arrows=True),
    '<div class="a">&#8634;<span>a stage that fails its check is repeated, and the failure is written down</span></div>',
    row(card("grey", "Design science", "The artefact and its evaluation are the contribution (Hevner et al., 2004)"), card("grey", "Agile stages", "Small working increments, each verified before the next"),
        card("grey", "Fixed protocol", "Outcomes, rules and workloads are frozen before comparison")))

fig("ethics", "<table><tr><th>THE EXPOSURE</th><th>WHAT WAS BUILT AGAINST IT</th><th>WHAT IS LEFT</th></tr>" + "".join(
    f'<tr><td>{pill(c, a)}</td><td>{b}</td><td>{pill(d, e)}</td></tr>' for c, a, b, d, e in [
        ("red", "Harm to other systems", "Load programs hold only names inside this cluster; every plan has a highest rate", "green", "held"),
        ("orange", "Exposure of people", "Invented accounts; measurements hold no name, address, token or amount", "green", "held"),
        ("blue", "Real money", "Sandbox rupees; no connection to a bank, wallet or card network", "green", "held"),
        ("purple", "A machine that acts", "Off, Shadow and Active; limits on the number of pods; a person can always switch it off", "green", "held"),
        ("gold", "A false accusation", "Demand is called unusual, never malicious; nobody is blocked by it", "gold", "must be explained"),
        ("gold", "Overstatement", "Limits beside every result; invalid runs are published", "gold", "depends on the author"),
        ("grey", "Approval", "The platform grew after the proposal was submitted", "red", "to be confirmed")]) + "</table>")

fig("literature",
    row(card("blue", "Reactive scaling", "Acts on measured load. Simple, common and late. Nguyen et al. (2020); Kubernetes (2026)", "Theme 1"),
        card("teal", "Predictive scaling", "Acts on expected load. Roy et al. (2011); Rzadca et al. (2020)", "Theme 2"),
        card("purple", "Scaling under uncertainty", "Adds a margin for error. Shen et al. (2011); Pan et al. (2023)", "Theme 3")),
    row(card("orange", "Bursts and attacks", "Flash crowds and abuse look alike from afar. Jung et al. (2002); Ben David and Bremler-Barr (2021)", "Theme 4"),
        card("green", "Payment platforms", "Large, real and closed. Xue et al. (2022); Wang et al. (2022, 2024); Zou et al. (2024)", "Theme 5"),
        card("gold", "Fair evaluation", "Same demand, all runs, honest load. Schroeder et al. (2006); Papadopoulos et al. (2021)", "Theme 6")))

fig("gapmap",
    row(card("blue", "Real payment platforms", ["Millions of real requests", "Deep models and private traces", "Nobody outside can repeat the result"], "Strong on realism"),
        card("purple", "Open, reproducible studies", ["Anyone can run them", "Simulators or invented processor load", "No money that has to balance"], "Strong on openness")),
    down("the space between them"),
    card("navy", "An open, working, database-backed payment application in which forecast, headroom and safeguards are judged one by one", "", "Where this project stands"),
    row(card("grey", "Does prediction still help when the database is part of the delay?"), card("grey", "How much comes from the forecast, the margin, or simply more pods?"),
        card("grey", "Does retraining change the service, or only the forecast error?")))

fig("layers", *[card(c, t, b, g) for c, t, b, g in [
    ("blue", "Website", "Next.js, React and TypeScript. Keeps sessions on its server, so the browser never holds a token", "Layer 1: presentation"),
    ("teal", "Payment platform", "Python and FastAPI. One program in four rings (domain, application, infrastructure, presentation), started in three roles", "Layer 2: the service that is scaled"),
    ("green", "Records", "PostgreSQL in Docker: one database for people and money, one for measurements, models and decisions", "Layer 3: data"),
    ("gold", "Intelligence", "Measuring, usual level, shape, unusual demand, forecast, headroom, policy, and a trainer with champion and challenger", "Layer 4: Kavach AI"),
    ("purple", "Platform", "Kubernetes on one computer (kind), network rules, restricted rights, Prometheus as an independent witness", "Layer 5: where it runs"),
    ("grey", "Experiments", "Planned demand, open-loop load, validity rules, statistics and exported evidence", "Layer 6: how it is judged")]])

fig("loop",
    strip("Every five seconds, for the sign-in service and the payment service separately"),
    down(),
    row(card("blue", "Measure", "Arrivals, waiting times, errors, processor use, pods", "1"), card("teal", "Judge", "Usual level, shape of the demand, unusual or not", "2"),
        card("purple", "Forecast", "Demand 20 seconds ahead, if a trusted model exists", "3"), arrows=True),
    down(),
    row(card("gold", "Decide", "Pods = demand / (safe rate &times; (1 &minus; headroom)), rounded up, then safety rules", "4"),
        card("orange", "Act", "Only in Active mode, only within limits", "5"), card("grey", "Record", "Inputs, reasons and result, also when nothing changes", "6"), arrows=True),
    down(), strip("No trusted forecast? Kavach uses the demand it measures. No measurement? It changes nothing."))

fig("transfer",
    row(card("blue", "Request", "Who, how much, and a key for this attempt", "1"), card("teal", "Check", "Session, limits, receiver, balance", "2"),
        card("purple", "Book", "Minus for one, plus for the other, in one transaction", "3"), card("green", "Commit", "Refused if the sum is not zero", "4"),
        card("gold", "Answer", "Kept under the key, so a retry gets the same answer", "5"), arrows=True),
    num("!", "Four refusals that protect the money"),
    row(card("red", "Sent twice", "The same key returns the first result"), card("red", "Not enough money", "A balance can never fall below zero"),
        card("red", "Two at the same moment", "Rows are locked in a fixed order"), card("red", "Changing history", "Entries cannot be edited or deleted")))

fig("pods",
    strip("Example with the measured safe rate of the payment service: 17.7 standard requests per second and pod"),
    down(),
    row(card("blue", "Demand now", "40.0 per second", "measured"), card("purple", "Demand in 20 s", "52.0 per second", "forecast"), card("gold", "Headroom", "10%", "margin"), arrows=True),
    down("the larger of the two demands counts"),
    card("navy", "52.0 / (17.7 &times; 0.90) = 3.26 &#8594; 4 pods", "Without the forecast: 40.0 / (17.7 &times; 0.90) = 2.51, so 3 pods, and the fourth would come after the rise"),
    strip("The two demand values are an arithmetic example, not a measurement"))

fig("training",
    row(card("blue", "Data", "Windows of valid, labelled runs", "1"), card("teal", "Split by time", "70% learn, 15% choose, 15% judge, whole runs only", "2"),
        card("purple", "Five methods", "Last value, moving average, EWMA, Random Forest, XGBoost", "3"), card("gold", "Challenger", "The best on the middle part", "4"), arrows=True),
    down("tested once on the last part"),
    row(card("green", "At least 3% better than the model in use, and better than the best simple rule", "It becomes the champion. The old one stays available for return"),
        card("red", "Anything less", "It is stored, marked as rejected, and not used")))

fig("modes",
    row(card("grey", "Off", ["Measures and records", "Changes nothing", "Used while collecting data"], "Mode 1"), card("gold", "Shadow", ["Decides and records", "Changes nothing", "Mistakes become visible without harm"], "Mode 2"),
        card("teal", "Active", ["Decides and acts", "Between one and the highest allowed number", "A person can return to Off at any time"], "Mode 3"), arrows=True))

fig("protocol", "<table><tr><th>STEP</th><th>QUESTION</th><th>OUTPUT</th><th>STATE ON 16 DECEMBER 2026</th></tr>" + "".join(
    f"<tr><td><b>{i}. {a}</b></td><td>{b}</td><td>{c}</td><td>{pill(*d)}</td></tr>" for i, (a, b, c, d) in enumerate([
        ("Costs", "What does each request cost?", "Weights of standard requests", ("green", "done, repeat after the PIN change")),
        ("Capacity", "What can one pod serve?", "Safe rate per pod", ("green", "done, repeat after the PIN change")),
        ("Start", "How long until a new pod serves?", "Forecast horizon", ("green", "done")),
        ("Agreement", "Do our numbers match Prometheus?", "Trust in the measuring", ("green", "done")),
        ("Collect", "How does demand behave?", "Training data", ("gold", "under way")),
        ("Study", "Which method, horizon and margin?", "Offline results", ("red", "pending")),
        ("Tune", "What is the best HPA?", "The opponent", ("red", "pending")),
        ("Compare", "Static, HPA or Kavach?", "The main result", ("red", "pending")),
        ("Components", "What does each part add?", "Explanation of the result", ("red", "pending"))], 1)) + "</table>")

fig("questions",
    row(card("blue", "RQ1: technical", "How far can short-term forecasting and adaptive headroom keep a working payment API within its latency objective, compared with static allocation and a tuned reactive autoscaler, and at what cost in pods?"),
        card("red", "RQ2: ethical", "How can attack-like traffic and automated scaling decisions be designed, tested and reported so that nobody is harmed or misled?")),
    down(),
    row(card("grey", "H1 Forecast", "A tree model is closer than the last value on runs it has not seen"), card("grey", "H2 Service", "Less time outside the objective than the tuned HPA while demand rises"),
        card("grey", "H3 Margin", "Adaptive headroom is no worse than the best fixed one for a similar price"), card("grey", "H4 Renewal", "Gated retraining lowers error after demand changes")),
    down(), strip("All four can fail. A failure will be reported in the same place as a success."))

fig("future",
    row(card("teal", "Next", ["Finish the PIN and QR screens", "Repeat costs and capacity", "Collect training data, about 19 hours", "Train and study the models"], "Before the comparison"),
        card("blue", "Then", ["Tune the HPA, about 6 hours", "Main comparison, about 35 hours", "Component study, about 9 hours", "Write the final findings"], "The answer to RQ1"),
        card("purple", "After the thesis", ["More than one machine", "Scaling the database side", "A longer record with weekly cycles", "A trial with a licensed provider"], "Beyond this project"), arrows=True))

fig("swot",
    row(card("green", "Strengths", ["A working platform, not a script", "Measured data only", "A finished first study to learn from", "Every decision has a recorded reason"]),
        card("red", "Weaknesses", ["One laptop and one node", "Demand is planned by the author", "One person builds and evaluates", "Main comparison not yet run"])),
    row(card("blue", "Opportunities", ["An open testbed that others can repeat", "Useful to small providers in Nepal", "Room for database scaling"]),
        card("gold", "Threats", ["A throttled processor spoils runs", "Little time before submission", "Results may not carry over to a cloud", "Attack-like load can be misunderstood"])))

fig("pestle",
    row(card("blue", "Political", "Payment services are supervised, so a sandbox must never be mistaken for one"), card("teal", "Economic", "Idle copies cost money; failed payments cost trust"), card("purple", "Social", "People depend on wallets on salary days and at festivals")),
    row(card("orange", "Technological", "Kubernetes and open tools make the study affordable"), card("red", "Legal", "Computer misuse law, data protection and the licensing of wallets. A closed sandbox stays outside all three"), card("green", "Environmental", "Fewer idle pods need less electricity; long experiments use some")))

MONTHS = ["Aug", "Sep", "Oct", "Nov", "Dec", "Jan"]


def bar(a, b, c):
    return (f'<td colspan="6" style="position:relative;height:36px;padding:0"><div style="position:absolute;left:{a / 6 * 100}%;'
            f'width:{(b - a) / 6 * 100}%;top:8px;height:20px;border-radius:5px;background:{C[c][1]}"></div></td>')


fig("gantt", '<table style="table-layout:fixed"><tr><th style="width:38%">WORK</th>' + "".join(f"<th>{m}</th>" for m in MONTHS) + "</tr>" + "".join(
    f"<tr><td>{n}</td>{bar(a, b, c)}</tr>" for n, a, b, c in [
        ("Proposal (submitted 6 August)", 0, .2, "grey"), ("First study: build and calibrate", 1.17, 1.87, "grey"),
        ("First study: comparison runs", 1.83, 1.97, "grey"), ("First study: analysis and writing", 1.9, 3.95, "grey"),
        ("Review, requirements, new platform", 4.42, 4.52, "teal"), ("Costs, capacity, start-up time", 4.46, 4.53, "teal"), ("This draft for review", 4.49, 4.56, "blue"),
        ("PIN, QR and monitoring (planned)", 4.53, 4.75, "gold"), ("Data collection, training (planned)", 4.65, 4.95, "gold"),
        ("Tuning and comparison (planned)", 4.9, 5.3, "gold"), ("Final findings, submission (planned)", 5.2, 5.7, "gold")]) + "</table>"
    '<p style="color:#4b5563;font-size:15px">Grey: finished first study. Green and blue: this study so far. Gold: planned; the dates must be agreed with the supervisor.</p>')

ICONS = [
    ("DIGITAL PAYMENTS", '<rect x="5" y="12" width="38" height="26" rx="5"/><path d="M5 20h38M12 30h10"/>'),
    ("FORECASTING", '<path d="M6 40h36M8 32l9-8 7 5 8-13"/><path d="M32 16l8-8M34 8h6v6" stroke="#E8A33D"/>'),
    ("KUBERNETES", '<path d="M24 5l17 9v20l-17 9-17-9V14z"/><circle cx="24" cy="24" r="6"/><path d="M24 11v7M24 30v7M12 18l7 3M29 27l7 3M36 18l-7 3M19 27l-7 3"/>'),
    ("SAFE LEDGER", '<path d="M24 5c7 4 12 5 17 5 0 16-6 27-17 33C13 37 7 26 7 10c5 0 10-1 17-5z"/><path d="M17 24l5 5 9-10" stroke="#E8A33D"/>'),
    ("FAIR EVALUATION", '<path d="M24 7v33M14 40h20M10 14h28M10 14l-6 14h12zM38 14l-6 14h12z"/>')]

fig("cover", """<svg viewBox="0 0 1000 440" width="1048" fill="none" stroke="#3F5787" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">
<g transform="translate(0 -10)">
<path d="M330 330h340l26 34q4 12-12 12H316q-16 0-12-12z" fill="#DCE6F5"/><rect x="345" y="120" width="310" height="210" rx="14" fill="#fff"/>
<path d="M500 152c30 18 52 22 72 22 2 60-22 102-72 124-50-22-74-64-72-124 20 0 42-4 72-22z" fill="#EAF1FB"/><path d="M468 226l22 24 44-50" stroke="#E8A33D" stroke-width="10"/>
<rect x="70" y="170" width="150" height="250" rx="22" fill="#fff"/><rect x="88" y="196" width="114" height="66" rx="9" fill="#3F5787"/><path d="M104 218h44M104 238h70" stroke="#fff"/><path d="M96 290h98M96 316h98M96 342h60" stroke="#A9BBDC"/><rect x="96" y="368" width="98" height="26" rx="13" fill="#E8A33D" stroke="none"/>
<path d="M232 230q45-80 100-60" stroke-dasharray="2 14"/><path d="M668 170q50-60 92-30" stroke-dasharray="2 14"/>
<g transform="translate(772 120)"><path d="M50 0l48 26v52L50 104 2 78V26z" fill="#EAF1FB"/><path d="M160 0l48 26v52l-48 26-48-26V26z" fill="#EAF1FB"/><path d="M105 96l48 26v52l-48 26-48-26v-52z" fill="#FBEBD0" stroke="#E8A33D"/><path d="M2 26l48 26 48-26M50 52v52M112 26l48 26 48-26M160 52v52"/><path d="M57 122l48 26 48-26M105 148v52" stroke="#E8A33D"/></g>
<path d="M762 420h220"/><path d="M778 398l40-18 36 8 44-30 36 6 44-30"/><path d="M956 332l22 2-4 22"/>
<path d="M392 88c-34 0-40-40-6-44 8-34 62-36 74-6 30-8 50 26 26 50z" fill="#fff"/><path d="M560 76q18-34 36 0t36 0 36 0 36 0" stroke="#E8A33D"/></g>
</svg><div class="r" style="border:1.5px solid #E5E7EB;border-radius:16px;padding:20px 6px;gap:0">""" + "".join(
    f'<div style="text-align:center;{"" if i == 0 else "border-left:1.5px solid #D5D9E2"}"><svg width="62" height="62" viewBox="0 0 48 48" fill="none" stroke="#3F5787" stroke-width="2.6" '
    f'stroke-linecap="round" stroke-linejoin="round">{p}</svg><div style="font-weight:700;font-size:14px;color:#3F5787;margin-top:6px">{t}</div></div>'
    for i, (t, p) in enumerate(ICONS)) + "</div>")

if __name__ == "__main__":
    html = f'<meta charset="utf-8"><style>{CSS}</style>' + "".join(f'<div class="f" id="{k}">{v}</div>' for k, v in figs.items())
    Path(__file__).with_name("diagrams.html").write_text(html, encoding="utf-8")
    print(len(figs), "diagrams")
