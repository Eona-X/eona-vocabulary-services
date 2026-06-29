"""
Integration tests for the W3C ODRL 2.2 vocabulary in the Eona catalog.

ODRL ships as an OWL ontology whose terms are typed skos:Concept but carry no
skos:inScheme. The loader links them to a clean-curie ConceptScheme (eona:odrl)
so Prez surfaces ODRL as a browsable collection with its terms as OGC Records
items. The ontology IRI <http://www.w3.org/ns/odrl/2/> equals the odrl:
namespace, so its only curie is the empty-localname "odrl:" that Prez cannot
route as a collection — hence the browsable scheme lives at eona:odrl instead.

Ontology / term / catalog-membership facts are asserted against the live
Oxigraph endpoint (like test_crosswalk.py); the browsable collection and its
items are asserted through Prez (like test_netex.py).
"""

from __future__ import annotations

import os
import time

import requests

from conftest import CATALOG

OXIGRAPH_BASE = os.environ.get("OXIGRAPH_BASE", "http://oxigraph:7878").rstrip("/")
READY_TIMEOUT_S = int(os.environ.get("READY_TIMEOUT_S", "120"))
HTTP_TIMEOUT_S = int(os.environ.get("HTTP_TIMEOUT_S", "30"))

OWL = "http://www.w3.org/2002/07/owl#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"

ODRL_NS = "http://www.w3.org/ns/odrl/2/"
ODRL_ONTOLOGY = ODRL_NS  # the owl:Ontology IRI equals the namespace
ODRL_SCHEME = "https://vocab.eona-x.eu/odrl"
ODRL_SCHEME_CURIE = "eona:odrl"
ODRL_TITLE = "ODRL Version 2.2"
EONA_CATALOG_IRI = "https://vocab.eona-x.eu/catalog"

# Full number of ODRL skos:Concepts linked into the scheme (stable: the bundled,
# version-pinned ODRL22.ttl does not change).
ODRL_CONCEPT_COUNT = 214

# A few core ODRL terms that must surface as browsable concepts.
ODRL_CORE_TERMS: tuple[str, ...] = (
    f"{ODRL_NS}Policy",
    f"{ODRL_NS}Permission",
    f"{ODRL_NS}Prohibition",
    f"{ODRL_NS}Duty",
    f"{ODRL_NS}Asset",
)


# --- live Oxigraph helpers (ontology / term / membership facts) ----------------

def _select(query: str, _ask: bool = False):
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
    """Block until the ODRL ontology is present in the live endpoint."""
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


# --- Prez black-box helpers (browsable collection + items) ---------------------

def _count(store, sparql: str) -> int:
    rows = list(store.query(sparql))
    return int(rows[0]["n"].value)


def _prez_ask(store, sparql: str) -> bool:
    return bool(store.query(sparql))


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
    """ODRL is registered in eona:catalog as the browsable eona:odrl scheme.

    Asserted via the SPARQL endpoint: the hasPart edge from catalog-fragment.ttl
    points at the clean-curie ConceptScheme (not the empty-curie ontology IRI),
    which is what lets Prez route it as a collection.
    """
    assert _ask(
        f"ASK {{ <{EONA_CATALOG_IRI}> <{DCTERMS}hasPart> <{ODRL_SCHEME}> }}"
    ), "ODRL scheme is not a dcterms:hasPart member of eona:catalog"
    assert _ask(
        f"ASK {{ <{ODRL_SCHEME}> a <{SKOS}ConceptScheme> }}"
    ), "eona:odrl is not typed skos:ConceptScheme"
    # The empty-curie ontology IRI must NOT be a catalog member (it would render
    # an unroutable collections/odrl:/items link in the UI).
    assert not _ask(
        f"ASK {{ <{EONA_CATALOG_IRI}> <{DCTERMS}hasPart> <{ODRL_ONTOLOGY}> }}"
    ), "ODRL ontology IRI must not be a direct catalog member"


def test_odrl_scheme_is_member_collection_of_catalog(fetch_store):
    """The ODRL scheme is listed as a member collection of eona:catalog."""
    store = fetch_store(f"/catalogs/{CATALOG}/collections?limit=300")
    assert _prez_ask(
        store, f"ASK {{ <{ODRL_SCHEME}> a <{SKOS}ConceptScheme> }}"
    ), "ODRL scheme not listed as a member collection of eona:catalog"


def test_odrl_scheme_has_title(fetch_store):
    """The scheme's collection page carries the curated title/label."""
    store = fetch_store(f"/catalogs/{CATALOG}/collections/{ODRL_SCHEME_CURIE}")
    assert _prez_ask(
        store, f'ASK {{ <{ODRL_SCHEME}> <{DCTERMS}title> "{ODRL_TITLE}" }}'
    ), "ODRL scheme missing dcterms:title on its collection page"
    assert _prez_ask(
        store, f'ASK {{ <{ODRL_SCHEME}> <{RDFS}label> "{ODRL_TITLE}" }}'
    ), "ODRL scheme missing rdfs:label on its collection page"


def test_odrl_items_list_concepts(fetch_store):
    """The scheme's /items lists every ODRL term, incl. the core ones."""
    store = fetch_store(
        f"/catalogs/{CATALOG}/collections/{ODRL_SCHEME_CURIE}/items?limit=1000"
    )
    n = _count(
        store, f"SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ ?c a <{SKOS}Concept> }}"
    )
    assert n == ODRL_CONCEPT_COUNT, (
        f"expected {ODRL_CONCEPT_COUNT} ODRL concepts, got {n}"
    )
    for iri in ODRL_CORE_TERMS:
        assert _prez_ask(
            store, f"ASK {{ <{iri}> a <{SKOS}Concept> }}"
        ), f"ODRL scheme items missing concept {iri}"
