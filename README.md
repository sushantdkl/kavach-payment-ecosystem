# Kavach payment ecosystem

A sandbox digital wallet and shop payment platform, and **Kavach AI**, a separate system that measures the platform,
forecasts demand and scales its services on Kubernetes. Undergraduate research project by Sushant Dhakal (240005),
Softwarica College with Coventry University.

**No real money, cards, banks or customers are involved, and none may be connected.**

See [how to sign in and use each portal](docs/design/user-flows.md) and the [verification report](docs/audit/functionality-verification.md).

## Folders

| Folder | What it is | Made with |
|---|---|---|
| [frontend](frontend) | Website for customers, shops, staff and Kavach | TypeScript, React (`.tsx`), Next.js, Tailwind |
| [backend](backend) | Payment platform | Python, FastAPI, PostgreSQL |
| [ai](ai) | Kavach: measuring, forecasting, scaling, training | Python, scikit-learn, XGBoost |
| [experiments](experiments) | Scripted customers, recorded studies, statistics | Python, aiohttp |
| [infrastructure](infrastructure) | Kubernetes, Prometheus | YAML |
| [scripts](scripts) | Setup, cluster, accounts, campaigns | Python, Node |
| [docs](docs) | Research, decisions, algorithms, protocol, viva guide | Markdown |

## Run it on your computer

Needs Docker Desktop, [Node 22 or newer](https://nodejs.org) and [uv](https://docs.astral.sh/uv/).

```
npm run setup
npm run dev
```

`setup` installs everything, starts PostgreSQL in Docker if you have no `backend/.env` yet, and creates the tables.
`dev` starts three programs: the API (port 8000), the webhook worker and the website on <http://localhost:3000>.
Run it in this folder: inside `frontend` the same command starts only the website, without its API.
Kavach is not needed for this. The platform works without it.

To look into the database: `docker compose exec postgres psql -U kavach_owner kavach_pay_db`. In the cluster,
`kubectl -n kavach-pay exec -it postgres-0 -- psql -U kavach_owner kavach_ai_db`.

## Run everything on Kubernetes

Also needs `kubectl`. The script downloads `kind`, builds the images and creates its own cluster.

```
npm run cluster:up
python scripts/sandbox.py
```

The website is then on <http://localhost:8080>. `sandbox.py` creates one customer, one shop and one administrator and
writes their random passwords to `data/sandbox-accounts.json`, which git ignores.

Open [Business](http://localhost:8080/merchant) with the merchant account or [Administration](http://localhost:8080/admin)
and [Kavach AI](http://localhost:8080/kavach) with the administrator account. Use the matching entry's email and
password on the shared sign-in page. Read the file privately with `Get-Content data/sandbox-accounts.json`.

Under Personal → Account and security, set a four-digit MPIN before paying. There is no shared MPIN.

## Tests

| Command | Checks |
|---|---|
| `npm test` | platform, Kavach and website, with a real PostgreSQL |
| `uv run --directory experiments pytest` | workloads, statistics, protocol |
| `npm run test:browser --prefix frontend` | the website in a real browser, against a running platform |

## Experiments

```
python scripts/campaign.py start capacity start agreement collect STEPS_...
python scripts/campaign.py logs
python scripts/campaign.py export
```

The rules are in the [protocol](docs/experiments/protocol.md). Use the computer for nothing else while runs are measured.

## Read more

[Architecture](docs/architecture/overview.md) · [Algorithms](docs/algorithms/README.md) ·
[Machine learning](docs/machine-learning/README.md) · [Databases](docs/database/README.md) ·
[Decisions](docs/adr/) · [Security](docs/audit/security-review.md) · [Viva guide](docs/learning/viva-guide.md) ·
[Limitations](docs/limitations.md) · [Progress](docs/progress.md) · [Checklist](docs/audit/verification-checklist.md) ·
[Use of AI tools](docs/ethics/ai-use-log.md)
