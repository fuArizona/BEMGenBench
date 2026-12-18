# EnergyPlus Schedule Patterns

Most patterns below are an **index**: which real, EnergyPlus-shipped `ExampleFiles/*.idf` object to read for a pattern (with `/energyplus-idf-examples` if that skill is installed, otherwise by opening the file), instead of a hand-copied value that can drift over time (see the HVAC lookup rule in this skill's `SKILL.md`).

**Why not every entry became a pointer:** a schedule's exact hour-by-hour shape
is a design choice, not a single "correct" answer the way a rated equipment
curve is — so the goal here isn't "find the one true source," it's "point at a
real, plausible starting point instead of an invented one, and say so plainly
when no verified real match was found." One entry below (§5.2b) still carries a
disclosed hand-authored fallback, kept only for a deliberately simplified
model — see its own note for why the real, preferred practice there needs no
schedule at all.

**How to use a pointer entry below:**
```bash
/energyplus-idf-examples get <Class> <ObjectName> --file <ExampleFile.idf>
```
For the two appliance schedules built from a `Schedule:Year` /
`Schedule:Week:Compact` / `Schedule:Day:Hourly` chain (not a single
`Schedule:Compact`), use `trace` instead, anchored on the `Schedule:Year`
object, to pull the whole chain in one call:
```bash
/energyplus-idf-examples trace Schedule:Year <ObjectName> --file <ExampleFile.idf>
```
Then adapt the retrieved object's name and values to the model at hand — treat
it as a real starting point to review, not a value to copy blindly (same
review discipline as any other `/energyplus-idf-examples` result).

---

## 1. ScheduleTypeLimits Definitions

Small, definitional, and effectively never wrong or stale (a bound like
"Fraction is 0 to 1" isn't a design judgment call) — kept as inline text
rather than a pointer, since a tool call would add friction for no real
benefit here. Always define these before any schedule references them.

```
ScheduleTypeLimits,
    Fraction,                !- Name
    0.0,                     !- Lower Limit Value
    1.0,                     !- Upper Limit Value
    Continuous,              !- Numeric Type
    Dimensionless;           !- Unit Type

ScheduleTypeLimits,
    On/Off,                  !- Name
    0,                       !- Lower Limit Value
    1,                       !- Upper Limit Value
    Discrete,                !- Numeric Type
    Availability;            !- Unit Type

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

ScheduleTypeLimits,
    Control Type,            !- Name
    0,                       !- Lower Limit Value
    4,                       !- Upper Limit Value
    Discrete,                !- Numeric Type
    Control;                 !- Unit Type

ScheduleTypeLimits,
    AnyNumber;               !- Name  (no bounds — use for CO2, humidity ratio, etc.)
```

## 2. Always-On / Always-Off Schedules

Also kept inline — ubiquitous, trivial, no design judgment involved.

```
Schedule:Compact,
    Always On,               !- Name
    On/Off,                  !- Schedule Type Limits Name
    Through: 12/31,
    For: AllDays,
    Until: 24:00, 1;         !- always 1 (on)

Schedule:Compact,
    Always Off,              !- Name
    On/Off,                  !- Schedule Type Limits Name
    Through: 12/31,
    For: AllDays,
    Until: 24:00, 0;         !- always 0 (off)
```

---

## 3. Residential Patterns — Index

Taken from `AirflowNetwork_MultiZone_House.idf` (a real
single-zone house example) and `SingleFamilyHouse_HP_Slab.idf` (a Building
America residential prototype, `BA_*` naming convention).

| # | Pattern | Class | Object name | Source file | Notes |
|---|---|---|---|---|---|
| 3.1 | Occupancy | `Schedule:Compact` | `HOUSE OCCUPANCY` | `AirflowNetwork_MultiZone_House.idf` | 3-tier weekday profile |
| 3.2 | Interior lighting | `Schedule:Compact` | `HOUSE LIGHTING` | `AirflowNetwork_MultiZone_House.idf` | |
| 3.3 | Activity level | `Schedule:Compact` | `Activity Sch` | `AirflowNetwork_MultiZone_House.idf` | Constant 131.8 W/person — not time-varying; if a day/night split matters for the model, adapt by hand |
| 3.4 | Plug loads / equipment | `Schedule:Compact` | `INTERMITTENT` | `AirflowNetwork_MultiZone_House.idf` | Confirmed live: genuinely referenced by an `ElectricEquipment` object in that file, not just a coincidentally-named schedule |
| 3.5 | Thermostat control type | `Schedule:Compact` | `Dual Zone Control Type Sched` | `AirflowNetwork_MultiZone_House.idf` | Value 4 = `ThermostatSetpoint:DualSetpoint` |
| 3.6 | Heating setpoint | `Schedule:Compact` | `Dual Heating Setpoints` | `AirflowNetwork_MultiZone_House.idf` | |
| 3.7 | Cooling setpoint | `Schedule:Compact` | `Dual Cooling Setpoints` | `AirflowNetwork_MultiZone_House.idf` | |
| 3.8 | DHW setpoint | `Schedule:Compact` | `dhw_setpt` | `SingleFamilyHouse_HP_Slab.idf` | 48°C — matches the ≥48.89°C appliance-requirement convention closely enough to adapt |
| 3.9 | DHW ambient temperature (`Schedule` indicator) | `Schedule:Compact` | `Ambient Temp Schedule` (on `WaterHeater:Mixed` object `SHWSys1 Water Heater`) | `ASHRAE901_ApartmentHighRise_STD2019_Denver.idf` | One of many real examples with `Ambient Temperature Indicator = Schedule`. Constant 22.0°C — close to the old hand-authored fallback's 21.0°C. **Still prefer `Ambient Temperature Indicator = Zone`** (pointing directly at the tank's real zone) **when a suitable zone exists** — that remains the more common, more realistic real-model choice; use this Schedule-based pointer only when the water heater genuinely isn't modeled inside a zone. |
| 3.10 | Refrigerator | `Schedule:Year` (chain) | `Refrigerator` | `SingleFamilyHouse_HP_Slab.idf` | Built from `Schedule:Year` → `Schedule:Week:Compact` (`RefrigeratorWeek`) → `Schedule:Day:Hourly` (`RefrigeratorDay`) — use `trace`, not `get`, to pull the full chain |
| 3.11 | Clothes dryer | `Schedule:Day:Hourly` (in the `Schedule:Year` `ClothesDryer` chain) | `ClothesDryerWeekday` / `ClothesDryerWeekend` / `ClothesDryerVacation` | `SingleFamilyHouse_HP_Slab.idf` | Separate weekday/weekend/vacation variants — more detailed than a single combined schedule; use `trace` |
| 3.12 | Cooking range | `Schedule:Day:Hourly` (in the `Schedule:Year` `CookingRange` chain) | `CookingRangeDay` (via `CookingRangeWeek`) | `SingleFamilyHouse_HP_Slab.idf` | Modeled separately from clothes dryer in this file, not combined |

---

## 4. Commercial Patterns (ASHRAE 90.1 Office) — Index

Taken from `ASHRAE901_OfficeSmall_STD2019_Denver.idf` (a real
DOE 2019 prototype small-office model) — every value below is the file's own,
at hourly granularity, not a hand-simplified approximation.

| # | Pattern | Class | Object name | Source file | Notes |
|---|---|---|---|---|---|
| 4.1 | Occupancy | `Schedule:Compact` | `BLDG_OCC_SCH_wo_SB` | `ASHRAE901_OfficeSmall_STD2019_Denver.idf` | Hourly; `_w_SB`/`_wo_SB` variants exist (with/without setback) — pick per model intent |
| 4.2 | Activity level | `Schedule:Compact` | `ACTIVITY_SCH` | same file | |
| 4.3 | Interior lighting | `Schedule:Compact` | `BLDG_LIGHT_SCH` | same file | |
| 4.4 | Equipment | `Schedule:Compact` | `BLDG_EQUIP_SCH` | same file | |
| 4.5 | HVAC availability | `Schedule:Compact` | `HVACOperationSchd` | same file | `HVACOperationSchd_w_SB` variant also exists |
| 4.6 | Heating setpoint | `Schedule:Compact` | `HTGSETP_SCH_NO_OPTIMUM` | same file | 15.56°C setback / 21.11°C occupied |
| 4.7 | Cooling setpoint | `Schedule:Compact` | `CLGSETP_SCH_NO_OPTIMUM` | same file | 29.44°C setback / 23.89°C occupied |

---

## 5. HVAC Setpoint Schedules — Index

| # | Pattern | Class | Object name | Source file | Notes |
|---|---|---|---|---|---|
| 5.1 | Supply air temp — cooling | `Schedule:Compact` | `Seasonal-Reset-Supply-Air-Temp-Sch` | `ASHRAE901_OfficeSmall_STD2019_Denver.idf` | Constant 13.0°C year-round in this file |
| 5.2a | Supply air temp — heating, **central VAV convention** | `Schedule:Compact` | `Heating-Supply-Air-Temp-Sch` | `ASHRAE901_OfficeSmall_STD2019_Denver.idf` (also `5ZoneCostEst.idf`, `ASHRAE901_RetailStandalone_STD2019_Denver.idf`, others) | Constant 16.0°C, confirmed used at the **central AHU** node feeding downstream VAV boxes with their own terminal reheat coils — this is a cold/mixed-air-deck value, NOT the final zone-discharge temperature |
| 5.2b | Supply air temp — heating, **single-zone / unitary convention** | `SetpointManager:SingleZone:Reheat` | `Supply Air Temp Manager ZN1` | `IndEvapCoolerRTUoffice.idf` (same file as row 6 of `hvac-examples-index.md`) | **Why:** the reason no real example of a *fixed* ~50°C schedule was found is that real single-zone systems don't use one — they use this dynamic setpoint manager instead, which computes the actual discharge temperature needed to meet zone load between `Minimum Supply Air Temperature` (13°C in this file) and `Maximum Supply Air Temperature` (40°C), rather than holding a constant value. **Prefer `SetpointManager:SingleZone:Reheat` in a real model** — it directly follows zone demand and needs no separate schedule at all. A fixed-schedule value (e.g. the hand-authored 50.0°C below) remains a legitimate simplification for early-stage/scoping models, or when a fixed setpoint is genuinely the intent (e.g. testing a specific discharge condition) — kept for that case only. |
| 5.3 | Fan operating schedule | `Schedule:Compact` | `CyclingFanSchedule` | `AirflowNetwork_MultiZone_House.idf` | Mirrors HVAC availability |

**Hand-authored fallback for §5.2b** — only for a deliberately simplified/scoping
model with no separate terminal reheat stage; for a real design, use §5.2b's
`SetpointManager:SingleZone:Reheat` pointer instead (no schedule needed at all).
If using a VAV system with terminal reheat, use §5.2a's real example instead:
```
Schedule:Compact,
    SAT Setpoint Heating,    !- Name
    Temperature,             !- Schedule Type Limits Name
    Through: 12/31,
    For: AllDays,
    Until: 24:00, 50.0;
```

---

## Notes

- `Schedule:Compact` keywords `Through:`, `For:`, and `Until:` are case-sensitive.
- Multiple day types in a single `For:` line must be space-separated: `For: Weekdays SummerDesignDay`.
- `For: AllOtherDays` catches any day type not yet assigned for that date range.
- A `Through: 12/31` span covering all day types must appear before the semicolon terminator.
- Fractional values between 0 and 1 represent fraction of peak; the peak value is set in the object (e.g., `Lighting Level {W}` in `Lights`).
- Activity level is in **W/person** — not a fraction. Typical values: 72 W (sleeping), 120 W (seated light work), 175 W (standing light work), 250 W (moderate activity).
- Control type schedule values: 1 = SingleHeating, 2 = SingleCooling, 3 = SingleHeatingOrCooling, 4 = DualSetpoint.
