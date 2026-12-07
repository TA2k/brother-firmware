# MFC-J5730DW port investigation

Status on 2026-12-07: an experimental calibration implementation and a separate
read-only diagnostic build produce complete legacy firmware containers. The
calibration backend is tested as compiled ARM code, including comparisons with
the native percentage getter. The diagnostic build has booted on the SPEC `0103`
device after TFTP transfer and a physical restart; its native page and
authenticated counters were verified. An earlier calibration/rule build also booted
after IPv4 TFTP and a physical restart. Its four per-color rule forms were verified;
Magenta's rules were saved, read back and restored without changing counters.
Cyan was calibrated to 50% and read back, with the other colors unchanged.
Cyan calibration survived a confirmed restart, but the saved rule records did
not: the rule revision returned to zero. The missing native file commit was
added, and a subsequent confirmed power-button restart retained revision 2 and
all saved rule values without changing any consumption counters. Separate
guarded USB and TCP tools support experimental transfers; USB did not establish
installation and TCP has not been used for an update. The existing J5720DW builder
and uploader retain their exact model, source and version guards.

The published cleaning/catalogue build was installed and hardware-tested on
2026-12-07. Two earlier TFTP attempts had timed out without a completed
transfer or installation; the subsequent direct home-LAN transfer succeeded.

## Hardware validation on 2026-12-07

