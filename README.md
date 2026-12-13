# FinPay–Sentinel

**Explainable Multi-Agent RAG System for FinTech Cybersecurity**

FinPay is a payment sandbox. Sentinel is the security operations centre (SOC) that investigates its events. Together they let a team follow a suspicious login or transfer from the first alert through evidence review, an administrator’s decision and an audit record. All accounts, balances and payments are fictional. No bank or payment provider is connected.

**Team** · Manas Mishra, Aditya Kumar Singh and Krishna Gopal Kashyap  
**Mentor** · Ms. Chhavi Bajpai, GLA University

[Run locally](#run-locally) · [Architecture](#architecture) · [Try an investigation](#try-an-investigation) · [Evaluation](#evaluation) · [Troubleshooting](#troubleshooting)

![Sentinel security operations dashboard, captured during development](docs/screenshots/sentinel-dashboard.png)

## Why this project exists

A customer who forgets a password and an intruder trying to access an account can produce similar login failures. A later sign-in from a new device, a new beneficiary and a large transfer give the analyst more context. Sentinel brings those records into one timeline, retrieves relevant guidance and explains why the sequence deserves review. The analyst can inspect the supporting events before anyone restricts an account.

## Architecture

```mermaid
flowchart TD
    UI[FinPay customer UI] --> DJ[Django REST API]
    DJ --> DB[(PostgreSQL: accounts, payments, event outbox)]
    DB --> W[Event delivery worker]
    W -->|Authenticated event delivery| API[Sentinel FastAPI]
    API --> SOCDB[(SOC records: SQLite locally)]
    API --> G[LangGraph investigation]
    KB[Playbooks, policies, incidents, MITRE and NIST] --> Q[(Qdrant)]
    Q -->|Relevant passages| G
    G <-->|Live investigation and response| LLM[Gemini or OpenAI]
    G --> SOC[Sentinel analyst dashboard]
    SOC -->|Review evidence| A{SOC administrator}
    A -->|Approve supported control| API
    A -->|Reject| LOG[Decision history]
    API -->|Authenticated action request| DJ
    DJ -->|Enforcement record| DB
```

Both frontends use React, TypeScript and Vite. Django manages users and issues JWTs. FastAPI checks the signed-in user's role through Django. FinPay saves events before delivery so the worker can retry after an interruption. Stable event IDs let Sentinel recognise repeat deliveries.

### Five investigation stages

| Stage | What it does | What an analyst can inspect |
| --- | --- | --- |
| Detection | Correlates FinPay events with configurable rules. Supported benchmark records can also use a trained specialist. | Triggered signals and event IDs |
| Enrichment | Retrieves relevant passages from the security knowledge base. | Source IDs, versions and text |
| Investigation | Uses the available evidence to propose an explanation and alternatives. | Hypothesis and cited observations |
| Risk and review | Checks evidence, references and model disagreement. Routes uncertain cases to a person. | Priority factors and review reasons |
| Response | Suggests next steps consistent with the evidence and guidance. | Recommendations and any supported control requests |

These are five workflow roles. A normal live investigation uses two language-model calls, for investigation and response. Application priority is a policy score capped at 100. A score of 80 does not mean an 80% probability of fraud. Learned likelihood is available only for compatible benchmark inputs.

The recorded retrieval experiment used 76 documents split into 658 passages. Local encoding hashes tokens into 768 dimensions and normalises the vectors for cosine search. Windows contain up to 1,800 characters with a 200-character overlap. A matching source ID confirms that the reference exists. An analyst must still check whether the passage supports the claim.

## Run locally

The following commands target **Windows PowerShell in VS Code** with Git, Python 3.12, Node.js 22 and Docker Desktop installed. Start Docker Desktop and wait for the engine. The local launcher uses Docker for the FinPay PostgreSQL database and runs the applications on the host.

### 1. Clone and install

```powershell
git clone https://github.com/manasmishra-07/Explainable-Multi-Agent-RAG-System-for-FinTech-Cybersecurity.git
Set-Location Explainable-Multi-Agent-RAG-System-for-FinTech-Cybersecurity
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock -r finpay_backend/requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix finpay_frontend ci
.\.venv\Scripts\python.exe -m scripts.init_local_env
```

The last command reads [the configuration template](.env.example) and creates a private `.env` with random local passwords, signing keys and service tokens. It leaves an existing file untouched. Keep the file private. The default offline mode requires no provider key.

### 2. Prepare the database and knowledge index

Run once on a new installation, before starting the apps. Wait for PostgreSQL to become healthy.

```powershell
& 'C:\Program Files\Docker\Docker\resources\bin\docker.exe' compose -f docker-compose.yml -f docker-compose.finpay.yml up -d --wait finpay-postgres
.\.venv\Scripts\python.exe finpay_backend/manage.py migrate
.\.venv\Scripts\python.exe finpay_backend/manage.py provision_local
.\.venv\Scripts\python.exe -m scripts.seed_database
```

Seeding creates fictional scenarios and builds the local Qdrant index. For an empty SOC with only the knowledge index, use `python -m scripts.ingest_rag` from the virtual environment instead of seeding. Stop the SOC backend before rebuilding an embedded index.

### 3. Start all services

From the repository root, use this command for subsequent starts too.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-local.ps1
```

| Service | Address or purpose |
| --- | --- |
| Sentinel dashboard | http://127.0.0.1:5175 |
| FinPay customer app | http://127.0.0.1:5176 |
| Django administration | http://127.0.0.1:8001/admin/ |
| SOC API documentation | http://127.0.0.1:8000/docs |
| SOC readiness | http://127.0.0.1:8000/api/health/ready |
| Event worker | Background process that forwards FinPay events to Sentinel |
| PostgreSQL | Local port 5433, container port 5432 |

The launcher writes process logs to `.local-logs/`. It skips ports already in use. Check that an existing process belongs to this checkout if a dashboard looks outdated.

### Local accounts

Use the value of the corresponding variable in your own private configuration. Provisioning creates missing accounts and preserves existing passwords.

| Username | Password variable | Access |
| --- | --- | --- |
| `customer01` | `LOCAL_CUSTOMER_PASSWORD` | FinPay wallet, beneficiaries and payments |
| `analyst01` | `LOCAL_ANALYST_PASSWORD` | Sentinel investigation and evidence review |
| `socadmin01` | `LOCAL_SOC_ADMIN_PASSWORD` | Sentinel review and approval of supported actions |
| `systemadmin` | `LOCAL_SYSTEM_ADMIN_PASSWORD` | Django administration and user management |

### Optional live investigation

Set `APP_MODE=live`, `LLM_PROVIDER=gemini`, `GEMINI_API_KEY` and `GEMINI_MODEL` in the private file. Choose a model available to your provider account. For OpenAI, select `LLM_PROVIDER=openai` and supply `OPENAI_API_KEY` and `OPENAI_MODEL`. Live mode also requires a private `ANALYST_TOKEN`, generated during setup. Keep `AUTH_PROVIDER=django` for connected logins and `EMBEDDING_PROVIDER=local` for the local index.

Restart the SOC backend after configuration changes. Live requests send incident context to the selected provider and may use paid quota. Use fictional data. Offline investigations provide deterministic output. The application does not fine-tune Gemini or OpenAI on benchmark rows.

## Try an investigation

1. Sign in to FinPay with a sandbox customer. Create a beneficiary and initiate a fictional payment. The customer app records the activity.
2. Open Sentinel as `analyst01`. Review recent FinPay alerts or open a seeded incident. Ordinary activity may produce no alert.
3. Run the investigation. Compare the hypothesis with the event timeline, retrieved passages and risk factors.
4. For an eligible connected customer incident, open the security action centre as `socadmin01`. Review the target, supporting evidence and duration before approving or rejecting a request.
5. Inspect the customer's security status and the audit history. Revoking sessions invalidates existing logins. MFA requires an additional verification step. A login restriction prevents access for the approved period.

A generated recommendation is guidance. Only a supported, authorised action can change a FinPay account. Seeded scenarios have no corresponding live customer to restrict.

## Evaluation

The repository includes aggregate results and the specialist models used by the dashboard. Raw benchmark files, local customer databases, per-case predictions, API caches and generated indexes stay outside Git. Use only trusted model files. Loading a joblib file can execute Python code.

### Full classifier tests

[PaySim](data/raw/paysim/README.md) simulates financial transactions. The training subset used 153,401 rows and the chronological test used 300,799. [CIC-IDS2017](data/raw/cicids2017/README.md) supplied one Friday DDoS capture, with 132,833 training and 44,645 test flows after grouping duplicates and applying the split. MITRE ATT&CK, NIST, policies and playbooks supply retrieval context.

| Classifier | PaySim accuracy | Fraud recall | PaySim macro F1 | CIC macro F1 |
| --- | ---: | ---: | ---: | ---: |
| Majority baseline | 99.1220% | 0.00% | 49.78% | 36.49% |
| Logistic regression | 99.5130% | 46.27% | 81.14% | 99.91% |
| Linear SVM | 99.4801% | 41.76% | 79.13% | 99.90% |
| Decision tree | 99.9967% | 99.66% | 99.90% | 99.97% |
| Random forest | 99.9983% | 99.81% | 99.95% | 99.98% |
| Histogram gradient boosting | 99.9997% | 99.96% | 99.99% | 99.98% |

The majority baseline missed all 2,641 fraudulent PaySim test transactions despite exceeding 99% accuracy. Recall measures how much fraud the model found. Macro F1 gives each class equal weight. The strong tree model scores depend on the available features and the particular datasets.

[PaySim measurements](research/models/v3/paysim/benchmark.json) · [CIC measurements](research/models/v3/cicids2017/benchmark.json) · [Training protocol and calibration](docs/research-v3.md)

### V4 live screening comparison

The matched comparison used 64 PaySim records and 64 CIC records, with 32 examples of each class per domain. Each method saw the same cases.

| Method | Correct | Incorrect | Sent for review | Correct / all |
| --- | ---: | ---: | ---: | ---: |
| Specialist classifier | 128 | 0 | 0 | 100.00% |
| Classifier + one RAG call | 119 | 3 | 6 | 92.97% |
| V4 multi-agent workflow | 119 | 0 | 9 | 92.97% |

V4 sent three additional false positives to review. Six attacks also remained under review. Its 100% conditional accuracy covers only the 119 cases it decided. The matched control reached the same number of correct decisions with fewer calls. The contribution is the investigation, explicit handling of uncertainty and human approval path. The study does not establish superior classification, generalisation to other networks or independently verified explanation quality.

[Recorded V4 results](research/results/v4/test/summary.json) · [V4 protocol, limitations and commands](docs/research-v4.md)

### Reproduce and test

Run tests from the repository root. Django tests use an isolated SQLite database.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe finpay_backend/manage.py test finpay_backend.core --settings=finpay_backend.config.test_settings --noinput
npm.cmd --prefix frontend run build
npm.cmd --prefix finpay_frontend run build
```

For a new offline scenario evaluation, use `python -m scripts.evaluate` in the virtual environment. This updates the scenario reports separately from the V4 comparison.

To retrain, use a separate experimental checkout. Obtain the CSVs using the dataset links above, check the hashes against the manifests in `data/raw/`, and move the archived `research/models/v2` and `research/models/v3` directories outside that checkout first. The benchmark scripts preserve completed results and reject changed frozen protocols.

```powershell
.\.venv\Scripts\python.exe -m scripts.train_domain_detectors paysim data/raw/paysim/transactions.csv --output research/models/v2/paysim
.\.venv\Scripts\python.exe -m scripts.train_domain_detectors cicids2017 data/raw/cicids2017/Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv --output research/models/v2/cicids2017
.\.venv\Scripts\python.exe -m scripts.benchmark_classical paysim
.\.venv\Scripts\python.exe -m scripts.benchmark_classical cicids2017
```

Follow the V4 protocol for a new live run. Archive previous results separately. Earlier sample exclusions, model versions and provider availability can affect reproduction. The published summaries can be viewed without rerunning live calls.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Login fails | Confirm Docker is running and Django is listening on 8001. Check the portal and username. For an existing local user, use Django’s interactive `changepassword` command. Editing the private configuration alone does not reset the database password. |
| No new alerts | Check the event worker logs, the two service tokens and SOC readiness. Only activity matching detection rules creates an alert. |
| Empty evaluation page | Check that the running backend uses this checkout and can read `research/results/v4/test/summary.json` and the two V3 benchmark files. |
| Provider errors | Check the selected model and quota. Retry a temporary availability error later. A failed call cannot establish a live finding. |
| Qdrant storage locked | Stop the other process using the same local index before indexing again. |
| API root shows 404 | Open the SOC dashboard on 5175 or API documentation on 8000/docs. Django admin runs on 8001. |

## Repository guide

| Path | Contents |
| --- | --- |
| [backend](backend/) and [frontend](frontend/) | Sentinel API, agents, detection, retrieval and dashboard |
| [finpay_backend](finpay_backend/) and [finpay_frontend](finpay_frontend/) | Django identity, payments, controls and customer UI |
| [config](config/) and [data](data/) | Rule configuration, security knowledge and dataset instructions |
| [scripts](scripts/) | Setup, event and data preparation, evaluation and verification tools |
| [research](research/) | Experiment snapshots, model artifacts and aggregate measurements |
| [docs](docs/) | Design notes, protocols and historical implementation records |
| [deploy](deploy/) | Optional hosting configuration. The local setup above runs independently of cloud hosting. |

The project is a research implementation. It has no connection to real payment networks. External validation, independent analyst assessment and production security review remain future work..

