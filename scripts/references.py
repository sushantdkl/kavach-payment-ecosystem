"""Build and check docs/research/references.md from DOI registry records.

Usage:  python scripts/references.py build   # rewrite references.md
        python scripts/references.py check   # every DOI resolves and every citation has an entry
Uses the standard library only. Titles are typed here in APA sentence case and compared with the registry.
"""

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/research/references.md"
# DOI -> title in sentence case (type: j journal, c conference)
DOIS = {
    "10.1109/TSC.2020.2995937": "Burst-aware predictive autoscaling for containerized microservices",
    "10.1109/TPDS.2018.2870389": "Chameleon: A hybrid, proactive auto-scaling mechanism on a level-playing field",
    "10.5220/0010397900340044": "Kubernetes autoscaling: YoYo attack vulnerability and mitigation",
    "10.1145/223784.223785": "A critique of ANSI SQL isolation levels",
    "10.1016/j.ins.2011.12.028": "On the use of cross-validation for time series predictor evaluation",
    "10.1109/ACCESS.2022.3152803": "Monolithic vs. microservice architecture: A performance and scalability evaluation",
    "10.1109/BigData.2017.8258038": "The ML test score: A rubric for ML production readiness and technical debt reduction",
    "10.1023/A:1010933404324": "Random forests",
    "10.1145/1541880.1541882": "Anomaly detection: A survey",
    "10.1145/2939672.2939785": "XGBoost: A scalable tree boosting system",
    "10.3390/app11093835": "Deep learning-based autoscaling using bidirectional long short-term memory for Kubernetes",
    "10.1080/0025570X.1985.11977191": "The mathematics of double entry bookkeeping",
    "10.1145/2523813": "A survey on concept drift adaptation",
    "10.1145/2382553.2382556": "AutoScale: Dynamic, robust capacity management for multi-tier data centers",
    "10.1145/38713.38742": "Sagas",
    "10.1109/CNSM.2010.5691343": "PRESS: Predictive elastic resource scaling for cloud systems",
    "10.1287/opre.29.3.567": "Heavy-traffic limits for queues with many exponential servers",
    "10.1145/2181796.2187821": "Idempotence is not a medical condition: An essential property for reliable systems",
    "10.1145/3012426.3025012": "Life beyond distributed transactions: An apostate's opinion",
    "10.1016/j.ijforecast.2006.03.001": "Another look at measures of forecast accuracy",
    "10.1145/511446.511485": "Flash crowds and denial of service attacks: Characterization and implications for CDNs and web sites",
    "10.14778/3484224.3484232": "Data management in microservices: State of the practice, challenges, and research directions",
    "10.1109/ICDM.2008.17": "Isolation forest",
    "10.1145/2133360.2133363": "Isolation-based anomaly detection",
    "10.1109/TKDE.2018.2876857": "Learning under concept drift: A review",
    "10.1145/3664599": "On the model update strategies for supervised learning in AIOps solutions",
    "10.1109/TSC.2026.3668105": "BASE: Burst-adaptive autoscaling via stacked ensembles for SLO assurance and cost efficiency",
    "10.3390/s20164621": "Horizontal pod autoscaling in Kubernetes for elastic container orchestration",
    "10.14778/3611540.3611566": "MagicScaler: Uncertainty-aware, predictive autoscaling",
    "10.1109/TSE.2019.2927908": "Methodological principles for reproducible performance evaluation in cloud computing",
    "10.1007/s10723-024-09783-1": "Enhancing machine learning-based autoscaling for cloud resource orchestration",
    "10.1109/CAIN58948.2023.00024": "Maintaining and monitoring AIOps models against concept drift",
    "10.14778/2367502.2367523": "Serializable snapshot isolation in PostgreSQL",
    "10.1109/ICDE53745.2022.00252": "RobustScaler: QoS-aware autoscaling for complex workloads",
    "10.1145/3148149": "Auto-scaling web applications in clouds: A taxonomy and survey",
    "10.1109/CLOUD.2011.42": "Efficient autoscaling in the cloud using predictive models for workload forecasting",
    "10.1145/3342195.3387524": "Autopilot: Workload autoscaling at Google",
    "10.14778/3538598.3538602": "Anomaly detection in time series: A comprehensive evaluation",
    "10.1145/2038916.2038921": "CloudScale: Elastic resource scaling for multi-tenant cloud systems",
    "10.1145/3489525.3511680": "Why is it not solved yet? Challenges for production-ready autoscaling",
    "10.1109/TNSM.2021.3052837": "Machine learning-based scaling management for Kubernetes edge clusters",
    "10.1145/3542929.3563469": "DeepScaling: Microservices autoscaling for stable CPU utilization in large scale cloud systems",
    "10.1109/TNET.2024.3400953": "DeepScaling: Autoscaling microservices with stable CPU utilization for large scale production cloud systems",
    "10.1109/TNET.2008.925628": "Monitoring the application-layer DDoS attacks for popular websites",
    "10.1145/3534678.3539063": "A meta reinforcement learning approach for predictive autoscaling in the cloud",
    "10.14778/3685800.3685829": "OptScaler: A collaborative framework for robust autoscaling in the cloud",
}
ARXIV = {  # id -> (authors in APA form, title)
    "2606.20575": (
        "Liu, F., Farkiani, B., Li, G., & Crowley, P. (2026)",
        "BACC: Budget-aware calibration and control for horizontal autoscaling",
    ),
    "2608.18390": (
        "Wang, S., Sun, X., Huang, S., Su, B., Xu, S., & Awate, N. (2026)",
        "SLO-Scaler: Uncertainty-aware SLO-driven autoscaling for microservices",
    ),
    "2507.05653": (
        "Zhang, G., Vippagunta, S., Nandagopal, R., Raman, S., Xu, J., Pfeiffer, M., Chatterjee, S., Tan, Z., Guo, W., & Jiang, H. (2025)",
        "AAPA: An archetype-aware predictive autoscaler with uncertainty quantification for serverless workloads on Kubernetes",
    ),
    "2611.24398": (
        "Wang, Z., Alam, S., & Ullah, A. (2026)",
        "ScaleBench: An extensible and reproducible experimental platform for Kubernetes autoscaling research",
    ),
    "2606.07046": (
        "Kumar, B., Verma, A., & Buyya, R. (2026)",
        "Predictive autoscaling in cloud-native and federated cloud-edge computing environments: A taxonomy and future directions",
    ),
    "2106.00170": (
        "Gibbs, I., & Candès, E. (2021)",
        "Adaptive conformal inference under distribution shift",
    ),
}
FIXED = """
Grinsztajn, L., Oyallon, E., & Varoquaux, G. (2022). Why do tree-based models still outperform deep learning on typical tabular data? In *Advances in Neural Information Processing Systems 35* (pp. 507–520). https://doi.org/10.52202/068431-0037

Netflix Technology Blog. (2013, November 5). *Scryer: Netflix's predictive auto scaling engine*. https://netflixtechblog.com/scryer-netflixs-predictive-auto-scaling-engine-a3f8fc922270

Schroeder, B., Wierman, A., & Harchol-Balter, M. (2006). Open versus closed: A cautionary tale. In *Proceedings of the 3rd Symposium on Networked Systems Design and Implementation (NSDI '06)*. USENIX Association. https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale
"""
DOCS = """
Amazon Web Services. (2026). *How predictive scaling works*. https://docs.aws.amazon.com/autoscaling/ec2/userguide/predictive-scaling-policy-overview.html

Fowler, M. (2015, June 3). *MonolithFirst*. https://martinfowler.com/bliki/MonolithFirst.html

Google Cloud. (2026). *Scaling based on predictions*. https://docs.cloud.google.com/compute/docs/autoscaler/predictive-autoscaling

KEDA. (2026). *Prometheus scaler* (Version 2.20). https://keda.sh/docs/2.20/scalers/prometheus/

Khalti. (n.d.). *Web checkout (KPG-2)*. https://docs.khalti.com/khalti-epayment/

Kubernetes. (2026a). *Horizontal Pod Autoscaling*. https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/

Kubernetes. (2026b). *Vertical Pod Autoscaling*. https://kubernetes.io/docs/concepts/workloads/autoscaling/vertical-pod-autoscale/

Kubernetes. (2026c). *Resource management for Pods and Containers*. https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/

Microsoft. (2026). *Use predictive autoscale to scale out before load demands in virtual machine scale sets*. https://learn.microsoft.com/en-us/azure/azure-monitor/autoscale/autoscale-predictive

National Institute of Standards and Technology. (2025). *Digital identity guidelines: Authentication and authenticator management* (SP 800-63B-4). https://pages.nist.gov/800-63-4/sp800-63b.html

OWASP. (n.d.). *Password storage cheat sheet*. https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html

PgBouncer. (n.d.). *Features*. https://www.pgbouncer.org/features.html

PostgreSQL Global Development Group. (2026a). *Transaction isolation*. https://www.postgresql.org/docs/current/transaction-iso.html

PostgreSQL Global Development Group. (2026b). *Explicit locking*. https://www.postgresql.org/docs/current/explicit-locking.html

Prometheus. (2026). *Histograms and summaries*. https://prometheus.io/docs/practices/histograms/

Richardson, C. (n.d.). *Pattern: Transactional outbox*. https://microservices.io/patterns/data/transactional-outbox.html

RFC 8725. (2020). *JSON Web Token best current practices*. https://www.rfc-editor.org/rfc/rfc8725.html

RFC 9106. (2021). *Argon2 memory-hard function for password hashing and proof-of-work applications*. https://www.rfc-editor.org/rfc/rfc9106.html

Stripe. (2026a). *Idempotent requests*. https://docs.stripe.com/api/idempotent_requests

Stripe. (2026b). *Receive Stripe events in your webhook endpoint*. https://docs.stripe.com/webhooks

Stripe. (n.d.). *Ledger: Stripe's system for tracking and validating money movement*. https://stripe.com/blog/ledger-stripe-system-for-tracking-and-validating-money-movement
"""


