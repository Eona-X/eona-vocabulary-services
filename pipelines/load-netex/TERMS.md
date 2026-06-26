# NeTEx/Transmodel — EV charging & alternative-fuel (subset) terms

Hub-curated SKOS rendering of the NeTEx (CEN/TS 16614, Transmodel-based) vehicle
charging / alternative-fuel / recharging subset, scoped for the EMDS demo. NeTEx
proper is published natively as XSD and is PT-scoped, but it *does* carry a real
(adjacent) model for charging and alternative fuel — the entities, attributes and
enumerations below use the verbatim NeTEx v2.0 names. The SKOS framing
(Entity / Attribute / Code value) is the hub's rendering, not a NeTEx-native
artefact. Published as a SKOS `ConceptScheme` so the terms are browsable in Prez
and alignable by the crosswalk (#446).

The crosswalk issue #446 MUST read this file to align these IRIs directly against
the DATEX II counterparts (see `pipelines/load-datex-ii/TERMS.md`).

- Namespace prefix: `netex:`
- Namespace URI: `https://vocab.eona-x.eu/netex/`
- Named graph (ontology): `https://vocab.eona-x.eu/netex`
- Named graph (catalog fragment): `https://vocab.eona-x.eu/catalog/netex`
- Version: `0.2.0`

## Sources (NeTEx v2.0, github.com/TransmodelEcosystem/NeTEx, branch v2.0)

- `xsd/netex_framework/netex_reusableComponents/netex_nm_equipmentEnergy_version.xsd` — `VehicleChargingEquipment`, `RefuellingEquipment`, `BatteryEquipment`, `TypeOfPlug`, `TypeOfBatteryChemistry`
- `xsd/netex_framework/netex_reusableComponents/netex_nm_equipmentEnergy_support.xsd` — `PlugTypeEnumeration`, `CurrentTypeEnumeration`, `PowerCouplingTypeEnumeration`, `FuelTypeEnumeration`
- `xsd/netex_framework/netex_reusableComponents/netex_nm_chargingEquipmentProfile_version.xsd` — `RechargingEquipmentProfile`
- `xsd/netex_part_1/part1_ifopt/netex_rechargingPointAssignment_version.xsd` — `RechargingStation`, `RechargingBay`, `RechargingPointAssignment`
- `xsd/netex_framework/netex_utility/netex_units.xsd` — `WattageType` / `VoltageType` / `WattHoursType` (all `xsd:decimal`, SI W / V / Wh)
- Standard docs: https://netex-cen.eu/ , http://www.transmodel-cen.eu/

## ConceptScheme

| IRI | prefLabel / title |
| --- | --- |
| `https://vocab.eona-x.eu/netex/ev-charging` | NeTEx/Transmodel — EV charging & alternative-fuel (subset) |

## Entities (skos:Concept, dcterms:type "Entity", skos:topConceptOf)

| NeTEx IRI | NeTEx element | prefLabel |
| --- | --- | --- |
| `netex:ElectricVehicleChargingEquipment` | VehicleChargingEquipment | Electric Vehicle Charging Equipment |
| `netex:RefuellingEquipment` | RefuellingEquipment | Refuelling Equipment |
| `netex:BatteryEquipment` | BatteryEquipment | Battery Equipment |
| `netex:RechargingStation` | RechargingStation | Recharging Station |
| `netex:RechargingPointAssignment` | RechargingPointAssignment | Recharging Point Assignment |
| `netex:RechargingEquipmentProfile` | RechargingEquipmentProfile | Recharging Equipment Profile |

## Attributes (skos:Concept, dcterms:type "Attribute", skos:broader <entity>)

Value type carried via `skos:scopeNote "Value type: ..."` + `rdfs:range`
(an xsd datatype, or — for enumeration-valued attributes — the attribute's own
concept which roots the code values).

| Attribute IRI | Entity | Value type |
| --- | --- | --- |
| `netex:availabilityStatus` | ElectricVehicleChargingEquipment | enumeration (hub-curated; 5 codes) |
| `netex:powerRating` | ElectricVehicleChargingEquipment | xsd:decimal (kW; NeTEx MaximumPower is W) |
| `netex:connectorStandard` | ElectricVehicleChargingEquipment | enumeration PlugTypeEnumeration (16 codes) |
| `netex:location` | ElectricVehicleChargingEquipment | structured (Transmodel Point/Location) |
| `netex:freeRecharging` | ElectricVehicleChargingEquipment | xsd:boolean |
| `netex:reservationRequired` | ElectricVehicleChargingEquipment | xsd:boolean |
| `netex:reservationUrl` | ElectricVehicleChargingEquipment | xsd:anyURI |
| `netex:gridVoltage` | ElectricVehicleChargingEquipment | xsd:decimal (V) |
| `netex:currentType` | ElectricVehicleChargingEquipment | enumeration CurrentTypeEnumeration (4 codes) |
| `netex:powerCouplingType` | ElectricVehicleChargingEquipment | enumeration PowerCouplingTypeEnumeration (6 codes) |
| `netex:fuelType` | RefuellingEquipment | enumeration FuelTypeEnumeration (18 codes) |
| `netex:batteryCapacity` | BatteryEquipment | xsd:decimal (Wh) |
| `netex:batteryUsableCapacity` | BatteryEquipment | xsd:decimal (Wh) |
| `netex:nominalVoltage` | BatteryEquipment | xsd:decimal (V) |
| `netex:maximumChargingPower` | BatteryEquipment | xsd:decimal (W) |
| `netex:typeOfBatteryChemistry` | BatteryEquipment | classification reference |
| `netex:totalPower` | RechargingStation | xsd:decimal (W) |
| `netex:servedScheduledStopPoints` | RechargingPointAssignment | reference list (ScheduledStopPoint) |
| `netex:chargingVoltage` | RechargingEquipmentProfile | xsd:decimal (V) |
| `netex:profileMaximumChargingPower` | RechargingEquipmentProfile | xsd:decimal (W) |
| `netex:preparationDuration` | RechargingEquipmentProfile | xsd:duration |
| `netex:finalisationDuration` | RechargingEquipmentProfile | xsd:duration |
| `netex:profilePlugType` | RechargingEquipmentProfile | enumeration PlugTypeEnumeration (range → connectorStandard) |
| `netex:profileCurrentType` | RechargingEquipmentProfile | enumeration CurrentTypeEnumeration (range → currentType) |
| `netex:profilePowerCouplingType` | RechargingEquipmentProfile | enumeration PowerCouplingTypeEnumeration (range → powerCouplingType) |

## Code values (skos:Concept, dcterms:type "Code value", skos:broader <attribute>)

Each carries `skos:notation` with the verbatim NeTEx enumeration token.

- `connectorStandard` (PlugTypeEnumeration): undefined, type1, type2, type3, typeE, typeF, typeG, typeJ, combinedChargingSystem, ccsCombo1Plug, ccsCombo2Plug, tesla, nema5-20, avcon, CHAdeMO, shockproof
- `currentType` (CurrentTypeEnumeration): undefined, 1-PhaseAC, 3-PhaseAC, DC
- `powerCouplingType` (PowerCouplingTypeEnumeration): undefined, plug, pantographAbove, pantograph, induction, other
- `fuelType` (FuelTypeEnumeration): battery, biodiesel, diesel, dieselBatteryHybrid, electricContact, electricity, ethanol, hydrogen, liquidGas, tpg, methane, naturalGas, petrol, petrolBatteryHybrid, petrolLeaded, petrolUnleaded, none, other
- `availabilityStatus` (hub-curated; NeTEx static schema has no equipment availability — real-time status is a SIRI concern): available, occupied, reserved, outOfService, unknown

## Crosswalk mappings (#446) — DATEX II counterparts

The 5 preserved IRIs below are referenced verbatim by the crosswalk and MUST NOT
be renamed. The newly added entities/attributes/codes are not yet mapped (the
DATEX II subset only carries the 5 counterparts).

| NeTEx IRI | DATEX II counterpart |
| --- | --- |
| `netex:ElectricVehicleChargingEquipment` | `datex:ElectricVehicleChargingPoint` |
| `netex:availabilityStatus` | `datex:status` |
| `netex:powerRating` | `datex:power` |
| `netex:connectorStandard` | `datex:connectorType` |
| `netex:location` | `datex:location` |

`netex:ElectricVehicleChargingEquipment` and the other 5 entities are the
scheme's `skos:topConceptOf` / `skos:hasTopConcept`.
