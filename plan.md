# Trace — Engineering Incident Context MCP

**Project:** Trace  
**Folder:** `E:\sift-MCP`  
**Status:** Phase 1 complete — MCP server verified (v1.0.0 target)  
**License:** MIT (intended for GitHub open-source release)  
**Author:** You (internal build)

---

## 1. Why the Name: Trace

**Pronunciation:** /treɪs/ — one syllable, instantly understandable.  
**Meaning:** In engineering, a "trace" is what you follow during an incident — a stack trace, an error trace, a distributed trace, an audit trace. Trace does exactly that: it follows an incident through the scattered signals across GitHub, Jira, Slack, PagerDuty, and Datadog-style traces, and returns one correlated picture.

**Why not random:** The name describes the core action an engineer takes during a page — "trace the issue" — and the core output of the tool — a trace of what changed, who touched it, and where it broke.

**Alternatives considered and rejected:**
- `Sift` — too abstract, feels like a generic verb, weak domain connection.
- `Triage` — overloaded in incident tooling; implies action/dispatch, not read-only context assembly.
- `Context` — too generic; collides with every programming concept named Context.
- `Thread` — overloaded (OS threads, Discord threads, email threads); ambiguous.
- `Prism` / `Nexus` / `Pulse` — too flashy or abstract; not engineering-native.

---

## 2. What I Understood (Requirements Restated)

You want **two deliverables**, built together:

1. **Trace** — a production-ready, open-source Model Context Protocol server (v1.0.0, ship to GitHub) that assembles engineering incident context into one AI call. It reads from locally simulated dummy data (fake GitHub, Jira, Slack, PagerDuty, Datadog-style traces) — **zero real credentials, zero network to prod SaaS, read-only by default.**

2. **A web simulation** — a browser-based demo populated with loads of dummy data mimicking a production environment. It must showcase **two personas:**
   - **Technical user:** an engineer who queries `get_incident_context(service="payments-api")` and gets structured, correlated data.
   - **Non-technical / "just fix it" user:** someone who types natural language like `"payments thing broke, explain it"` or `"checkout is down, fix it"` and gets a plain-language incident briefing.

You also want a **full-proof plan** covering: techstack (suitable, not flashy), end-to-end flow, possible failures/roadblocks, the one-word name, coding practices, and rigorous tests — all written to `plan.md` before any implementation code proceeds.

---

## 3. Techstack (Suitable, Not Flashy)

| Layer | Choice | Reason |
|-------|--------|--------|
| **MCP server language/runtime** | **Python 3.11+** + **FastMCP** (PrefectHQ/fastmcp) | FastMCP is the most adopted Python MCP framework (~29k stars). Pythonic, spec-compliant, fast to write correct servers. Official MCP SDK is TypeScript-first, but FastMCP is the pragmatic pick for a small team shipping v1.0.0. |
| **Dummy data store** | **SQLite** (local file) + **JSON seed files** | Zero infrastructure. Runs offline. Easy to inspect, reset, and version-control seed data. No Postgres/Redis needed for v1. |
| **Web simulation frontend** | **React + Vite + Tailwind CSS** | Standard, lightweight, not flashy. Vite for fast dev server. Tailwind for rapid UI without custom CSS. |
| **Web simulation backend** | **None needed** (static) or **FastAPI** (optional) | The simulation can be fully static: it reads the same dummy JSON/SQLite as the MCP and renders scenarios. v1: static + embedded dummy data. |
| **Testing (Python)** | **pytest** + **pytest-asyncio** + **mypy** (strict) + **ruff** | Industry-standard Python chain. Gravitas-python verification: mypy → ruff → pytest. |
| **Testing (Web)** | **Vitest** + **React Testing Library** + **Playwright** (E2E) | Vitest matches Vite. Playwright for end-to-end simulation scenarios (technical user flow vs. natural-language flow). |
| **MCP protocol testing** | **MCP Inspector** (official) | Verify spec compliance, tool schemas, transport behavior. |
| **Packaging / distribution** | **PyPI** (`pip install trace-mcp`) + **npm/npx** (`npx trace-mcp`) + **GitHub Releases** | Dual distribution so any MCP client can consume it. |
| **CI / CD** | **GitHub Actions** | Lint, type-check, unit tests, E2E tests, build + publish on tag. |
| **Pre-commit** | **pre-commit** (ruff, mypy, pytest) | Catch issues before commit. |

