# Trace — Build Checklist

Tracked per phase and subphase. Each item is marked only after its command/output
was observed in this session.

## Phase 0 — Plan approval
- [x] 0.1 Recon: official MCP servers, top GitHub MCP repos, awesome list
- [x] 0.2 Name chosen: **Trace**
- [x] 0.3 `plan.md` written and approved

## Phase 1 — MCP server scaffold  ✅ COMPLETE
- [x] 1.1 Project structure + `git init`
- [x] 1.2 `pyproject.toml` (deps + mypy/ruff/pytest config)
- [x] 1.3 Install dependencies with `uv` (fastmcp 2.14.7, pydantic 2.14.4)
- [x] 1.4 Pydantic models (TDD RED→GREEN, 18 tests)
- [x] 1.5 SQLite data layer (TDD RED→GREEN, 20 tests)
- [x] 1.6 Dummy-data seed script + `dummy-data/trace.db` (TDD, 4 tests)
- [x] 1.7 MCP tools (TDD RED→GREEN, 13 tests)
- [x] 1.8 FastMCP server entrypoint + `__main__` (TDD, 6 tests)
- [x] 1.9 `.pre-commit-config.yaml` (in `mcp-server/`)
- [x] 1.10 Verification: mypy strict clean, ruff clean, pytest 61 passed
- [x] 1.11 Protocol smoke test: 8 tools listed + correlated call via FastMCP Client
- [x] 1.12 Phase 1 evidence reported

## Phase 2 — Web simulation (React + Vite)
- [ ] 2.1 Scaffold `web-sim/` (Vite + React + TS + Tailwind)
- [ ] 2.2 Shared dummy data loader
- [ ] 2.3 `TechnicalView` (Persona A: structured dashboard)
- [ ] 2.4 `PlainLanguageView` (Persona B: "X broke, explain/fix")
- [ ] 2.5 `ChaosLab` (edit/inject dummy data, re-run)
- [ ] 2.6 Vitest unit tests
- [ ] 2.7 Playwright E2E for both persona flows

## Phase 3 — Connect sim to MCP logic
- [ ] 3.1 Wire `trace-client` to tool logic
- [ ] 3.2 Polish UI + demo scenarios
- [ ] 3.3 E2E green for both personas

## Phase 4 — Docs & release
- [ ] 4.1 README, architecture, API reference, simulation guide
- [ ] 4.2 GitHub Actions CI + release workflow
- [ ] 4.3 `LICENSE` (MIT), `CONTRIBUTING.md`
- [ ] 4.4 Tag v1.0.0 + publish to PyPI/npm

## Guardrails (all phases)
- [x] Read-only tools only (Phase 1: all 8 tools are reads)
- [x] Dummy data only (Phase 1: seeded local SQLite, no network/credentials)
- [x] Type annotations everywhere (`mypy --strict` clean)
- [x] No bare `except`, no builtin shadowing
- [x] Every new function has a test that failed first (RED→GREEN observed per module)

## Rulings (Phase 1)
- **R1 — Import package renamed `trace` → `trace_mcp`.** Python ships a stdlib
  `trace` module, so `import trace` resolved to the stdlib and failed outside
  pytest. Brand/CLI stay `Trace` / `trace-mcp`; only the import path changed
  (also `python -m trace_mcp`). Cost if wrong: none; the published CLI name is
  unchanged.
- **R2 — `.pre-commit-config.yaml` lives in `mcp-server/`** for Phase 1; a root
  aggregator will be added in Phase 2 when `web-sim/` exists. Cost if wrong:
  minor path change.
- **R3 — Official MCP Inspector deferred to Phase 4 CI.** Protocol was validated
  end-to-end with FastMCP's official client (`list_tools` + `call_tool`), which
  speaks the same wire protocol. Inspector will be wired into CI in Phase 4.
  Cost if wrong: Inspector might surface a schema nit that CI would catch later.