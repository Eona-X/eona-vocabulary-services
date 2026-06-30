"""
One-shot loader: write the Gaia-X ICAM semantic model vocabularies into their own
Oxigraph named graphs, make each browsable for Prez, then rebuild the default
graph as the union of ALL named graphs in the store.

Scope (the Gaia-X ICAM semantic model — https://gaia-x.gitlab.io/technical-committee/
identity-credentials-and-access-management-working-group/icam/semantic_model/):
  - Gaia-X ontology .................. https://w3id.org/gaia-x/development#  (gx:)
  - W3C Decentralized Identifiers .... https://www.w3.org/ns/did#           (did:)
  - W3C Verifiable Credentials ....... https://www.w3.org/2018/credentials# (cred:)
  - W3C Security / Data Integrity .... https://w3id.org/security#           (sec:)
  - W3C Data Privacy Vocabulary ...... https://w3id.org/dpv#               (dpv:)
ODRL (the usage/access-policy half of ICAM) is already loaded by load-odrl, so it
is intentionally not repeated here.

Why mirror to default: Prez 4.x queries the SPARQL default graph for its OGC
Records endpoints. Data sitting only in named graphs is invisible to Prez.

Chaining: this loader runs AFTER load-odrl (the tail of the
mobility -> DATEX II -> NeTEx -> crosswalk -> ODRL chain). The ICAM vocabularies
are independent of those graphs; rebuild_default_graph unions EVERY named graph in
the store (not just this loader's assets), so the default graph ends up as the
cumulative union of everything any sibling loader has written — order-independent
and idempotent.

Browsability (mirrors load-odrl's transforms — these are what Prez needs to render
a non-empty scheme, see ADR-005): unlike ODRL, these vocabularies are plain
OWL/RDFS (or, for DPV, native SKOS) and do NOT ship the SKOS scaffolding Prez's
OGC-Records + concept-hierarchy queries rely on. For each vocabulary the loader
therefore, scoped strictly to the vocabulary's own namespace:
  1. types its owl:Class / rdfs:Class / rdf:Property / owl:*Property terms as
     skos:Concept (so Prez lists them as items),
  2. mirrors rdfs:label -> skos:prefLabel (Prez orders/renders top concepts by
     prefLabel; without it the hierarchy renders empty) with a local-name fallback
     for unlabelled terms, and rdfs:comment -> skos:definition for term pages,
  3. derives skos:broader/narrower from rdfs:subClassOf / rdfs:subPropertyOf /
     rdfs:domain (both ends in-namespace) so the tree nests instead of being flat,
  4. links every concept to its clean-curie eona: ConceptScheme via skos:inScheme,
  5. marks each scheme's roots skos:topConceptOf / skos:hasTopConcept (Prez needs
     these to render the concept hierarchy at all).

Idempotency: each asset is written with HTTP PUT on the Graph Store Protocol
(atomic replace of the target graph), and every SPARQL INSERT below re-derives the
same triples from the just-replaced graph, so re-running the container reloads
identical content without producing duplicates. The default-graph rebuild drops
and re-inserts the union — also idempotent.

Source: per ADR/operator choice the vocabularies are fetched live from their
canonical W3C / w3id IRIs at run time (absolute=True). Pin a vocab to a bundled
local copy by flipping it to local=True with a committed .ttl for offline builds.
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
READY_TIMEOUT_S = int(os.environ.get("READY_TIMEOUT_S", "120"))
HTTP_TIMEOUT_S = int(os.environ.get("HTTP_TIMEOUT_S", "120"))

SKOS = "http://www.w3.org/2004/02/skos/core#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
DCTERMS = "http://purl.org/dc/terms/"


@dataclass(frozen=True)
class Vocab:
    """One ICAM vocabulary: where to fetch it, where to store it, and the clean
    eona: ConceptScheme its terms are linked to for browsing.

    source resolution:
      local=True    -> source_path is a filesystem path (vs the script dir)
      absolute=True -> source_path is a full URL fetched as-is
    namespace: only terms whose IRI starts with this prefix are turned into
      browsable concepts, so imported/external terms (e.g. Gaia-X re-using odrl:,
      schema:) never leak into this vocabulary's scheme.
    """

    source_path: str
    graph_iri: str
    scheme_iri: str
    namespace: str
    content_type: str = "text/turtle"
    local: bool = False
    absolute: bool = True


VOCABS: tuple[Vocab, ...] = (
    Vocab(
        source_path="https://w3id.org/gaia-x/development#",
        graph_iri="https://w3id.org/gaia-x/development",
        scheme_iri="https://vocab.eona-x.eu/gaia-x",
        namespace="https://w3id.org/gaia-x/development#",
    ),
    Vocab(
        source_path="https://www.w3.org/ns/did",
        graph_iri="https://www.w3.org/ns/did",
        scheme_iri="https://vocab.eona-x.eu/did",
        namespace="https://www.w3.org/ns/did#",
    ),
    Vocab(
        source_path="https://www.w3.org/2018/credentials",
        graph_iri="https://www.w3.org/2018/credentials",
        scheme_iri="https://vocab.eona-x.eu/vc",
        namespace="https://www.w3.org/2018/credentials#",
    ),
    Vocab(
        source_path="https://w3id.org/security",
        graph_iri="https://w3id.org/security",
        scheme_iri="https://vocab.eona-x.eu/security",
        namespace="https://w3id.org/security#",
    ),
    Vocab(
        # DPV's w3id IRI does not content-negotiate to Turtle; the canonical
        # machine-readable file lives in the w3c/dpv repo (DPV 2.1, version-pinned).
        source_path="https://raw.githubusercontent.com/w3c/dpv/master/2.1/dpv/dpv.ttl",
        graph_iri="https://w3id.org/dpv",
        scheme_iri="https://vocab.eona-x.eu/dpv",
        namespace="https://w3id.org/dpv#",
    ),
)

# Catalog fragment: merges the eona: ConceptScheme members + their titles and the
# vann prefix bindings into the shared eona:catalog via the default-graph union.
# Does NOT redefine the catalog (mobility's catalog.ttl owns that).
CATALOG_FRAGMENT = Vocab(
    source_path="catalog-fragment.ttl",
    graph_iri="https://vocab.eona-x.eu/catalog/icam",
    scheme_iri="",
    namespace="",
    local=True,
    absolute=False,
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


def load_body(v: Vocab) -> bytes:
    if v.local:
        return read_local(v.source_path)
    if v.absolute:
        return fetch(v.source_path, accept=v.content_type)
    raise RuntimeError(f"asset {v.source_path} has no resolvable source")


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
        raise RuntimeError(f"PUT {url} failed: {r.status_code} {r.text[:500]}")
    LOG.info("graph %s loaded (status=%d)", graph_iri, r.status_code)


def graph_size(base: str, graph_iri: str) -> int:
    q = f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{graph_iri}> {{ ?s ?p ?o }} }}"
    return _count(base, q)


def default_graph_size(base: str) -> int:
    return _count(base, "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }")


def _count(base: str, query: str) -> int:
    r = requests.get(
        f"{base}/query",
        params={"query": query},
        headers={"Accept": "application/sparql-results+json"},
        timeout=HTTP_TIMEOUT_S,
    )
    r.raise_for_status()
    return int(r.json()["results"]["bindings"][0]["n"]["value"])


def sparql_update(base: str, update: str) -> None:
    r = requests.post(f"{base}/update", data={"update": update}, timeout=HTTP_TIMEOUT_S)
    if r.status_code not in (200, 204):
        raise RuntimeError(f"SPARQL UPDATE failed: {r.status_code} {r.text[:500]}")


def type_terms_as_concepts(base: str, graph: str, ns: str) -> None:
    """Type the vocabulary's own classes and properties as skos:Concept.

    OWL/RDFS vocabularies do not type their terms skos:Concept, so Prez's
    OGC-Records `items` query (which lists skos:Concepts) returns nothing. Promote
    every owl:Class / rdfs:Class / rdf:Property / owl:{Object,Datatype,Annotation}
    Property whose IRI is in this vocabulary's namespace to a skos:Concept. The
    Gaia-X ontology additionally models its classes as SHACL sh:NodeShape (e.g.
    gx:AccessControlManagementShape), so those are promoted too. The namespace
    filter keeps imported/external terms out of the scheme. Idempotent.
    """
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph}> {{ ?c a <{SKOS}Concept> }} }} WHERE {{ "
        f"GRAPH <{graph}> {{ ?c a ?t . VALUES ?t {{ "
        f"<http://www.w3.org/2002/07/owl#Class> <{RDFS}Class> "
        f"<http://www.w3.org/1999/02/22-rdf-syntax-ns#Property> "
        f"<http://www.w3.org/2002/07/owl#ObjectProperty> "
        f"<http://www.w3.org/2002/07/owl#DatatypeProperty> "
        f"<http://www.w3.org/2002/07/owl#AnnotationProperty> "
        f"<http://www.w3.org/ns/shacl#NodeShape> }} "
        f'FILTER(isIRI(?c) && STRSTARTS(STR(?c), "{ns}")) }} }}',
    )


def relate_broader(base: str, graph: str, ns: str) -> None:
    """Derive skos:broader/narrower from the vocabulary's own subsumption edges.

    rdfs:subClassOf / rdfs:subPropertyOf (and rdfs:domain, linking a property to
    the entity it describes) become skos:broader/narrower so Prez renders a nested
    tree instead of one flat list. Both ends are constrained to be in-namespace
    skos:Concepts, which excludes blank-node restrictions and external superclasses
    (e.g. owl:Thing). Idempotent.
    """
    for child_pred in (f"{RDFS}subClassOf", f"{RDFS}subPropertyOf", f"{RDFS}domain"):
        sparql_update(
            base,
            f"INSERT {{ GRAPH <{graph}> {{ "
            f"?c <{SKOS}broader> ?p . ?p <{SKOS}narrower> ?c }} }} WHERE {{ "
            f"GRAPH <{graph}> {{ "
            f"?c a <{SKOS}Concept> ; <{child_pred}> ?p . ?p a <{SKOS}Concept> . "
            f"FILTER(?c != ?p) "
            f'FILTER(STRSTARTS(STR(?c), "{ns}") && STRSTARTS(STR(?p), "{ns}")) }} }}',
        )


def add_labels_and_definitions(base: str, graph: str, ns: str) -> None:
    """Give every concept a skos:prefLabel (and skos:definition where available).

    Prez orders and renders top concepts by skos:prefLabel; a concept without one
    renders empty in the hierarchy. Mirror rdfs:label -> skos:prefLabel, then for
    any still-unlabelled concept synthesise a prefLabel from the IRI local name
    (the part after the last '#' or '/'). Also mirror rdfs:comment ->
    skos:definition so term pages show a description. All scoped to the namespace
    and idempotent.
    """
    # rdfs:label -> skos:prefLabel (language tags preserved).
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph}> {{ ?c <{SKOS}prefLabel> ?l }} }} WHERE {{ "
        f"GRAPH <{graph}> {{ ?c a <{SKOS}Concept> ; <{RDFS}label> ?l . "
        f'FILTER(STRSTARTS(STR(?c), "{ns}")) }} }}',
    )
    # Local-name fallback for concepts that still have no prefLabel.
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph}> {{ ?c <{SKOS}prefLabel> ?label }} }} WHERE {{ "
        f"GRAPH <{graph}> {{ ?c a <{SKOS}Concept> . "
        f'FILTER(STRSTARTS(STR(?c), "{ns}")) '
        f"FILTER NOT EXISTS {{ ?c <{SKOS}prefLabel> ?any }} "
        f'BIND(REPLACE(STR(?c), "^.*[#/]", "") AS ?label) FILTER(?label != "") }} }}',
    )
    # rdfs:comment -> skos:definition.
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph}> {{ ?c <{SKOS}definition> ?d }} }} WHERE {{ "
        f"GRAPH <{graph}> {{ ?c a <{SKOS}Concept> ; <{RDFS}comment> ?d . "
        f'FILTER(STRSTARTS(STR(?c), "{ns}")) }} }}',
    )


def link_concepts_to_scheme(base: str, graph: str, scheme: str, ns: str) -> None:
    """skos:inScheme every in-namespace concept to the clean-curie eona: scheme."""
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph}> {{ ?c <{SKOS}inScheme> <{scheme}> }} }} WHERE {{ "
        f"GRAPH <{graph}> {{ ?c a <{SKOS}Concept> . "
        f'FILTER(STRSTARTS(STR(?c), "{ns}")) }} }}',
    )


def mark_top_concepts(base: str, graph: str, scheme: str) -> None:
    """Mark scheme roots skos:topConceptOf / skos:hasTopConcept.

    A concept is a root when it is inScheme the scheme and has no skos:broader that
    is also inScheme it. Prez needs these to render the concept hierarchy at all.
    Both directions asserted; idempotent.
    """
    sparql_update(
        base,
        f"INSERT {{ GRAPH <{graph}> {{ "
        f"?c <{SKOS}topConceptOf> <{scheme}> . <{scheme}> <{SKOS}hasTopConcept> ?c }} }} "
        f"WHERE {{ GRAPH <{graph}> {{ ?c <{SKOS}inScheme> <{scheme}> . "
        f"FILTER NOT EXISTS {{ ?c <{SKOS}broader> ?b . ?b <{SKOS}inScheme> <{scheme}> }} }} }}",
    )


def make_browsable(base: str, v: Vocab) -> None:
    LOG.info("make %s browsable as scheme %s", v.graph_iri, v.scheme_iri)
    type_terms_as_concepts(base, v.graph_iri, v.namespace)
    relate_broader(base, v.graph_iri, v.namespace)
    add_labels_and_definitions(base, v.graph_iri, v.namespace)
    link_concepts_to_scheme(base, v.graph_iri, v.scheme_iri, v.namespace)
    mark_top_concepts(base, v.graph_iri, v.scheme_iri)


def all_named_graphs(base: str) -> tuple[str, ...]:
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
    """Drop the default graph, then copy EVERY named graph in the store into it.

    Unioning all named graphs (not only this loader's assets) makes the rebuild
    order-independent and idempotent, so the one-shot loaders run in sequence and
    each leaves the default graph as the union of everything loaded so far. Prez
    only reads the default graph, so it must see the cumulative union.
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
    LOG.info("ICAM loader start: target=%s", OXIGRAPH_BASE)
    wait_for_oxigraph(OXIGRAPH_BASE, READY_TIMEOUT_S)

    for v in VOCABS:
        put_graph(OXIGRAPH_BASE, v.graph_iri, v.content_type, load_body(v))
        LOG.info("graph %s now holds %d triples", v.graph_iri, graph_size(OXIGRAPH_BASE, v.graph_iri))
        make_browsable(OXIGRAPH_BASE, v)
        LOG.info(
            "graph %s browsable, now holds %d triples",
            v.graph_iri,
            graph_size(OXIGRAPH_BASE, v.graph_iri),
        )

    put_graph(
        OXIGRAPH_BASE,
        CATALOG_FRAGMENT.graph_iri,
        CATALOG_FRAGMENT.content_type,
        load_body(CATALOG_FRAGMENT),
    )

    rebuild_default_graph(OXIGRAPH_BASE)
    LOG.info("default graph now holds %d triples", default_graph_size(OXIGRAPH_BASE))

    LOG.info("ICAM loader done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
