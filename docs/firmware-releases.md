# Firmware releases with GitHub Actions

Two manually started workflows download an exact original, build its matching
patch and publish an experimental **pre-release**. Neither connects to a printer.

| Workflow | Supported target | Installed-version input |
| --- | --- | --- |
| **Build and release MFC-J5720DW R firmware** | MFC-J5720DW, SPEC 0003, R2401191337 | Required exact current version; default `R2401191337:F58C` |
| **Build and release MFC-J5730DW ZA firmware** | MFC-J5730DW, SPEC 0103, ZA2509120535 | No input |

## MFC-J5720DW R

The workflow file is `.github/workflows/firmware-release-j5720dw.yml`. Push it to
the repository's default branch, then open **Actions > Build and release
MFC-J5720DW R firmware > Run workflow**. Select the source branch and enter the
exact version currently reported by the printer. The default is the original R
version; if a custom R build is installed, supply its full version including
checksum. The uploader later enforces this value, so one package is only usable
with that installed-version guard. Changing this input does not choose a
different source or provide a downgrade from another firmware family.

The workflow always downloads `LZ5014_R.djf` from the fixed official HTTPS URL
and requires SHA-256
`e57db7c645a5add6cfe5a486ad7755de154870cd4f228b63ce4ca7addb822eca`.
It runs the existing R builder, source and private-R integration tests, host C
checks and compiled ARM payload emulation with mocked native devices. The P
comparison and private ZA tests are skipped because their inputs are absent.
Packaging checks the embedded payload and hooks against the emulated ELF and
binds the passing report to the candidate hash. It retains the uploader's model,
SPEC and installed-version guards.

Each manual run creates a pre-release tagged `mfc-j5720dw-r-RUN_ID-RUN_ATTEMPT`.
The read-only build and separate write-enabled publishing jobs use the same
checksum-before-publication procedure described below for the ZA workflow.
There is no release on an ordinary push or pull request.

The four R downloads are `MFC-J5720DW_R2401191337-F58C_ink-control.bin`,
`manifest.json`, `LICENSE` and `SHA256SUMS`. Download them together and verify
the checksums. Emulation runs during the build; report files are not published. The manifest
records source commit and run provenance in `release_build`. Inspect the package
with `tools/transfer_firmware.py DIRECTORY` from the matching source checkout;
follow the [explicit upload instructions](../README.md#4-review-and-upload-explicitly)
for TCP 9100 transfer. No ELF, original image or expanded firmware is released.

The R build has per-color calibration and consumption-based low-ink detection,
plus the existing counter-based EMPTY patch. It does not acquire the J5730DW
policy switches or cleaning controls. This English R build has no hardware
validation; emulated storage is not physical retention. The J5730DW-specific
TFTP and manual power-cycle observations must not be assumed for this model.
The licensing limits at the end of this guide apply to both workflows.

## MFC-J5730DW ZA

The **Build and release MFC-J5730DW ZA firmware** workflow downloads the pinned
original ZA image, builds the patched calibration firmware, runs offline checks
and publishes a GitHub **pre-release**. It supports only **MFC-J5730DW, SPEC 0103**
and original firmware **ZA2509120535**. It never connects to a printer.

### Run the ZA workflow

1. Commit and push the source, including `.github/workflows/firmware-release.yml`,
   to your fork. The workflow must exist on the repository's default branch for
   the manual **Run workflow** control to appear.
2. Open **Actions > Build and release MFC-J5730DW ZA firmware > Run workflow**.
   Select the source branch you intend to build and start the run.
3. After both jobs succeed, open the release URL in the run summary or the
   repository's **Releases** page.

There is no release on ordinary pushes or pull requests. Each manual run uses
`mfc-j5730dw-za-RUN_ID-RUN_ATTEMPT` as its tag and targets the exact checked-out
commit. Rerunning creates a new tag, rather than replacing an existing package.
Releases remain marked as experimental pre-releases and are not set as Latest.
The publishing job uses the repository's automatic `GITHUB_TOKEN` with
`contents: write`; no personal access token or printer password is needed.

### What is checked for ZA

- Download from the fixed official HTTPS URL. The required source SHA-256 is
  `ae372126058fa9a51fb2fc132f408126bd811c8bf33ae1fa4788ad1f5c03e5ed`.
  A changed or unavailable source stops the workflow; it does not select another
  firmware or disable the source guard.
- Build the existing calibration payload with pinned development dependencies.
  Both low/empty policies default to all colors; existing saved rules still
  take precedence on the printer.
- Run the source, compiled-payload and private-ZA native tests, plus host C
  component checks. Tests for the separate J5720DW images are skipped because
  the workflow does not download those private inputs.
- Execute the startup and receiver emulators against the actual new package.
- Re-verify the complete container, payload source hashes and hash-bound reports
  before collecting the release assets.
- Check assets after transfer between jobs and again after downloading them
  from the draft GitHub release. Publish only after these checks succeed.

The build job has read-only repository permissions. The separate publishing job
receives only the selected assets and has release write permission. The original
`.djf`, expanded images, compiler output, local HTML previews and browser artifacts
are not uploaded. A failed publication can leave a draft release for inspection;
the workflow does not overwrite or automatically delete it.

### ZA release files

| File | Purpose |
| --- | --- |
| `MFC-J5730DW_ZA2509120535_ink-control.bin` | Complete patched legacy update container |
| `manifest.json` | Candidate filename and hashes; features, limits and build provenance |
| `LICENSE` | MIT notice for this project's own code, not manufacturer content |
| `SHA256SUMS` | SHA-256 checksums for all other assets |

Download all four files into one directory. Instructions are in the release
notes; startup and receiver checks run during the build. Verify the downloads with
`shasum -a 256 -c SHA256SUMS` on macOS or `sha256sum -c SHA256SUMS` on Linux.
Only the `.bin` is sent to the printer. Follow the
[TFTP instructions](mfc-j5730dw-investigation.md#tftp-update-procedure-on-macos),
including the [manual power cycle](mfc-j5730dw-investigation.md#manual-power-cycle-after-updating).
Release creation does not flash a printer and does not validate physical update
completion. The original image and expanded application are still needed when
using the repository's separate offline inspection tools; a release asset set
is not a replacement for their build directory.

## Validation and licensing limits

These are experimental packages, not manufacturer-signed or manufacturer-supported
releases. The [recorded ZA release passed hardware tests](mfc-j5730dw-investigation.md#hardware-validation-on-2026-12-07)
of installation, power-cycle boot, retained counters/rules and Normal / Black web
cleaning with replay rejection. The other eight cleaning choices have offline
validation only. General service codes remain a catalogue without remote start
bindings. The English R rebuild has no hardware validation.

CI performs offline checks; it does not establish hardware validation of future
builds. Build manifests retain their build-time validation flags and observations.
Later device results are recorded separately by candidate hash in the target
profile, investigation and release notes. Cartridge compatibility and recovery
remain outside the completed ZA device tests.

Patched binaries contain manufacturer content. The project's MIT license covers
its own source, not Brother's firmware, and does not grant redistribution rights
for that content. See [Licensing scope](licensing.md). The Git source tree keeps
original and generated firmware excluded; the manually started workflow is the
explicit publication path for generated packages.
