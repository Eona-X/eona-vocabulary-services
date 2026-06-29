"""
Integration tests for the W3C ODRL 2.2 vocabulary in the Eona catalog.

ODRL is mirrored faithfully as an OWL ontology and registered as a plain
dcat:Resource member of eona:catalog (not a skos:ConceptScheme). Prez's
OGC-Records collection listing surfaces member *schemes* as collections, not
arbitrary dcat:Resource members, so — like test_crosswalk.py — these tests query
the live Oxigraph endpoint (OXIGRAPH_BASE/query, default http://oxigraph:7878)
directly to confirm the ontology loaded and the catalog hasPart edge reached the
default graph Prez reads.
"""

from __future__ import annotations

import os
import time

import requests

OXIGRAPH_BASE = os.environ.get("OXIGRAPH_BASE", "http://oxigraph:7878").rstrip("/")
READY_TIMEOUT_S = int(os.environ.get("READY_TIMEOUT_S", "120"))
HTTP_TIMEOUT_S = int(os.environ.get("HTTP_TIMEOUT_S", "30"))

OWL = "http://www.w3.org/2002/07/owl#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
DCAT = "http://www.w3.org/ns/dcat#"

ODRL_NS = "http://www.w3.org/ns/odrl/2/"
ODRL_ONTOLOGY = ODRL_NS  # the owl:Ontology IRI equals the namespace
ODRL_TITLE = "ODRL Version 2.2"
EONA_CATALOG_IRI = "https://vocab.eona-x.eu/catalog"

# A few core ODRL terms that must be present (typed skos:Concept in ODRL22.ttl).
ODRL_CORE_TERMS: tuple[str, ...] = (
    f"{ODRL_NS}Policy",
    f"{ODRL_NS}Permission",
    f"{ODRL_NS}Prohibition",
    f"{ODRL_NS}Duty",
    f"{ODRL_NS}Asset",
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


def _wait_for_odrl() -> None:
    """Block until the ODRL ontology is present in the live endpoint.

    The tests service starts after Prez, and Prez only starts once the ODRL
    loader exits 0, so the data is present by the time these run. Guard
    defensively in case ordering ever changes.
    """
    deadline = time.monotonic() + READY_TIMEOUT_S
    last = None
    while time.monotonic() < deadline:
        try:
            if _ask(f"ASK {{ <{ODRL_ONTOLOGY}> a <{OWL}Ontology> }}"):
                return
            last = "ODRL ontology not yet present"
        except requests.RequestException as e:
            last = repr(e)
        time.sleep(2)
    raise AssertionError(
        f"Oxigraph/ODRL not ready at {OXIGRAPH_BASE} after {READY_TIMEOUT_S}s ({last})"
    )


def test_odrl_ontology_loaded():
    """Guard: the ODRL ontology is present in the live endpoint."""
    _wait_for_odrl()


def test_odrl_core_terms_present():
    """The core ODRL terms are loaded as skos:Concepts."""
    for iri in ODRL_CORE_TERMS:
        assert _ask(
            f"ASK {{ <{iri}> a <{SKOS}Concept> }}"
        ), f"ODRL term {iri} missing or not a skos:Concept"


def test_odrl_is_catalog_member():
    """ODRL is a dcterms:hasPart member of eona:catalog, typed dcat:Resource.

    Asserted via the SPARQL endpoint rather than through Prez's listing: ODRL is
    a plain dcat:Resource (not a skos:ConceptScheme), and Prez's OGC-Records
    collection listing surfaces member *schemes* as collections, not arbitrary
    dcat:Resource members. The hasPart edge from catalog-fragment.ttl is what
    makes it browsable as a catalog member resource page in Prez; here we confirm
    that edge reached the default graph Prez reads.
    """
    assert _ask(
        f"ASK {{ <{EONA_CATALOG_IRI}> <{DCTERMS}hasPart> <{ODRL_ONTOLOGY}> }}"
    ), "ODRL ontology is not a dcterms:hasPart member of eona:catalog"
    assert _ask(
        f"ASK {{ <{ODRL_ONTOLOGY}> a <{DCAT}Resource> }}"
    ), "ODRL ontology is not typed dcat:Resource"


def test_odrl_resource_has_title():
    """The catalog fragment's title/label reached the default graph."""
    assert _ask(
        f'ASK {{ <{ODRL_ONTOLOGY}> <{DCTERMS}title> "{ODRL_TITLE}" }}'
    ), "ODRL resource missing dcterms:title"