**Not used (intentionally):** Kubernetes, OAuth, Redis, Postgres, GraphQL, microservices, message queues. Those are enterprise-platform concerns, explicitly rejected for v1. This stays small.

---

## 4. End-to-End Flow

### 4.1. Dummy Data Simulation (Production Mimic)

A local `seed_data.py` populates SQLite/JSON with a fake company "Acme Corp" and a fake service `payments-api`:

| Table / File | Contents |
|--------------|----------|
| `services` | `payments-api`, `checkout-service`, `inventory-api`, `user-svc` |
| `deploys` | service, version, author, timestamp, status, linked PR |
| `prs` | repo, number, title, author, state, linked service, linked Jira |
| `jira_tickets` | key, summary, status, service, linked PR, linked Slack |
| `slack_threads` | channel, incident_id, message_count, last_message, linked PagerDuty |
| `pagerduty_incidents` | id, service, severity, status, ack_time, acknowledged_by |
| `error_traces` | service, error_type, count, timestamp, trace_id |

**Chaos injection:** Seeds include correlated incidents — e.g., `payments-api` deploy `v2.4.1` 18 min ago ↔ open PR #2841 ↔ Jira `PAY-884` ↔ Slack `#incident-payments` ↔ PagerDuty `INC-4421` SEV-2 ↔ 3x error spike. This lets us test that Trace correlates context, not just dumps data.

### 4.2. MCP Server Flow (Technical User)

```
User (Claude Code / Cursor / VS Code)
        │
        ▼
MCP Client config (stdio transport)
        │
        ▼
Trace MCP server (Python, FastMCP)
        │
        ▼
Tool: get_incident_context(service="payments-api")
        │
        ▼
Reads from local SQLite dummy data (no network, no credentials)
        │
        ▼
Returns ONE correlated JSON blob:
  {
    "service": "payments-api",
    "recent_deploy": {...},
    "open_prs": [...],
    "linked_jira_tickets": [...],
    "slack_thread": {...},
    "pagerduty_incident": {...},
    "recent_errors": {...},
    "summary": "payments-api spiking 5xxs; deploy v2.4.1 18 min ago correlates"
  }
        │
        ▼
AI assistant presents to user; user reverts deploy / writes fix
```

### 4.3. Web Simulation Flow (Two Personas)

**Persona A — Technical user:**
1. Opens web sim at `localhost:5173` (or GitHub Pages).
2. Selects service `payments-api` from dropdown.
3. Clicks "Get Incident Context" → calls Trace MCP logic (embedded or via API).
4. Sees a structured dashboard: deploy, PRs, Jira, Slack, PagerDuty, errors — all correlated.
5. Can edit dummy data in a "Chaos Lab" panel and re-run to see how context changes.

**Persona B — "X thing broke, explain it/fix it":**
1. Sees a single search bar: *"What's wrong?"*
2. Types: `"payments thing broke, explain it"` or `"checkout is down, fix it"`.
3. Simulation parses intent (keyword match / simple intent routing for v1) → maps to `payments-api` or `checkout-service`.
4. Runs `get_incident_context` under the hood.
5. Renders a **plain-language incident briefing** (no JSON, no jargon):
   > "Payments is spiking errors. A deploy went out 18 minutes ago. There's an open PR and a PagerDuty SEV-2. Slack thread #incident-payments has 12 messages. Likely cause: the recent deploy."
6. Can click "Show technical details" to expand into Persona A's view.

---

## 5. Possible Failures / Roadblocks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| **Dummy data lacks real correlations** | High | High | Build a "Chaos Lab" in the web sim to inject known correlations; write tests that assert deploy↔PR↔Jira↔Slack↔PagerDuty links exist for at least one service. |
| **MCP schema drift** | Medium | Medium | Pin MCP protocol version; use FastMCP decorators for schema generation; run MCP Inspector in CI. |
| **Context window bloat** | Medium | Medium | Keep tool output concise; summarize before returning raw JSON; add `max_items` pagination. |
| **Temptation to add write tools** | High | High | Hard rule: v1 is read-only. No deploy, no ticket-close, no Slack post. Enforce in code review. |
| **Offline-first vs. real SaaS** | Low | Medium | Clearly document: v1 = dummy data only. Real GitHub/Jira adapters = Phase 2. |
| **Web sim and MCP drift out of sync** | Medium | Medium | Share the same dummy-data seed scripts between MCP server and web sim. |
| **FastMCP async gotchas** | Low | Low | Use `pytest-asyncio`; test all tools as async functions. |

