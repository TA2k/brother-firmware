# Validation and limitations

## MFC-J5720DW R evidence

The original German control build was reported working by the device operator.
Before that, the read-only diagnostic image displayed actual counters on the
printer and accepted its authenticated POST form. This demonstrated the
flash-resident payload, renderer callback and request ABI on that one device.
No serial number, private IP address, password, device dump or upload report is
included here. The English rebuild changes UI strings and the project layout;
it has not been separately flashed during repository preparation.

The source includes firmware-independent unit tests, C parser/model tests and
an emulator for the compiled control payload. Emulation provides mocked native
calls, devices, storage, resource locks and ADC input. Its simulated persistence
case reloads stored values into a new emulated instance. It does not boot the
original Brother firmware or exercise a real EEPROM driver.

The existing emulator covers all colors, near-to-full calibration, stale forms,
permissions/origin checks, busy guards, write/read-back faults, rollback failure,
pending usage races, dispatch-disable failures, preserved foreign guards and
latch freezing. Each new port needs equivalent tests against its own compiled
payload and device bindings.

## MFC-J5730DW ZA evidence

The [released ZA build was tested on hardware on 2026-12-07](mfc-j5730dw-investigation.md#hardware-validation-on-2026-12-07).
IPv4 TFTP installation and power-cycle boot succeeded. The new authenticated
page exposed all nine cleaning choices and the service catalogue. All four
calibration values and raw counters, saved rules and their revision matched
the pre-update readings after boot.

One Normal / Black cleaning request through the web form showed Cleaning,
returned to Ready and advanced consumption. Replay of the same form was rejected;
saved rules and their revision were unchanged. The operator confirmed cleaning
worked. Earlier builds also tested selected-color calibration, normal-restart
retention and continued consumption after printing.

These observations apply to the recorded candidate hash. CI remains offline;
new or different builds need their own hardware checks. The other eight cleaning
choices have offline validation only.

## Remaining device coverage

- EEPROM programming/durability for the English J5720DW R rebuild.
- Full normal-to-near and near-to-full native state transitions over time.
- Interaction with maintenance, cancellation, printing and cartridge faults.
- Recovery from interrupted transfers and power loss.

No claim of universal compatibility, independent hardware certification, or
power-loss atomicity is made. Keep source identity, build manifest and operator
observations separate. A transport completion report is not a flash read-back.
