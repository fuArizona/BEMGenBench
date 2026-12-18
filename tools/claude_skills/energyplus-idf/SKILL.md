---
name: energyplus-idf
description: Create or update EnergyPlus IDF (Input Data File) files. Use this skill whenever the user wants to create a new EnergyPlus model, modify an existing IDF file, add or change EnergyPlus objects (materials, constructions, zones, HVAC, schedules, outputs, thermostats, water heaters, infiltration, lighting, equipment, windows, etc.), fix simulation warnings by editing IDF parameters, or ask about EnergyPlus input syntax. Trigger for any request involving .idf file editing, EnergyPlus model building, or changing simulation inputs.
argument-hint: <idf_path> [description of changes or "new"]
allowed-tools: [Read, Edit, Write, Glob, Grep, Bash, Skill]
---

# EnergyPlus IDF Editor — v23.1

Create new IDF files from scratch or modify existing ones using precise, syntax-correct EnergyPlus input.
Object schemas in this skill are derived from the EnergyPlus 23.1 Input Data Dictionary (`Energy+.idd`, build 87ed9199d4).

## Usage

```
/energyplus-idf C:\path\to\model.idf  update water heater setpoint to 49C
/energyplus-idf C:\path\to\new.idf    new  simple one-zone office, Tucson AZ
```

Arguments (from `$ARGUMENTS`):
- **Argument 1** — path to the IDF file (may or may not exist yet)
- **Argument 2+** — what to create or change; if the word `new` appears, treat this as a creation request

---

## Step 1 — Determine mode

Parse `$ARGUMENTS`. Extract:
- `idf_path` — the file path
- `intent` — everything after the path

Check whether the file exists with Glob. If it exists → **UPDATE mode**. If not → **CREATE mode**.

---

## Step 2 — CREATE mode

When creating a new IDF:

1. Ask the user (or infer from the intent) for:
   - Location / climate (needed for `Site:Location` and design days)
   - Floor area and number of zones
   - HVAC type (gas furnace + DX cooling, heat pump, PTAC, ideal loads, etc.)
   - Fuel sources
   - Any special systems (water heater, lighting, plug loads, ventilation)

2. Build the IDF with all required sections in order (see **IDF Section Order** below).

3. Write the file with the Write tool.

4. Run the bundled syntax validator (see **Automated Syntax Validation** below) and fix any reported errors before proceeding.

5. Confirm the path and summarize what was created.

---

## Step 3 — UPDATE mode

When modifying an existing IDF:

1. Read the full IDF with the Read tool.
2. Identify every object that must be added, removed, or changed.
3. For each change, apply it with the Edit tool (prefer targeted edits over full rewrites).
4. After all edits, verify the changes with Read or Grep, then run the bundled syntax validator (see **Automated Syntax Validation** below) and fix any reported errors.
5. Summarize every change made and why.

### Targeted edit patterns

**Change a field value** — find the object by its unique name and replace just the field:
```
! Before
WaterHeater:Mixed,
  DHW Water Heater,   !- Name
  0.189,              !- Tank Volume {m3}
  Old Sched,          !- Setpoint Temperature Schedule Name

! After — change only the schedule name
  New Sched,          !- Setpoint Temperature Schedule Name
```

**Add a new object** — append after the last object of the same class, or before the `Output:` section if no peers exist.

**Remove an object** — delete from the class keyword through (and including) the terminating semicolon.

---

## IDF Syntax Rules

These rules apply to both CREATE and UPDATE operations:

- Every object ends with a **semicolon** on the last field line.
- Fields are separated by **commas**. A trailing comma on any non-last field line is required.
- Inline comments use `!-` (field annotation) or `!` (free comment).
- Object names are case-insensitive but preserve the case from the original file when editing.
- Numeric values use SI units unless the object definition specifies otherwise.
- Blank fields use a comma with no value: `  ,  !- optional field`.
- `Version` object must be the **first** non-comment object.
- All alpha fields are limited to 100 characters. Lines are limited to 500 characters.
- Fields marked `\required-field` must have a value; they cannot be left blank.
- Fields marked `\autosizable` accept the keyword `Autosize`.
- Fields marked `\autocalculatable` accept the keyword `Autocalculate`.
- Even if a field is optional, its comma placeholder must be included unless it is the last field.

### SI Unit Reference
| Quantity | Unit |
|---|---|
| Temperature | °C |
| Temperature difference | deltaC |
| Length | m |
| Area | m² |
| Volume | m³ |
| Power | W |
| Energy | J |
| Flow rate (air/fluid) | m³/s |
| Flow per area | m³/s-m² |
| Flow per person | m³/s-person |
| Mass flow | kg/s |
| Pressure | Pa |
| Density | kg/m³ |
| Conductivity | W/m-K |
| Thermal resistance | m²-K/W |
| U-factor | W/m²-K |
| Angle / azimuth | deg |
| Time zone | hr |
| Activity level | W/person |
| Lighting power density | W/m² |
| CO₂ generation | m³/s-W |

---

## IDF Section Order (for new files)

```
!-Generator  Manual
!-Option     SortedOrder

  Version, 23.1;

! ── Simulation Parameters ──────────────────────────
  SimulationControl, ...;
  Building, ...;
  Timestep, ...;
  RunPeriod, ...;
  HeatBalanceAlgorithm, ...;
  SurfaceConvectionAlgorithm:Inside, ...;
  SurfaceConvectionAlgorithm:Outside, ...;

! ── Location & Climate ─────────────────────────────
  Site:Location, ...;
  Site:WaterMainsTemperature, ...;
  SizingPeriod:DesignDay, ... (heating);
  SizingPeriod:DesignDay, ... (cooling);

! ── Schedules ──────────────────────────────────────
  ScheduleTypeLimits, ...;
  Schedule:Compact, ... (occupancy);
  Schedule:Compact, ... (lighting);
  Schedule:Compact, ... (equipment);
  Schedule:Compact, ... (thermostat heating setpoint);
  Schedule:Compact, ... (thermostat cooling setpoint);
  Schedule:Compact, ... (DHW setpoint);
  Schedule:Compact, ... (activity level);

! ── Materials & Constructions ──────────────────────
  Material, ...;
  Material:NoMass, ...;
  Material:AirGap, ...;
  WindowMaterial:SimpleGlazingSystem, ...;
  Construction, ...;

! ── Geometry ───────────────────────────────────────
  GlobalGeometryRules, ...;
  Zone, ...;
  BuildingSurface:Detailed, ...;
  FenestrationSurface:Detailed, ...;

! ── Internal Gains ─────────────────────────────────
  People, ...;
  Lights, ...;
  ElectricEquipment, ...;
  GasEquipment, ...;
  HotWaterEquipment, ...;
  OtherEquipment, ...;

! ── Infiltration & Ventilation ─────────────────────
  ZoneInfiltration:DesignFlowRate, ...;
  DesignSpecification:OutdoorAir, ...;
  ZoneVentilation:DesignFlowRate, ...;

! ── HVAC ───────────────────────────────────────────
  ZoneControl:Thermostat, ...;
  ThermostatSetpoint:DualSetpoint, ...;
  (sizing, system, coil objects)

! ── Water Heating ──────────────────────────────────
  WaterHeater:Mixed, ...;

! ── Output Requests ────────────────────────────────
  Output:VariableDictionary, IDF;
  OutputControl:Table:Style, HTML;
  Output:Table:SummaryReports, AllSummary;
  Output:Variable, *, Zone Mean Air Temperature, Hourly;
  Output:Meter, Electricity:Facility, Monthly;
  Output:Diagnostics, ...;
```

---

## Object Reference (EnergyPlus 23.1 IDD)

Each entry shows: field ID, field name, type, choices/constraints, default, and required status.
`[R]` = `\required-field`, `[AS]` = `\autosizable`, `[AC]` = `\autocalculatable`.

---

### Version
`unique-object`

| Field | Name | Type | Default |
|---|---|---|---|
| A1 | Version Identifier | alpha | 23.1 |

---

### SimulationControl
`unique-object` · `min-fields: 7`

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 | Do Zone Sizing Calculation | choice | Yes, No | No |
| A2 | Do System Sizing Calculation | choice | Yes, No | No |
| A3 | Do Plant Sizing Calculation | choice | Yes, No | No |
| A4 | Run Simulation for Sizing Periods | choice | Yes, No | Yes |
| A5 | Run Simulation for Weather File Run Periods | choice | Yes, No | Yes |
| A6 | Do HVAC Sizing Simulation for Sizing Periods | choice | Yes, No | — |
| N1 | Maximum Number of HVAC Sizing Simulation Passes | integer | — | — |

---

