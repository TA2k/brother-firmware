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
| Calculated-empty action | Continue / Native stop | Bypass printer-consumption and chip-counter exhaustion stops for the selected color, or retain native checks |

**Save COLOR level** calibrates one color. **Save COLOR rules** changes its two
rules without recalibrating ink. Checkboxes and selections do not save anything;
**Refresh readings (does not save)** only reads. Stale, unauthenticated, busy or
faulted requests are rejected. **Total used** and **Since low** are raw internal
consumption counters, not milliliters or pages.

Selecting Native sensor changes the low-ink decision after saving. It does not
reset counters or guarantee an immediate change to the remaining-ink percentage.
Returning both rules to native behavior does not undo an earlier calibration or
restore the original firmware binary. There is no calibration undo button.

Percentage calibration is optional and independent of the cartridge patch. Use
it to align the printer's consumption estimate with your estimate of the actual
remaining ink; it does not measure the liquid level. The shared cartridge module
can run without calibration or a web interface.

Percentage calibration changes consumption counters in the printer; it does not
write the cartridge chip's remaining counter. With Continue selected, valid chip
remaining-count replies are clamped to at least 6 at their shared dispatch point;
larger readings stay unchanged. Six is a raw chip count, not 6% ink. The rule also
applies to the separate native exhaustion check and its previously latched error.
For chip reply `2` (no acknowledgement) or `33` (the observed activation error),
Continue selects the existing native counter mode (`0x46`) instead. The underlying
cause of reply 33 is not established. The native page's Details section retains
the original reply status and kind for each color. Other communication, identification
and compatibility failures keep their native handling. Native stop preserves
the original reply. These changes do not write to the cartridge chip.

The earlier exhaustion-bit bypass and central count floor passed offline checks
but did not resolve Cyan's No Cartridge fault. The reply-2 fallback reached a
Replace Ink state; a subsequent activation returned reply 33 and blocked
calibration. On 2026-12-07, the extended fallback removed that fault on the tested
J5730DW: Cyan 39% saved and read back, Ready returned, and one color test page
increased both the printer page count and Cyan consumption counter. This verifies
the currently installed cartridge; reinsertion, later depletion and long-term
operation remain untested. The new 39% save has not had a separate retention test
after another restart.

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

Custom low-warning thresholds, writing/resetting cartridge chips, authentication
exceptions, JSON import/export and detailed classified fault reporting are not
available. Non-genuine classification, unreadable chip, missing cartridge,
wrong color and exhausted consumption are distinct conditions. Existing
cartridge/fault handling remains separate except for the chip-counter exhaustion
and reply-2/33 fallback described above.

See the [investigation and hardware limits](mfc-j5730dw-investigation.md) and
[porting workflow](porting-with-llm.md) for implementation evidence.
