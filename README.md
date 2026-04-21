# grafana-dashboard-lint

Tiny linter for Grafana dashboard JSON, plus two Postgres
dashboards I actually use. Catches the boring bugs that slip past
review and show up as a 3am page.

```mermaid
flowchart LR
    D[dashboard.json] --> L[grafana-lint]
    L --> R1[unique panel IDs]
    L --> R2[datasource declared]
    L --> R3[refresh not too aggressive]
    L --> R4[alerts have summary + description]
    L --> R5[dashboard has a title]
    R1 --> O[findings<br/>errors + warnings]
    R2 --> O
    R3 --> O
    R4 --> O
    R5 --> O
```

Lectura en español: [README.es.md](./README.es.md)

## Why

Grafana ships a JSON schema, which catches typos. It does not
catch the things that actually break dashboards in production:

- Two panels with the same `id` → provisioning race, permalinks
  point to the wrong thing.
- Missing `datasource` on a panel → imports silently use the org
  default, which is usually Prometheus-dev on the staging org and
  nothing at all on prod.
- `refresh: 5s` left on a dashboard pinned to a wall TV → the
  Postgres exporter sees 12 concurrent scrapes per minute over the
  weekend.
- Alerts with no `summary` / `description` → PagerDuty sends you a
  panel title and nothing else at 3am.

This linter just checks those things. Nothing more ambitious.

## Companion

Pairs with
[postgres-bloat-report](https://github.com/sarteta/postgres-bloat-report).
The Postgres dashboards in `dashboards/` visualise the same metrics
the bloat report flags, so you can spot drift before the report
generates.

## Quickstart

```bash
pip install -e .

# Lint one dashboard
grafana-lint dashboards/postgres-overview.json

# Lint every JSON in a folder (shell glob)
grafana-lint dashboards/*.json

# Disable a rule you don't care about
grafana-lint --disable refresh_not_too_aggressive dashboards/*.json

# CI mode — fail the job on any warning, not just errors
grafana-lint --warn-is-error dashboards/*.json
```

## Rules

| id                           | severity | what it catches                                                              |
|------------------------------|----------|-------------------------------------------------------------------------------|
| `title_present`              | error    | Dashboard with no title — shows up as "Untitled" in the folder, easy to lose.|
| `unique_panel_ids`           | error    | Duplicate panel IDs, including inside rows.                                  |
| `datasource_declared`        | error    | Panels without a datasource — silent drift on import.                        |
| `refresh_not_too_aggressive` | warn     | `refresh` below `--min-refresh-s` (default 30s).                             |
| `alerts_have_annotations`    | warn     | Alert blocks missing `summary` or `description` annotations.                 |

## Bundled dashboards

Two dashboards live in `dashboards/` and are covered by the linter
in CI:

- `postgres-overview.json` — connections, TPS, cache hit ratio,
  replication lag. Standard PG overview, wired for the
  [postgres_exporter](https://github.com/prometheus-community/postgres_exporter).
- `postgres-bloat.json` — top bloated tables + dead tuples ratio,
  with an alert template wired for `pg_stat_user_tables_n_dead_tup`.

Datasource UIDs (`prom`, `pg-main`) are placeholders — change them
to match your Grafana provisioning.

## Known gaps

- Only lints the subset of rules that have bitten me. Happy to add
  more if the PR comes with a case for why.
- Doesn't validate PromQL / SQL inside `targets[].expr` — that's a
  different problem and Grafana already has "test query" UI for it.
- Doesn't yet understand `library panels` (panels defined once and
  referenced across dashboards).
- Output format is text + JSON. No SARIF yet for GitHub's code
  scanning UI. On my list.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

The dashboards in `dashboards/` are asserted clean in CI, and the
linter is exercised with fixtures that exhibit each kind of bad
input.

## License

MIT © 2026 Santiago Arteta
