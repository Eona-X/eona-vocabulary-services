"""
One-shot loader: write the W3C ODRL 2.2 vocabulary (OWL ontology) into an
Oxigraph named graph, then rebuild the default graph as the union of ALL named
graphs in the store.

Why mirror to default: Prez 4.x queries the SPARQL default graph for its OGC
Records endpoints. Data sitting only in named graphs is invisible to Prez.

Chaining: this loader runs AFTER load-crosswalk-netex-datex (the tail of the
mobility -> DATEX II -> NeTEx -> crosswalk chain). ODRL is independent of the
EV-charging vocabularies; rebuild_default_graph unions EVERY named graph in the
store (not just this loader's assets), so the default graph ends up as the
cumulative union of everything any sibling loader has written — order-independent
and idempotent.

Idempotency: each asset is written with HTTP PUT on the Graph Store Protocol
(atomic replace of the target graph). The default-graph rebuild drops the
default graph and re-inserts the union — also idempotent. Re-running the
container reloads identical content without producing duplicate triples.

Source: ODRL 2.2 is a stable W3C Recommendation published natively as RDF; the
canonical Turtle is https://www.w3.org/ns/odrl/2/ODRL22.ttl. It is bundled here
(local=True) and version-pinned for reproducible, offline builds. A remote-fetch
path stays available by flipping the asset to absolute=True with that URL.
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
# ODRL ships bundled and version-pinned (local=True); SOURCE_BASE is unset by
# default. Flip the asset to absolute=True with the canonical W3C URL
# (https://www.w3.org/ns/odrl/2/ODRL22.ttl) to mirror the live copy instead.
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
    # The W3C ODRL 2.2 vocabulary: an OWL ontology (classes, properties, plus the
    # SKOS concepts/collections that structure the published spec). The ontology
    # IRI <http://www.w3.org/ns/odrl/2/> lives inside this graph; its skos:Concepts
    # are linked to the eona:odrl ConceptScheme (see link_concepts_to_scheme) so
    # Prez lists them as items.
    Asset(
        source_path="odrl.ttl",
        graph_iri="http://www.w3.org/ns/odrl/2",
        content_type="text/turtle",
        local=True,
    ),
    # Catalog fragment: merges one dcterms:hasPart edge (the eona:odrl scheme) +
    # its title/label/description + the odrl: vann binding into the shared
    # eona:catalog via the default-graph union. Does NOT redefine the catalog
    # (mobility's catalog.ttl owns that).
    Asset(
        source_path="catalog-fragment.ttl",
        graph_iri="https://vocab.eona-x.eu/catalog/odrl",
        content_type="text/turtle",
        local=True,
    ),
)

# The ODRL named graph (matches the ontology asset above) and the clean-curie
# ConceptSchemes (declared in catalog-fragment.ttl) the ODRL terms are linked to:
# the full vocabulary plus the entities (owl:Class) and attributes (rdf:Property)
# sub-schemes.
ODRL_GRAPH = "http://www.w3.org/ns/odrl/2"
ODRL_SCHEME = "https://vocab.eona-x.eu/odrl"
ODRL_ENTITIES_SCHEME = "https://vocab.eona-x.eu/odrl-entities"
ODRL_ATTRIBUTES_SCHEME = "https://vocab.eona-x.eu/odrl-attributes"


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


def add_skos_pref_labels(base: str, graph_iri: str) -> None:
    """Mirror rdfs:label to skos:prefLabel for every ODRL concept.

    ODRL labels its terms with rdfs:label, but Prez's concept-hierarchy query
    selects (and orders) top concepts by skos:prefLabel — without it the hierarchy
    / member tree renders empty even though the flat items list is populated. Copy
    each concept's rdfs:label to skos:prefLabel (language tags preserved). Scoped to
    the ODRL graph; idempotent (the asset PUT replaces the graph each run).
    """
    skos_pref_label = "http://www.w3.org/2004/02/skos/core#prefLabel"
    skos_concept = "http://www.w3.org/2004/02/skos/core#Concept"
    rdfs_label = "http://www.w3.org/2000/01/rdf-schema#label"
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph_iri}> {{ ?c <{skos_pref_label}> ?l }} }} "
        f"WHERE {{ GRAPH <{graph_iri}> {{ ?c a <{skos_concept}> ; <{rdfs_label}> ?l }} }}",
    )
    LOG.info("mirrored rdfs:label -> skos:prefLabel for ODRL concepts")


def link_concepts_to_scheme(base: str, graph_iri: str, scheme_iri: str) -> int:
    """Add skos:inScheme <scheme> to every skos:Concept in the ODRL graph.

    ODRL ships as an OWL ontology whose terms are typed skos:Concept but carry no
    skos:inScheme, so Prez's OGC-Records items listing would be empty. Linking the
    concepts to the clean-curie eona:odrl ConceptScheme makes the vocabulary
    browsable. The insert is scoped to the ODRL graph; the default-graph rebuild
    then unions it. Idempotent: the asset PUT replaces the graph first, so re-runs
    re-insert the same triples without duplication.
    """
    skos_in_scheme = "http://www.w3.org/2004/02/skos/core#inScheme"
    skos_concept = "http://www.w3.org/2004/02/skos/core#Concept"
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph_iri}> {{ ?c <{skos_in_scheme}> <{scheme_iri}> }} }} "
        f"WHERE {{ GRAPH <{graph_iri}> {{ ?c a <{skos_concept}> }} }}",
    )
    n = graph_size(base, graph_iri)
    LOG.info("linked ODRL concepts to scheme %s (graph now %d triples)", scheme_iri, n)
    return n


def classify_entities_and_attributes(
    base: str, graph_iri: str, entities_scheme: str, attributes_scheme: str
) -> None:
    """Split ODRL terms into browsable entity / attribute sub-schemes.

    ODRL classes (owl:Class) become Entities and properties (rdf:Property) become
    Attributes — each linked into its sub-scheme via skos:inScheme and tagged
    dcterms:type so Prez lists and labels them. The split is derived purely from
    ODRL's own rdf:type; no semantics are invented. Scoped to the ODRL graph and
    idempotent (the asset PUT replaces the graph before each run).
    """
    owl_class = "http://www.w3.org/2002/07/owl#Class"
    rdf_property = "http://www.w3.org/1999/02/22-rdf-syntax-ns#Property"
    skos_concept = "http://www.w3.org/2004/02/skos/core#Concept"
    skos_in_scheme = "http://www.w3.org/2004/02/skos/core#inScheme"
    dcterms_type = "http://purl.org/dc/terms/type"
    for rdf_type, scheme, label in (
        (owl_class, entities_scheme, "Entity"),
        (rdf_property, attributes_scheme, "Attribute"),
    ):
        sparql_update(
            base,
            f"INSERT {{ GRAPH <{graph_iri}> {{ "
            f'?c <{skos_in_scheme}> <{scheme}> ; <{dcterms_type}> "{label}" }} }} '
            f"WHERE {{ GRAPH <{graph_iri}> {{ ?c a <{rdf_type}> , <{skos_concept}> }} }}",
        )
        LOG.info("classified ODRL %ss into %s", label.lower(), scheme)


def nest_attributes_under_entities(base: str, graph_iri: str) -> None:
    """Nest attributes under their entity via skos:broader/narrower (netex style).

    An ODRL property whose rdfs:domain is a named ODRL class (an entity) is linked
    skos:broader that entity, and the entity skos:narrower the property, so Prez
    renders attributes beneath the entity they belong to. Restricting the domain
    to a class that is itself a skos:Concept naturally excludes ODRL's blank-node
    union domains, so only cleanly-attributable properties are nested. Scoped to
    the ODRL graph and idempotent (the asset PUT replaces the graph each run).
    """
    owl_class = "http://www.w3.org/2002/07/owl#Class"
    rdf_property = "http://www.w3.org/1999/02/22-rdf-syntax-ns#Property"
    skos_concept = "http://www.w3.org/2004/02/skos/core#Concept"
    skos_broader = "http://www.w3.org/2004/02/skos/core#broader"
    skos_narrower = "http://www.w3.org/2004/02/skos/core#narrower"
    rdfs_domain = "http://www.w3.org/2000/01/rdf-schema#domain"
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph_iri}> {{ "
        f"?p <{skos_broader}> ?d . ?d <{skos_narrower}> ?p }} }} "
        f"WHERE {{ GRAPH <{graph_iri}> {{ "
        f"?p a <{rdf_property}> , <{skos_concept}> ; <{rdfs_domain}> ?d . "
        f"?d a <{owl_class}> , <{skos_concept}> }} }}",
    )
    LOG.info("nested named-domain ODRL attributes under their entities")


def mark_top_concepts(base: str, graph_iri: str, scheme_iris: tuple[str, ...]) -> None:
    """Mark each scheme's roots as skos:topConceptOf / skos:hasTopConcept.

    A concept is a top concept of a scheme when it is skos:inScheme it and has no
    skos:broader that is also inScheme the same scheme. Prez needs these roots to
    render a scheme's concept hierarchy — without them the tree/member view is
    empty even though the flat /items list is populated. So entities (and any
    un-nested term) become roots of the full scheme, the 23 nested attributes hang
    under their entity, and the entity/attribute sub-schemes get their own roots.
    Both directions are asserted. Scoped to the ODRL graph; idempotent (the asset
    PUT replaces the graph each run).
    """
    skos = "http://www.w3.org/2004/02/skos/core#"
    for scheme in scheme_iris:
        sparql_update(
            base,
            f"INSERT {{ GRAPH <{graph_iri}> {{ "
            f"?c <{skos}topConceptOf> <{scheme}> . <{scheme}> <{skos}hasTopConcept> ?c }} }} "
            f"WHERE {{ GRAPH <{graph_iri}> {{ ?c <{skos}inScheme> <{scheme}> . "
            f"FILTER NOT EXISTS {{ ?c <{skos}broader> ?b . ?b <{skos}inScheme> <{scheme}> }} }} }}",
        )
        LOG.info("marked top concepts for scheme %s", scheme)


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
    one plus the mobilityDCAT-AP / DATEX II / NeTEx / crosswalk siblings — can run
    in sequence and each leaves the default graph as the union of everything
    loaded so far. Prez only ever reads the default graph, so it must see the
    cumulative union.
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

    add_skos_pref_labels(OXIGRAPH_BASE, ODRL_GRAPH)
    link_concepts_to_scheme(OXIGRAPH_BASE, ODRL_GRAPH, ODRL_SCHEME)
    classify_entities_and_attributes(
        OXIGRAPH_BASE, ODRL_GRAPH, ODRL_ENTITIES_SCHEME, ODRL_ATTRIBUTES_SCHEME
    )
    nest_attributes_under_entities(OXIGRAPH_BASE, ODRL_GRAPH)
    mark_top_concepts(
        OXIGRAPH_BASE,
        ODRL_GRAPH,
        (ODRL_SCHEME, ODRL_ENTITIES_SCHEME, ODRL_ATTRIBUTES_SCHEME),
    )

    rebuild_default_graph(OXIGRAPH_BASE)
    LOG.info("default graph now holds %d triples", default_graph_size(OXIGRAPH_BASE))

    LOG.info("loader done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
