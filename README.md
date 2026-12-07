# Brother Ink Control

Experimental firmware customization for the **Brother MFC-J5720DW** and
**MFC-J5730DW**, adding English ink controls to the printer's existing web interface.

A visibly full cartridge can still enter the printer's low-ink state. This
project adds per-color calibration from **1% to 100%** and updates the native
consumption/sensor counters. Both builds support consumption-based low-ink
detection. The J5730DW also has persistent low/empty rules for each color.
Its current Continue rule also clamps valid chip remaining-count replies to at
least 6, bypasses the separate chip-counter exhaustion check and selects native
counter mode for chip replies 2 and 33. On the tested J5730DW, the reply-33 fix
removed Cyan's Cannot Detect fault, allowed calibration to 39%, and completed a
color test page with consumption counting. Reinsertion and long-term operation
with this fix have not yet been tested.
Percentage calibration does not write the chip.

**Use only the package for your exact model and SPEC.** The two models use
different firmware formats, native bindings and update procedures. Other models
or source revisions need their own reverse engineering and validation.

## Status and scope

| Item | MFC-J5720DW | MFC-J5730DW |
| --- | --- | --- |
| Exact original source | `LZ5014_R.djf`, `R2401191337:F58C` | `D0061H_ZA.djf`, `ZA2509120535` |
| SPEC | `0003` | `0103` |
| Per-color calibration | 1% to 100%, real consumption/sensor counters | 1% to 100%, real consumption/sensor counters |
| Low/empty behavior | Consumption-based low detection and counter-based EMPTY suppression | Persistent low/empty rules, selectable per color |
| Cleaning controls | Not included | Normal, Strong and Strongest for Black, Colors or All; Normal / Black web cleaning hardware-tested |
| Update procedure | Guarded TCP 9100 uploader | Tested IPv4 TFTP path, followed by manual power cycle after flashing |
| Validation | Host C tests, container checks and ARM emulation; current English build not hardware-tested | Hardware-tested reference builds: TFTP installation, power-cycle boot, retained counters/rules, Normal / Black web cleaning and replay rejection; calibration/printing tests. New builds receive offline validation |

Both interfaces use the authenticated native status page at
`http://PRINTER_ADDRESS/general/status.html`, with one color per calibration save.
See [Ink Control options](docs/ink-control-options.md) for the J5730DW controls.

The Git source tree contains no original Brother firmware, vendor updater,
extracted image, generated firmware binary, personal printer data or credentials.
Manual [release workflows](docs/firmware-releases.md) can download the exact
R source for the J5720DW or ZA source for the J5730DW, build and check the
matching patch, and publish an experimental firmware pre-release. This project
is not affiliated with or supported by Brother.

## Download firmware or create a release