### Building
`unique-object` · `required-object` · `min-fields: 8`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 | Name | alpha | — | NONE |
| N1 | North Axis | real | deg | 0.0 |
| A2 | Terrain | choice | Country, Suburbs, City, Ocean, Urban | Suburbs |
| N2 | Loads Convergence Tolerance Value | real | W · (0, 0.5] | 0.04 |
| N3 | Temperature Convergence Tolerance Value | real | deltaC · (0, 0.5] | 0.4 |
| A3 | Solar Distribution | choice | MinimalShadowing, FullExterior, FullInteriorAndExterior, FullExteriorWithReflections, FullInteriorAndExteriorWithReflections | FullExterior |
| N4 | Maximum Number of Warmup Days | integer | >0 | 25 |
| N5 | Minimum Number of Warmup Days | integer | >0 | 1 |

---

### Timestep
`unique-object` · `format: singleLine`

| Field | Name | Type | Range | Default |
|---|---|---|---|---|
| N1 | Number of Timesteps per Hour | integer | 1–60 | 6 |

---

### Site:Location
`unique-object` · `min-fields: 5`

| Field | Name | Type | Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| N1 | Latitude | real | deg · −90 to +90 | 0.0 |
| N2 | Longitude | real | deg · −180 to +180 | 0.0 |
| N3 | Time Zone | real | hr · −12 to +14 | 0.0 |
| N4 | Elevation | real | m · −300 to <8900 | 0.0 |

---

### SizingPeriod:DesignDay

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| N1 [R] | Month | integer | 1–12 | — |
| N2 [R] | Day of Month | integer | 1–31 | — |
| A2 [R] | Day Type | choice | Sunday, Monday, …, Holiday, SummerDesignDay, WinterDesignDay, CustomDay1, CustomDay2 | — |
| N3 | Maximum Dry-Bulb Temperature | real | C · −90 to 70 | — |
| N4 | Daily Dry-Bulb Temperature Range | real | deltaC · ≥0 | 0 |
| A3 | Dry-Bulb Temperature Range Modifier Type | choice | MultiplierSchedule, DifferenceSchedule, TemperatureProfileSchedule, DefaultMultipliers | DefaultMultipliers |
| A4 | Dry-Bulb Temperature Range Modifier Day Schedule Name | object-list | — | — |
| A5 | Humidity Condition Type | choice | WetBulb, DewPoint, HumidityRatio, Enthalpy, RelativeHumiditySchedule, WetBulbProfileMultiplierSchedule, WetBulbProfileDifferenceSchedule, WetBulbProfileDefaultMultipliers | WetBulb |
| N5 | Wetbulb or DewPoint at Maximum Dry-Bulb | real | C | — |
| A6 | Humidity Condition Day Schedule Name | object-list | — | — |
| N6 | Humidity Ratio at Maximum Dry-Bulb | real | kgWater/kgDryAir | — |
| N7 | Enthalpy at Maximum Dry-Bulb | real | J/kg | — |
| N8 | Daily Wet-Bulb Temperature Range | real | deltaC | — |
| N9 | Barometric Pressure | real | Pa · 31000–120000 | — |
| N10 [R] | Wind Speed | real | m/s · 0–40 | — |
| N11 [R] | Wind Direction | real | deg · 0–360 | — |
| A7 | Rain Indicator | choice | Yes, No | No |
| A8 | Snow Indicator | choice | Yes, No | No |
| A9 | Daylight Saving Time Indicator | choice | Yes, No | No |
| A10 | Solar Model Indicator | choice | ASHRAEClearSky, ZhangHuang, Schedule, ASHRAETau, ASHRAETau2017 | ASHRAEClearSky |
| A11 | Beam Solar Day Schedule Name | object-list | — | — |
| A12 | Diffuse Solar Day Schedule Name | object-list | — | — |
| N12 | ASHRAE Clear Sky Optical Depth for Beam Irradiance (taub) | real | dimensionless · 0–1.2 | 0 |
| N13 | ASHRAE Clear Sky Optical Depth for Diffuse Irradiance (taud) | real | dimensionless · 0–3 | 0 |
| N14 | Sky Clearness | real | 0–1.2 | 0.0 |
| N15 | Maximum Number Warmup Days | integer | — | — |
| A13 | Begin Environment Reset Mode | choice | FullResetAtBeginEnvironment | — |

---

### RunPeriod
`min-fields: 7`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| N1 [R] | Begin Month | integer | 1–12 | — |
| N2 [R] | Begin Day of Month | integer | 1–31 | — |
| N3 | Begin Year | integer | — | — |
| N4 [R] | End Month | integer | 1–12 | — |
| N5 [R] | End Day of Month | integer | 1–31 | — |
| N6 | End Year | integer | — | — |
| A2 | Day of Week for Start Day | choice | Sunday, Monday, Tuesday, Wednesday, Thursday, Friday, Saturday | — |
| A3 | Use Weather File Holidays and Special Days | choice | Yes, No | Yes |
| A4 | Use Weather File Daylight Saving Period | choice | Yes, No | Yes |
| A5 | Apply Weekend Holiday Rule | choice | Yes, No | No |
| A6 | Use Weather File Rain Indicators | choice | Yes, No | Yes |
| A7 | Use Weather File Snow Indicators | choice | Yes, No | Yes |
| A8 | Treat Weather as Actual | choice | Yes, No | No |
| A9 | First Hour Interpolation Starting Values | choice | Hour1, Hour24 | Hour24 |

---

### Site:WaterMainsTemperature

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 [R] | Calculation Method | choice | Schedule, Correlation, CorrelationFromWeatherFile | CorrelationFromWeatherFile |
| A2 | Temperature Schedule Name | object-list | — | — |
| N1 | Annual Average Outdoor Air Temperature | real | C | — |
| N2 | Maximum Difference In Monthly Average Outdoor Air Temperatures | real | deltaC · ≥0 | — |

---

### ScheduleTypeLimits

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| N1 | Lower Limit Value | real | — | — |
| N2 | Upper Limit Value | real | — | — |
| A2 | Numeric Type | choice | Continuous, Discrete | — |
| A3 | Unit Type | choice | Dimensionless, Temperature, DeltaTemperature, PrecipitationRate, Angle, ConvectionCoefficient, ActivityLevel, Velocity, Capacity, Power, Availability, Percent, Control, Mode | Dimensionless |

---

### Schedule:Compact
`min-fields: 5` · `extensible:1` · `format: compactSchedule`

| Field | Name | Notes |
|---|---|---|
| A1 [R] | Name | — |
| A2 | Schedule Type Limits Name | object-list |
| A3+ | Field N | Extensible keyword/value pairs: `Through: MM/DD`, `For: <DayType>`, `Until: HH:MM, <value>`, `Interpolate: Yes/No` |

**Common day-type keywords for `For:`**: `AllDays`, `Weekdays`, `Weekends`, `AllOtherDays`, `Sunday`–`Saturday`, `Holiday`, `SummerDesignDay`, `WinterDesignDay`, `CustomDay1`, `CustomDay2`

---

### Schedule:Day:Hourly
`min-fields: 26`

| Field | Name | Type | Default |
|---|---|---|---|
| A1 [R] | Name | alpha | — |
| A2 | Schedule Type Limits Name | object-list | — |
| N1–N24 | Hour 1–24 | real | 0 |

---

### Schedule:Week:Compact
`min-fields: 3` · `extensible:2`

| Field | Name | Notes |
|---|---|---|
| A1 [R] | Name | — |
| A2 [R] | DayType List 1 | choice: AllDays, AllOtherDays, Weekdays, Weekends, Sunday–Saturday, Holiday, SummerDesignDay, WinterDesignDay, CustomDay1, CustomDay2 |
| A3 [R] | Schedule:Day Name 1 | object-list |
| A4, A5 … | DayType List N / Schedule:Day Name N | extensible pairs |

---

### Schedule:Year
`min-fields: 7` · `extensible:5` (up to 13 week-schedule spans)

| Field | Name | Type |
|---|---|---|
| A1 [R] | Name | alpha |
| A2 | Schedule Type Limits Name | object-list |
| A3 [R] | Schedule:Week Name 1 | object-list |
| N1 [R] | Start Month 1 | integer 1–12 |
| N2 [R] | Start Day 1 | integer 1–31 |
| N3 [R] | End Month 1 | integer 1–12 |
| N4 [R] | End Day 1 | integer 1–31 |
| A4+, N5+… | Additional week spans (extensible, up to 13 total) | — |

---

### Material
`min-fields: 6`

