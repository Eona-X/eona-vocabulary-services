"""
Integration tests for the NeTEx <-> DATEX II EV-charging crosswalk (alignment
graph) — the EMDS-demo passerelle (issue #446).

Core AC is SPARQL queryability in BOTH directions. Prez does not expose raw
SPARQL, so these tests query the live Oxigraph endpoint (OXIGRAPH_BASE/query,
default http://oxigraph:7878) directly: given a DATEX II term return its NeTEx
equivalent, and the reverse. The crosswalk asserts each match in both directions
explicitly, so we do not rely on a reasoner — but we still query with the
symmetric union pattern (skos:closeMatch|skos:exactMatch + inverse) to match the
AC wording and be robust to which direction was authored.

A best-effort Prez-visibility check confirms the alignment resource is reachable
as a dcterms:hasPart member of eona:catalog (asserted via the SPARQL endpoint,
see the note on that test for why we do not assert it through Prez's listing).
"""

from __future__ import annotations

import os
import time

import requests

OXIGRAPH_BASE = os.environ.get("OXIGRAPH_BASE", "http://oxigraph:7878").rstrip("/")
READY_TIMEOUT_S = int(os.environ.get("READY_TIMEOUT_S", "120"))
HTTP_TIMEOUT_S = int(os.environ.get("HTTP_TIMEOUT_S", "30"))

SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
DCAT = "http://www.w3.org/ns/dcat#"

DATEX_NS = "https://vocab.eona-x.eu/datex-ii/"
NETEX_NS = "https://vocab.eona-x.eu/netex/"
ALIGNMENT_IRI = "https://vocab.eona-x.eu/alignments/netex-datex-ii"
ALIGNMENT_TITLE = "NeTEx ↔ DATEX II crosswalk (EV-charging)"

# The 5 core crosswalk-anchor pairs: (DATEX II IRI, NeTEx IRI) that must always
# resolve in both directions. Mirrors crosswalk.ttl and the two TERMS.md files.
PAIRS: tuple[tuple[str, str], ...] = (
    (f"{DATEX_NS}ElectricVehicleChargingPoint", f"{NETEX_NS}ElectricVehicleChargingEquipment"),
    (f"{DATEX_NS}status", f"{NETEX_NS}availabilityStatus"),
    (f"{DATEX_NS}power", f"{NETEX_NS}powerRating"),
    (f"{DATEX_NS}connectorType", f"{NETEX_NS}connectorStandard"),
    (f"{DATEX_NS}location", f"{NETEX_NS}location"),
)

# Full number of distinct cross-vocabulary matches and per-mapping reified
# rdf:Statements the enriched crosswalk publishes (incl. connector code-value
# enum alignments), from the bundled crosswalk.ttl.
CROSSWALK_PAIR_COUNT = 16
CROSSWALK_REIFIED_COUNT = 9

# Symmetric SKOS match path: either match predicate, in either direction.
_MATCH_PP = f"(<{SKOS}exactMatch>|<{SKOS}closeMatch>)"


def _wait_for_oxigraph() -> None:
    """Block until the Oxigraph SPARQL endpoint answers and the crosswalk is loaded.

    The tests service starts once Prez is up, and Prez only starts after the
    crosswalk loader exits 0, so by the time these run the data is present. We
    still guard defensively in case ordering ever changes.
    """
    deadline = time.monotonic() + READY_TIMEOUT_S
    last = None
    while time.monotonic() < deadline:
        try:
            rows = _select(f"ASK {{ <{ALIGNMENT_IRI}> ?p ?o }}", _ask=True)
            if rows:
                return
            last = "crosswalk graph not yet present"
        except requests.RequestException as e:
            last = repr(e)
        time.sleep(2)
    raise AssertionError(
        f"Oxigraph/crosswalk not ready at {OXIGRAPH_BASE} after {READY_TIMEOUT_S}s ({last})"
    )


def _select(query: str, _ask: bool = False):
    """Run a SPARQL SELECT/ASK against the live Oxigraph endpoint."""
    r = requests.get(
        f"{OXIGRAPH_BASE}/query",
        params={"query": query},
        headers={"Accept": "application/sparql-results+json"},
        timeout=HTTP_TIMEOUT_S,
    )
    r.raise_for_status()
    data = r.json()
    if _ask:
        return bool(data.get("boolean"))
    return data["results"]["bindings"]


def _ask(query: str) -> bool:
    return _select(query, _ask=True)


def test_oxigraph_crosswalk_loaded():
    """Guard: the alignment graph is present in the live endpoint."""
    _wait_for_oxigraph()


