# Ink Control options

The MFC-J5730DW ZA calibration build adds separate calibration, rule and cleaning
forms to the authenticated native status page. All controls are in English and
use native HTML without JavaScript or external assets. This page documents the
implemented behavior; it is not a list of options available in stock firmware.

## Per-color controls

| Control | Choices | Effect |
| --- | --- | --- |
| Actual remaining ink | 1 to 100% | Recalibrate the selected color's real consumption counters and related state |
| Low-ink source | Counter / Native sensor | Choose which input drives the low-ink decision; preserve raw optical diagnostics |
| Calculated-empty action | Continue / Native stop | Change only the empty decision attributed to consumption counters |

**Save COLOR level** calibrates one color. **Save COLOR rules** changes its two
rules without recalibrating ink. Checkboxes and selections do not save anything;
**Refresh readings (does not save)** only reads. Stale, unauthenticated, busy or
faulted requests are rejected. **Total used** and **Since low** are raw internal
consumption counters, not milliliters or pages.

Selecting Native sensor changes the low-ink decision after saving. It does not
reset counters or guarantee an immediate change to the remaining-ink percentage.
Returning both rules to native behavior does not undo an earlier calibration or
restore the original firmware binary. There is no calibration undo button.

Both rules default to Counter/Continue for all colors when no saved settings
exist. Builder options `--count-based-low-colors` and `--continue-empty-colors`
each accept `all`, `none`, or unique comma-separated `black,yellow,cyan,magenta`.
These set initial defaults; valid saved rules take precedence after restart.

## Storage and validation

Each rule save checks the displayed revision and changes only the selected
color. Two native flash files hold versioned, checksummed records. The writer
closes and verifies a new record, commits its path through the native file
transaction API, verifies it again, then publishes the active rules. A torn
record falls back to the other valid record on loading. An uncertain write or
lock result blocks further custom storage operations until restart.

Earlier builds demonstrated Cyan calibration, unchanged other colors, continued
consumption after printing, and calibration retention after a confirmed restart.
Rule values and their saved revision also survived a confirmed normal restart
after the missing native commit was fixed. The released ZA build also retained
all four counters, calibration values, rules and their revision across its
installation and power-cycle boot on 2026-12-07. Active settings, readback and durable
storage are different observations. These tests do not establish arbitrary
power-loss atomicity or exclusion of every concurrent native task.

## Head cleaning and service catalogue

The current source adds Normal, Strong and Strongest cleaning for Black, Colors
or All. Colors means Cyan, Magenta and Yellow together. **Start cleaning** submits
one confirmed request to the native scheduler. Refreshing cannot start a job,
and a per-boot token prevents replay of the same submitted form.

The web form passed a **Normal / Black** hardware test on 2026-12-07: the printer
reported Cleaning, returned to Ready and advanced its consumption counters.
Replaying the same form was rejected, and saved rules and their revision stayed
unchanged. The operator also confirmed cleaning worked. All nine choices have
compiled/native queue tests; the other eight choices have offline validation only.
See the [exact tested build](mfc-j5730dw-investigation.md#hardware-validation-on-2026-12-07).
Cleaning does not directly recalibrate counters or save rules; the native
operation consumes ink.

The [service catalogue](mfc-j5730dw-service-codes.md) lists 68 standard and
36 special entries with documented restrictions and unknown meanings. Those
general service codes have no remote start binding.

## Not implemented

Custom low-warning thresholds, refill/chip-reset exceptions, authentication
exceptions, JSON import/export and detailed classified fault reporting are not
available. Non-genuine classification, unreadable chip, missing cartridge,
wrong color and exhausted consumption are distinct conditions. Existing
cartridge/fault handling remains separate from the supported counter policies.

See the [investigation and hardware limits](mfc-j5730dw-investigation.md) and
[porting workflow](porting-with-llm.md) for implementation evidence.