| Field | Name | Type | Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Roughness | choice | VeryRough, Rough, MediumRough, MediumSmooth, Smooth, VerySmooth | — |
| N1 [R] | Thickness | real | m · >0 | — |
| N2 [R] | Conductivity | real | W/m-K · >0 | — |
| N3 [R] | Density | real | kg/m³ · >0 | — |
| N4 [R] | Specific Heat | real | J/kg-K · ≥100 | — |
| N5 | Thermal Absorptance | real | (0, 0.99999] | 0.9 |
| N6 | Solar Absorptance | real | 0–1 | 0.7 |
| N7 | Visible Absorptance | real | 0–1 | 0.7 |

---

### Material:NoMass
`min-fields: 3`

| Field | Name | Type | Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Roughness | choice | VeryRough, Rough, MediumRough, MediumSmooth, Smooth, VerySmooth | — |
| N1 [R] | Thermal Resistance | real | m²-K/W · ≥0.001 | — |
| N2 | Thermal Absorptance | real | (0, 0.99999] | 0.9 |
| N3 | Solar Absorptance | real | 0–1 | 0.7 |
| N4 | Visible Absorptance | real | 0–1 | 0.7 |

---

### Material:AirGap
`min-fields: 2`

| Field | Name | Type | Range |
|---|---|---|---|
| A1 [R] | Name | alpha | — |
| N1 [R] | Thermal Resistance | real | m²-K/W · >0 |

---

### WindowMaterial:SimpleGlazingSystem
`min-fields: 3`

| Field | Name | Type | Range |
|---|---|---|---|
| A1 [R] | Name | alpha | — |
| N1 [R] | U-Factor | real | W/m²-K · >0 |
| N2 [R] | Solar Heat Gain Coefficient | real | (0, 1) |
| N3 | Visible Transmittance | real | (0, 1) |

---

### WindowMaterial:Glazing
`min-fields: 14`

| Field | Name | Type | Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Optical Data Type | choice | SpectralAverage, Spectral, BSDF, SpectralAndAngle | — |
| A3 | Window Glass Spectral Data Set Name | object-list | — | — |
| N1 [R] | Thickness | real | m · >0 | — |
| N2 | Solar Transmittance at Normal Incidence | real | 0–1 | — |
| N3 | Front Side Solar Reflectance at Normal Incidence | real | 0–1 | — |
| N4 | Back Side Solar Reflectance at Normal Incidence | real | 0–1 | — |
| N5 | Visible Transmittance at Normal Incidence | real | 0–1 | — |
| N6 | Front Side Visible Reflectance at Normal Incidence | real | 0–1 | — |
| N7 | Back Side Visible Reflectance at Normal Incidence | real | 0–1 | — |
| N8 | Infrared Transmittance at Normal Incidence | real | 0–1 | 0.0 |
| N9 | Front Side Infrared Hemispherical Emissivity | real | (0, 1) | 0.84 |
| N10 | Back Side Infrared Hemispherical Emissivity | real | (0, 1) | 0.84 |
| N11 | Conductivity | real | W/m-K · >0 | 0.9 |
| N12 | Dirt Correction Factor for Solar and Visible Transmittance | real | (0, 1] | 1.0 |
| A4 | Solar Diffusing | choice | No, Yes | No |
| N13 | Young's modulus | real | Pa · >0 | 7.2e10 |
| N14 | Poisson's ratio | real | (0, 1) | 0.22 |

---

### WindowMaterial:Gas
`min-fields: 3`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Gas Type | choice | Air, Argon, Krypton, Xenon, Custom | — |
| N1 [R] | Thickness | real | m · >0 | — |
| N2–N12 | Conductivity/Viscosity/Specific Heat coefficients A/B/C, Molecular Weight, Specific Heat Ratio | real | (used only for Custom gas type) | — |

---

### Construction

| Field | Name | Type |
|---|---|---|
| A1 [R] | Name | alpha |
| A2 [R] | Outside Layer | object-list (Material name) |
| A3–A11 | Layer 2–10 | object-list (inner to inner, up to 10 total layers) |

---

### GlobalGeometryRules
`required-object` · `unique-object`

| Field | Name | Type | Keys |
|---|---|---|---|
| A1 [R] | Starting Vertex Position | choice | UpperLeftCorner, LowerLeftCorner, UpperRightCorner, LowerRightCorner |
| A2 [R] | Vertex Entry Direction | choice | Counterclockwise, Clockwise |
| A3 [R] | Coordinate System | choice | Relative, World |
| A4 | Daylighting Reference Point Coordinate System | choice | Relative, World | (default Relative) |
| A5 | Rectangular Surface Coordinate System | choice | Relative, World | (default Relative) |

---

### Zone
`min-fields: 2`

| Field | Name | Type | Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| N1 | Direction of Relative North | real | deg | 0 |
| N2 | X Origin | real | m | 0 |
| N3 | Y Origin | real | m | 0 |
| N4 | Z Origin | real | m | 0 |
| N5 | Type | integer | 1 (only valid value) | 1 |
| N6 | Multiplier | integer | ≥1 | 1 |
| N7 [AC] | Ceiling Height | real | m | autocalculate |
| N8 [AC] | Volume | real | m³ | autocalculate |
| N9 [AC] | Floor Area | real | m² | autocalculate |
| A2 | Zone Inside Convection Algorithm | choice | Simple, TARP, CeilingDiffuser, AdaptiveConvectionAlgorithm, TrombeWall, ASTMC1340 | — |
| A3 | Zone Outside Convection Algorithm | choice | SimpleCombined, TARP, DOE-2, MoWiTT, AdaptiveConvectionAlgorithm | — |
| A4 | Part of Total Floor Area | choice | Yes, No | Yes |

---

### BuildingSurface:Detailed
`min-fields: 20` · `format: vertices` · `extensible:3`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Surface Type | choice | Floor, Wall, Ceiling, Roof | — |
| A3 [R] | Construction Name | object-list | — | — |
| A4 [R] | Zone Name | object-list | — | — |
| A5 | Space Name | object-list | — | — |
| A6 [R] | Outside Boundary Condition | choice | Adiabatic, Surface, Zone, Outdoors, Foundation, Ground, GroundFCfactorMethod, OtherSideCoefficients, OtherSideConditionsModel, GroundSlabPreprocessorAverage, GroundSlabPreprocessorCore, GroundSlabPreprocessorPerimeter, GroundBasementPreprocessorAverageWall, GroundBasementPreprocessorAverageFloor, GroundBasementPreprocessorUpperWall, GroundBasementPreprocessorLowerWall | — |
| A7 | Outside Boundary Condition Object | object-list | (required when A6=Surface or Zone) | — |
| A8 | Sun Exposure | choice | SunExposed, NoSun | SunExposed |
| A9 | Wind Exposure | choice | WindExposed, NoWind | WindExposed |
| N1 [AC] | View Factor to Ground | real | 0–1 | autocalculate |
| N2 [AC] | Number of Vertices | integer | ≥3 | autocalculate |
| N3–N65+ | Vertex X/Y/Z Coordinates | real | m (groups of 3, extensible) | — |

---

### FenestrationSurface:Detailed
`min-fields: 18` · `format: vertices`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Surface Type | choice | Window, Door, GlassDoor, TubularDaylightDome, TubularDaylightDiffuser | — |
| A3 [R] | Construction Name | object-list | — | — |
| A4 [R] | Building Surface Name | object-list | — | — |
| A5 | Outside Boundary Condition Object | object-list | — | — |
| N1 [AC] | View Factor to Ground | real | 0–1 | autocalculate |
| A6 | Frame and Divider Name | object-list | — | — |
| N2 | Multiplier | real | ≥1 | 1.0 |
| N3 [AC] | Number of Vertices | integer | 3–4 | autocalculate |
| N4–N15 | Vertex 1–4 X/Y/Z Coordinates | real | m | — |

---

### Shading:Site:Detailed / Shading:Building:Detailed
`min-fields: 12` · `format: vertices` · `extensible:3`

| Field | Name | Type | Default |
|---|---|---|---|
| A1 [R] | Name | alpha | — |
| A2 | Transmittance Schedule Name | object-list | — |
| N1 [AC] | Number of Vertices | integer ≥3 | autocalculate |
| N2+ | Vertex X/Y/Z Coordinates | real m (extensible groups of 3) | — |

---

### ShadingProperty:Reflectance
`min-fields: 3`

| Field | Name | Type | Range | Default |
|---|---|---|---|---|
| A1 [R] | Shading Surface Name | object-list | — | — |
| N1 | Diffuse Solar Reflectance of Unglazed Part | real | 0–1 | 0.2 |
| N2 | Diffuse Visible Reflectance of Unglazed Part | real | 0–1 | 0.2 |
| N3 | Fraction of Shading Surface That Is Glazed | real | 0–1 | 0.0 |
| A2 | Glazing Construction Name | object-list | — | — |

---

