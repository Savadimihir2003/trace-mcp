# Trace MCP Server

Read-only Model Context Protocol (MCP) server that assembles engineering incident
context from locally simulated data (GitHub, Jira, Slack, PagerDuty, error traces).

> v1 is **read-only** and runs entirely on **dummy data**. No real credentials or
> production network access are used. Real SaaS adapters are planned for Phase 2.

## Install (development)

```bash
cd mcp-server
uv sync --extra dev
```

## Run

```bash
uv run python -m trace_mcp
```

## Tools

| Tool | Purpose |
|------|---------|
| `get_incident_context(service)` | One correlated incident picture for a service |
| `recent_deploys(service)` | Recent deployments, newest first |
| `open_prs(repo)` | Open pull requests for a repository |
| `linked_jira_tickets(service)` | Jira tickets linked to a service |
| `slack_incident_thread(incident_id)` | Slack incident thread |
| `pagerduty_incident(incident_id)` | PagerDuty incident details |
| `recent_errors(service)` | Recent error traces |
| `service_health(service)` | Aggregated health summary |

## Test

```bash
uv run pytest -v
uv run mypy src/trace_mcp --strict
uv run ruff check .
```
