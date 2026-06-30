"""
Integration tests for the Gaia-X ICAM (Identity, Credential & Access Management)
semantic model in the Eona catalog.

The ICAM vocabularies — the Gaia-X ontology plus W3C DID, Verifiable Credentials,
Security/Data-Integrity, and the DPV — ship as plain OWL/RDFS (or, for Gaia-X,
SHACL node shapes; for DPV, native SKOS) without the SKOS scaffolding Prez needs
to browse them. The load-icam loader types their terms skos:Concept, gives each a
skos:prefLabel, links them to a clean-curie ConceptScheme (eona:gaia-x, eona:did,
eona:vc, eona:security, eona:dpv) and marks scheme roots, exactly as load-odrl
does for ODRL. These tests assert that scaffolding holds.

The vocabularies are fetched live from their canonical IRIs, so exact term counts
drift with upstream; the tests therefore assert structural invariants and
conservative lower bounds rather than fixed totals. Catalog-membership and term
facts are asserted against the live Oxigraph endpoint (like test_crosswalk.py);
the browsable collections and their items are asserted through Prez (like
test_netex.py).
"""

from __future__ import annotations

import os
import time

import requests

from conftest import CATALOG

OXIGRAPH_BASE = os.environ.get("OXIGRAPH_BASE", "http://oxigraph:7878").rstrip("/")
READY_TIMEOUT_S = int(os.environ.get("READY_TIMEOUT_S", "120"))
HTTP_TIMEOUT_S = int(os.environ.get("HTTP_TIMEOUT_S", "30"))

SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"

EONA_CATALOG_IRI = "https://vocab.eona-x.eu/catalog"

GAIA_X_NS = "https://w3id.org/gaia-x/development#"
DID_NS = "https://www.w3.org/ns/did#"
VC_NS = "https://www.w3.org/2018/credentials#"
SECURITY_NS = "https://w3id.org/security#"
DPV_NS = "https://w3id.org/dpv#"


class Scheme:
    """One browsable ICAM ConceptScheme and its assertion fixtures."""

    def __init__(self, curie, iri, title, namespace, min_concepts, sample_term):
        self.curie = curie
        self.iri = iri
        self.title = title
        self.namespace = namespace
        self.min_concepts = min_concepts
        self.sample_term = namespace + sample_term


# One scheme per ICAM vocabulary. Lower bounds are conservative (well below the
# observed counts) so upstream additions never break the suite; a drop below them
# signals a real loader/fetch regression. Sample terms are long-standing terms of
# each vocabulary, anchored on their post-load skos:Concept membership (the loader
# types DID/VC/security terms from rdfs:Class / rdf:Property and Gaia-X from
# sh:NodeShape, so we assert the transformed state, not the source rdf:type).
SCHEMES: tuple[Scheme, ...] = (
    Scheme("eona:gaia-x", "https://vocab.eona-x.eu/gaia-x",
           "Gaia-X Ontology (ICAM)", GAIA_X_NS, 100, "AccessUsagePolicyShape"),
    Scheme("eona:did", "https://vocab.eona-x.eu/did",
           "W3C Decentralized Identifiers (DID)", DID_NS, 5, "VerificationMethod"),
    Scheme("eona:vc", "https://vocab.eona-x.eu/vc",
           "W3C Verifiable Credentials", VC_NS, 20, "CredentialStatus"),
    Scheme("eona:security", "https://vocab.eona-x.eu/security",
           "W3C Security / Data Integrity", SECURITY_NS, 40, "proof"),
    Scheme("eona:dpv", "https://vocab.eona-x.eu/dpv",
           "Data Privacy Vocabulary (DPV)", DPV_NS, 500, "PersonalData"),
)


# --- live Oxigraph helpers -----------------------------------------------------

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


def _scheme_concept_count(scheme_iri: str) -> int:
    rows = _select(
        f"SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ "
        f"?c a <{SKOS}Concept> ; <{SKOS}inScheme> <{scheme_iri}> }}"
    )
    return int(rows[0]["n"]["value"])


def _wait_for_icam() -> None:
    """Block until the ICAM schemes are present in the live endpoint."""
    deadline = time.monotonic() + READY_TIMEOUT_S
    last = None
    while time.monotonic() < deadline:
        try:
            if _ask(
                f"ASK {{ <https://vocab.eona-x.eu/dpv> a <{SKOS}ConceptScheme> }}"
            ):
                return
            last = "ICAM schemes not yet present"
        except requests.RequestException as e:
            last = repr(e)
        time.sleep(2)
    raise AssertionError(
        f"Oxigraph/ICAM not ready at {OXIGRAPH_BASE} after {READY_TIMEOUT_S}s ({last})"
    )