### People
`min-fields: 10`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A3 [R] | Number of People Schedule Name | object-list | — | — |
| A4 | Number of People Calculation Method | choice | People, People/Area, Area/Person | People |
| N1 | Number of People | real | ≥0 | — |
| N2 | People per Floor Area | real | person/m² · ≥0 | — |
| N3 | Floor Area per Person | real | m²/person · ≥0 | — |
| N4 | Fraction Radiant | real | 0–1 | 0.3 |
| N5 [AC] | Sensible Heat Fraction | real | 0–1 | autocalculate |
| A5 [R] | Activity Level Schedule Name | object-list | (W/person) | — |
| N6 | Carbon Dioxide Generation Rate | real | m³/s-W · 0–3.82E-7 | 3.82E-8 |
| A6 | Enable ASHRAE 55 Comfort Warnings | choice | Yes, No | No |
| A7 | Mean Radiant Temperature Calculation Type | choice | ZoneAveraged, SurfaceWeighted, AngleFactor | ZoneAveraged |
| A8 | Surface Name/Angle Factor List Name | object-list | — | — |
| A9 | Work Efficiency Schedule Name | object-list | — | — |
| A10 | Clothing Insulation Calculation Method | choice | ClothingInsulationSchedule, DynamicClothingModelASHRAE55, CalculationMethodSchedule | ClothingInsulationSchedule |
| A11 | Clothing Insulation Calculation Method Schedule Name | object-list | — | — |
| A12 | Clothing Insulation Schedule Name | object-list | — | — |
| A13 | Air Velocity Schedule Name | object-list | — | — |
| A14–A20 | Thermal Comfort Model 1–7 Type | choice | Fanger, Pierce, KSU, AdaptiveASH55, AdaptiveCEN15251, CoolingEffectASH55, AnkleDraftASH55 | — |

---

### Lights
`min-fields: 11`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A3 [R] | Schedule Name | object-list | — | — |
| A4 | Design Level Calculation Method | choice | LightingLevel, Watts/Area, Watts/Person | LightingLevel |
| N1 | Lighting Level | real | W · ≥0 | — |
| N2 | Watts per Zone Floor Area | real | W/m² · ≥0 | — |
| N3 | Watts per Person | real | W/person · ≥0 | — |
| N4 | Return Air Fraction | real | 0–1 | 0 |
| N5 | Fraction Radiant | real | 0–1 | 0 |
| N6 | Fraction Visible | real | 0–1 | 0 |
| N7 | Fraction Replaceable | real | 0–1 | 1.0 |
| A5 | End-Use Subcategory | alpha | — | General |
| A6 | Return Air Fraction Calculated from Plenum Temperature | choice | Yes, No | No |
| N8 | Return Air Fraction Function of Plenum Temperature Coefficient 1 | real | ≥0 | 0.0 |
| N9 | Return Air Fraction Function of Plenum Temperature Coefficient 2 | real | 1/K · ≥0 | 0.0 |
| A7 | Return Air Heat Gain Node Name | node | — | — |
| A8 | Exhaust Air Heat Gain Node Name | node | — | — |

---

### ElectricEquipment
`min-fields: 10`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A3 [R] | Schedule Name | object-list | — | — |
| A4 | Design Level Calculation Method | choice | EquipmentLevel, Watts/Area, Watts/Person | EquipmentLevel |
| N1 | Design Level | real | W · ≥0 | — |
| N2 | Watts per Zone Floor Area | real | W/m² · ≥0 | — |
| N3 | Watts per Person | real | W/person · ≥0 | — |
| N4 | Fraction Latent | real | 0–1 | 0 |
| N5 | Fraction Radiant | real | 0–1 | 0 |
| N6 | Fraction Lost | real | 0–1 | 0 |
| A5 | End-Use Subcategory | alpha | — | General |

---

### GasEquipment
`min-fields: 10`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A3 [R] | Schedule Name | object-list | — | — |
| A4 | Design Level Calculation Method | choice | EquipmentLevel, Watts/Area, Watts/Person, Power/Area, Power/Person | EquipmentLevel |
| N1 | Design Level | real | W · ≥0 | — |
| N2 | Power per Zone Floor Area | real | W/m² · ≥0 | — |
| N3 | Power per Person | real | W/person · ≥0 | — |
| N4 | Fraction Latent | real | 0–1 | 0 |
| N5 | Fraction Radiant | real | 0–1 | 0 |
| N6 | Fraction Lost | real | 0–1 | 0 |
| N7 | Carbon Dioxide Generation Rate | real | m³/s-W · 0–4E-7 | 0.0 |
| A5 | End-Use Subcategory | alpha | — | General |

---

### HotWaterEquipment
`min-fields: 10`

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A3 [R] | Schedule Name | object-list | — | — |
| A4 | Design Level Calculation Method | choice | EquipmentLevel, Watts/Area, Watts/Person, Power/Area, Power/Person | EquipmentLevel |
| N1 | Design Level | real | W · ≥0 | — |
| N2 | Power per Zone Floor Area | real | W/m² · ≥0 | — |
| N3 | Power per Person | real | W/person · ≥0 | — |
| N4 | Fraction Latent | real | 0–1 | 0 |
| N5 | Fraction Radiant | real | 0–1 | 0 |
| N6 | Fraction Lost | real | 0–1 | 0 |
| A5 | End-Use Subcategory | alpha | — | General |

---

### OtherEquipment
`min-fields: 11`

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Fuel Type | choice | None, Electricity, NaturalGas, Propane, FuelOilNo1, FuelOilNo2, Diesel, Gasoline, Coal, OtherFuel1, OtherFuel2, Steam, DistrictHeating, DistrictCooling | None |
| A3 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A4 [R] | Schedule Name | object-list | — | — |
| A5 | Design Level Calculation Method | choice | EquipmentLevel, Watts/Area, Watts/Person, Power/Area, Power/Person | EquipmentLevel |
| N1 | Design Level | real | W | — |
| N2 | Power per Zone Floor Area | real | W/m² | — |
| N3 | Power per Person | real | W/person | — |
| N4 | Fraction Latent | real | 0–1 | 0 |
| N5 | Fraction Radiant | real | 0–1 | 0 |
| N6 | Fraction Lost | real | 0–1 | 0 |
| N7 | Carbon Dioxide Generation Rate | real | m³/s-W · 0–4E-7 | 0.0 |
| A6 | End-Use Subcategory | alpha | — | General |

---

### ZoneInfiltration:DesignFlowRate
`min-fields: 12`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A3 | Schedule Name | object-list | — | — |
| A4 | Design Flow Rate Calculation Method | choice | Flow/Zone, Flow/Area, Flow/ExteriorArea, Flow/ExteriorWallArea, AirChanges/Hour | Flow/Zone |
| N1 | Design Flow Rate | real | m³/s · ≥0 | — |
| N2 | Flow Rate per Floor Area | real | m³/s-m² · ≥0 | — |
| N3 | Flow Rate per Exterior Surface Area | real | m³/s-m² · ≥0 | — |
| N4 | Air Changes per Hour | real | 1/hr · ≥0 | — |
| N5 | Constant Term Coefficient | real | — | 1 |
| N6 | Temperature Term Coefficient | real | — | 0 |
| N7 | Velocity Term Coefficient | real | — | 0 |
| N8 | Velocity Squared Term Coefficient | real | — | 0 |

---

### ZoneVentilation:DesignFlowRate
`min-fields: 15`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 [R] | Zone or ZoneList or Space or SpaceList Name | object-list | — | — |
| A3 | Schedule Name | object-list | — | — |
| A4 | Design Flow Rate Calculation Method | choice | Flow/Zone, Flow/Area, Flow/Person, AirChanges/Hour | Flow/Zone |
| N1 | Design Flow Rate | real | m³/s · ≥0 | — |
| N2 | Flow Rate per Floor Area | real | m³/s-m² · ≥0 | — |
| N3 | Flow Rate per Person | real | m³/s-person · ≥0 | — |
| N4 | Air Changes per Hour | real | 1/hr · ≥0 | — |
| A5 | Ventilation Type | choice | Natural, Intake, Exhaust, Balanced | Natural |
| N5 | Fan Pressure Rise | real | Pa · ≥0 | 0 |
| N6 | Fan Total Efficiency | real | >0 | 1 |
| N7 | Constant Term Coefficient | real | — | 1 |
| N8 | Temperature Term Coefficient | real | — | 0 |
| N9 | Velocity Term Coefficient | real | — | 0 |
| N10 | Velocity Squared Term Coefficient | real | — | 0 |
| N11 | Minimum Indoor Temperature | real | C · −100–100 | −100 |
| A6 | Minimum Indoor Temperature Schedule Name | object-list | — | — |
| N12 | Maximum Indoor Temperature | real | C · −100–100 | 100 |
| A7 | Maximum Indoor Temperature Schedule Name | object-list | — | — |
| N13 | Delta Temperature | real | deltaC · ≥−100 | −100 |
| A8 | Delta Temperature Schedule Name | object-list | — | — |
| N14 | Minimum Outdoor Temperature | real | C · −100–100 | −100 |
| A9 | Minimum Outdoor Temperature Schedule Name | object-list | — | — |
| N15 | Maximum Outdoor Temperature | real | C · −100–100 | 100 |
| A10 | Maximum Outdoor Temperature Schedule Name | object-list | — | — |
| N16 | Maximum Wind Speed | real | m/s · 0–40 | 40 |

