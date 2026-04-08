"""Lint rules.

Each rule is a plain function: ``(dashboard_dict, config) -> list[Finding]``.
The registry is a module-level dict keyed by rule id so the CLI can
enable / disable rules by name.

The set of rules is intentionally small — the ones that have bitten
me in a dashboard review. Not a generic JSON-schema validator;
Grafana already ships that.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

Dashboard = dict[str, Any]


@dataclass
class Finding:
    rule: str
    severity: str  # "error" | "warn"
    path: str
    message: str


@dataclass
class Config:
    min_refresh_s: int = 30       # refresh faster than this → warn
    require_datasource: bool = True
    require_alert_annotations: bool = True


# -- helpers --------------------------------------------------------


def _panels(dashboard: Dashboard):
    """Yield (path, panel) for every panel, flattening row-children."""
    for i, p in enumerate(dashboard.get("panels") or []):
        yield f"panels[{i}]", p
        # Grafana rows nest panels under the row.
        if p.get("type") == "row":
            for j, child in enumerate(p.get("panels") or []):
                yield f"panels[{i}].panels[{j}]", child


def _parse_refresh(raw: str | None) -> int | None:
    """Grafana encodes refresh as "30s", "5m", "1h", etc."""
    if not raw or not isinstance(raw, str):
        return None
    raw = raw.strip()
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    if raw[-1] in units and raw[:-1].isdigit():
        return int(raw[:-1]) * units[raw[-1]]
    return None


# -- rules ----------------------------------------------------------


def rule_unique_panel_ids(d: Dashboard, cfg: Config) -> list[Finding]:
    """Panel IDs collide → provisioning / permalinks break silently."""
    seen: dict[int, str] = {}
    out: list[Finding] = []
    for path, p in _panels(d):
        pid = p.get("id")
        if pid is None:
            out.append(Finding(
                rule="unique_panel_ids",
                severity="error",
                path=path,
                message="panel has no id",
            ))
            continue
        if pid in seen:
            out.append(Finding(
                rule="unique_panel_ids",
                severity="error",
                path=path,
                message=f"duplicate panel id {pid} (also at {seen[pid]})",
            ))
        else:
            seen[pid] = path
    return out


def rule_datasource_declared(d: Dashboard, cfg: Config) -> list[Finding]:
    """Every panel must declare a datasource, otherwise Grafana uses
    the 'default' data source of whatever org the dashboard is
    imported into — which is usually not what you want."""
    if not cfg.require_datasource:
        return []
    out: list[Finding] = []
    for path, p in _panels(d):
        if p.get("type") == "row":
            continue
        if not p.get("datasource"):
            out.append(Finding(
                rule="datasource_declared",
                severity="error",
                path=path,
                message=f"panel '{p.get('title', '<untitled>')}' has no datasource",
            ))
    return out


def rule_refresh_not_too_aggressive(d: Dashboard, cfg: Config) -> list[Finding]:
    """Dashboards set to refresh=5s murder the datasource when left
    open on a wall TV over the weekend. Warn below 30s."""
    raw = d.get("refresh")
    secs = _parse_refresh(raw)
    if secs is None or secs >= cfg.min_refresh_s:
        return []
    return [Finding(
        rule="refresh_not_too_aggressive",
        severity="warn",
        path="refresh",
        message=(
            f"refresh='{raw}' ({secs}s) is under min_refresh_s"
            f"={cfg.min_refresh_s}; consider relaxing"
        ),
    )]


def rule_alerts_have_annotations(d: Dashboard, cfg: Config) -> list[Finding]:
    """Alerts without ``summary`` / ``description`` annotations are
    useless in PagerDuty — the paged engineer gets a panel title
    and nothing else."""
    if not cfg.require_alert_annotations:
        return []
    out: list[Finding] = []
    for path, p in _panels(d):
        alert = p.get("alert")
        if not alert:
            continue
        annotations = alert.get("annotations") or {}
        missing = [k for k in ("summary", "description") if not annotations.get(k)]
        if missing:
            out.append(Finding(
                rule="alerts_have_annotations",
                severity="warn",
                path=f"{path}.alert",
                message=f"alert missing annotations: {', '.join(missing)}",
            ))
    return out


def rule_title_present(d: Dashboard, cfg: Config) -> list[Finding]:
    title = d.get("title")
    if not title or not isinstance(title, str) or not title.strip():
        return [Finding(
            rule="title_present",
            severity="error",
            path="title",
            message="dashboard has no title",
        )]
    return []


# -- registry -------------------------------------------------------


Rule = Callable[[Dashboard, Config], list[Finding]]

ALL_RULES: dict[str, Rule] = {
    "title_present": rule_title_present,
    "unique_panel_ids": rule_unique_panel_ids,
    "datasource_declared": rule_datasource_declared,
    "refresh_not_too_aggressive": rule_refresh_not_too_aggressive,
    "alerts_have_annotations": rule_alerts_have_annotations,
}


def lint(dashboard: Dashboard, *, config: Config | None = None,
         enabled: set[str] | None = None) -> list[Finding]:
    cfg = config or Config()
    active = enabled if enabled is not None else set(ALL_RULES)
    findings: list[Finding] = []
    for name, fn in ALL_RULES.items():
        if name in active:
            findings.extend(fn(dashboard, cfg))
    return findings