# --- Prez black-box helpers ----------------------------------------------------

def _count(store, sparql: str) -> int:
    rows = list(store.query(sparql))
    return int(rows[0]["n"].value)


def _prez_ask(store, sparql: str) -> bool:
    return bool(store.query(sparql))


# --- tests ---------------------------------------------------------------------

def test_icam_loaded():
    """Guard: the ICAM schemes are present in the live endpoint."""
    _wait_for_icam()


def test_icam_schemes_are_catalog_members():
    """Each ICAM vocabulary is a dcterms:hasPart ConceptScheme of eona:catalog."""
    for s in SCHEMES:
        assert _ask(
            f"ASK {{ <{EONA_CATALOG_IRI}> <{DCTERMS}hasPart> <{s.iri}> . "
            f"<{s.iri}> a <{SKOS}ConceptScheme> }}"
        ), f"{s.curie} is not a ConceptScheme member of eona:catalog"
        # The raw namespace IRI must not itself be a catalog member (it carries the
        # empty-localname curie Prez cannot route as a collection).
        assert not _ask(
            f"ASK {{ <{EONA_CATALOG_IRI}> <{DCTERMS}hasPart> <{s.namespace}> }}"
        ), f"raw namespace {s.namespace} must not be a direct catalog member"


def test_icam_concepts_present_topped_and_labelled():
    """Every scheme has concepts, at least one root, and no unlabelled concept.

    skos:prefLabel on every concept and at least one skos:topConceptOf are exactly
    what Prez needs to render a non-empty, browsable concept hierarchy.
    """
    for s in SCHEMES:
        n = _scheme_concept_count(s.iri)
        assert n >= s.min_concepts, (
            f"{s.curie}: expected >= {s.min_concepts} concepts, got {n}"
        )
        # No concept in the scheme may lack a skos:prefLabel.
        assert not _ask(
            f"ASK {{ ?c <{SKOS}inScheme> <{s.iri}> . "
            f"FILTER NOT EXISTS {{ ?c <{SKOS}prefLabel> ?l }} }}"
        ), f"{s.curie}: some concept has no skos:prefLabel (Prez would render empty)"
        # At least one root so the hierarchy renders.
        assert _ask(
            f"ASK {{ ?c <{SKOS}topConceptOf> <{s.iri}> }}"
        ), f"{s.curie}: no skos:topConceptOf root"


def test_icam_sample_terms_browsable():
    """A long-standing term of each vocabulary surfaces as a labelled concept."""
    for s in SCHEMES:
        assert _ask(
            f"ASK {{ <{s.sample_term}> a <{SKOS}Concept> ; "
            f"<{SKOS}inScheme> <{s.iri}> ; <{SKOS}prefLabel> ?l }}"
        ), f"{s.curie}: sample term {s.sample_term} not a labelled concept in scheme"


def test_icam_schemes_are_member_collections(fetch_store):
    """Each ICAM scheme is listed as a member collection of eona:catalog."""
    store = fetch_store(f"/catalogs/{CATALOG}/collections?limit=300")
    for s in SCHEMES:
        assert _prez_ask(
            store, f"ASK {{ <{s.iri}> a <{SKOS}ConceptScheme> }}"
        ), f"{s.curie} not listed as a member collection of eona:catalog"


def test_icam_scheme_pages_have_titles(fetch_store):
    """Each scheme's collection page carries the curated title/label."""
    for s in SCHEMES:
        store = fetch_store(f"/catalogs/{CATALOG}/collections/{s.curie}")
        assert _prez_ask(
            store, f'ASK {{ <{s.iri}> <{DCTERMS}title> "{s.title}" }}'
        ), f"{s.curie} missing dcterms:title on its collection page"
        assert _prez_ask(
            store, f'ASK {{ <{s.iri}> <{RDFS}label> "{s.title}" }}'
        ), f"{s.curie} missing rdfs:label on its collection page"


def test_icam_items_list_concepts(fetch_store):
    """Each scheme's /items lists its concepts (at least the lower bound)."""
    for s in SCHEMES:
        store = fetch_store(
            f"/catalogs/{CATALOG}/collections/{s.curie}/items?limit=2000"
        )
        n = _count(
            store, f"SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE {{ ?c a <{SKOS}Concept> }}"
        )
        assert n >= s.min_concepts, (
            f"{s.curie} /items: expected >= {s.min_concepts} concepts, got {n}"
        )