---

### DesignSpecification:OutdoorAir
`min-fields: 1`

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 | Outdoor Air Method | choice | Flow/Person, Flow/Area, Flow/Zone, AirChanges/Hour, Sum, Maximum, IndoorAirQualityProcedure, ProportionalControlBasedOnDesignOccupancy, ProportionalControlBasedOnOccupancySchedule | Flow/Person |
| N1 | Outdoor Air Flow per Person | real | m³/s-person · ≥0 | 0.00944 |
| N2 | Outdoor Air Flow per Zone Floor Area | real | m³/s-m² · ≥0 | 0.0 |
| N3 | Outdoor Air Flow per Zone | real | m³/s · ≥0 | 0.0 |
| N4 | Outdoor Air Flow Air Changes per Hour | real | 1/hr · ≥0 | 0.0 |
| A3 | Outdoor Air Schedule Name | object-list | — | — |
| A4 | Proportional Control Minimum Outdoor Air Flow Rate Schedule Name | object-list | — | — |

---

### ZoneControl:Thermostat

| Field | Name | Type | Keys |
|---|---|---|---|
| A1 [R] | Name | alpha | — |
| A2 [R] | Zone or ZoneList Name | object-list | — |
| A3 [R] | Control Type Schedule Name | object-list | — |
| A4 [R] | Control 1 Object Type | choice | ThermostatSetpoint:SingleHeating, ThermostatSetpoint:SingleCooling, ThermostatSetpoint:SingleHeatingOrCooling, ThermostatSetpoint:DualSetpoint |
| A5 [R] | Control 1 Name | object-list | — |
| A6–A11 | Control 2–4 Object Type / Name | choice + object-list | (additional controls if schedule has multiple values) |
| N1 | Temperature Difference Between Cutout And Setpoint | real | deltaC · ≥0 | 0.0 |

---

### ThermostatSetpoint:SingleHeating / :SingleCooling

| Field | Name | Type |
|---|---|---|
| A1 [R] | Name | alpha |
| A2 | Setpoint Temperature Schedule Name | object-list |

---

### ThermostatSetpoint:DualSetpoint

| Field | Name | Type |
|---|---|---|
| A1 [R] | Name | alpha |
| A2 | Heating Setpoint Temperature Schedule Name | object-list |
| A3 | Cooling Setpoint Temperature Schedule Name | object-list |

---

### WaterHeater:Mixed

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| N1 [AS] | Tank Volume | real | m³ · ≥0 | 0.0 |
| A2 [R] | Setpoint Temperature Schedule Name | object-list | — | — |
| N2 | Deadband Temperature Difference | real | deltaC · ≥0 | 0.0 |
| N3 | Maximum Temperature Limit | real | C | — |
| A3 | Heater Control Type | choice | Cycle, Modulate | Cycle |
| N4 [AS] | Heater Maximum Capacity | real | W · ≥0 | — |
| N5 | Heater Minimum Capacity | real | W · ≥0 | — |
| N6 | Heater Ignition Minimum Flow Rate | real | m³/s · ≥0 | 0.0 |
| N7 | Heater Ignition Delay | real | s · ≥0 | 0.0 |
| A4 [R] | Heater Fuel Type | choice | Electricity, NaturalGas, Propane, FuelOilNo1, FuelOilNo2, Coal, Diesel, Gasoline, OtherFuel1, OtherFuel2, Steam, DistrictHeating | — |
| N8 [R] | Heater Thermal Efficiency | real | (0, 1] | — |
| A5 | Part Load Factor Curve Name | object-list | — | — |
| N9 | Off Cycle Parasitic Fuel Consumption Rate | real | W · ≥0 | 0.0 |
| A6 | Off Cycle Parasitic Fuel Type | choice | (same as A4) | — |
| N10 | Off Cycle Parasitic Heat Fraction to Tank | real | 0–1 | 0.0 |
| N11 | On Cycle Parasitic Fuel Consumption Rate | real | W · ≥0 | 0.0 |
| A7 | On Cycle Parasitic Fuel Type | choice | (same as A4) | — |
| N12 | On Cycle Parasitic Heat Fraction to Tank | real | 0–1 | 0.0 |
| A8 [R] | Ambient Temperature Indicator | choice | Schedule, Zone, Outdoors | — |
| A9 | Ambient Temperature Schedule Name | object-list | (required when A8=Schedule) | — |
| A10 | Ambient Temperature Zone Name | object-list | (required when A8=Zone) | — |
| A11 | Ambient Temperature Outdoor Air Node Name | node | (required when A8=Outdoors) | — |
| N13 | Off Cycle Loss Coefficient to Ambient Temperature | real | W/K · ≥0 | — |
| N14 | Off Cycle Loss Fraction to Zone | real | 0–1 | 1.0 |
| N15 | On Cycle Loss Coefficient to Ambient Temperature | real | W/K · ≥0 | — |
| N16 | On Cycle Loss Fraction to Zone | real | 0–1 | 1.0 |
| N17 | Peak Use Flow Rate | real | m³/s · ≥0 | — |
| A12 | Use Flow Rate Fraction Schedule Name | object-list | — | — |
| A13 | Cold Water Supply Temperature Schedule Name | object-list | — | — |
| A14 | Use Side Inlet Node Name | node | — | — |
| A15 | Use Side Outlet Node Name | node | — | — |
| N18 | Use Side Effectiveness | real | 0–1 | 1.0 |
| A16 | Source Side Inlet Node Name | node | — | — |
| A17 | Source Side Outlet Node Name | node | — | — |
| N19 | Source Side Effectiveness | real | (0, 1] | 1.0 |
| N20 [AS] | Use Side Design Flow Rate | real | m³/s · ≥0 | autosize |
| N21 [AS] | Source Side Design Flow Rate | real | m³/s · ≥0 | autosize |
| N22 | Indirect Water Heating Recovery Time | real | hr · >0 | 1.5 |
| A18 | Source Side Flow Control Mode | choice | StorageTank, IndirectHeatPrimarySetpoint, IndirectHeatAlternateSetpoint | IndirectHeatPrimarySetpoint |
| A19 | Indirect Alternate Setpoint Temperature Schedule Name | object-list | — | — |
| A20 | End-Use Subcategory | alpha | — | General |

---

### WaterHeater:Stratified

| Field | Name | Type | Keys / Range | Default |
|---|---|---|---|---|
| A1 [R] | Name | alpha | — | — |
| A2 | End-Use Subcategory | alpha | — | General |
| N1 [AS,R] | Tank Volume | real | m³ · >0 | — |
| N2 [AS,R] | Tank Height | real | m · >0 | — |
| A3 | Tank Shape | choice | VerticalCylinder, HorizontalCylinder, Other | VerticalCylinder |
| N3 | Tank Perimeter | real | m · ≥0 | — |
| N4 | Maximum Temperature Limit | real | C | — |
| A4 | Heater Priority Control | choice | MasterSlave, Simultaneous | MasterSlave |
| A5 [R] | Heater 1 Setpoint Temperature Schedule Name | object-list | — | — |
| N5 | Heater 1 Deadband Temperature Difference | real | deltaC · ≥0 | 0.0 |
| N6 [AS] | Heater 1 Capacity | real | W · ≥0 | — |
| N7 | Heater 1 Height | real | m · ≥0 | — |
| A6 [R] | Heater 2 Setpoint Temperature Schedule Name | object-list | — | — |
| N8 | Heater 2 Deadband Temperature Difference | real | deltaC · ≥0 | 0.0 |
| N9 | Heater 2 Capacity | real | W · ≥0 | — |
| N10 | Heater 2 Height | real | m · ≥0 | — |
| A7 [R] | Heater Fuel Type | choice | Electricity, NaturalGas, Propane, FuelOilNo1, FuelOilNo2, Coal, Diesel, Gasoline, OtherFuel1, OtherFuel2, Steam, DistrictHeating | — |
| N11 [R] | Heater Thermal Efficiency | real | (0, 1] | — |
| N12 | Off Cycle Parasitic Fuel Consumption Rate | real | W · ≥0 | 0.0 |
| A8 | Off Cycle Parasitic Fuel Type | choice | (same as A7) | — |
| N13 | Off Cycle Parasitic Heat Fraction to Tank | real | 0–1 | — |