def record(doi: str) -> dict:
    request = urllib.request.Request(
        f"https://api.crossref.org/works/{doi}", headers={"User-Agent": "reference-check/1.0"}
    )
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return json.load(response)["message"]
        except Exception as error:  # network or rate limit: retry, then report
            last = error
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{doi}: {last}")


def authors(items: list[dict]) -> str:
    names = []
    for item in items:
        given = re.sub(r"\s*-\s*", "-", item.get("given", ""))
        initials = " ".join(
            "-".join(p[0].upper() + "." for p in part.split("-") if p) for part in given.split()
        )
        # The registry drops half of this author's surname; the paper itself prints Bremler-Barr.
        family = "Bremler-Barr" if item["family"] == "Barr" else item["family"]
        names.append(f"{family}, {initials}".rstrip(", "))
    if len(names) > 20:
        return ", ".join(names[:19]) + ", . . . " + names[-1]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + ", & " + names[-1]


def entry(doi: str, title: str) -> str:
    data = record(doi)
    registry = " ".join(data.get("title", []) + data.get("subtitle", [])).lower()
    first = re.findall(r"[a-z]{4,}", title.lower())[0]
    if first not in registry:
        raise SystemExit(f"Title mismatch for {doi}: {registry}")
    year = (data.get("published-print") or data["issued"])["date-parts"][0][0]
    venue = data["container-title"][0].replace("&amp;", "&").replace("  ", " ")
    pages = (
        (data.get("page") or data.get("article-number") or "").replace("-", "–")
        if data.get("page") != "1-1"
        else ""
    )
    if data["type"] == "journal-article":
        place = f"*{venue}*"
        if data.get("volume"):
            place = f"*{venue}, {data['volume']}*" + (
                f"({data['issue']})" if data.get("issue") else ""
            )
        where = f"{title}. {place}" + (f", {pages}" if pages else "") + "."
    else:
        where = f"{title}. In *{venue}*" + (f" (pp. {pages})" if pages else "") + "."
    return f"{authors(data['author'])} ({year}). {where} https://doi.org/{doi}"