---

## 6. Skills I Will Use (GRAVITAS Process)

Per AGENTS.md and the loaded skills:

| Skill | Role in this project |
|-------|---------------------|
| **gravitas** | Process layer: read-before-write, stay in scope, completion needs evidence, verdicts after verification. |
| **gravitas-python** | Python recon (pyproject.toml, mypy strict, ruff, pytest), anti-pattern avoidance (bare except, builtin shadowing), test patterns. |
| **test-driven-development** | Write tests before implementation code for every MCP tool and simulation component. |
| **systematic-debugging** | If tests/CI fail, diagnose before fixing. |
| **writing-plans** | This document is the plan; it must be approved before implementation. |
| **executing-plans** | Once plan.md is approved, implement per this plan. |

---

## 7. Ideal Success Scenario

An on-call engineer gets paged for `payments-api` 5xx errors. Instead of opening GitHub, Jira, Slack, PagerDuty, and Datadog in five tabs, they type into their AI coding assistant:

> "payments-api is spiking 5xxs. What changed recently and what's the incident status?"

Trace returns one correlated picture in a single turn:

```
SERVICE: payments-api
RECENT DEPLOY: v2.4.1, 18 min ago, by @sam, "retry logic for gateway timeout"
OPEN PR: #2841 "refactor payment webhook" (open, touches payments-api)
JIRA: PAY-884 "Intermittent gateway timeout" (In Progress)
PAGERDUTY: INC-4421, SEV-2, acknowledged 40 min ago
SLACK: #incident-payments — 12 messages, last: "error spike started after deploy"
RECENT ERRORS: gateway_timeout, 3x baseline, 147 occurrences in last 30 min
```

The engineer reverts v2.4.1 in 2 minutes instead of spending 15 minutes context-switching. The web sim demonstrates this exact flow for both personas, using only dummy data.

---

## 8. Folder Structure (`E:\sift-MCP`)

> Note: the import package is `trace_mcp` (not `trace`) because Python's stdlib
> already ships a `trace` module. The brand and CLI name remain `Trace` /
> `trace-mcp`.

```
E:\sift-MCP\
├── plan.md                      # This document (approval gate)
├── README.md                    # Project overview, install, usage
├── LICENSE                      # MIT
├── CONTRIBUTING.md              # How to contribute
├── .github/
│   └── workflows/
│       ├── ci.yml               # lint + type + test + e2e
│       └── release.yml          # publish to PyPI/npm on tag
├── mcp-server/                  # Python FastMCP server
│   ├── pyproject.toml           # deps: fastmcp, pydantic, sqlite3, mypy, ruff, pytest
│   ├── src/
│   │   ├── trace_mcp/
│   │   │   ├── __init__.py
│   │   │   ├── server.py        # MCP server entrypoint, tool definitions
│   │   │   ├── tools.py         # get_incident_context + supporting tools
│   │   │   ├── data.py          # SQLite dummy-data access layer
│   │   │   ├── models.py        # Pydantic models for context output
│   │   │   └── seed.py          # Dummy data generator
│   │   └── __main__.py
│   ├── tests/
│   │   ├── conftest.py          # pytest fixtures (in-memory SQLite)
│   │   ├── test_tools.py        # Unit tests for each MCP tool
│   │   ├── test_data.py         # Tests for dummy-data access layer
│   │   └── test_models.py       # Pydantic model validation tests
│   └── README.md                # MCP-server-specific docs
├── web-sim/                     # React + Vite simulation
│   ├── package.json
│   ├── vite.config.ts
│   ├── index.html
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── TechnicalView.tsx    # Persona A: structured dashboard
│   │   │   ├── PlainLanguageView.tsx # Persona B: "X thing broke" search
│   │   │   ├── ChaosLab.tsx         # Inject/edit dummy data
│   │   │   └── ContextCard.tsx
│   │   ├── data/
│   │   │   └── dummy-data.json    # Shared dummy data (synced with mcp-server)
│   │   └── lib/
│   │       └── trace-client.ts    # Calls Trace logic (embedded or API)
│   ├── tests/
│   │   ├── App.test.tsx
│   │   └── e2e/
│   │       └── simulation.spec.ts # Playwright: both persona flows
│   └── README.md
├── dummy-data/                  # Version-controlled seed data (SQLite + JSON)
│   ├── seed.sql
│   ├── services.json
│   ├── deploys.json
│   ├── prs.json
│   ├── jira_tickets.json
│   ├── slack_threads.json
│   ├── pagerduty_incidents.json
│   └── error_traces.json
├── docs/
│   ├── architecture.md
│   ├── api-reference.md         # MCP tool schemas
│   └── simulation-guide.md      # How to run the web sim
└── .pre-commit-config.yaml
```