---

### Output:Variable
`format: singleLine`

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 | Key Value | alpha | (zone/system name or `*` for all) | * |
| A2 [R] | Variable Name | external-list | (see RDD file after simulation) | — |
| A3 | Reporting Frequency | choice | Detailed, Timestep, Hourly, Daily, Monthly, RunPeriod, Environment, Annual | Hourly |
| A4 | Schedule Name | object-list | — | — |

---

### Output:Meter
`format: singleLine`

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 [R] | Key Name | external-list | (see MDD file after simulation) | — |
| A2 | Reporting Frequency | choice | Detailed, Timestep, Hourly, Daily, Monthly, RunPeriod, Environment, Annual | Hourly |

---

### Output:Table:SummaryReports
`unique-object` · `extensible:1`

Each `A1`–`AN` field is a report name choice. Common values:
`AllSummary`, `AllSummaryAndSizingPeriod`, `AnnualBuildingUtilityPerformanceSummary`,
`InputVerificationandResultsSummary`, `DemandEndUseComponentsSummary`,
`SourceEnergyEndUseComponentsSummary`, `ClimaticDataSummary`, `EquipmentSummary`,
`EnvelopeSummary`, `SurfaceShadowingSummary`, `ShadingSummary`, `LightingSummary`,
`HVACSizingSummary`, `SystemSummary`, `ComponentSizingSummary`,
`OutdoorAirSummary`, `ObjectCountSummary`, `ComponentCostEconomicsSummary`,
`AdaptiveComfortSummary`, `ThermalResilienceSummary`

---

### Output:Table:Monthly
`extensible:2`

| Field | Name | Notes |
|---|---|---|
| A1 [R] | Name | Table name |
| N1 | Digits After Decimal | integer 0–10, default 2 |
| A2, A3 | Variable or Meter Name 1, Aggregation Type 1 | Aggregation types: SumOrAverage, Maximum, Minimum, ValueWhenMaximumOrMinimum, HoursNonZero, HoursZero, HoursPositive, HoursNonPositive, HoursNegative, HoursNonNegative, SumOrAverageDuringHoursShown, MaximumDuringHoursShown, MinimumDuringHoursShown |
| A4, A5+ | Additional variable/aggregation pairs (extensible) | — |

---

### OutputControl:Table:Style
`unique-object`

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 | Column Separator | choice | Comma, Tab, Fixed, HTML, XML, CommaAndHTML, CommaAndXML, TabAndHTML, XMLandHTML, All | Comma |
| A2 | Unit Conversion | choice | None, JtoKWH, JtoMJ, JtoGJ, InchPound | None |

---

### Output:VariableDictionary
`min-fields: 1` · `format: singleLine`

| Field | Name | Type | Keys | Default |
|---|---|---|---|---|
| A1 | Key Field | choice | IDF, regular | regular |
| A2 | Sort Option | choice | Name, Unsorted | — |

---

### Output:Diagnostics
`unique-object` · `extensible:1`

Each field is a choice key:
`DisplayAllWarnings`, `DisplayExtraWarnings`, `DisplayUnusedSchedules`,
`DisplayUnusedObjects`, `DisplayAdvancedReportVariables`,
`DisplayZoneAirHeatBalanceOffBalance`, `DoNotMirrorDetachedShading`,
`DoNotMirrorAttachedShading`, `DisplayWeatherMissingDataWarnings`,
`ReportDuringWarmup`, `ReportDetailedWarmupConvergence`,
`ReportDuringHVACSizingSimulation`

---

## Common Object Templates

### Version
```
Version,
    23.1;                    !- Version Identifier
```

### SimulationControl
```
SimulationControl,
    Yes,                     !- Do Zone Sizing Calculation
    Yes,                     !- Do System Sizing Calculation
    No,                      !- Do Plant Sizing Calculation
    Yes,                     !- Run Simulation for Sizing Periods
    Yes,                     !- Run Simulation for Weather File Run Periods
    ,                        !- Do HVAC Sizing Simulation for Sizing Periods
    ;                        !- Maximum Number of HVAC Sizing Simulation Passes
```

### Building
```
Building,
    My Building,             !- Name
    0,                       !- North Axis {deg}
    Suburbs,                 !- Terrain
    0.04,                    !- Loads Convergence Tolerance Value {W}
    0.4,                     !- Temperature Convergence Tolerance Value {deltaC}
    FullExterior,            !- Solar Distribution
    25,                      !- Maximum Number of Warmup Days
    6;                       !- Minimum Number of Warmup Days
```

### Site:Location (Tucson, AZ)
```
Site:Location,
    Tucson-Davis-Monthan.AFB_AZ_USA WMO=722745,  !- Name
    32.17,                   !- Latitude {deg}
    -110.88,                 !- Longitude {deg}
    -7.00,                   !- Time Zone {hr}
    809.00;                  !- Elevation {m}
```

### Site:WaterMainsTemperature
```
Site:WaterMainsTemperature,
    CorrelationFromWeatherFile,  !- Calculation Method
    ,                        !- Temperature Schedule Name
    ,                        !- Annual Average Outdoor Air Temperature {C}
    ;                        !- Maximum Difference In Monthly Average Outdoor Air Temperatures {deltaC}
```

### RunPeriod (full year)
```
RunPeriod,
    annual,                  !- Name
    1,                       !- Begin Month
    1,                       !- Begin Day of Month
    ,                        !- Begin Year
    12,                      !- End Month
    31,                      !- End Day of Month
    ,                        !- End Year
    Sunday,                  !- Day of Week for Start Day
    Yes,                     !- Use Weather File Holidays and Special Days
    Yes,                     !- Use Weather File Daylight Saving Period
    No,                      !- Apply Weekend Holiday Rule
    Yes,                     !- Use Weather File Rain Indicators
    Yes,                     !- Use Weather File Snow Indicators
    No,                      !- Treat Weather as Actual
    Hour24;                  !- First Hour Interpolation Starting Values
```

### ScheduleTypeLimits
```
ScheduleTypeLimits,
    Fraction,                !- Name
    0.0,                     !- Lower Limit Value
    1.0,                     !- Upper Limit Value
    Continuous,              !- Numeric Type
    Dimensionless;           !- Unit Type

ScheduleTypeLimits,
    Temperature,             !- Name
    -60,                     !- Lower Limit Value
    200,                     !- Upper Limit Value
    Continuous,              !- Numeric Type
    Temperature;             !- Unit Type

ScheduleTypeLimits,
    ActivityLevel,           !- Name
    0,                       !- Lower Limit Value
    1000,                    !- Upper Limit Value
    Continuous,              !- Numeric Type
    ActivityLevel;           !- Unit Type
```

### Schedule:Compact (DHW setpoint at 49°C = 120°F)
```
Schedule:Compact,
    DHW Setpoint Temp Sched, !- Name
    Temperature,             !- Schedule Type Limits Name
    Through: 12/31,          !- Field 1
    For: AllDays,            !- Field 2
    Until: 24:00, 49.0;      !- Field 3
```

### Schedule:Compact (dual setpoint thermostat — heating 21°C / cooling 24°C)
```
Schedule:Compact,
    Htg Setpoint,            !- Name
    Temperature,             !- Schedule Type Limits Name
    Through: 12/31,
    For: AllDays,
    Until: 24:00, 21.0;

Schedule:Compact,
    Clg Setpoint,            !- Name
    Temperature,             !- Schedule Type Limits Name
    Through: 12/31,
    For: AllDays,
    Until: 24:00, 24.0;
```

### Material (standard gypsum board)
```
Material,
    1/2in Gypsum Board,      !- Name
    Smooth,                  !- Roughness
    0.0127,                  !- Thickness {m}
    0.16,                    !- Conductivity {W/m-K}
    784.9,                   !- Density {kg/m3}
    830.0,                   !- Specific Heat {J/kg-K}
    0.9,                     !- Thermal Absorptance
    0.92,                    !- Solar Absorptance
    0.92;                    !- Visible Absorptance
```

### WindowMaterial:SimpleGlazingSystem (ENERGY STAR window, CZ2)
```
WindowMaterial:SimpleGlazingSystem,
    Win Simple,              !- Name
    2.05,                    !- U-Factor {W/m2-K}
    0.25;                    !- Solar Heat Gain Coefficient
```

### GlobalGeometryRules
```
GlobalGeometryRules,
    UpperLeftCorner,         !- Starting Vertex Position
    CounterClockWise,        !- Vertex Entry Direction
    World;                   !- Coordinate System
```

