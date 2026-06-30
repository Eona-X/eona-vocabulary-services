# NeTEx/Transmodel — EV charging (subset) terms

Hub-curated Transmodel/NeTEx-style RDF subset for the EV-charging domain, scoped
for the EMDS demo. NeTEx proper covers PT network/timetable; EV charging is
modelled here as an adjacent subset. Published as a SKOS `ConceptScheme` so the
terms are browsable in Prez and alignable by the crosswalk (#446).

The crosswalk issue #446 MUST read this file to align these IRIs directly
against the DATEX II counterparts (see `pipelines/load-datex-ii/TERMS.md`).

- Namespace prefix: `netex:`
- Namespace URI: `https://vocab.eona-x.eu/netex/`
- Named graph (ontology): `https://vocab.eona-x.eu/netex`
- Named graph (catalog fragment): `https://vocab.eona-x.eu/catalog/netex`
- Version: `0.1.0`

## ConceptScheme

| IRI | prefLabel / title |
| --- | --- |
| `https://vocab.eona-x.eu/netex/ev-charging` | NeTEx/Transmodel — EV charging (subset) |

## Concepts (skos:Concept, skos:inScheme ev-charging) + DATEX II counterpart

| NeTEx IRI | skos:prefLabel | DATEX II counterpart (#446) |
| --- | --- | --- |
| `https://vocab.eona-x.eu/netex/ElectricVehicleChargingEquipment` | Electric Vehicle Charging Equipment | `datex:ElectricVehicleChargingPoint` |
| `https://vocab.eona-x.eu/netex/availabilityStatus` | Availability status | `datex:status` |
| `https://vocab.eona-x.eu/netex/powerRating` | Power rating (kW) | `datex:power` |
| `https://vocab.eona-x.eu/netex/connectorStandard` | Connector standard | `datex:connectorType` |
| `https://vocab.eona-x.eu/netex/location` | Location (Transmodel Point/Location) | `datex:location` |

`netex:ElectricVehicleChargingEquipment` is the scheme's `skos:topConceptOf` /
`skos:hasTopConcept`.