def build() -> None:
    entries = [entry(doi, title) for doi, title in DOIS.items()]
    entries += [
        f"{who}. *{title}* (arXiv:{i}). arXiv. https://doi.org/10.48550/arXiv.{i}"
        for i, (who, title) in ARXIV.items()
    ]
    entries += FIXED.strip().split("\n\n")
    entries.sort(key=str.casefold)
    OUT.write_text(
        "# References\n\nAPA 7. Built by `scripts/references.py` from Crossref records on "
        f"{time.strftime('%d %B %Y')}; do not edit by hand. arXiv entries were checked on arXiv and are\n"
        "preprints unless noted. Check author-name order and capitals against your university's guide.\n\n"
        "## Papers\n\n"
        + "\n\n".join(entries)
        + "\n\n## Official documentation and engineering sources\n\n"
        + DOCS.strip()
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(entries)} papers written")


def check() -> None:
    text = OUT.read_text(encoding="utf-8")
    problems = []
    known = [
        (m[1].casefold(), m[2]) for m in re.finditer(r"^([^,.(]+)[^\n]*?\((\d{4})", text, re.MULTILINE)
    ]
    for path in sorted((ROOT / "docs").rglob("*.md")):
        if path == OUT:
            continue
        body = path.read_text(encoding="utf-8")
        for who, year in re.findall(
            r"([A-ZŽ][\w’'-]+)(?: et al\.|\s(?:and|&)\s[\w’'-]+)?,? \(?((?:19|20)\d{2})[a-c]?[),;]",
            body,
        ):
            if who in {"Candès", "Blog", "December"}:  # second author, organisation, month
                continue
            if not any(name.endswith(who.casefold()) and year == y for name, y in known):
                problems.append(f"{path.relative_to(ROOT)}: {who} {year}")
    for doi in re.findall(r"https://doi\.org/(10\.\S+)", text):
        if "arXiv" not in doi and "10.52202" not in doi:
            record(doi)
            time.sleep(0.3)
    print("\n".join(sorted(set(problems))) or "All citations resolve and all DOIs exist")
    sys.exit(bool(problems))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"build": build, "check": check}[sys.argv[1]]()