### Zone
```
Zone,
    Living Zone,             !- Name
    0,                       !- Direction of Relative North {deg}
    0, 0, 0,                 !- X, Y, Z Origin {m}
    1,                       !- Type
    1,                       !- Multiplier
    autocalculate,           !- Ceiling Height {m}
    autocalculate,           !- Volume {m3}
    autocalculate,           !- Floor Area {m2}
    ,                        !- Zone Inside Convection Algorithm
    ,                        !- Zone Outside Convection Algorithm
    Yes;                     !- Part of Total Floor Area
```

### People
```
People,
    Living Zone People,      !- Name
    Living Zone,             !- Zone or ZoneList or Space or SpaceList Name
    Occupancy Sched,         !- Number of People Schedule Name
    People,                  !- Number of People Calculation Method
    2,                       !- Number of People
    ,                        !- People per Floor Area {person/m2}
    ,                        !- Floor Area per Person {m2/person}
    0.3,                     !- Fraction Radiant
    autocalculate,           !- Sensible Heat Fraction
    Activity Sched;          !- Activity Level Schedule Name
```

### Lights
```
Lights,
    Living Zone Lights,      !- Name
    Living Zone,             !- Zone or ZoneList or Space or SpaceList Name
    Lighting Sched,          !- Schedule Name
    LightingLevel,           !- Design Level Calculation Method
    500,                     !- Lighting Level {W}
    ,                        !- Watts per Zone Floor Area {W/m2}
    ,                        !- Watts per Person {W/person}
    0.0,                     !- Return Air Fraction
    0.32,                    !- Fraction Radiant
    0.25,                    !- Fraction Visible
    1.0,                     !- Fraction Replaceable
    General;                 !- End-Use Subcategory
```

### ElectricEquipment
```
ElectricEquipment,
    Living Zone Plug Loads,  !- Name
    Living Zone,             !- Zone or ZoneList or Space or SpaceList Name
    Equipment Sched,         !- Schedule Name
    EquipmentLevel,          !- Design Level Calculation Method
    800,                     !- Design Level {W}
    ,                        !- Watts per Zone Floor Area {W/m2}
    ,                        !- Watts per Person {W/person}
    0.0,                     !- Fraction Latent
    0.5,                     !- Fraction Radiant
    0.0,                     !- Fraction Lost
    General;                 !- End-Use Subcategory
```

### ZoneInfiltration:DesignFlowRate
```
ZoneInfiltration:DesignFlowRate,
    Living Zone Infiltration, !- Name
    Living Zone,             !- Zone or ZoneList or Space or SpaceList Name
    Always On,               !- Schedule Name
    Flow/ExteriorArea,       !- Design Flow Rate Calculation Method
    ,                        !- Design Flow Rate {m3/s}
    ,                        !- Flow Rate per Floor Area {m3/s-m2}
    0.000302,                !- Flow Rate per Exterior Surface Area {m3/s-m2}
    ,                        !- Air Changes per Hour {1/hr}
    1.0,                     !- Constant Term Coefficient
    0.0,                     !- Temperature Term Coefficient
    0.0,                     !- Velocity Term Coefficient
    0.0;                     !- Velocity Squared Term Coefficient
```

### WaterHeater:Mixed (gas, 49°C setpoint — fixes undersized DHW warning)
```
WaterHeater:Mixed,
    DHW Water Heater,        !- Name
    0.189,                   !- Tank Volume {m3}
    DHW Setpoint Temp Sched, !- Setpoint Temperature Schedule Name
    2.0,                     !- Deadband Temperature Difference {deltaC}
    82.22,                   !- Maximum Temperature Limit {C}
    Cycle,                   !- Heater Control Type
    4500,                    !- Heater Maximum Capacity {W}
    ,                        !- Heater Minimum Capacity {W}
    ,                        !- Heater Ignition Minimum Flow Rate {m3/s}
    ,                        !- Heater Ignition Delay {s}
    NaturalGas,              !- Heater Fuel Type
    0.78,                    !- Heater Thermal Efficiency
    ,                        !- Part Load Factor Curve Name
    20,                      !- Off Cycle Parasitic Fuel Consumption Rate {W}
    NaturalGas,              !- Off Cycle Parasitic Fuel Type
    0.8,                     !- Off Cycle Parasitic Heat Fraction to Tank
    ,                        !- On Cycle Parasitic Fuel Consumption Rate {W}
    NaturalGas,              !- On Cycle Parasitic Fuel Type
    ,                        !- On Cycle Parasitic Heat Fraction to Tank
    Schedule,                !- Ambient Temperature Indicator
    DHW Amb Temp Sched,      !- Ambient Temperature Schedule Name
    ,                        !- Ambient Temperature Zone Name
    ,                        !- Ambient Temperature Outdoor Air Node Name
    6.0,                     !- Off Cycle Loss Coefficient to Ambient Temperature {W/K}
    1.0,                     !- Off Cycle Loss Fraction to Zone
    6.0,                     !- On Cycle Loss Coefficient to Ambient Temperature {W/K}
    1.0,                     !- On Cycle Loss Fraction to Zone
    ,                        !- Peak Use Flow Rate {m3/s}
    ,                        !- Use Flow Rate Fraction Schedule Name
    ,                        !- Cold Water Supply Temperature Schedule Name
    ,                        !- Use Side Inlet Node Name
    ,                        !- Use Side Outlet Node Name
    1.0,                     !- Use Side Effectiveness
    ,                        !- Source Side Inlet Node Name
    ,                        !- Source Side Outlet Node Name
    1.0,                     !- Source Side Effectiveness
    Autosize,                !- Use Side Design Flow Rate {m3/s}
    Autosize,                !- Source Side Design Flow Rate {m3/s}
    1.5,                     !- Indirect Water Heating Recovery Time {hr}
    IndirectHeatPrimarySetpoint,  !- Source Side Flow Control Mode
    ,                        !- Indirect Alternate Setpoint Temperature Schedule Name
    DHW;                     !- End-Use Subcategory
```

### Thermostat (dual setpoint)
```
ZoneControl:Thermostat,
    Living Zone Thermostat,  !- Name
    Living Zone,             !- Zone or ZoneList Name
    Thermostat Type Sched,   !- Control Type Schedule Name
    ThermostatSetpoint:DualSetpoint,  !- Control 1 Object Type
    Living Zone Dual SP;     !- Control 1 Name

ThermostatSetpoint:DualSetpoint,
    Living Zone Dual SP,     !- Name
    Htg Setpoint,            !- Heating Setpoint Temperature Schedule Name
    Clg Setpoint;            !- Cooling Setpoint Temperature Schedule Name
```

### Output requests (standard set)
```
Output:VariableDictionary,
    IDF;                     !- Key Field

OutputControl:Table:Style,
    HTML,                    !- Column Separator
    None;                    !- Unit Conversion

Output:Table:SummaryReports,
    AllSummary;              !- Report 1 Name

Output:Variable,
    *,                       !- Key Value
    Zone Mean Air Temperature,  !- Variable Name
    Hourly;                  !- Reporting Frequency

Output:Meter,
    Electricity:Facility,    !- Key Name
    Monthly;                 !- Reporting Frequency

Output:Meter,
    NaturalGas:Facility,     !- Key Name
    Monthly;                 !- Reporting Frequency
```

---

## Reference Files

Supplementary reference files are in the `references/` folder next to this `SKILL.md`. Read them with the Read tool when needed:

| File | When to use |
|------|-------------|
| `schedule-patterns.md` | Adding or editing schedules — ScheduleTypeLimits definitions and Always-On/Off are inline text; residential/commercial occupancy, lighting, equipment, thermostat, DHW, and HVAC-setpoint patterns are now an **index** pointing at real `ExampleFiles/*.idf` objects — invoke `/energyplus-idf-examples get`/`trace` per the file's own instructions rather than copying a value straight out of this file, except the two entries (§3.9, §5.2b) explicitly marked as hand-authored with no verified real match |
| `hvac-examples-index.md` | Building an HVAC system of a common type — a pointer-only index (no field lists, no copied values) naming which real `ExampleFiles/*.idf` object to `trace`/`get` per system archetype (Ideal Loads, Furnace+DX, heat pump, PTAC so far). Does not replace the mandatory lookup below — it only shortcuts the "which example file do I search" step |

The field lists and example values of HVAC objects are not kept in this skill: hand-maintained copies drift from the installed EnergyPlus version. `/energyplus-schema` gives the field grammar and the installation's `ExampleFiles` give real object values and wiring; both read the installation directly.

---

## HVAC Objects — Mandatory Live Lookup

**Before writing or editing ANY HVAC object** — fans, DX/heating coils and their
`Curve:*` performance curves, `AirLoopHVAC`, `AirLoopHVAC:UnitarySystem` /
`UnitaryHeatPump:AirToAir`, setpoint managers, air terminals, `ZoneHVAC:*`, pumps,
plant loop, node/branch/connector objects, availability managers, sizing objects,
controllers — you **must** invoke both of the following (there is no reference file
containing field lists or values to fall back to for these objects — see
`references/hvac-examples-index.md` if you just need to know which real example
file to point the second one at, for a common system archetype):

