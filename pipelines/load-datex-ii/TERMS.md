# DATEX II — EnergyInfrastructure (EV-charging subset) terms

Hub-curated RDF subset of the DATEX II EnergyInfrastructure model, scoped to EV
charging (IRVE) for the EMDS demo. Published as a SKOS `ConceptScheme` so the
terms are browsable in Prez and alignable by the crosswalk (#446).

Downstream issues #445 / #446 MUST read this file to stay consistent with the
exact IRIs and labels below.

- Namespace prefix: `datex:`
- Namespace URI: `https://vocab.eona-x.eu/datex-ii/`
- Named graph (ontology): `https://vocab.eona-x.eu/datex-ii`
- Named graph (catalog fragment): `https://vocab.eona-x.eu/catalog/datex-ii`
- Version: `0.1.0`

## ConceptScheme

| IRI | prefLabel / title |
| --- | --- |
| `https://vocab.eona-x.eu/datex-ii/energy-infrastructure` | DATEX II — EnergyInfrastructure (EV-charging subset) |

## Concepts (skos:Concept, skos:inScheme energy-infrastructure)

| IRI | skos:prefLabel |
| --- | --- |
| `https://vocab.eona-x.eu/datex-ii/ElectricVehicleChargingPoint` | Electric Vehicle Charging Point |
| `https://vocab.eona-x.eu/datex-ii/status` | Charging point status |
| `https://vocab.eona-x.eu/datex-ii/power` | Rated power (kW) |
| `https://vocab.eona-x.eu/datex-ii/connectorType` | Connector type |
| `https://vocab.eona-x.eu/datex-ii/location` | Location (latitude/longitude) |

`datex:ElectricVehicleChargingPoint` is the scheme's `skos:topConceptOf` /
`skos:hasTopConcept`.
