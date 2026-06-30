"""
Integration tests for the DATEX II EnergyInfrastructure (EV-charging) subset
served by Prez over Oxigraph (issue #433).

Same black-box style as test_vocabulary_browser.py: fetch a live Prez response
as Turtle, parse it with pyoxigraph, assert via SPARQL. Verifies the DATEX II
SKOS scheme is a browsable collection under eona:catalog and that its curated
concepts surface as OGC Records items.
"""

from __future__ import annotations

from conftest import CATALOG

SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"

DATEX_NS = "https://vocab.eona-x.eu/datex-ii/"
DATEX_SCHEME = f"{DATEX_NS}energy-infrastructure"
DATEX_SCHEME_TITLE = "DATEX II — EnergyInfrastructure (EV-charging subset)"

# Prez curie for the DATEX II scheme, from the datex: vann binding in
# catalog-fragment.ttl.
DATEX_SCHEME_CURIE = "datex:energy-infrastructure"

# The core crosswalk-anchor concept IRIs that must always be present (mirror
# pipelines/load-datex-ii/TERMS.md). The enriched scheme holds more concepts;
# DATEX_CONCEPT_COUNT is the full count published in the bundled datex-ii.ttl.
DATEX_CORE_CONCEPTS: tuple[str, ...] = (
    f"{DATEX_NS}ElectricVehicleChargingPoint",
    f"{DATEX_NS}status",
    f"{DATEX_NS}power",
    f"{DATEX_NS}connectorType",
    f"{DATEX_NS}location",
)

# Full number of skos:Concepts the enriched EnergyInfrastructure subset publishes.
DATEX_CONCEPT_COUNT = 86


def _count(store, sparql: str) -> int:
    rows = list(store.query(sparql))
    return int(rows[0]["n"].value)


def _ask(store, sparql: str) -> bool:
    return bool(store.query(sparql))


def test_datex_scheme_is_member_collection_of_catalog(fetch_store):
    """The DATEX II scheme is listed as a member collection of eona:catalog.

    Prez does not echo the underlying dcterms:hasPart edge on its listing
    responses; it expresses catalog membership by generating the scheme as a
    collection under the catalog. So we assert membership via the catalog's
    collections listing — the scheme only appears there because the hasPart edge
    merged into the shared eona:catalog (catalog-fragment.ttl) is present in the
    default graph Prez reads.
    """
    store = fetch_store(f"/catalogs/{CATALOG}/collections?limit=100")
    assert _ask(
        store,
        f"ASK {{ <{DATEX_SCHEME}> a <{SKOS}ConceptScheme> }}",
    ), "DATEX II scheme not listed as a member collection of eona:catalog"


def test_datex_scheme_has_title(fetch_store):
    """The scheme's collection page carries the curated title/label.

    Confirms the title/label stanza from catalog-fragment.ttl reached Prez, so
    the scheme renders with a human-readable name rather than its bare IRI.
    """
    store = fetch_store(
        f"/catalogs/{CATALOG}/collections/{DATEX_SCHEME_CURIE}"
    )
    assert _ask(
        store,
        f'ASK {{ <{DATEX_SCHEME}> <{DCTERMS}title> "{DATEX_SCHEME_TITLE}" }}',
    ), "DATEX II scheme missing dcterms:title on its collection page"
    assert _ask(
        store,
        f'ASK {{ <{DATEX_SCHEME}> <{RDFS}label> "{DATEX_SCHEME_TITLE}" }}',
    ), "DATEX II scheme missing rdfs:label on its collection page"


def test_datex_items_list_concepts(fetch_store):
    """The scheme's /items lists every published skos:Concept, incl. the core anchors."""
    store = fetch_store(
        f"/catalogs/{CATALOG}/collections/{DATEX_SCHEME_CURIE}/items?limit=500"
    )
    n = _count(
        store,
        f"SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ ?c a <{SKOS}Concept> }}",
    )
    assert n == DATEX_CONCEPT_COUNT, (
        f"expected {DATEX_CONCEPT_COUNT} DATEX II concepts, got {n}"
    )
    for iri in DATEX_CORE_CONCEPTS:
        assert _ask(
            store, f"ASK {{ <{iri}> a <{SKOS}Concept> }}"
        ), f"DATEX II scheme missing concept {iri}"