1. **`/energyplus-schema <ClassName>`** — authoritative field names, order, types,
   required status, and constraints, read live from the installed
   `Energy+.schema.epJSON`.
2. **Real examples** (`/energyplus-idf-examples` if that skill is installed; otherwise open
   and search the installation's own `ExampleFiles/*.idf`) — real, EnergyPlus-shipped values
   and wiring, read live:
   - `get <ClassName> [object_name]` for a single object's real field values (e.g. a
     specific DX coil performance curve's coefficients)
   - `trace <ClassName> --file <example.idf>` for how multiple objects wire together
     into a complete working system (e.g. `AirLoopHVAC:UnitarySystem` + its two
     coils + fan + air loop + the shared node-name chain connecting them)

**When `/energyplus-idf-examples search` returns several plausible files,** do not just
take the top-ranked one — its ranking is by occurrence count, not fit. Choose using that
skill's "Step 2b — Choosing among candidate files": read each candidate's description
header, then compare on system type, scale, unneeded extras (AirflowNetwork, DOAS, plant
loops, repeated units) and sizing. If the archetype has a row in
`references/hvac-examples-index.md`, use that row instead. Record the choice as
described under "Reporting Changes" → "Example provenance".

**Why no hand-copied reference:** a stale field count, reversed field order or coefficients transcribed from an unrelated example can silently give a wrong but non-crashing model. Reading the installation on every call avoids that.

---

## Schema Lookup Fallback (non-HVAC classes)

For classes **outside** the HVAC scope above, when an EnergyPlus class or field detail
is **not covered** by the reference files (e.g., an uncommon object like
`Foundation:Kiva`, or any class not listed in the reference tables), use the
`/energyplus-schema` skill to look it up before writing or editing the object. The
skill is self-contained — no MCP server required.

1. **If you need to check whether a class exists** or find the correct name:
   Invoke `/energyplus-schema search <pattern>` (e.g., `search coil:cooling:dx`).

2. **If you need the exact field names, types, required status, defaults, or constraints
 for a specific class**, invoke `/energyplus-schema <ClassName>`
 (e.g., `/energyplus-schema Coil:Cooling:DX:SingleSpeed`). Use the returned field table
 as the authoritative source for that object's syntax.

**Decision rule — use this fallback when any of these is true:**
- The object is not an HVAC object (HVAC objects always require the mandatory lookup
  above, regardless of whether they're documented in the reference files).
- The class is not documented in `schedule-patterns.md` or the inline Object
  Reference section above.
- You are unsure of a field's allowed values, range, or required status.
- The user requests an object you have not written a template for in this skill.

**Do not guess field order or constraints from memory when the schema skill is available.**
Always prefer the live schema over recalled syntax for unfamiliar objects.

---

## RAG Fallback: Querying EnergyPlus Documentation

When `/energyplus-schema` has returned field definitions but you still need
**behavioral explanation, Input-Output Reference prose, simulation error context, or
version-specific notes**, invoke the `/energyplus-rag` skill:

```
/energyplus-rag <specific EnergyPlus object, concept, or error text>
```

**When to trigger the RAG fallback (use AFTER /energyplus-schema, not instead of it):**
- You have the field list but need to understand what a field *does*
- The user pastes a simulation warning or error — query the exact error text
- You need recommended value ranges or best-practice guidance (not just min/max constraints)
- The object has version-specific behavior and you need to confirm how it works in v23.1

**Query tips:**
- Be specific: prefer `"ZoneHVAC:PackagedTerminalAirConditioner cycling ratio field"` over `"HVAC"`
- For error messages, paste the exact warning text as the query
- If the RAG response is insufficient, tell the user what was found and what remains
uncertain — do not silently guess

---

## Automated Syntax Validation

`scripts/validate_idf.py` deterministically checks the plain-TEXT format of an
IDF file — no schema lookup, no third-party packages (stdlib only). Run it in
CREATE mode after writing the file, and in UPDATE mode after every batch of
edits, before reporting done:

```bash
python "<skill_dir>/scripts/validate_idf.py" "<idf_path>"
```

It prints one JSON object (`object_count`, `errors`, `warnings`, `valid`) and
exits 0 only if `errors` is empty (warnings never fail the run). **Fix every
reported error before considering the file done; review each warning** —
`dangling_reference` and `duplicate_named_object` are heuristics (see the
script's own docstring for exactly how, and their known false-positive
cases), not schema-verified, so a warning may occasionally be a false alarm,
but is more often a real mistake worth checking.

**Scope — deliberately limited (schema validation is downstream, not pre-emptive):** this script checks the raw
text format only (semicolon/comma structure, `Version`-first,
`GlobalGeometryRules` presence, duplicate names, line/field length limits,
and declared-name cross-references). It does **not** check field types,
required-ness, enum values, or min/max constraints against the schema —
a schema validator is not the purpose of this script. Use `/energyplus-schema` for that, and for HVAC
objects specifically, the mandatory lookup rule further up this file already
requires it.

## Validation Checklist

Before saving, verify — items marked **(script)** are now checked
deterministically by `scripts/validate_idf.py` above; run it rather than
eyeballing these. The rest still require domain/schema judgment and stay
manual:

- [ ] **(script)** Every object ends with a semicolon on its last field line (`unterminated_object`)
- [ ] All fields that are not the last use a trailing comma
- [ ] All `\required-field` fields have values (not blank) — schema-dependent, use `/energyplus-schema`
- [ ] `\autosizable` fields use `Autosize` keyword (not a number) when appropriate — schema-dependent
- [ ] `\autocalculatable` fields use `Autocalculate` keyword when appropriate — schema-dependent
- [ ] **(script, heuristic)** All referenced names (schedule names, material names, zone names, construction names) exist in the file (`dangling_reference`) — node names are explicitly excluded from this check (see script docstring); class-correctness of the match is not verified
- [ ] **(script, heuristic)** No duplicate object names within the same class (`duplicate_named_object`); a stricter, non-heuristic check also catches any duplicated `unique-object` class (`duplicate_unique_object`)
- [ ] **(script)** `Version` object is first (before any other object) (`version_not_first`)
- [ ] **(script)** `GlobalGeometryRules` is present whenever `BuildingSurface:Detailed` objects exist (`missing_global_geometry_rules`)
- [ ] **(script)** Line length ≤ 500 characters, alpha field values ≤ 100 characters (`line_too_long`, `field_too_long`)
- [ ] Design days reference the same location as `Site:Location`
- [ ] `ZoneControl:Thermostat` references a valid schedule whose values correspond to the control type numbers (1=Heating, 2=Cooling, 3=HeatingOrCooling, 4=Dual)
- [ ] `WaterHeater:Mixed` A8 (`Ambient Temperature Indicator`) matches the populated ambient node/zone/schedule field (A9, A10, or A11)
- [ ] `People` A5 (`Activity Level Schedule Name`) references a schedule with `ActivityLevel` type limits (W/person, typically 70–200 W/person)
- [ ] `RunPeriod` begin/end months and days are consistent with the weather file year
- [ ] `BuildingSurface:Detailed` Outside Boundary Condition Object (A7) is populated whenever A6=Surface or A6=Zone
- [ ] `FenestrationSurface:Detailed` vertex count (N3) matches the actual number of vertex coordinate triplets

---

## Reporting Changes

After any CREATE or UPDATE, report:

1. **File written/updated:** `<path>`
2. **Objects modified/added:** list each class and name with a one-line description of the change
3. **Reason for each change** (especially if fixing a warning from a prior simulation)
4. **Validation status:** note any issues found during checklist review
5. **Example provenance** (only when an HVAC system or object was adapted from an
   `ExampleFiles` file): the file(s) used and what was kept, dropped or rescaled; for each
   closest candidate you rejected, one line on why it was not chosen. If the file came
   straight from a `references/hvac-examples-index.md` row, cite the row number instead
   of re-arguing the choice.
6. **Next step:** suggest running `/energyplus-sim` if changes warrant a re-run

## Key Editing Rules

1. **Names are case-sensitive** and must match exactly across all references
2. **Schedules must cover the full year** — gaps cause fatal errors
3. **Every zone needs**: Zone object + all 6 surfaces + thermostat + people/lights/equipment (or explicit zeros) + HVAC connection
4. **Construction layers run outside → inside**
5. **HVACTemplate objects** require `-x` flag at runtime to expand — prefer explicit Loop objects for production models
6. When **removing objects**, search the entire IDF for references to that object's name

