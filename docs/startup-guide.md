# Startup Guide

How to bring up the Eona Vocabulary Services stack locally, verify it is
healthy, load data, run the tests, and tear it down again.

The whole stack runs through Docker Compose. You do not need Python, Node, or
any RDF tooling installed on the host — everything runs in containers.

---

## Prerequisites

- **Docker Engine** with the **Compose v2** plugin (`docker compose`, not the
  legacy `docker-compose`). Check with:
  ```bash
  docker --version
  docker compose version
  ```
- **Internet access on first run.** The mobilityDCAT-AP loader fetches the
  ontology and SHACL shapes from GitHub; the Oxigraph, Prez, and Prez UI base
  images are pulled from public registries.
- Free local ports: **7878** (Oxigraph), **8000** (Prez API), **3000**
  (Prez UI).

---

## Architecture at a glance

| Service                        | Role                                              | Port  | Lifecycle              |
| ------------------------------ | ------------------------------------------------- | ----- | ---------------------- |
| `oxigraph`                     | RDF triplestore + SPARQL endpoint (RocksDB)       | 7878  | long-running           |
| `loader-mobility-dcat-ap`      | Loads mobilityDCAT-AP ontology + SHACL shapes     | —     | one-shot, exits 0      |
| `loader-datex-ii`              | Loads DATEX II EV-charging SKOS subset             | —     | one-shot, exits 0      |
| `loader-netex`                 | Loads NeTEx/Transmodel EV-charging SKOS subset    | —     | one-shot, exits 0      |
| `loader-crosswalk-netex-datex` | Loads the NeTEx ↔ DATEX II alignment graph         | —     | one-shot, exits 0      |
| `prez`                         | Read-only Linked Data API + HTML (SPARQL-driven)  | 8000  | long-running           |
| `prez-ui`                      | Nuxt SPA front-end for Prez                        | 3000  | long-running           |
| `tests`                        | pytest integration suite (`test` profile only)    | —     | one-shot, on demand    |

**Boot order matters.** The four loaders are chained
(`service_completed_successfully`) and run sequentially:

```
oxigraph  →  mobility-dcat-ap  →  datex-ii  →  netex  →  crosswalk  →  prez  →  prez-ui
```

Each loader PUTs its data into its own named graph, then rebuilds the default
graph as the union of all named graphs (order-independent and idempotent).
Prez only starts after the final loader exits 0, because it runs link
generation against the populated default graph at boot — starting it against
an empty store leaves the catalogs blank.

---

## Quick start

From the repository root:

```bash
# First run (builds the loader + UI images, then starts everything)
docker compose up -d --build
```

The loaders run in sequence; the first one pulls remote vocabularies, so the
initial boot takes a bit longer than later ones. Watch progress with:

```bash
docker compose ps
docker compose logs -f loader-mobility-dcat-ap loader-datex-ii loader-netex loader-crosswalk-netex-datex
```

When all four loaders show `Exited (0)` and `prez` / `prez-ui` are `Up`, the
stack is ready.

On subsequent runs you can drop `--build` unless you changed a loader, the
UI, or its build args:

```bash
docker compose up -d
```

---

## Verify it works

**Oxigraph (SPARQL endpoint):**

```bash
curl http://localhost:7878/query \
  --data-urlencode 'query=SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }'
```

A non-zero count means the loaders populated the store.

**Prez API** — open <http://localhost:8000/> in a browser (HTML), or request
RDF directly via content negotiation:

```bash
curl -H 'Accept: text/turtle' http://localhost:8000/catalogs
```

**Prez UI** — open <http://localhost:3000/> for the browsable explorer.

> The Prez API endpoint is baked into the UI at **build time**
> (`NUXT_PUBLIC_PREZ_API_ENDPOINT=http://localhost:8000`). If you expose Prez
> on a different host or port, rebuild the UI with the matching build arg.

---

## Running the integration tests

The test suite lives behind the `test` Compose profile, so a normal
`docker compose up` does not run it. Run it explicitly:

```bash
docker compose --profile test up --build \
  --abort-on-container-exit --exit-code-from tests tests
```

This builds the test image, runs pytest against the live Prez API (and the
Oxigraph endpoint directly for the crosswalk round-trip), and exits with the
suite's status code. The stack must already be up, or Compose will start the
dependencies it needs.

---

## Common operations

```bash
# Tail logs for everything
docker compose logs -f

# Restart just Prez (e.g. after reloading data manually)
docker compose restart prez

# Re-run the loaders against a running Oxigraph (idempotent)
docker compose up -d --build \
  loader-mobility-dcat-ap loader-datex-ii loader-netex loader-crosswalk-netex-datex

# Stop the stack but keep the data volume
docker compose down

# Stop and WIPE the triplestore (deletes the oxigraph-data volume)
docker compose down -v
```

---

## Troubleshooting

- **Prez catalogs / collections are empty.** Prez booted before the loaders
  finished, or a loader failed. Confirm all four loaders exited 0
  (`docker compose ps`), then `docker compose restart prez`.
- **A loader exits non-zero on first run.** Usually no internet access or
  GitHub raw was unreachable. Re-run the loaders once connectivity is back —
  PUTs are idempotent, so re-running is safe.
- **Oxigraph shows no healthcheck status.** Expected. The Oxigraph image is
  distroless (no shell), so the container healthcheck is disabled; liveness is
  checked externally with the `curl` command above.
- **Port already in use.** Something else owns 7878, 8000, or 3000. Stop the
  other process or remap the host port in `docker-compose.yml`.

---

## Next steps

- Architecture decisions: [`docs/adr/`](./adr) — start with
  [ADR-004 (Oxigraph)](./adr/004-l1-l3-component-reselection.md) and
  [ADR-005 (vocabulary browser)](./adr/005-vocabulary-browser-selection.md).
- How vocabularies are loaded: the `load.py` and `*.ttl` files under
  [`pipelines/`](../pipelines).
- Contributing changes: [`CONTRIBUTING.md`](../CONTRIBUTING.md).
