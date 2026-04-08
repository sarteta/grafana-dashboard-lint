from grafanalint.rules import (
    Config,
    _parse_refresh,
    lint,
    rule_alerts_have_annotations,
    rule_datasource_declared,
    rule_refresh_not_too_aggressive,
    rule_title_present,
    rule_unique_panel_ids,
)


def _mk_panel(**kw):
    base = {"id": 1, "title": "p", "datasource": {"uid": "pg"}, "type": "timeseries"}
    base.update(kw)
    return base


def _mk_dashboard(**kw):
    base = {
        "title": "my dash",
        "refresh": "1m",
        "panels": [_mk_panel()],
    }
    base.update(kw)
    return base


# -- parse_refresh -------------------------------------------------


def test_parse_refresh_known_units():
    assert _parse_refresh("5s") == 5
    assert _parse_refresh("2m") == 120
    assert _parse_refresh("1h") == 3600
    assert _parse_refresh("1d") == 86400


def test_parse_refresh_bad_input():
    assert _parse_refresh(None) is None
    assert _parse_refresh("") is None
    assert _parse_refresh("5x") is None
    assert _parse_refresh("m") is None


# -- title ---------------------------------------------------------


def test_title_required():
    assert rule_title_present(_mk_dashboard(title=""), Config())[0].severity == "error"
    assert rule_title_present(_mk_dashboard(title="ok"), Config()) == []


def test_title_missing_key():
    d = _mk_dashboard()
    d.pop("title")
    findings = rule_title_present(d, Config())
    assert len(findings) == 1


# -- panel ids -----------------------------------------------------


def test_unique_ids_passes_on_distinct():
    d = _mk_dashboard(panels=[_mk_panel(id=1), _mk_panel(id=2)])
    assert rule_unique_panel_ids(d, Config()) == []


def test_unique_ids_flags_duplicate():
    d = _mk_dashboard(panels=[_mk_panel(id=1), _mk_panel(id=1)])
    findings = rule_unique_panel_ids(d, Config())
    assert len(findings) == 1
    assert "duplicate panel id 1" in findings[0].message


def test_unique_ids_flags_missing_id():
    panel = _mk_panel()
    panel.pop("id")
    d = _mk_dashboard(panels=[panel])
    [f] = rule_unique_panel_ids(d, Config())
    assert "no id" in f.message


def test_unique_ids_descends_into_rows():
    row = {"id": 100, "type": "row", "panels": [_mk_panel(id=1), _mk_panel(id=1)]}
    d = _mk_dashboard(panels=[row])
    findings = rule_unique_panel_ids(d, Config())
    assert any("duplicate panel id 1" in f.message for f in findings)


# -- datasource ----------------------------------------------------


def test_datasource_required_by_default():
    p = _mk_panel()
    p.pop("datasource")
    d = _mk_dashboard(panels=[p])
    [f] = rule_datasource_declared(d, Config())
    assert "no datasource" in f.message


def test_datasource_can_be_disabled():
    p = _mk_panel()
    p.pop("datasource")
    d = _mk_dashboard(panels=[p])
    assert rule_datasource_declared(d, Config(require_datasource=False)) == []


def test_datasource_skips_row_panels():
    d = _mk_dashboard(panels=[{"id": 10, "type": "row", "title": "r"}])
    assert rule_datasource_declared(d, Config()) == []


# -- refresh -------------------------------------------------------


def test_refresh_ok_on_default():
    assert rule_refresh_not_too_aggressive(_mk_dashboard(refresh="1m"), Config()) == []


def test_refresh_flags_too_aggressive():
    findings = rule_refresh_not_too_aggressive(_mk_dashboard(refresh="5s"), Config())
    assert len(findings) == 1
    assert findings[0].severity == "warn"


def test_refresh_unparseable_is_ignored():
    assert rule_refresh_not_too_aggressive(_mk_dashboard(refresh=""), Config()) == []


# -- alerts --------------------------------------------------------


def test_alert_without_annotations_warns():
    panel = _mk_panel(alert={"name": "high-cpu", "annotations": {}})
    d = _mk_dashboard(panels=[panel])
    [f] = rule_alerts_have_annotations(d, Config())
    assert f.severity == "warn"
    assert "summary" in f.message and "description" in f.message


def test_alert_with_full_annotations_is_clean():
    panel = _mk_panel(alert={
        "name": "high-cpu",
        "annotations": {"summary": "cpu high", "description": "see runbook"},
    })
    assert rule_alerts_have_annotations(_mk_dashboard(panels=[panel]), Config()) == []


def test_no_alert_is_clean():
    assert rule_alerts_have_annotations(_mk_dashboard(), Config()) == []


# -- lint() orchestration ------------------------------------------


def test_lint_runs_all_rules_by_default():
    p = _mk_panel()
    p.pop("datasource")
    d = _mk_dashboard(title="", panels=[p], refresh="5s")
    findings = lint(d)
    rules = {f.rule for f in findings}
    assert "title_present" in rules
    assert "datasource_declared" in rules
    assert "refresh_not_too_aggressive" in rules


def test_lint_respects_enabled_set():
    d = _mk_dashboard(title="")
    findings = lint(d, enabled={"title_present"})
    assert all(f.rule == "title_present" for f in findings)
