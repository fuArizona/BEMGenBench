# EnergyPlus HVAC System Examples - Index

A pointer-only index: **no field lists and no copied values**. Each row names a real
EnergyPlus-shipped `ExampleFiles/*.idf` object to read live for one HVAC system
archetype, so the values cannot drift from the installed EnergyPlus version. The
rule "look up HVAC objects live" is in `SKILL.md` ("HVAC Objects - Mandatory Live
Lookup"); read that first.

**The index does not replace the live lookup.** Read the field grammar with
`/energyplus-schema <ClassName>` and the example object from the `ExampleFiles`
folder of the EnergyPlus installation (with `/energyplus-idf-examples` if that skill
is installed, otherwise open the file named below and search for the object name).
The index only shortcuts the choice of file. If your archetype is not listed, search
the `ExampleFiles` folder for the anchor class.

**Coverage is partial.** Only a few common archetypes are listed. A missing archetype
is not unsupported.

**How to use a row:** read the anchor object and the objects it references (coils,
fans, curves, branches, node names) in the source file, adapt them to the building,
and check every field against `/energyplus-schema <ClassName>`. The example is a
working system to adapt, not a set of values to copy blindly (capacities and flow
rates in particular).

---

## Index

| # | System archetype | Anchor class | Object name | Source file | Notes |
|---|---|---|---|---|---|
| 1 | Ideal Loads (scoping, early stage, parametric studies; no coil, fan or plant objects) | `ZoneHVAC:IdealLoadsAirSystem` | `ZONE 1 Ideal Loads` (five near-identical zones; any works) | `5Zone_IdealLoadsAirSystems_ReturnPlenum.idf` | Small, clean chain |
| 2 | Gas furnace + DX cooling (single-zone unitary) | `AirLoopHVAC:Unitary:Furnace:HeatCool` | `FurnaceAC1 Furnace with DX Cooling` | `House-2FurnaceAC-SequentialLoad.idf` | The file holds two near-identical systems (`FurnaceAC1`, `FurnaceAC2`) that share node names and schedules; a trace returns both, ignore the second. The zone-side objects (thermostat, `ZoneHVAC:EquipmentConnections`, equipment list, air terminal) connect only through the zone name, so read them directly in the file (search for `LIVING ZONE`) |
| 3 | Air-source heat pump (single zone) | `AirLoopHVAC:UnitaryHeatPump:AirToAir` | `DXAC Heat Pump 1` | `HeatPumpAuto.idf` | Full chain: both DX coils, performance curves, fan, outdoor-air system, branches. The backup coil in this file is gas (`Coil:Heating:Fuel`); for electric backup take `Coil:Heating:Electric` from another example. A heat pump without a supplemental heating coil can leave many unmet heating hours in a cold climate, so include one from the start. In a building with almost no cooling load, the autosized DX cooling coil can sit at its minimum capacity and give a recurring "coil frost/freeze" warning; this is harmless to the results |
| 4 | PTAC (packaged terminal, DX cooling + electric heat) | `ZoneHVAC:PackagedTerminalAirConditioner` | `Zone2PTAC` | `PackagedTerminalAirConditioner.idf` | PTAC + `Coil:Cooling:DX:SingleSpeed` + `Coil:Heating:Electric` + `Fan:SystemModel` + `OutdoorAir:Mixer` + curves; runs without Severe errors |
| 5 | Ground-source (water-to-air) heat pump | `AirLoopHVAC:UnitaryHeatPump:WaterToAir` | `Water-To-Air Heat Pump Unit 1` | `HeatPumpWaterToAirEquationFit.idf` | Five near-identical units share a condenser loop with a ground heat exchanger, so a trace is truncated; read the coils, curves and ground-heat-exchanger objects one by one. The absolute coil and flow sizes are for a large building; rescale them for a small one, or a "mass flow rate smaller than 25% of rated" warning recurs |
| 6 | Single zone without a unitary wrapper (bare `CoilSystem:Cooling:DX` + a separate heating coil on one scheduled supply-air setpoint, no terminal reheat) | `CoilSystem:Cooling:DX` | `DX Cooling Coil System ZN1` | `IndEvapCoolerRTUoffice.idf` | A DX cooling coil and a separate heating coil on the same setpoint node, with no unitary logic between them, can fight each other between the heating and cooling seasons (recurring frost/freeze warning). Use a unitary wrapper object unless a bare coil system is intended |

---

## Adding a row

1. Search the `ExampleFiles` folder of the installation for the anchor class.
2. Prefer a small example; a large commercial prototype file pulls in far more than needed.
3. Add the row after a model built from it has run in EnergyPlus, with the caveats found.