---

## 9. Coding Practices & Rigorous Tests

### 9.1. Python (MCP Server) — following gravitas-python

**pyproject.toml** will include:
```toml
[tool.mypy]
strict = true

[tool.ruff]
line-length = 100
select = ["E", "F", "I", "N", "Q", "S", "UP"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

**Verification chain (must pass before any PR):**
```
mypy . --strict
ruff check .
ruff format --check .
pytest -v --tb=short --cov=trace_mcp --cov-report=term-missing
```

**Anti-patterns banned:** bare `except:`, shadowing builtins (`list`, `id`, `type`), missing type annotations, dicts for structured data (use Pydantic/dataclasses).

### 9.2. Test Strategy (TDD)

**Layer 1 — Unit tests (pytest):** Every MCP tool tested in isolation with an in-memory SQLite fixture. Examples:
- `get_incident_context` returns correlated context for a known service.
- `get_incident_context` returns empty/appropriate result for unknown service.
- `recent_deploys` returns deploys sorted by timestamp desc.
- `linked_jira_tickets` returns tickets linked to the service.
- `recent_errors` returns error traces within time window.
- Pydantic models reject invalid input (e.g., empty service name).

**Layer 2 — Contract tests:** MCP Inspector validates tool input/output schemas conform to MCP spec.

**Layer 3 — Integration tests:** Full server spins up, client calls tool, verifies end-to-end JSON shape.

**Layer 4 — Web sim unit tests (Vitest):** Component rendering, plain-language view formatting, chaos-lab data mutation.

**Layer 5 — E2E tests (Playwright):**
- Technical user flow: select service → click context → verify all 6 panels render.
- Natural-language flow: type "payments thing broke" → verify plain-language briefing appears with severity and likely cause.
- Dummy data edit → re-run → verify updated context reflects the edit.

### 9.3. Pre-commit & CI

- `pre-commit` runs ruff + mypy + pytest on every commit.
- GitHub Actions runs the full chain on push and PR.
- Release only on git tag; publishes to PyPI and creates GitHub Release.

---

## 10. How I Will Proceed (Phases)

| Phase | Work | Gate |
|-------|------|------|
| **Phase 0 — Now** | Write and approve `plan.md` | You approve this document |
| **Phase 1** | Scaffold `mcp-server/`: FastMCP server, tool schemas, Pydantic models, SQLite data layer, dummy-data seed script | Tests pass; MCP Inspector validates |
| **Phase 2** | Implement all MCP tools (`get_incident_context` + 6 supporting tools) with TDD | 100% tool coverage; mypy strict clean |
| **Phase 3** | Scaffold `web-sim/`: React + Vite, two persona views, shared dummy data | Vitest + Playwright E2E pass |
| **Phase 4** | Connect web sim to MCP logic; build Chaos Lab; polish UI | Both persona flows demo-able |
| **Phase 5** | Docs (README, architecture, API reference, simulation guide) + CI/CD + GitHub release v1.0.0 | Published to PyPI/npm + GitHub Repo |

---

## 11. Immediate Next Step

**This plan.md is the approval gate.** Per the hard-gate principle, I will not write implementation code until you review and approve it. Once approved, I will:

1. Create `mcp-server/pyproject.toml` and the FastMCP server scaffold.
2. Write the dummy-data seed script and SQLite schema.
3. Write tests first (TDD), then implement tools.
4. Stand up the web simulation.

**Please confirm:** Do you approve this plan with the name **Trace**, or do you want changes to the name, techstack, scope, or folder structure before I start writing code?