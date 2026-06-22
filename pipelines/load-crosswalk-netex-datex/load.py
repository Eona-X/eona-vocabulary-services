"""
One-shot loader: write the hub-curated NeTEx <-> DATEX II EV-charging crosswalk
(alignment graph) into Oxigraph named graphs, then rebuild the default graph as
the union of ALL named graphs in the store.

Why mirror to default: Prez 4.x queries the SPARQL default graph for its OGC
Records endpoints. Data sitting only in named graphs is invisible to Prez.

Chaining: this loader runs LAST, AFTER load-netex (which runs after
load-datex-ii, which runs after load-mobility-dcat-ap). The crosswalk only
references the DATEX II / NeTEx concept IRIs (the concepts themselves live in the
datex/netex graphs loaded by the earlier siblings); it never redefines them.
rebuild_default_graph unions EVERY named graph in the store (not just this
loader's assets), so the default graph ends up as the cumulative union of
everything any sibling loader has written — order-independent and idempotent.

Idempotency: each asset is written with HTTP PUT on the Graph Store Protocol
(atomic replace of the target graph). The default-graph rebuild drops the
default graph and re-inserts the union — also idempotent. Re-running the
container reloads identical content without producing duplicate triples.

Source: this alignment graph is hub-curated for the EMDS demo (demo point C),
not mirrored from an upstream distribution, so the assets ship bundled
(local=True). A remote-fetch code path is kept available via the SOURCE_BASE env
var for future-proofing.
"""

from __future__ import annotations

import logging
import os
import sys
import time
from dataclasses import dataclass
from urllib.parse import quote

import requests

LOG = logging.getLogger("loader")

OXIGRAPH_BASE = os.environ.get("OXIGRAPH_BASE", "http://oxigraph:7878")
# The crosswalk is hub-curated; SOURCE_BASE is unset by default and the assets
# ship bundled (local=True). Set SOURCE_BASE + flip an asset's local flag to
# fetch the alignment graph from a remote mirror instead.
SOURCE_BASE = os.environ.get("SOURCE_BASE", "")
READY_TIMEOUT_S = int(os.environ.get("READY_TIMEOUT_S", "120"))
HTTP_TIMEOUT_S = int(os.environ.get("HTTP_TIMEOUT_S", "60"))


@dataclass(frozen=True)
class Asset:
    # source resolution:
    #   local=True     -> source_path is a filesystem path (vs the script dir)
    #   absolute=True  -> source_path is a full URL fetched as-is
    #   otherwise      -> source_path is relative to SOURCE_BASE
    source_path: str
    graph_iri: str
    content_type: str
    local: bool = False
    absolute: bool = False


ASSETS: tuple[Asset, ...] = (
    # The alignment graph: SKOS match triples (both directions) between the
    # DATEX II and NeTEx EV-charging concepts, per-mapping provenance via RDF
    # reification, plus a graph-level alignment resource node. Lives in its own
    # named graph so it is NOT merged into the datex/netex source graphs.
    Asset(
        source_path="crosswalk.ttl",
        graph_iri="https://vocab.eona-x.eu/alignments/netex-datex-ii",
        content_type="text/turtle",
        local=True,
    ),
    # Catalog fragment: merges one dcterms:hasPart edge (the alignment resource)
    # + its title/label + the align: vann binding into the shared eona:catalog
    # via the default-graph union. Does NOT redefine the catalog (mobility's
    # catalog.ttl owns that).
    Asset(
        source_path="catalog-fragment.ttl",
        graph_iri="https://vocab.eona-x.eu/catalog/crosswalk-netex-datex",
        content_type="text/turtle",
        local=True,
    ),
)


def wait_for_oxigraph(base: str, timeout_s: int) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            r = requests.get(f"{base}/", timeout=5)
            if r.status_code < 500:
                LOG.info("oxigraph reachable at %s (status=%d)", base, r.status_code)
                return
        except requests.RequestException as e:
            last_err = e
        time.sleep(2)
    raise RuntimeError(f"oxigraph not ready after {timeout_s}s: {last_err}")


def fetch(url: str, accept: str = "text/turtle") -> bytes:
    LOG.info("fetch %s", url)
    r = requests.get(url, headers={"Accept": accept}, timeout=HTTP_TIMEOUT_S)
    r.raise_for_status()
    return r.content