Tested release: [`mfc-j5730dw-za-47841385660-1`](https://github.com/TA2k/brother-firmware/releases/tag/mfc-j5730dw-za-47841385660-1),
`MFC-J5730DW_ZA2509120535_ink-control.bin`, 27,897,159 bytes, SHA-256:

```text
63ed848dbe4fdee17d98866be3b2a99fc65213685a51e98b9284d9735f1e8faf
```

- Exact model MFC-J5730DW, SPEC `0103`, installed ZA and Ready/Online checked
  before one complete IPv4 TFTP transfer on the local network.
- The operator reported a frozen/black display without update progress and
  explicitly requested a restart. A 30-second power cycle restored the printer.
  A reset SNMP uptime independently confirmed boot; authenticated HTTP and
  PJL Ready/Online returned.
- All four calibration values and raw counters, saved rules and their revision
  matched the pre-update readings. The new page contained all nine cleaning
  choices and the 68 standard / 36 special service-code catalogue.
- One **Normal / Black** request through the authenticated web form was accepted.
  Replaying the same form was explicitly rejected. The printer reported
  **Reinigen** (Cleaning), then **Bereit** (Ready), with increased consumption
  counters and unchanged saved rules/revision. The operator confirmed it worked.

This is device evidence for the exact candidate above. The other eight cleaning
choices have offline validation only. No interrupted-flash recovery, general
service-code execution or complete concurrent-operation coverage was tested.
The successful boot does not provide an external flash-completion signal for
future updates. Private addresses, credentials and raw device logs are not published.

## Target and original firmware

A read-only PJL query initially returned model `MFC-J5730DW`, SPEC `0103`, and firmware
`MAIN Y2305151925`. An update query using those fields and an empty serial number
returned `ZA2509120535` with the official source URL below. The image is a newer
revision, not a copy of that installed Y firmware. After the diagnostic update,
a fresh query confirmed `ZA2509120535`, SPEC `0103`, Ready and online.

| Property | Verified value |
| --- | --- |
| Original source | https://update-akamai.brother.co.jp/CS/D0061H_ZA.djf |
| Size | 27,897,471 bytes |
| SHA-256 | `ae372126058fa9a51fb2fc132f408126bd811c8bf33ae1fa4788ad1f5c03e5ed` |
| Model code in package | `8CH-215-001` |
| Internal program label | `MFC-J563USA` |
| Flash start / ROM1 start | `0xe0060000` / `0xe0c10000` |
| Signature | Version 1, RSA-2048 PKCS#1 v1.5 / SHA-256 |

The association with J5730DW comes from Brother's response to the exact model and
SPEC query. Internal program names and lists of product strings alone do not
establish compatibility.

`D0061H_Y.djf` returned HTTP 404. A candidate named `D0061G_Y.djf` was available,
but has model code `8CH-213-001`, internal label `MFC-J533USA`, different flash/RAM
layout and footer timestamp `2509120759`. It is not established as compatible and
does not match the installed timestamp `2305151925`. It is excluded from the new
extractor. The installed Y original has not been obtained.

## Reproducible offline extraction

Keep the original image under the ignored `inputs/` directory. Run:

```sh
uv run --no-project tools/extract_bh17.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf build/j5730dw-za-analysis
```

The output directory must be new. The tool rejects every other source SHA-256
before producing output. It performs no network operations. Outputs are analysis
sections and a manifest; they are not an update package.

The tool verifies the outer lengths and trailer, embedded-key signature, flash
header complements, 2,990 absolute-address frames and their chained checksums,
the final footer address, ROM1 length/checksum, the named little-endian section
table, and three bounded zlib streams. Re-encoding the parsed frames reproduces
the original package byte-for-byte while preserving opaque regions and original
compressed bytes. This is not an independently implemented firmware repacker.

| Extracted section | Bytes | Declared load address |
| --- | ---: | --- |
| PageTable | 33,792 | `0xe0060000` |
| KernelRo | 212,368 | `0x40400000` |
| ZlibRo | 24,043,740 | `0x40433e00` |
| ZlibRw | 796 | `0x41c00e00` |
| Zlib2Rw | 1,311,164 | `0x4282c400` |

The two RW streams follow the compressed RO stream in the package. Their table
source addresses describe separate flash locations and cannot be used as direct
offsets into the compacted package. ROM0's final 27-byte frame follows an address
gap; concatenating it with the preceding bytes does not produce a contiguous
flash image. The extractor saves it separately.

The ROM0 footer checksum now matches the sum of bytes across the complete
ROM0 flash range, excluding the final two checksum bytes and treating gaps as
erased `0xff` bytes, modulo 65536. This relationship was checked on both original
V and ZA images; the extractor's exact-source guard still accepts only ZA.

`UpdRom1Offset` is checked relative to the update stream at signed-body offset
`0x44`; that stream includes an opaque 23-byte prologue before the printable
BH17 header. `UpdProgramFileSize` matches the last-byte offset from that same
stream origin. ROM1 is independently located from the validated frame boundary
and checked against its own length and checksum. ROM1 resource-table internals
and boot-time verification remain undecoded. The signature was also checked
independently with OpenSSL, which
returned `Verified OK`. Both implementations used the embedded public key; no
separately trusted manufacturer key was available.

## Static code evidence

All addresses below refer only to the extracted ZA application, loaded at
`0x40433e00`. They are not native bindings for the installed Y firmware.

| Location | Observation | Limit |
| --- | --- | --- |
| `0x40433e00` | ARM little-endian entry decodes to register setup and CP15 operations | Exact processor/core and complete ABI not established |
| `0x40892ad0` | `T-Kernel/OS SVC in execution` string | Identifies a T-Kernel component, not an exact OS release |
| `0x40748e74` | Thumb-2 function checks signature marker/version, hashes a buffer and accepts only a successful cryptographic verification result | This routine alone does not cover every update transport |
| `0x4060b5f0` | Direct call to that function; failure reaches `Security download failed` and an error exit | Reachability on the live device and alternative paths unverified |
| `0x404d39e8` | `judge_inksouchi_near_refill() START` | String lead only; not a recovered counter API |
| `0x404d51a4` | `set_ink_empty_ninsyo` diagnostic text | Cartridge authentication/fault handling must be separated from consumption counters |

The existing ARMv5TE/Thumb-1 big-endian payload cannot be reused as a binary.
The observed signature-checking path also prevents assuming the J5720DW legacy
upload method works here. This is not proof that every J5730DW update route
requires signatures, or that no custom firmware is possible.

### Additional offline update-path evidence

A second ZA path reaches the flash entry through
`4057154a -> 4060a64a -> 4060a58c -> 4044003e`. The local checker `4060a58c`
validates receive-buffer state, a reflected `0x8408` CRC and the model code.
Its prefix classifier and initial model tables have been recovered. A TFTP
receive routine calls the shared stream writer and close handler leading to
this receiver. The later successful diagnostic boot establishes that a modified
container can be installed through TFTP on the tested device.

An exact-source Unicorn test executes the actual ZA CRC and model routines.
Both the original body and a body with one changed payload byte and a repaired
CRC reach a stop hook at `4044003e`, before that entry executes. A corrupt CRC,
foreign model, null buffer, empty buffer and receive-error flag are rejected.
The last three cases assert distinct native diagnostic codes. Four isolated
model cases also pass, for eleven cases in total. The known RSA entry is
monitored and was not called by the gate body and executed callees in these
runs; checks inside stubbed routines are outside that observation.

The test supplies the receive buffer directly and stubs device-preparation and
logging calls and skips the backup-preparation branch. It does not cover the
receive lifecycle, the lower flash parser, boot checks, recovery or the installed
Y version. This is a local acceptance
result in an emulator. The separate later TFTP boot is the hardware evidence;
this harness alone does not establish installation or recovery.

## Verification performed

```sh
BROTHER_BH17_IMAGE=inputs/mfc-j5730dw/D0061H_ZA.djf \
  uv run --no-project -m unittest discover -s tests -v
uv run --no-project tools/verify_components.py
```

Synthetic tests cover address overlap/gaps, truncated frames, modified payloads
and final checksums, little-endian section fields, truncated/oversized/trailing
zlib data, out-of-bounds sections and the exact-source output guard. Optional
original-image tests check extraction, a fixed application hash, signature
corruption and signature framing. The original J5720DW image integration tests
require their separate private inputs and were not run in this investigation.

An independent Claude review found no actionable correctness or regression
defects in this offline increment. Its diagnostic-message suggestion was adopted:
crossing the signed boundary is now reported separately from a checksum failure.
The reviewer did not receive the vendor binary or independently execute tests.

Two further independent reviews covered the native gate harness and the
ROM0 checksum/header-offset increment. The gate review's diagnostic-code
suggestion was implemented, its RSA-observation limit was made explicit, and
the unexecuted backup branch remains a documented gap. The extractor review
found no confirmed defects; its checksum metadata wording was clarified.
All 18 targeted extractor tests, including the exact ZA integration checks,
passed. Invalid flash-header offsets have no synthetic negative tests; the
private-image integration checks exercise their expected values. These reviews
do not independently establish hardware acceptance or boot-time behavior.

## Read-only diagnostic container

`tools/build_bh17_diagnostic.py` builds a diagnostic application against the exact
ZA original. It checks the status route descriptor and replaces its callback
pointer at `0x419e7c14`, preserving the native page wrapper and status renderer.
An added panel reads total consumption, consumption since low ink, and the native
percentage for all four colors. It requires the native login flag and an exact
GET method before reading these additional counters. It implements no POST
calibration and calls no counter writer.

```sh
uv run --no-project --with ziglang==0.13.0 tools/build_bh17_diagnostic.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf analysis/j5730-diagnostic
uv run --no-project --with unicorn==2.1.2 tools/emulate_bh17_diagnostic.py \
  analysis/j5730-diagnostic/diagnostic.elf \
  --report analysis/j5730-diagnostic/emulation.json
uv run --no-project --with unicorn==2.1.2 tools/emulate_bh17_startup.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf \
  analysis/j5730-diagnostic/patched-ZlibRo.bin \
  --report analysis/j5730-diagnostic/startup.json
uv run --no-project --with unicorn==2.1.2 tools/emulate_bh17_update.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf \
  analysis/j5730-diagnostic/experimental-firmware.bin \
  analysis/j5730-diagnostic/patched-ZlibRo.bin \
  --report analysis/j5730-diagnostic/update-path.json
```

The build directory and report files must be new. The builder uses little-endian Thumb with
software-float ABI and explicitly disables NEON/VFP CPU features. The linker
rejects writable payload state. The builder checks the executable segment and
restores the original callback in a copy to verify that the rest of the original
application is unchanged. The payload must end before `0x41c00000`, where the
native startup writes data, and before initialized RW. These bounds alone do
not establish loader capacity.

The compiled payload passed 25 emulation cases covering all colors, unsigned
40-bit and 32-bit counter boundaries, authentication/method rejection, counter
and level errors, output failures and original-renderer failure. Additional
native calls are allowlisted, and writes by emulated instructions are restricted
to the stack. The native APIs, including the original renderer, are mocked;
their internal effects and real storage error behavior are outside these tests.
The native page wrapper ignores renderer return values, so the emulation does
not establish a propagated HTTP error when a renderer fails.

An independent Claude review found no confirmed defects within this offline
scope. Its environment-buffer question was resolved by tracing the native
REQUEST_METHOD path to a bounded string-copy function and executing five buffer
boundary cases on the original code. The original title pointer and placement
before the closing body/html footer were confirmed from the image. Some of the
25 payload cases are defensive mock cases outside the observed native return
ranges; they are not distinct hardware scenarios. The reviewer did not execute
the tools or have access to the vendor image.

The builder produces ROM0 fragments with the updated RO size field,
recompressed application, original RW streams and repaired frame/footer checksums.
It preserves the fixed second program, frame addresses and frame sizes. It
re-extracts the result and compares every section. It also writes the complete
`experimental-firmware.bin` with the recovered 47-byte legacy prefix, corrected
body CRC and original ROM1. `container.json` verifies the whole package;
`manifest.json` records its hash, size and diagnostic payload identity.
The package has no manufacturer signature. Both manifests keep `flashable` and
`upload_enabled` false; `firmware_image` now means a complete container exists.
The separate `transfer_bh17_usb.py` tool now offers an explicit experimental USB
transfer with model/SPEC/installed-version checks; this does not change those
hardware-validation flags. Counter samples are not atomic, and native wrappers
can discard storage-driver errors. Later complete diagnostic and calibration
builds booted on this device, as recorded in the hardware checkpoint below.

The native update harness runs original ZA receiver initialization, fragmented
stream parsing, close, CRC and model checks. Two differently fragmented valid
streams reach a stop at the flash entry. Corrupt, truncated and foreign-model
streams are rejected, including a foreign model with a repaired CRC. Five
cases pass. Allocation, device preparation, notifications and cleanup are
stubbed, backup preparation is skipped, and the flash entry never executes.
This does not test the installed Y receiver, real transport, flashing or boot.

The startup harness executes native copy/zero operations and memory-protection
setup from `0x40433e4c` through `0x40434008`. The appended diagnostic code survives
that interval. Decompressed sections are injected, a memory-controller helper
is stubbed, and later boot stages remain untested. Its report records these
limits separately from the package checks.

The original ZA table declares RW sources at `0xe1800100` and `0xe1800420`,
while the original compressed length prefixes are at `0xe0b45f2a` and
`0xe0b45fa7`. Thus the table already differs from the compacted stream locations
before repacking. The builder preserves these fields. Complete containers now
also preserve the actual compressed-stream positions: a smaller zlib stream is
padded with valid nonfinal empty DEFLATE blocks to the original exact byte count.
If no tested compression setting fits, the build fails instead of moving RW.
The output is decompressed again with exact size, end-of-stream and checksum
checks. This removes the relocation dependency. Complete builds using these
preserved positions subsequently booted on the SPEC `0103` device.

The requested configurable behavior is specified in
[Per-color ink control options](ink-control-options.md). The calibration build
below implements the core counter behavior and live per-color low/empty forms.
The new settings writer uses two checksummed native flash files and a 20-byte
cache in the exact startup alignment gap. Emulated startup and policy tests pass;
normal-restart retention was subsequently verified after adding the native file
commit. Advanced cartridge overrides remain unimplemented.

## Experimental calibration container

Add `--calibration` to the same exact-source builder:

```sh
uv run --no-project --with-requirements requirements-dev.txt \
  tools/build_bh17_diagnostic.py inputs/mfc-j5730dw/D0061H_ZA.djf \
  analysis/j5730-calibration --calibration
BROTHER_BH17_IMAGE=inputs/mfc-j5730dw/D0061H_ZA.djf \
BROTHER_BH17_CONTROL_DIR=analysis/j5730-calibration \
  uv run --no-project --with-requirements requirements-dev.txt \
  -m unittest discover -s tests -v
```

The build reuses `src/native_level_model.c` and the original level-parser behavior.
Shared request-envelope validation in `src/web_request.c` also serves rule saves.
The separate ZA bindings follow the original transaction sequence: reserve the
printer, reject stale or gated state, calculate one selected color's total and
sensor counters, write and read back physical storage, then publish coherent RAM
and pending state in a short dispatch-disabled section. Failed storage operations
attempt verified restoration and report uncertainty separately.

The form is appended to `/general/status.html` through the existing page wrapper,
so it is reachable from the normal status navigation. It uses native login,
authenticated same-origin POST and the original parser. Only the selected color
is calibrated. The form has no CSS, JavaScript or external assets; compiled
rendering tests cap the complete panel, including rules, cleaning and the
catalogue, at 16 KiB. Standalone previews are not embedded or required to build.

The calibration build also implements the original project's two counter
policies: the near-sensor source derives its logical result from total usage,
and `0x404d30dc` suppresses counter-derived EMPTY. The latter patch is compared
with the original wrapper for all 256 input values, with logging on and off.
Raw optical samples remain available in native diagnostic memory. Cartridge
presence, chip communication and authentication errors retain their separate
handling. The additional chip-counter policy below extends the empty rule.

Both policies default to all four colors. `--count-based-low-colors` and
`--continue-empty-colors` independently accept `all`, `none`, or comma-separated
`black,yellow,cyan,magenta` selections. These are defaults when no saved rules exist.
The native page changes each color's rules through a separate authenticated
**Save rules** form without recalibrating counters. Tests cover all 16 masks, all 256
counter outputs, sensor thresholds and mixed selections in generated payloads.

USB interface 0, alternate 0 exposes the printer class `7/1/2`, with bulk OUT
`0x01` and IN `0x82`. Matched PJL responses confirm firmware identity, status,
configuration and reported memory capacity. Delayed replies must be drained and
matched to their query. `RNVRAM ADDRESS=0` and `159` returned no data in the
observed installed Y state. The examined ZA RNVRAM handler narrows its address
to 16 bits and reads one EEPROM byte; it is not an executable-flash read API.
The separate native debug dump writes to a USB mass-storage file, and no reachable
PC-cable debug-console path has been established. No installed-Y firmware backup
has been obtained.

Two diagnostic USB transfers completed at the host. The second started with
the cover closed and verified `CODE=10001`, `ONLINE=TRUE`, but subsequent
queries still reported Y and the original status page. USB receipt did not
establish installation.

The ZA TFTP write handler checks the remote filename as an administrator
password and opens the traced legacy receiver. A final short data block closes
that receiver and reaches its CRC/model gate. A live TFTP read request was
rejected as an illegal operation. The system TFTP client was checked against
a local UDP receiver for unchanged binary bytes and correct final-block framing.
It then reported all 27,897,159 diagnostic bytes transferred to the printer,
with per-packet retries. HTTP and USB control queries stopped responding
afterwards. A physical restart subsequently confirmed the installed diagnostic
page; a completed transfer by itself had not established that result.

`transfer_bh17_network.py` provides a separate experimental TCP option using
the original repository's sender and write-side EOF. Exact package and device
guards plus a ready/online check precede transmission. Eleven focused USB/TCP
tests pass; an independent review's low-severity transport-label finding was
corrected. No TCP firmware transfer has been performed.

Ten additional original/patched comparisons execute the native empty-state
caller, counter wrapper and state setter. Starting with all four colors marked
empty, the patched path clears old counter-derived empty bits in RAM and the
encoded persistent byte. An independently asserted cartridge fault still keeps
its matching color empty. Counter input, configuration, notifications and NVRAM
APIs are mocked; the whole task scheduler and physical storage are not tested.

Native EEPROM callbacks are patched at two guarded instruction sites to stop
after a failed lock. The new writer holds the checked EEPROM semaphore, reads
physical bytes, verifies writes, updates the cache and restores partial changes
on error. Total and sensor slots and the selected fields at `0x596` and `0x515`
are handled together. These operations are not power-loss atomic.

Printer operation type 1 reserves native resources 2 and 4. The actual resource
manager is exercised in emulation; representative direct-print and maintenance
clients are covered. This does not establish exclusion of every autonomous task
or interrupt. The sensor hook freezes logical state during the calibration
reservation, and the backend rejects relevant RAM changes before publication.

Compiled tests exercise all colors, normal/near transitions, actual native
percentage reads, stale/busy/fault rejection, physical I/O failures and rollback.
Native storage comparison and resource-manager code execute, while physical bus
and OS primitives are mocked. The final container can be passed to the same
startup and receiver commands shown above. None of these checks proves installed
Y acceptance, full boot, real EEPROM persistence or runtime timing.

An additional eight-case probe executes the original page wrapper and its
preflight instructions. Successful POST saves reach the compiled backend for
all four colors; GET, missing login, foreign Origin and a timed-out session
perform no writes. The normal service configuration, HTTP environment, page
chrome and physical services are mocked. The earlier HTTP dispatcher and live
transport are still outside this verification.

The final calibration suite ran 106 tests: 98 passed and eight were skipped for
missing private J5720DW originals. The independent core review found no confirmed
high/medium defects. Its cleanup finding led to a regression test and correction:
a failed manager unlock after a busy reservation now reports uncertainty instead
of ordinary busy status. The correction also preserves uncertainty after a
successful reservation or release followed by an unlock failure. A follow-up
review found no confirmed defects in this correction and its caller paths.

The suggested release without verified mutex ownership was not adopted. A
persistent OS unlock failure can still retain a lock or reservation and require
restart. The tests do not establish OS cleanup legality after a failed dispatch
enable. These exceptional states remain explicit validation limits.

## Payload size and build bounds

Measure the compiled firmware panel and full payload, rather than a standalone
preview. The current complete panel is under 13 KiB, without JavaScript; compiled
rendering tests enforce a 16 KiB ceiling. The build manifest records payload and
application sizes, while `layout.json` records compressed size and remaining
space. Native UI code is compiled from `control.c`; no HTML file is a build input.

The original three compressed streams are followed by 412,665 erased bytes
before the fixed second program at `0xe0c00000`. That second program is not free
padding. Complete builds preserve the original compressed-stream positions and
frame span, as well as the original RW data and fixed program.

```sh
uv run --no-project tools/bh17_layout.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf --report build/za-layout.json
```

Create the report's parent directory first; an existing report is refused.
Without a replacement payload, this check requires byte-exact reconstruction
of the original ROM0 frames. Repacking rejects non-erased padding, compressed
overflow into the second program, and expanded RO overlapping startup/RW state.
An address gap alone does not establish usable RAM or loader capacity. Startup
emulation and a real boot are separate checks.

## Cartridge checks and downgrade evidence

### Chip remaining counter

Percentage calibration writes the printer's native EEPROM consumption counters,
not the cartridge chip. The separate ZA routine `0x4062f5c8` compares four
64-bit chip remaining counts at response offsets `0x20/0x28/0x30/0x38` with 5.
A valid response with a count of 0 through 5 sets that color's exhaustion bit
in the high nibble of its output byte 2. The alternate status `0x46` uses native
stored consumption thresholds instead; it is not treated as proof of exhaustion.

The shared driver dispatcher `0x4094047a` copies a 184-byte payload into an
event `0x1a5` message with an eight-byte header. Counter-update replies (kind 2)
and startup count reads (kind 5) carry the four 64-bit remaining counts at payload
offset `0x18`, becoming message offset `0x20`. `chip.c` now clamps each valid,
Continue-selected count below 6 to 6 before this copy. Larger counts and other
fields stay unchanged. Activation kinds 1 and 3 have different contents at those
offsets, so their counts are not modified. This changes the reported value inside
the printer, not the physical cartridge chip or the calibrated percentage.

The No Cartridge path is separate from the remaining-count comparison. Startup
decoder `0x4062f6de` turns reply `2` into the high-nibble flag in output byte 1.
Classifier `0x404d9820` combines that flag with native sensor state and can assign
class 0, propagated through `0x405ed0ce` and `0x405e950e` to the cartridge fault.
Changing the numeric remaining count alone does not change this classification.
The native driver already converts reply `2` to `0x46` in selected branches at
`0x40944ce0` and `0x409449e0`. The new shared-dispatch hook applies that existing
counter-mode fallback to Continue-selected colors for reply kinds 1, 2, 3 and 5.
It also converts the observed activation reply `33` (`0x21`): the original
driver-status table at `0x41132984`, used by `0x409400e0`, maps driver result
`0x1c` to this status. Decoder `0x4062f2ce` treats it as a generic chip fault.
The internal reason for driver result `0x1c` is not established; it is not proof
of a zero counter or an authentication failure. The fallback selects existing
counter mode without treating incomplete identification fields as valid data.
Native stop, blocked settings storage, inactive replies and other error statuses
preserve the original behavior. Native sensor classification is still executed.

A 16-byte volatile cache at `0x41c00da0`, immediately after the rule state and
maintenance token, records each color's original active reply status and kind
before policy conversion. Startup clears the full extended state area. The
authenticated native page displays these original observations under Details;
an inactive `0xff` reply does not erase the last active observation.

`chip.c` also hooks the original count routine and the shared fault aggregator at
`0x4062ecae`. Continue clears only the selected color's exhaustion bit for native
response status `0` or `0x46`. Aggregation recomputes the corresponding old latch
before the original checks reassert any other faults. Native stop keeps the
original checks. Hooking both routines covers the count callers `0x4062f6b6`
and `0x4062f6de`, as well as activation through `0x4062f55c`, which calls the
aggregator directly. These wrappers retain alternate-status handling and clear
stale latches. All overwritten prologues are exact-byte guarded and replayed
before returning to the native body. Chip transport and writes stay native.

Startup `0x404d999c` calls the count path and then `0x404d89de`, which can restore
class 5 from stored cartridge-error bytes `0x5d1/0x5d3/0x5d2/0x5d4`. The count
wrapper clears a stored value of 1 only for a Continue-selected, physically
present color with status 0/0x46 and no other fault bits. Native reads and writes
perform the change; absent cartridges and unrelated faults retain the marker.

Native ARM tests reproduce the original 0/5/6 boundary, exercise all 16 color
masks and 64-bit counts, run the response/count/aggregation chain, and check stale
exhaustion latches. The count and aggregation wrappers preserve other statuses;
the shared dispatcher additionally converts replies `2` and `33` as described above.
Tests execute the dispatcher through its original queue call, cover each affected
reply kind and unchanged failed/inactive statuses and unrelated messages, and
feed the clamped reply through the unmodified native count check. A native
startup-decoder/classifier test reproduces class 0 before the fallback and checks
the resulting classification for all four colors and sensor-bit combinations.
Tests also execute the original boot-time fault restoration and the activation
decoder/count/aggregator chain for reply 33, including Native Stop and unchanged
activation metadata.

The earlier exhaustion-bit bypass was installed and booted, with saved rules
retained, but the user still observed No Cartridge after reinsertion. That
device test did not resolve the reported problem. The central response floor
candidate, SHA-256
`c27b4e286208784bfa236bad1609dff8a8067b2472d1f2f39f1cb8fe0e1fd6a5`,
also passed offline checks and was fully transferred on 2026-12-07. Following
the authorized outlet power cycle, a fresh SNMP uptime confirmed boot. Repeated
PJL reads still reported `40410` / No Cartridge (C), cartridge state 0 and
cartridge-state error 0. All four consumption counters were unchanged. This is
a failed test of the proposed fix, not evidence that spent-cartridge reuse works
or proof that the chip was successfully read. The subsequent counter-mode
fallback targets the separate classification path described above; its hardware
result must be assessed independently.

That fallback candidate (`eb67787ed19ee4e8093d361481993eae2532dd36708535d91b50e4afaed4e45d`)
passed startup/update emulation and 166 regression tests, with eight optional
tests skipped. The isolated web test now links the chip-diagnostics module and
checks that the rendered status is the original reply. Transfer completed on
2026-12-07. Following the initial outlet power cycle, the printer did not return
normally and subsequently required the USB recovery described below. A later
reinstall with a longer observation interval booted and reached Replace Ink (C),
but did not enable printing. An independent review led to a
builder guard requiring initialized rule state for chip hooks; a rebuilt package
has byte-identical firmware and corrected capability metadata.

The startup stored-fault candidate completed TFTP at 20:36:52 UTC on 2026-12-07.
The autonomous outlet-off command followed 180.002 seconds later; power remained
off for 30 seconds after acknowledgement. Normal model/SPEC/ZA and a fresh SNMP
uptime confirmed boot. Cyan then reported internal class 2/error 0, while PJL
still reported Cannot Detect (`70053`). The authenticated original-chip display
showed Cyan reply 33/kind 1, and a 39% calibration remained blocked. The next
candidate therefore adds the reply-33 fallback above. Neither the successful
power cycle nor the internal class alone establishes working printing.

The reply-33 candidate, SHA-256
`5f5ea2454de42599021ba418ce636d67dc53f144a602e08548cb8c0287fe0318`,
completed its hardware test on 2026-12-07:

- TFTP acknowledged all 27,897,159 bytes in 54,487 blocks, taking 220.6 seconds.
  Transfer completed at 20:48:57.403 UTC. The outlet-off command was sent at
  20:51:57.544 UTC, 180.141 seconds later; power was confirmed off before the
  30-second pause and confirmed on again at 20:52:31.656 UTC.
- A fresh uptime and normal model/SPEC/ZA confirmed boot. Cannot Detect disappeared;
  the initial state was Low Ink (C), ONLINE=TRUE. The authenticated page still
  showed the original Cyan reply 33/kind 1, so the working result does not claim
  that the underlying chip response was repaired or its counter rewritten.
- The existing Cyan calibration saved and read back 39%. Its total consumption
  counter changed from 563,720,583 to 201,917,263; the other colors were unchanged.
  The saved rules remained packed value 252, revision 4. PJL returned Ready
  (`10001`), ONLINE=TRUE.
- One small Cyan test page completed. The printer's total and color page counters
  each increased by one, the Cyan consumption counter increased by 39,050, the
  host queue became empty, and Ready returned. The native percentage display
  showed 38% after printing. This establishes actual printing
  with the currently installed cartridge, beyond successful job submission.

Sixteen compiled chip-path tests and seven compiled web tests passed, together
with startup and update emulation. An independent Claude review found no confirmed
code defect in the reply-33 delta and identified hardware propagation/acceptance
as unverified at review time; the subsequent device test supplies evidence for
this exact case. Per-color scope is intentional. Physical print quality was not
visually assessed; cartridge reinsertion, later depletion, long-term operation
and retention of the new 39% calibration after another restart remain untested.

### Identification and version comparison

ZA contains explicit non-genuine classification paths: `0x404d9dd8` distinguishes
chip-reported status, refill detection and decrement-counter reset, with
`CART_NONGENUINE` diagnostics. `0x404d9cde` checks a per-color low-ink count and
near-empty flags for refill detection. This is more than a text-string match,
but classification alone is not a universal printing ban.

The response processing chain through `0x4062f55c` includes status decoding,
color validation (`0x4062f266`), mask compatibility (`0x4062f210`) and checks of
additional cartridge fields against allowed table values (`0x4062ef28`). The
complete meaning of those masks and table values remains unresolved. Aggregated faults reach
`0x4062ecae`, which sets persistent `set_cart_icerr` state and per-color bits
at `0x4283598b`. `0x404d4ab2` consumes those bits to set empty state and can
persist it at logical address `0x515`. The chip response producers and their
shared dispatcher are now mapped; any cryptographic authentication protocol
remains unresolved.

The independently signature-checked V2009141632 source also contains the
non-genuine/refill/reset diagnostics. Its status decoder at `0x40620f16` has
the same 644 instruction bytes as ZA's `0x4062f2ce`, excluding intervening
literal/padding ranges. Both native routines produced identical output in
2,048 bounded emulation comparisons: all 256 status values in each of four
color slots, with output state initially zero or all ones. Other input slots
were held at `0xff`. Color validation is also byte-identical across V/ZA.
These checks do not cover response generation, other caller-selected tables,
the complete print path or Y. They establish neither a new blanket ZA ban nor
the absence of chip-specific compatibility changes elsewhere.

A [J5730DW owner report](https://www.reddit.com/r/printers/comments/1j7vpec/problem_downgrading_mfcj5730dw/)
names Y2305151925 and unrecognized third-party cartridges, but provides no
working predecessor or successful downgrade result. The reported SPEC is 0115,
not this device's 0103. The often-cited
[BRAdmin downgrade](https://www.reddit.com/r/printers/comments/w60687/comment/ihkkjn9/)
uses L3770 laser MAIN/SUB firmware and does not validate an LC3219 counter fix.
These public reports do not establish that downgrading resolves this printer's
premature-empty symptom.

## Hardware checkpoint and remaining work

The diagnostic image was transferred twice over USB without a verified update.
A subsequent TFTP transfer reported the full container. The device stopped
responding and did not automatically restart; after more than fourteen minutes,
one physical restart returned it to Ready with the custom diagnostic page.
This establishes acceptance and boot of that exact image, not general recovery
from an arbitrary faulty image. Installed-Y flash readback was not obtained.

The installed rules/calibration container passed exact package, source, model, SPEC,
installed-ZA and Ready checks. The first hostname-based TFTP attempt timed out
at ACK 1; the printer remained Ready with the old page. The hostname resolved
IPv6 before IPv4. A subsequent transfer pinned to the verified IPv4 address
reported all 27,897,159 bytes in 259.1 seconds. This comparison supports a
transport-family issue in the first attempt without proving its exact cause.
After a physical restart, the authenticated native page showed all four new
rule forms and four separate calibration forms, confirming the new build ran.

Magenta's two rules were switched from Counter/Continue to Native sensor/Native
stop and then restored. Both saves were read back, with rule revisions 1 and 2;
all consumption counters and other colors' rules were unchanged. Cyan then
saved successfully at 50%, and a fresh read confirmed that value. The other
colors' percentages and counters remained unchanged. Earlier calibration
attempts had returned busy; the reservation code was not changed, and the
earlier cause is unresolved. The actual returned HTML was rendered with native
styles and visually checked without overflow at 1440 pixels.

USB is not required for this network path. Current complete builds preserve the
original physical stream positions and do not relocate the RW streams. Remaining
validation covers interactions with
concurrent printing, maintenance and sensor tasks. Advanced cartridge overrides
remain unimplemented.

### Head cleaning and service operations

The installed and tested build adds one compact cleaning form with nine choices to the
authenticated status page:
Normal, Strong or Strongest, each for Black, Colors or All. Colors means Cyan,
Magenta and Yellow together. Black cleaning can consume some color ink as well.
Selections and the confirmation checkbox do nothing until **Start cleaning**.
The **Refresh readings** link is a GET and cannot start a cleaning.

The new adapter submits jobs 1 through 9 to the original PJL maintenance ring
queue at `0x423662b4`, under the native scheduler mutex. It checks initialization,
blocking faults and the same three operation resources used by the scheduler.
The original scheduler rechecks these conditions when it starts the job and owns
the application lifecycle. It does not call the low-level head-cleaning driver
from the HTTP task. A per-boot request token rejects replay of a submitted form.
If enqueue notification fails, the sole new queue entry is removed while holding
the mutex. An uncertain removal or unlock blocks further custom actions until
restart. Neither ink calibration nor rule settings are written by this adapter.

The original firmware handlers were emulated for all nine mappings and invalid
color arguments. One hardware test of the existing network command
`NORMALPURGE=BLACK` showed the native **Reinigen** status, returned to **Bereit**,
and advanced the consumption counters. It did not change the saved rules or their
revision. The separate [web-form hardware test](#hardware-validation-on-2026-12-07)
also completed Normal / Black cleaning and rejected a replay. The other eight
web choices, including Strong and Strongest, have offline validation only.

The expandable **ZA service codes (68 standard, 36 special)** section lists every non-empty
entry in the exact ZA standard dispatch table at `0x4102f7e0`. The
[catalogue](mfc-j5730dw-service-codes.md) distinguishes 36 documented names from
32 undocumented handlers and notes the model/mode restrictions for 45 and 37.
The separate Special Maintenance namespace has 36 entries in the initialized
data table at `0x428334f8`; their meanings are unverified. These are panel
instructions, not remote start controls. A complete remote lifecycle for those
additional service modes has not been established. Initial fill and tube
refill use about 27 ml across all colors according to the model-family service
manual, chapter 5, pages 5-46 to 5-48. Waste-ink counter resets are not included.

The complete generated panel is under 13 KiB, uses native controls and no
JavaScript. The full legacy container retains its original byte length and
compressed-stream positions. Native queue tests cover every cleaning job, ring
wraparound, request replay, busy/fault rejection, notification failure, rollback,
and scheduler rechecks. OS scheduling, physical pumps and completion callbacks
remain outside those emulation tests.

### TFTP update procedure on macOS

IPv4 TFTP has installed both earlier diagnostic/calibration builds and the
[published cleaning build](#hardware-validation-on-2026-12-07) on this SPEC `0103` device. It is separate
from the experimental USB and TCP 9100 senders. The commands below describe the
system `/usr/bin/tftp` client tested on macOS, not a portable Linux client syntax.

1. Build from the exact ZA original, run the compiled tests and startup/receiver
   checks above, and match their source, application and candidate hashes to
   `manifest.json`. Rebuild and recheck after payload changes. Record the live
   model, SPEC, installed version, Ready state, counters and saved-rule revision.
2. Use the printer's verified IPv4 address. Prefer a direct LAN connection.
   Check `route -n get PRINTER_IPV4`: HTTP working over a VPN does not establish
   TFTP transfer support. The initial request uses UDP 69; the receiver replies
   from a newly opened UDP port. Do not replace a failed TFTP attempt with an
   unverified raw TCP firmware upload.
3. Start the client interactively from the repository root:

   ```sh
   /usr/bin/tftp PRINTER_IPV4
   ```

   Enter these commands at its prompt, replacing the two placeholders in `put`:

   ```text
   binary
   options off
   rexmt 2
   timeout 10
   put FIRMWARE_FILE ADMIN_PASSWORD
   quit
   ```

   `FIRMWARE_FILE` is the local file to send: the downloaded
   `MFC-J5730DW_ZA2509120535_ink-control.bin`, or
   `BUILD_DIRECTORY/experimental-firmware.bin` from a checked local build. The remote
   filename is the printer's current administrator password, not a firmware
   filename. The tested password/path had no whitespace or quoting characters;
   this example does not establish parsing for arbitrary passwords or paths.
   Keep the password out of shell arguments, saved transcripts and public logs.
   TFTP also sends that password unencrypted as the filename on the network;
   use a trusted connection.
   Binary mode, disabled option negotiation and default 512-byte blocks match
   the tested client configuration. Other clients need their own validation.
4. Check the actual `Sent N bytes` result against `candidate_size` in the
   manifest and record any timeout or partial transfer. The client can retransmit
   packets; do not automatically start the entire upload again. A failed attempt
   requires checking the printer and outstanding update state first.
5. A full byte count establishes transport completion only. Keep power connected
   and assess the printer's update state, then follow the manual power-cycle steps
   below. After the power cycle, authenticate again and verify the expected interface,
   unchanged counters and saved-rule revision before testing new controls.

No committed automatic TFTP uploader is provided; these are the manual client
steps. A UDP 69 response or successful USB write is not proof of installation.

### Manual power cycle after updating

A manual power cycle is the expected final step of this port's tested TFTP
update workflow. In the tested updates, the display remained frozen or black,
the printer did not restart automatically, and disconnecting/reconnecting power
was needed to start the new firmware. This is the normal procedure for this
legacy path, not an exceptional recovery step. It does not describe all Brother
update methods.

The original ZA legacy receiver remains unchanged. It calls the flash routine
in mode 1, which
sets the no-internal-reboot flag at `0x41ea68a0`, then calls the native completion
helper and enters the loop at `0x4060a608`. Native instruction tests cover the
mode flag and completion loop; they do not establish the live program counter.
No custom watchdog call, interrupt-mask change or build identifier is included.

1. Keep the printer powered throughout transfer and any displayed update progress.
2. A complete TFTP transfer confirms receipt only, not flash completion. The
   selected observation interval is **3 minutes after the full
   transfer completes**. Check the display during that interval. This is the
   requested workflow timing, not a verified external flash-completion signal.
3. This path currently has no verified external flash-completion signal.
   If completion is uncertain, leave power connected. A frozen/black display
   or a wait of over eight minutes does not prove completion. Do not interrupt
   displayed `Program Updating` progress. Once flashing has finished, disconnect
   power for 30 seconds and reconnect it. Automatic reboot and power-button
   restart did not work in the tested completion state.
4. Confirm the home screen, then open the authenticated status page and verify
   the saved rules, revision and ink readings.

An experimental watchdog hook did not produce an automatic restart on this
printer. A subsequent interrupt-mask restoration was reviewed offline but never
installed. The user chose the simpler manual workflow, and both additions were
removed. Historical freeze observations do not prove a specific live hang point.

The native percentage setter (`0x4046cd44`, properties `0x1a` through `0x1d`)
logs an unsupported property while returning zero. Four native emulation cases
confirm that it performs no calibration. The actual `editdot` entry at
`0x4059f294` accepts four 64-bit totals and a color mask. Eight bounded cases
confirm selected-color RAM/storage behavior with mocked NVRAM access: a native
mode can restore the previous stored total instead of applying the requested
one, and fractional counters remain unchanged. This function alone is not a
coherent calibration transaction. The new backend handles sensor counters,
state flags and exclusion separately. Selected-color hardware save/readback is
now verified, including calibration retention after a confirmed restart.

The editable rule records use a separate native filesystem. Successful close
and readback did not establish durability: after a confirmed normal power-button
cycle, the rule revision returned from 2 to 0. The original firmware's file
writers call `ffs_Transact` at `0x40a00184` after closing their files. The custom
writer had omitted that call. It now verifies the closed record, commits its
path, reads it again and only then publishes the new cache and success result.
Any write, close, verification or commit failure blocks further custom storage
operations until restart. The previous active cache is retained. Tests separate
visible file contents from committed contents and simulate a reboot from the
latter; native wrapper instructions also verify argument and error handling.
After installing the correction, a confirmed normal power-button restart
retained the exact saved revision 2 and all rule values; the four consumption
counters were also unchanged. SNMP uptime decreased across this cycle. This
establishes the tested normal-cycle retention, not arbitrary power-loss atomicity.
The attempted
independent Claude review returned a refusal with no findings, not a passed review.

Further native EEPROM emulation covers the eight counter slots, 1-, 4- and
32-byte write boundaries, read/write errors and readback mismatches. The lower
routine at `0x40473a84` reads actual device bytes through its hardware callback,
compares written bytes and retries a mismatched write once. Mode 0 bypasses the
RAM cache. Physical bus operations are mocked in these tests.

The standard read/write callbacks continue after a failed semaphore acquisition;
both can return success without holding that semaphore. A failed write on a
second page can also leave a partially changed EEPROM field while its cached
copy remains unchanged. Thus cached readback and a successful driver return
cannot establish a coherent calibration. The shared EEPROM semaphore is stored
at `0x41ecde04`; using it requires checking acquisition and avoiding an unverified
recursive acquisition through the standard callbacks.

The printer driver starts separate control, sensor, image and cartridge tasks.
The control task receives messages at `0x404de8e2` and dispatches them through
`0x404dd7f4`. Handling calibration in that task is a possible serialization route,
but it does not by itself exclude other tasks or active hardware. The new native
operation reservation covers the examined clients; coverage of every relevant
writer is not established. A selected-color hardware transaction succeeded while
the printer was Ready; this does not establish all concurrent hardware paths.

Brother's [failed-update FAQ](https://support.brother.com/g/b/sp/faqend.aspx?c=gb&lang=en&prod=mfcj5730dw_eu_as&faqid=faq00100273_001)
includes this model and instructs retrying its official Firmware Update Tool
over USB. That documents recovery from the described vendor-update error; it
does not establish recovery from an arbitrary broken custom image.

Raw printer responses, host/serial data, downloaded originals and disassembly
remain in ignored local directories. Firmware transfers and the diagnostic
restart are recorded there separately from the successful calibration and rule
writes. A one-page print under the installed custom build increased the device
page count and all four consumption counters without cartridge error codes.
Cyan moved from 50% to 49% at the integer display boundary. This establishes
processed-page consumption, not visual print quality or physical ink quantity.

## USB recovery from the striped loading screen

The exact-model [service manual SM-FAX173](https://www.ifixit.com/Document/OZOgF4AWdYWWYSyi/brother-mfc-j2330dw-j2730dw-j5330dw-j5335dw-j5730dw-j5830dw-j5930dw-service-manual.pdf)
shows the alternating vertical stripe pattern on printed page 4-4 (PDF page 259)
as the final firmware-loading-mode screen. Pages 4-3 and 4-4 specify a UPD file
sent through the maintenance USB printer. This is distinct from the normal
maintenance-mode-28 USB-stick workflow on page 5-17.

On 2026-12-07, the operator supplied the matching striped-screen photo and
connected USB. Read-only USB inspection returned `04f9:0152` and
`MFG:Brother;CMD:HBP;MDL:BHL2-Maintenance;CLS:PRINTER;`. Interface 0, alternate 0
was printer class 7/1/2 with bulk OUT `0x01` and IN `0x82`, both 64-byte maximum
packets. The normal Mac Firmware Update Tool reported that it could not find a
machine. These descriptors identify the maintenance transport, not the exact
physical model; the operator's model label was checked separately.

The verified original `D0061H_ZA.djf` contains the recovery stream at byte 143
through byte 27,897,186 inclusive. `UpdRom1Offset` is relative to that start, and
`UpdProgramFileSize` describes its last-byte offset. Extracting these unchanged
bytes gives a 27,897,044-byte UPD with SHA-256:

```text
a9680cb232c4d04abfe060bb8063c32592d311396c3ade4d9e757312b295e883
```

The exact source hash, source signature, frame checksums, ROM0 checksum, ROM1
checksum and these boundaries were verified before sending. The recovery stream
omits the outer PJL command, model/CRC wrapper and outer signature; its firmware
contents are original. This is extraction, not a filename change or a new patch.
The hardware result below establishes acceptance for this exact model, source
and loader state.

One direct USB bulk transfer completed without issuing a USB reset, configuration
change, partial-write retry or outlet power-cycle command. Its recorded times were:

| Event | UTC on 2026-12-07 |
| --- | --- |
| Recovery preparation/transfer record started | 19:37:07 |
| All 27,897,044 bytes transferred | 19:37:36 |
| First recorded normal USB identity `04f9:03d5` / MFC-J5730DW | 19:39:46 |

The operator observed stripes moving left and right during recovery and then
confirmed that the printer returned and worked. A fresh model/SPEC/ZA query and
SNMP uptime confirmed the running printer. The first recorded normal detection
was about **2:10 after transfer**, or **2:39 after the transfer record started**.
Polling did not measure the exact internal flash-completion instant. The
cartridge problem remained separate: the restored original reported Cyan Cannot
Detect (`70053`), with the same consumption counters as before.

The operator initially selected **2:30 after complete transfer** for TFTP
observation, then changed the instruction to an autonomous power cycle after
**3 minutes**, followed by 30 seconds without power and a boot check. This timing
applies only to a successful, complete transfer, never to a partial or failed
transfer or known active update progress. It is an operator instruction, not a
new display observation or a verified flash-completion signal.
A previous cycle had been initiated
only about 41 seconds after transfer; interrupted flashing is a plausible cause
of the subsequent loading-mode state, not a proven diagnosis. Recovery USB and
TFTP have different completion behavior. Moving stripes or any displayed update
progress must not be interrupted regardless of the chosen interval.

`tools/prepare_bh17_recovery.py` reproduces the verified original extraction;
`tools/transfer_bh17_recovery.py` inspects by default and sends only with explicit
physical model confirmation, a new report and the observed maintenance USB
identity. It accepts only bytes identical to the pinned original source stream.
Both public tools also pin the hardware-tested payload size and SHA-256. The
hardware transfer used a private helper; the public CLI refactor was checked with
mock USB success, enumeration, partial-write, interruption and report-failure paths,
plus an exact-source extraction comparison. It has not had a separate hardware
recovery run. Only this model with SPEC `0103` was tested.

The following modified-firmware reinstall completed TFTP at 19:50:17 UTC.
After the selected 150-second observation and a fresh no-progress display
confirmation, the outlet-off command was sent at 19:52:48 UTC (151 seconds later).
Power was restored after 30 seconds of confirmed off state. A fresh uptime and
normal identity confirmed boot; saved rules remained at revision 4. The cartridge
fault changed to Replace Ink (C), and printing remained blocked. This observation
does not validate a universal flashing duration or solve the cartridge problem.
See the [README recovery procedure](../README.md#recover-a-j5730dw-showing-vertical-stripes).
