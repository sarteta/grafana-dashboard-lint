# grafana-dashboard-lint

Linter chico para JSON de dashboards Grafana, más dos dashboards de
Postgres que uso en serio. Caza los bugs aburridos que se escapan
en review y aparecen como page a las 3 AM.

```mermaid
flowchart LR
    D[dashboard.json] --> L[grafana-lint]
    L --> R1[IDs de panel únicos]
    L --> R2[datasource declarado]
    L --> R3[refresh no muy agresivo]
    L --> R4[alertas con summary + description]
    L --> R5[dashboard con título]
    R1 --> O[findings<br/>errors + warnings]
    R2 --> O
    R3 --> O
    R4 --> O
    R5 --> O
```

English: [README.md](./README.md)

## Por qué

Grafana ya tira un JSON schema, que agarra typos. Pero no agarra
las cosas que realmente rompen dashboards en prod:

- Dos paneles con el mismo `id` → race en provisioning, permalinks
  apuntan al panel equivocado.
- `datasource` faltante en un panel → los imports usan el default
  de la org, que casi siempre es Prometheus-dev en staging y nada
  en prod.
- `refresh: 5s` en un dashboard pineado a un TV de pared → el
  exporter de Postgres ve 12 scrapes por minuto el fin de semana
  entero.
- Alertas sin `summary` / `description` → PagerDuty te manda el
  título del panel y nada más a las 3 AM.

Esto chequea esas cosas y nada más.

## Complemento

Va con
[postgres-bloat-report](https://github.com/sarteta/postgres-bloat-report).
Los dashboards Postgres en `dashboards/` visualizan las mismas
métricas que el reporte flagea.

## Quickstart

```bash
pip install -e .

# Lintar un dashboard
grafana-lint dashboards/postgres-overview.json

# Lintar todos los JSON de una carpeta (glob del shell)
grafana-lint dashboards/*.json

# Desactivar una regla que no te importa
grafana-lint --disable refresh_not_too_aggressive dashboards/*.json

# Modo CI — fallar el job en cualquier warning, no solo errores
grafana-lint --warn-is-error dashboards/*.json
```

## Reglas

| id                           | severity | qué agarra                                                                        |
|------------------------------|----------|-----------------------------------------------------------------------------------|
| `title_present`              | error    | Dashboard sin título — aparece como "Untitled" en el folder, fácil de perder.     |
| `unique_panel_ids`           | error    | IDs de panel duplicados, incluso dentro de rows.                                  |
| `datasource_declared`        | error    | Paneles sin datasource — drift silencioso al importar.                            |
| `refresh_not_too_aggressive` | warn     | `refresh` abajo de `--min-refresh-s` (default 30s).                               |
| `alerts_have_annotations`    | warn     | Bloques de alert sin annotations `summary` o `description`.                       |

## Dashboards incluidos

Dos dashboards en `dashboards/`, linteados en CI:

- `postgres-overview.json` — conexiones, TPS, cache hit ratio, lag
  de replicación. Overview PG estándar, cableado para
  [postgres_exporter](https://github.com/prometheus-community/postgres_exporter).
- `postgres-bloat.json` — top tablas con bloat + ratio de dead
  tuples, con plantilla de alert cableada a
  `pg_stat_user_tables_n_dead_tup`.

Los UIDs de datasource (`prom`, `pg-main`) son placeholders —
cambialos según tu provisioning.

## Limitaciones conocidas

- Solo lintea las reglas que me mordieron a mí. Acepto PRs con
  más, pero que vengan con un caso de por qué.
- No valida PromQL / SQL dentro de `targets[].expr` — es otro
  problema y Grafana ya tiene "test query" UI.
- Todavía no entiende `library panels`.
- Output text + JSON. Todavía no SARIF. Está en la lista.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Licencia

MIT © 2026 Santiago Arteta