def read_local(path: str) -> bytes:
    full = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    LOG.info("read %s", full)
    with open(full, "rb") as fh:
        return fh.read()


def put_graph(base: str, graph_iri: str, content_type: str, body: bytes) -> None:
    url = f"{base}/store?graph={quote(graph_iri, safe='')}"
    LOG.info("PUT %d bytes -> %s", len(body), url)
    r = requests.put(
        url,
        data=body,
        headers={"Content-Type": content_type},
        timeout=HTTP_TIMEOUT_S,
    )
    if r.status_code not in (200, 201, 204):
        raise RuntimeError(
            f"PUT {url} failed: {r.status_code} {r.text[:500]}"
        )
    LOG.info("graph %s loaded (status=%d)", graph_iri, r.status_code)


def graph_size(base: str, graph_iri: str) -> int:
    q = f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{graph_iri}> {{ ?s ?p ?o }} }}"
    r = requests.get(
        f"{base}/query",
        params={"query": q},
        headers={"Accept": "application/sparql-results+json"},
        timeout=HTTP_TIMEOUT_S,
    )
    r.raise_for_status()
    return int(r.json()["results"]["bindings"][0]["n"]["value"])


def default_graph_size(base: str) -> int:
    q = "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"
    r = requests.get(
        f"{base}/query",
        params={"query": q},
        headers={"Accept": "application/sparql-results+json"},
        timeout=HTTP_TIMEOUT_S,
    )
    r.raise_for_status()
    return int(r.json()["results"]["bindings"][0]["n"]["value"])


def sparql_update(base: str, update: str) -> None:
    r = requests.post(
        f"{base}/update",
        data={"update": update},
        timeout=HTTP_TIMEOUT_S,
    )
    if r.status_code not in (200, 204):
        raise RuntimeError(
            f"SPARQL UPDATE failed: {r.status_code} {r.text[:500]}"
        )


def all_named_graphs(base: str) -> tuple[str, ...]:
    """Every non-empty named graph currently in the store."""
    q = "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }"
    r = requests.get(
        f"{base}/query",
        params={"query": q},
        headers={"Accept": "application/sparql-results+json"},
        timeout=HTTP_TIMEOUT_S,
    )
    r.raise_for_status()
    return tuple(b["g"]["value"] for b in r.json()["results"]["bindings"])


def rebuild_default_graph(base: str) -> None:
    """
    Drop the default graph, then copy EVERY named graph in the store into it.

    Unioning all named graphs (rather than only this loader's assets) makes the
    rebuild order-independent and idempotent, so several one-shot loaders — this
    one plus the mobilityDCAT-AP / DATEX II / NeTEx siblings — can run in
    sequence and each leaves the default graph as the union of everything loaded
    so far. Prez only ever reads the default graph, so it must see the cumulative
    union.
    """
    iris = all_named_graphs(base)
    LOG.info("rebuilding default graph as union of %d named graphs", len(iris))
    sparql_update(base, "DROP SILENT DEFAULT")
    for iri in iris:
        sparql_update(base, f"INSERT {{ ?s ?p ?o }} WHERE {{ GRAPH <{iri}> {{ ?s ?p ?o }} }}")


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    LOG.info("loader start: source=%r target=%s", SOURCE_BASE or "(bundled)", OXIGRAPH_BASE)
    wait_for_oxigraph(OXIGRAPH_BASE, READY_TIMEOUT_S)

    for asset in ASSETS:
        if asset.local:
            body = read_local(asset.source_path)
        elif asset.absolute:
            body = fetch(asset.source_path, accept=asset.content_type)
        else:
            if not SOURCE_BASE:
                raise RuntimeError(
                    f"asset {asset.source_path} is remote but SOURCE_BASE is unset"
                )
            body = fetch(f"{SOURCE_BASE}/{asset.source_path}")
        put_graph(OXIGRAPH_BASE, asset.graph_iri, asset.content_type, body)
        count = graph_size(OXIGRAPH_BASE, asset.graph_iri)
        LOG.info("graph %s now holds %d triples", asset.graph_iri, count)

    rebuild_default_graph(OXIGRAPH_BASE)
    LOG.info("default graph now holds %d triples", default_graph_size(OXIGRAPH_BASE))

    LOG.info("loader done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
