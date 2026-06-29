"""
Integration tests for the NeTEx/Transmodel EV-charging subset served by Prez
over Oxigraph (issue #445).

Same black-box style as test_datex_ii.py: fetch a live Prez response as Turtle,
parse it with pyoxigraph, assert via SPARQL. Verifies the NeTEx SKOS scheme is a
browsable collection under eona:catalog and that its curated concepts surface
as OGC Records items.
"""

from __future__ import annotations

from conftest import CATALOG

SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"

NETEX_NS = "https://vocab.eona-x.eu/netex/"
NETEX_SCHEME = f"{NETEX_NS}ev-charging"
NETEX_SCHEME_TITLE = "NeTEx/Transmodel — EV charging (subset)"

# Prez curie for the NeTEx scheme, from the netex: vann binding in
# catalog-fragment.ttl.
NETEX_SCHEME_CURIE = "netex:ev-charging"

# The core crosswalk-anchor concept IRIs that must always be present (mirror
# pipelines/load-netex/TERMS.md). The enriched scheme holds more concepts;
# NETEX_CONCEPT_COUNT is the full count published in the bundled netex.ttl.
NETEX_CORE_CONCEPTS: tuple[str, ...] = (
    f"{NETEX_NS}ElectricVehicleChargingEquipment",
    f"{NETEX_NS}availabilityStatus",
    f"{NETEX_NS}powerRating",
    f"{NETEX_NS}connectorStandard",
    f"{NETEX_NS}location",
)

# Full number of skos:Concepts the enriched EV-charging subset publishes.
NETEX_CONCEPT_COUNT = 80


def _count(store, sparql: str) -> int:
    rows = list(store.query(sparql))
    return int(rows[0]["n"].value)


def _ask(store, sparql: str) -> bool:
    return bool(store.query(sparql))


def test_netex_scheme_is_member_collection_of_catalog(fetch_store):
    """The NeTEx scheme is listed as a member collection of eona:catalog.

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
        f"ASK {{ <{NETEX_SCHEME}> a <{SKOS}ConceptScheme> }}",
    ), "NeTEx scheme not listed as a member collection of eona:catalog"


def test_netex_scheme_has_title(fetch_store):
    """The scheme's collection page carries the curated title/label.

    Confirms the title/label stanza from catalog-fragment.ttl reached Prez, so
    the scheme renders with a human-readable name rather than its bare IRI.
    """
    store = fetch_store(
        f"/catalogs/{CATALOG}/collections/{NETEX_SCHEME_CURIE}"
    )
    assert _ask(
        store,
        f'ASK {{ <{NETEX_SCHEME}> <{DCTERMS}title> "{NETEX_SCHEME_TITLE}" }}',
    ), "NeTEx scheme missing dcterms:title on its collection page"
    assert _ask(
        store,
        f'ASK {{ <{NETEX_SCHEME}> <{RDFS}label> "{NETEX_SCHEME_TITLE}" }}',
    ), "NeTEx scheme missing rdfs:label on its collection page"


def test_netex_items_list_concepts(fetch_store):
    """The scheme's /items lists every published skos:Concept, incl. the core anchors."""
    store = fetch_store(
        f"/catalogs/{CATALOG}/collections/{NETEX_SCHEME_CURIE}/items?limit=500"
    )
    n = _count(
        store,
        f"SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ ?c a <{SKOS}Concept> }}",
    )
    assert n == NETEX_CONCEPT_COUNT, (
        f"expected {NETEX_CONCEPT_COUNT} NeTEx concepts, got {n}"
    )
    for iri in NETEX_CORE_CONCEPTS:
        assert _ask(
            store, f"ASK {{ <{iri}> a <{SKOS}Concept> }}"
        ), f"NeTEx scheme missing concept {iri}"
