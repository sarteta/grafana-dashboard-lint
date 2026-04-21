# Changelog

## [0.1.0] — 2026-04-21

First cut. Five rules, two bundled dashboards, exit-code semantics
for CI.

### Added

- Rule registry with five rules:
  `title_present`, `unique_panel_ids`, `datasource_declared`,
  `refresh_not_too_aggressive`, `alerts_have_annotations`.
- `grafana-lint` CLI with `--disable`, `--min-refresh-s`,
  `--format`, `--warn-is-error`.
- Bundled Postgres dashboards (`postgres-overview`, `postgres-bloat`)
  — both clean against the linter in CI.
- Descends into row panels when checking IDs / datasources.

### Known gaps

- Doesn't validate query bodies (PromQL / SQL).
- No library-panel awareness.
- No SARIF output for GitHub code scanning.
- Rule set is deliberately small — PRs welcome, but bring a case.

### Compatibility

- Python 3.9+
- Grafana dashboard schema v30+ (tested against v39).