Open [Releases](https://github.com/TA2k/brother-firmware/releases) and select the
package whose title names your model and source revision. Download all uploaded
firmware files from that release together, read the release notes, and verify `SHA256SUMS` before
using the model-specific update procedure:

- **MFC-J5720DW R:** `MFC-J5720DW_R2401191337-F58C_ink-control.bin`.
  The installed version must match the manifest's `required_installed_firmware`.
  The filename identifies the original source firmware, not that installed-version guard.
  Use the matching source checkout's `tools/transfer_firmware.py RELEASE_DIRECTORY`
  with the directory containing these downloads.
  Follow [Review and upload explicitly](#4-review-and-upload-explicitly).
- **MFC-J5730DW ZA:** `MFC-J5730DW_ZA2509120535_ink-control.bin`.
  Follow the [TFTP instructions](docs/mfc-j5730dw-investigation.md#tftp-update-procedure-on-macos)
  and [manual power-cycle procedure](docs/mfc-j5730dw-investigation.md#manual-power-cycle-after-updating).

Each release also includes `manifest.json`, `LICENSE` and `SHA256SUMS`.
Verification runs during the build; report files are not release downloads.
GitHub also lists automatic source-code archives. They are not firmware files
and are not included in `SHA256SUMS`.

With repository write access, open **Actions**, select **Build and release
MFC-J5720DW R firmware** or **Build and release MFC-J5730DW ZA firmware**, then
choose **Run workflow** on `master`. The R workflow asks for the printer's exact
installed version; its default is `R2401191337:F58C`. Each workflow downloads its
pinned original, builds and checks the patch, and publishes an experimental
pre-release with the named firmware and upload metadata. See the [release guide](docs/firmware-releases.md).
For your own copy, fork the repository and enable Actions in the fork first.

## Before building

Firmware modifications can make the device unusable. The J5720DW build always
uses consumption-based low-ink detection. On the J5730DW this applies to colors
with that rule selected. For those colors, the optical near signal no longer
decides the low-ink state.
Other cartridge/fault gates remain separate. Multi-field writes
are not power-loss atomic, and simulated read-back is not proof of physical
EEPROM persistence. Use a device you own and have a recovery plan suitable for
that exact hardware.

Both builders are offline. The R uploader only transmits with an explicit
`--send`, printer address and report path. The ZA update procedure is documented
separately. Neither a completed upload nor a passing emulation test proves a
successful device update.

## Requirements

The tested workflow is Linux with Python 3.12, a host C compiler (`cc`), and
GNU binutils (`nm`). Python 3.10+ can run the standard-library tools; Python
3.12 is recommended for the pinned tool wheels. On other versions, Unicorn
may require a native source build with additional dependencies.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

The pinned tools are Zig **0.13.0** and Unicorn **2.1.2**. No package is installed
into the printer. `tools/build_firmware.py` finds Zig on PATH or in the
installed `ziglang` package; `--zig /path/to/zig` overrides that selection.

## MFC-J5720DW R: build and install

These steps apply only to **MFC-J5720DW, SPEC 0003**, using the exact original R
image. For the other model, use the [J5730DW ZA instructions](#mfc-j5730dw-za-build-and-install).

### 1. Identify the printer without updating it

```sh
python tools/firmware_download.py --printer PRINTER_ADDRESS --query-only
```

Record model, SPEC, firmware ID and exact version. Query output may contain the
serial number; redact it before sharing. A normal download request, unlike
`--query-only`, contacts Brother's firmware server and can include that serial.
The vendor endpoint may change or decline to provide the required old image.

Obtain your own original firmware. Copy it to `inputs/LZ5014_R.djf`, or use
`--source` when building. The required source SHA-256 is:

```text
e57db7c645a5add6cfe5a486ad7755de154870cd4f228b63ce4ca7addb822eca
```

For the supported image, the following tools inspect it offline:

```sh
python tools/verify_update_signature.py inputs/LZ5014_R.djf
python tools/extract_djf.py inputs/LZ5014_R.djf build/extracted
```

An embedded-key signature check establishes internal consistency. A separately
trusted reference key is needed to establish manufacturer-key trust. The exact
source-hash guard is an additional target restriction.

### 2. Run tests

These checks need no printer and no proprietary firmware input:

```sh
python -m unittest discover -s tests -v
python tools/verify_components.py
```

Firmware integration tests run when `BROTHER_FIRMWARE_DIR` points at a directory
containing the exact original R image; P comparison tests additionally need the
original P image. They are skipped on a clean clone without those private files.

```sh
BROTHER_FIRMWARE_DIR=/path/to/private/firmware python -m unittest discover -s tests -v
```

### 3. Build an English firmware package

Use the **exact version currently reported by the printer** for the installed-
version guard. This example assumes an unmodified supported R image:

```sh
python tools/build_firmware.py \
  --source inputs/LZ5014_R.djf \
  --installed-firmware R2401191337:F58C \
  --output build/control
python tools/emulate_firmware.py --directory build/control \
  --report build/control/emulation-verification.json
```

If a previous custom build is installed, supply its reported version instead,
for example `R2401191337:39B9`. The source image must still be the exact original
R file, not a previously patched update.

The output contains `firmware.bin`, `manifest.json`, `control-payload.elf`, and
linker metadata. The manifest records the candidate version and SHA-256. English
UI strings change the firmware checksum, so the candidate version can differ
from earlier development builds. Use the manifest from your own build.

The builder checks source identity, hook bytes, framing, lengths, ROM0 checksums,
legacy CRC and flash bounds. It re-extracts the complete ROM0 and verifies that
RW and ROM1 remain unchanged. The modified package does not have a valid Brother
RSA signature; this implementation uses the evaluated model's legacy update
path. Availability of that path on another model is not assumed.

### 4. Review and upload explicitly

Inspect a package without connecting to the printer:

```sh
python tools/transfer_firmware.py build/control
```

Only when ready to update your supported printer:

```sh
python tools/transfer_firmware.py build/control \
  --host PRINTER_ADDRESS --send \
  --report build/control/upload-report.json
```

The tool validates the package, then checks the live model, SPEC and installed
version against the manifest before sending. It does not retry failed transfers.
Keep generated reports private: they can include your printer address.
After the printer finishes updating and restarts, query its version again and
compare it with `candidate_firmware` in the manifest.

### 5. Calibrate one cartridge

1. Open `http://PRINTER_ADDRESS/general/status.html` and sign in normally.
2. Wait until the printer is idle and check the cartridge's actual ink level.
3. Enter the target percentage, check the confirmation box, and click **Save**
   on that color's row. Other colors are not recalibrated.
4. Expect **Saved and read back**. For a newly full cartridge at 100%, its total
   and sensor counters should read zero and the native bar should show 100%.
5. Use **Reload status page**, wait, and check again. Restart the printer and
   verify retention before relying on the setting. A small color print should
   resume normal consumption counting.

A stale form, busy resource, missing authentication, foreign Origin or device
fault is rejected. Write failures trigger a verified restoration attempt.
If restoration cannot be fully verified, stop making changes and preserve the
current values/error for investigation. Some first-cartridge baseline
transitions reject partial targets; 100% is the supported initial calibration.

## MFC-J5730DW ZA: build and install

These steps apply only to **MFC-J5730DW, SPEC 0103**. Obtain the exact original
`D0061H_ZA.djf` with SHA-256:

```text
ae372126058fa9a51fb2fc132f408126bd811c8bf33ae1fa4788ad1f5c03e5ed
```

Before sending firmware, query the printer without updating it and confirm the
model, SPEC and installed version:

```sh
python tools/firmware_download.py --printer PRINTER_ADDRESS --query-only
```

Record its Ready state, counters and saved-rule revision as described in the
[TFTP preflight steps](docs/mfc-j5730dw-investigation.md#tftp-update-procedure-on-macos).

With the development dependencies installed, build into a new directory:

```sh
python tools/build_bh17_diagnostic.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf build/j5730dw-za --calibration
BROTHER_BH17_IMAGE=inputs/mfc-j5730dw/D0061H_ZA.djf \
  BROTHER_BH17_CONTROL_DIR=build/j5730dw-za \
  python -m unittest discover -s tests -v
python tools/emulate_bh17_startup.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf build/j5730dw-za/patched-ZlibRo.bin \
  --report build/j5730dw-za/startup.json
python tools/emulate_bh17_update.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf build/j5730dw-za/experimental-firmware.bin \
  build/j5730dw-za/patched-ZlibRo.bin --report build/j5730dw-za/update.json
```

The output includes `experimental-firmware.bin`, `manifest.json` and private
inspection files. Use the [documented IPv4 TFTP procedure](docs/mfc-j5730dw-investigation.md#tftp-update-procedure-on-macos).
This tested path needs a manual power cycle **after flashing has finished**.
Transfer completion, a frozen/black display or elapsed time alone does not
establish that it is safe to disconnect power; follow the linked procedure.
The selected post-transfer observation interval is **3 minutes**,
measured from the completed transfer. Never interrupt displayed update progress.

After boot, sign in at `http://PRINTER_ADDRESS/general/status.html`. Calibration
and rule changes have separate Save buttons for each color. Selecting options or
confirmation boxes does not save; refreshing only reads. See
[Ink Control options](docs/ink-control-options.md) for the controls and persistence
checks, and the [investigation](docs/mfc-j5730dw-investigation.md) for hardware
validation and remaining gaps.

### Recover a J5730DW showing vertical stripes

The alternating vertical stripes shown in the service manual's firmware-loading
mode are a recovery screen. On the tested printer, USB reported
`04f9:0152` / `BHL2-Maintenance`; the normal Mac Firmware Update Tool could not
find it. Direct USB recovery with the original ZA firmware restored normal boot
on 2026-12-07. This restores Brother's original firmware, without Ink Control.

Connect a USB cable directly to the computer. Prepare the recovery file from the
exact original ZA image, then inspect it without sending:

```sh
uv run --no-project tools/prepare_bh17_recovery.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf build/j5730dw-recovery
uv run --no-project tools/transfer_bh17_recovery.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf build/j5730dw-recovery
```

The extractor verifies the pinned original, signature and internal checksums,
then copies its unchanged embedded update stream into
`MFC-J5730DW_ZA2509120535_original-recovery.upd`. Merely renaming a DJF file is
not this conversion. The original image is not included in the repository.

For the tested macOS USB path, install `libusb` if needed (`brew install libusb`),
close the vendor updater, confirm the physical model label, and send once:

```sh
uv run --no-project --with pyusb tools/transfer_bh17_recovery.py \
  inputs/mfc-j5730dw/D0061H_ZA.djf build/j5730dw-recovery \
  --send-original --confirm-model MFC-J5730DW \
  --report build/j5730dw-recovery/transfer.json
```

The maintenance USB name is generic and cannot verify the physical model. The
sender requires one Brother USB device with the tested maintenance interface;
it rejects altered recovery bytes and stops on a failed or partial write.
The service manual also documents Windows FILEDG32 with the Brother Maintenance
USB Printer driver for sending the UPD file.

**Leave power and USB connected while the stripes move.** In the recorded
recovery, 27,897,044 bytes took about 29 seconds to transfer. The first recorded
normal USB detection was **2 minutes 10 seconds after transfer completion**;
normal boot with original ZA was confirmed. Cyan Cannot Detect remained, so
this recovery did not establish working cartridge detection or printing.
That observation bounds this recovery's completion time; it is not an exact
measurement of flash duration or a guarantee for TFTP. The **3-minute** interval above
is the selected TFTP observation period; active progress always means keep waiting.

After recovery, check the normal display and query the model, SPEC `0103` and
firmware `ZA2509120535` with the identification command above. Normal USB identity
on the tested printer was `04f9:03d5`. The public recovery sender reproduces the
bytes and transport used by the private helper in that recovery; its refactored
CLI has mock transport tests, not a separate hardware recovery run.

If sending fails, preserve the report. `bytes_sent` counts confirmed bytes and
can be a lower bound after a USB error. Before `transfer_started`, fix the reported
problem and use a new report filename for another attempt. After transfer starts,
an error or interruption leaves the loader state uncertain: do not automatically
resend or power-cycle. Keep power and USB connected while stripes or progress move.
Manual retry after an interrupted or partial transfer has not been tested here.
A completed transfer without a subsequent normal boot needs further diagnosis;
there is no tested automatic retry for that case. The TFTP 3-minute power-cycle interval
does not apply to USB recovery. If preparation fails, use a fresh output directory;
the sender rejects incomplete or altered files.

A **USB stick** is a separate method requiring the normal maintenance menu:
place the original model-matching `.djf` in a top-level `BROTHER` folder, enter
maintenance mode **28**, select the file and press **Mono Start**. This menu-based
method is documented in the exact-model service manual but was not hardware-tested
here and is not the procedure used for the striped recovery screen. See
[recovery details and source](docs/mfc-j5730dw-investigation.md#usb-recovery-from-the-striped-loading-screen).

## Repository layout

- `src/`: native web UI, request validation, counter math and exact-R bindings.
- `tools/`: offline extraction/build/verification, emulator, explicit uploader.
- `tests/`: firmware-independent tests and optional private-image integration tests.
- `profiles/`: separate exact-image target identities and model-specific bindings.
- `docs/`: architecture, firmware format, validation and porting methodology.
- `inputs/` and `build/`: private/ignored inputs and generated artifacts.

## Porting with an LLM

The experimental [MFC-J5730DW ZA port](docs/mfc-j5730dw-investigation.md)
uses a separate exact-source builder and native bindings for SPEC `0103`.
It reuses the request parser and counter mathematics, adds per-color calibration
and persistent low/empty rules to the authenticated status page, and preserves
the original compressed-stream positions and second program.

The [ZA reference build passed hardware tests on 2026-12-07](docs/mfc-j5730dw-investigation.md#hardware-validation-on-2026-12-07):
[IPv4 TFTP installation](docs/mfc-j5730dw-investigation.md#tftp-update-procedure-on-macos),
power-cycle boot, retained counters and saved rule revision, and authenticated
Normal / Black web cleaning with replay rejection. Earlier builds also verified
selected-color calibration, normal-restart retention and consumption after printing.
This tested TFTP path requires a [manual power cycle after flashing](docs/mfc-j5730dw-investigation.md#manual-power-cycle-after-updating)
as its normal final step; the printer does not restart automatically, and
transfer completion alone does not prove flashing is finished.

The current source also adds nine cleaning choices: Normal, Strong and Strongest
for Black, Colors or All. All nine choices have compiled/native queue tests;
Normal / Black has completed a hardware cleaning cycle through the web form.
The other eight choices have offline validation only. The
[service-code catalogue](docs/mfc-j5730dw-service-codes.md) lists 68 standard and
36 special entries; general service codes have no remote start binding.

See [Ink Control options](docs/ink-control-options.md) for the implemented Save
behavior and remaining feature gaps. The public tree contains source and tests;
standalone HTML previews and browser artifacts stay local.

Start with [Porting to another Brother model with an LLM](docs/porting-with-llm.md).
The reusable cartridge patch has a [single target profile](docs/porting-with-llm.md#reuse-the-cartridge-patch-with-one-target-profile)
for its addresses, original instructions and data layout. Its shared logic is
independent of percentage calibration and the web interface. Compatible revisions
reuse it with recovered bindings; other native ABIs still need their own adapter.
The guide provides a staged investigation workflow, a reusable prompt and required
hardware-validation checkpoints. The existing absolute addresses, sensor
polarity, locks, storage IDs and update path must all be re-derived for a new
target; removing source guards is not a substitute for doing that work.

See also [Architecture](docs/architecture.md), [Firmware format](docs/firmware-format.md)
and [Validation scope](docs/validation.md).

## Publishing and contributions

To build and publish patched J5720DW R or J5730DW ZA firmware with GitHub Actions,
follow the [release workflow guide](docs/firmware-releases.md). It explains each
fixed target, checks, release files and remaining hardware-validation limits.

Commit source only. `.gitignore` excludes vendor images, binaries, local reports,
credentials and development environments. Review `git status` and staged files
before pushing. Do not attach raw device dumps or unredacted logs to public issues.
For a new target, include its exact revision, source hash, evidence-backed binding
map, offline tests and a clear distinction between simulation and hardware results.

To create a local Git repository and publish it yourself:

```sh
git init -b main
git add README.md LICENSE .gitignore requirements-dev.txt inputs/README.md src tools tests profiles docs .github
git diff --cached --stat
git commit -m "Initial source release"
git remote add origin https://github.com/YOUR_ACCOUNT/YOUR_REPOSITORY.git
git push -u origin main
```

## License

The original source code and documentation in this repository are licensed under
the [MIT License](LICENSE). Original Brother firmware, vendor updater binaries
and third-party dependencies are not covered by this project's license.
See [Licensing scope](docs/licensing.md) for details.