def test_datex_to_netex_resolves():
    """Given a DATEX II term, the crosswalk returns its NeTEx equivalent (all 5)."""
    for datex_iri, netex_iri in PAIRS:
        rows = _select(
            f"SELECT ?n WHERE {{ <{datex_iri}> {_MATCH_PP} ?n . "
            f"FILTER(STRSTARTS(STR(?n), '{NETEX_NS}')) }}"
        )
        got = {b["n"]["value"] for b in rows}
        assert netex_iri in got, (
            f"DATEX II {datex_iri} did not resolve to NeTEx {netex_iri}; got {got}"
        )


def test_netex_to_datex_resolves():
    """Reverse direction: given a NeTEx term, return its DATEX II equivalent (all 5)."""
    for datex_iri, netex_iri in PAIRS:
        rows = _select(
            f"SELECT ?d WHERE {{ <{netex_iri}> {_MATCH_PP} ?d . "
            f"FILTER(STRSTARTS(STR(?d), '{DATEX_NS}')) }}"
        )
        got = {b["d"]["value"] for b in rows}
        assert datex_iri in got, (
            f"NeTEx {netex_iri} did not resolve to DATEX II {datex_iri}; got {got}"
        )


def test_all_pairs_present():
    """All published cross-vocabulary matches exist (symmetric counts as one)."""
    rows = _select(
        f"SELECT (COUNT(DISTINCT ?d) AS ?n) WHERE {{ "
        f"?d {_MATCH_PP} ?x . "
        f"FILTER(STRSTARTS(STR(?d), '{DATEX_NS}')) "
        f"FILTER(STRSTARTS(STR(?x), '{NETEX_NS}')) }}"
    )
    n = int(rows[0]["n"]["value"])
    assert n == CROSSWALK_PAIR_COUNT, (
        f"expected {CROSSWALK_PAIR_COUNT} matched DATEX II terms, got {n}"
    )


def test_per_mapping_reified_annotations_present():
    """At least one reified rdf:Statement carries skos:note + dcterms:source, and
    every reified mapping is fully annotated."""
    assert _ask(
        f"ASK {{ ?s a <{RDF}Statement> ; <{SKOS}note> ?note ; <{DCTERMS}source> ?src }}"
    ), "no reified mapping with skos:note + dcterms:source found"

    rows = _select(
        f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ "
        f"?s a <{RDF}Statement> ; "
        f"<{RDF}subject> ?subj ; <{RDF}predicate> ?pred ; <{RDF}object> ?obj ; "
        f"<{SKOS}note> ?note ; <{DCTERMS}source> ?src ; <{DCTERMS}created> ?created . "
        f"FILTER(STRSTARTS(STR(?subj), '{DATEX_NS}')) "
        f"FILTER(STRSTARTS(STR(?obj), '{NETEX_NS}')) }}"
    )
    n = int(rows[0]["n"]["value"])
    assert n == CROSSWALK_REIFIED_COUNT, (
        f"expected {CROSSWALK_REIFIED_COUNT} fully-annotated reified mappings, got {n}"
    )


def test_graph_level_provenance_present():
    """The alignment resource carries dcterms:title + dcterms:created provenance."""
    assert _ask(
        f'ASK {{ <{ALIGNMENT_IRI}> <{DCTERMS}title> "{ALIGNMENT_TITLE}" }}'
    ), "alignment resource missing dcterms:title"
    assert _ask(
        f"ASK {{ <{ALIGNMENT_IRI}> <{DCTERMS}created> ?c }}"
    ), "alignment resource missing dcterms:created"
    assert _ask(
        f"ASK {{ <{ALIGNMENT_IRI}> <{DCTERMS}creator> ?c }}"
    ), "alignment resource missing dcterms:creator"


def test_alignment_is_catalog_member():
    """The alignment resource is a dcterms:hasPart member of eona:catalog.

    Asserted via the SPARQL endpoint rather than through Prez's listing: the
    alignment is a plain dcat:Resource (not a skos:ConceptScheme), and Prez's
    OGC-Records collection listing surfaces member *schemes* as collections, not
    arbitrary dcat:Resource members. The hasPart edge from catalog-fragment.ttl
    is what makes it browsable as a catalog member resource page in Prez; here we
    confirm that edge reached the default graph Prez reads.
    """
    eona_catalog = "https://vocab.eona-x.eu/catalog"
    assert _ask(
        f"ASK {{ <{eona_catalog}> <{DCTERMS}hasPart> <{ALIGNMENT_IRI}> }}"
    ), "alignment resource is not a dcterms:hasPart member of eona:catalog"
    assert _ask(
        f"ASK {{ <{ALIGNMENT_IRI}> a <{DCAT}Resource> }}"
    ), "alignment resource is not typed dcat:Resource"
