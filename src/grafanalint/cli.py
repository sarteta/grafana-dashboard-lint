"""CLI."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import click

from .rules import ALL_RULES, Config, lint


def _load(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


@click.command()
@click.argument(
    "paths",
    nargs=-1,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
)
@click.option(
    "--disable",
    "disabled",
    multiple=True,
    type=click.Choice(sorted(ALL_RULES.keys())),
    help="Disable a rule (repeatable).",
)
@click.option(
    "--min-refresh-s",
    type=int,
    default=30,
    show_default=True,
    help="Warn when the dashboard refresh is faster than this.",
)
@click.option(
    "--format",
    "out_format",
    type=click.Choice(["text", "json"]),
    default="text",
    show_default=True,
)
@click.option(
    "--warn-is-error",
    is_flag=True,
    default=False,
    help="Exit non-zero if any warning is produced (not just errors).",
)
def main(paths: tuple[Path, ...], disabled: tuple[str, ...],
         min_refresh_s: int, out_format: str, warn_is_error: bool):
    """Lint one or more Grafana dashboard JSON files."""
    cfg = Config(min_refresh_s=min_refresh_s)
    enabled = set(ALL_RULES) - set(disabled)

    total_errors = 0
    total_warns = 0
    json_payload: list[dict] = []

    for p in paths:
        try:
            dashboard = _load(p)
        except json.JSONDecodeError as e:
            click.echo(f"{p}: invalid JSON — {e}", err=True)
            total_errors += 1
            continue

        findings = lint(dashboard, config=cfg, enabled=enabled)
        errors = [f for f in findings if f.severity == "error"]
        warns = [f for f in findings if f.severity == "warn"]
        total_errors += len(errors)
        total_warns += len(warns)

        if out_format == "json":
            json_payload.append({
                "file": str(p),
                "findings": [f.__dict__ for f in findings],
            })
        else:
            click.echo(f"=== {p} ===")
            if not findings:
                click.echo("  ok")
            for f in findings:
                click.echo(f"  [{f.severity}] {f.rule} @ {f.path}: {f.message}")

    if out_format == "json":
        click.echo(json.dumps(json_payload, indent=2))

    click.echo(
        f"\n{total_errors} error(s), {total_warns} warning(s)",
        err=(out_format == "json"),
    )

    exit_code = 0
    if total_errors > 0:
        exit_code = 1
    elif warn_is_error and total_warns > 0:
        exit_code = 1
    sys.exit(exit_code)
