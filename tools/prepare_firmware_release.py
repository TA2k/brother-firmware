#!/usr/bin/env python3
"""Verify a built J5720DW R candidate and collect its release assets offline."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

from build_firmware import FLASH, ROM0, RO, HOOK, payload_from_elf, thumb_function_symbol
from extract_djf import extract
from make_counter_candidate import SOURCE_SHA256
from transfer_firmware import load_candidate

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE_NAME = 'MFC-J5720DW_R2401191337-F58C_ink-control.bin'
ASSETS = (FIRMWARE_NAME, 'manifest.json', 'LICENSE', 'SHA256SUMS')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(source, directory, output, *, repository, commit, run_id):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Expected a GitHub owner/repository')
    if not re.fullmatch(r'[0-9a-f]{40}', commit) or not re.fullmatch(r'[1-9][0-9]*', run_id):
        raise ValueError('Expected a full commit SHA and positive workflow run ID')
    if output.exists():
        raise FileExistsError('Release directory must be new')
    if digest(source.read_bytes()) != SOURCE_SHA256:
        raise ValueError('Exact original R firmware required')
    candidate, manifest = load_candidate(directory)
    if (manifest.get('output_file') != 'firmware.bin' or
            not re.fullmatch(r'R2401191337:[0-9A-F]{4}', manifest['required_installed_firmware']) or
            manifest.get('features', {}).get('web_counter_editing') is not True):
        raise ValueError('Expected the supported R calibration build and installed-version guard')
    elf = (directory / 'control-payload.elf').read_bytes()
    payload, entry = payload_from_elf(elf)
    sensor = thumb_function_symbol(elf, 'cfw_count_based_sensor')
    # The extractor expects the official wrapper; load_candidate checked the legacy prefix.
    with tempfile.TemporaryDirectory() as temporary:
        wrapped = Path(temporary) / 'inspect.djf'
        wrapped.write_bytes(b'\x1b%-12345X@PJL EXECUTE BRDOWNLOAD\n' + candidate[47:])
        logical, streams, layout = extract(wrapped)
    ro = next(raw for name, raw, _ in streams if name == 'ro')
    if (logical[FLASH - ROM0:-27] != payload or
            ro[HOOK - RO:HOOK - RO + 4] != entry.to_bytes(4, 'big') or
            ro[0x402a47e2 - RO:0x402a47e2 - RO + 10] !=
            bytes.fromhex('4b01471846c0') + sensor.to_bytes(4, 'big')):
        raise ValueError('Firmware payload or hooks differ from the emulated ELF')
    if (digest(ro) != manifest['code_patch']['candidate_ro_sha256'] or
            manifest.get('candidate_firmware') != 'R2401191337:' + layout['firmware_checksum']):
        raise ValueError('Expanded firmware or version differs from the manifest')
    report_bytes = (directory / 'emulation-verification.json').read_bytes()
    report = json.loads(report_bytes)
    if (report.get('kind') != 'compiled-control-payload-emulation-with-mocked-native-devices' or
            report.get('hardware_test') is not False or report.get('printer_access') is not False or
            report.get('elf_sha256') != digest(elf) or
            report.get('candidate_sha256') != digest(candidate) or
            not report.get('cases') or
            any(case.get('passed') is not True or case.get('guard_released') is not True
                for case in report['cases'])):
        raise ValueError('Emulation report is missing, failed or for another candidate')
    url = f'https://github.com/{repository}'
    provenance = {
        'model': 'MFC-J5720DW', 'spec': '0003', 'source_firmware': 'R2401191337:F58C',
        'source_sha256': SOURCE_SHA256, 'candidate_sha256': digest(candidate),
        'required_installed_firmware': manifest['required_installed_firmware'],
        'repository': repository, 'commit': commit,
        'workflow_run': f'{url}/actions/runs/{run_id}',
        'hardware_validation': 'This workflow performs offline validation only',
    }
    release_manifest = dict(manifest, output_file=FIRMWARE_NAME, release_build=provenance)
    data = {
        FIRMWARE_NAME: candidate,
        'manifest.json': (json.dumps(release_manifest, indent=2) + '\n').encode(),
        'LICENSE': (ROOT / 'LICENSE').read_bytes(),
    }
    notes = f'''# Experimental MFC-J5720DW R firmware

Target: **MFC-J5720DW, SPEC 0003**, original source **R2401191337:F58C**.
Required currently installed version: **{manifest['required_installed_firmware']}**.
Candidate version: **{manifest['candidate_firmware']}**.
The filename identifies the original source firmware; the installed-version
requirement is recorded separately in the manifest.
Do not use this package on another model, SPEC or installed firmware version.

Built from [{commit}]({url}/commit/{commit}).
[Workflow run]({url}/actions/runs/{run_id}).
Candidate SHA-256: `{digest(candidate)}`.

This build adds English per-color ink calibration and consumption-based low-ink
detection. It retains the R counter-based EMPTY patch. Other cartridge and
sensor fault gates can still stop printing. It does not include the J5730DW's
per-color policy switches or cleaning controls.

Checks cover the exact original source, container reconstruction and checksums,
host C tests and compiled ARM payload emulation with mocked native devices.
This English build has not been tested on hardware. Emulation does not establish
physical storage persistence, update acceptance, flash completion or boot.
The manifest's validation limits are retained. This is not a manufacturer-signed update.

Download `{FIRMWARE_NAME}`, `manifest.json`, `LICENSE` and `SHA256SUMS`
into one directory. Only the `.bin` is sent to the printer. Verify the files with
`sha256sum -c SHA256SUMS` on Linux or `shasum -a 256 -c SHA256SUMS` on macOS.
Use the matching repository checkout's `tools/transfer_firmware.py DIRECTORY`
to inspect the package offline. Follow the [upload instructions]({url}/blob/{commit}/README.md#4-review-and-upload-explicitly)
for an explicit transfer using `--host`, `--send` and `--report`. The uploader
checks the live model, SPEC and installed version before sending over TCP 9100.
There is no automatic retry. Transfer completion does not prove flashing is
finished. The J5730DW TFTP and power-cycle observations do not establish this
model's completion procedure. Never interrupt displayed update progress.

This package incorporates Brother firmware. The project's MIT license covers
its original patch code, not manufacturer content, and does not grant rights
to redistribute that content. See [licensing scope]({url}/blob/{commit}/docs/licensing.md).
'''.encode()
    data['SHA256SUMS'] = ''.join(f'{digest(data[name])}  {name}\n'
                               for name in sorted(data)).encode()
    if set(data) != set(ASSETS):
        raise ValueError('Unexpected release asset set')
    output.mkdir(parents=True)
    for name, raw in data.items():
        with (output / name).open('xb') as stream:
            stream.write(raw)
    (output / 'RELEASE.md').write_bytes(notes)
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.directory, args.output,
                            repository=args.repository, commit=args.commit,
                            run_id=args.run_id), indent=2))


if __name__ == '__main__':
    main()
