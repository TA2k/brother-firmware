#!/usr/bin/env python3
"""Verify a built ZA candidate and collect only the intended release assets."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from extract_bh17 import SOURCE_SHA256
from repack_bh17 import verify_candidate

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE_NAME = 'MFC-J5730DW_ZA2509120535_ink-control.bin'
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
    candidate = (directory / 'experimental-firmware.bin').read_bytes()
    application = (directory / 'patched-ZlibRo.bin').read_bytes()
    verified = verify_candidate(source.read_bytes(), candidate, application)
    reports = {name: (directory / name).read_bytes()
            for name in ('manifest.json', 'startup.json', 'update.json')}
    manifest = json.loads(reports['manifest.json'])
    startup = json.loads(reports['startup.json'])
    update = json.loads(reports['update.json'])
    expected = {
        'profile_id': 'mfc-j5730dw-za-research', 'source_sha256': SOURCE_SHA256,
        'source_firmware': 'ZA2509120535', 'candidate_filename': 'experimental-firmware.bin',
        'candidate_sha256': digest(candidate), 'candidate_size': len(candidate),
        'application_sha256': digest(application), 'counter_calibration': True,
    }
    if any(manifest.get(key) != value for key, value in expected.items()):
        raise ValueError('Manifest does not describe this ZA calibration candidate')
    if (verified['candidate_sha256'] != manifest['candidate_sha256'] or
            not verified['rom0_layout']['compressed_stream_offsets_preserved']):
        raise ValueError('Candidate layout or digest differs from the verified package')
    profile = ROOT / 'profiles/mfc-j5730dw-za'
    paths = [p for p in profile.glob('*.c') if p.name != 'diagnostic.c']
    paths += list(profile.glob('*.h')) + list((ROOT / 'src').glob('*.h'))
    paths += [ROOT / 'src' / name for name in ('web_request.c', 'native_level_model.c')]
    current_sources = {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    if manifest.get('source_files') != current_sources:
        raise ValueError('Built payload sources differ from the current checkout')
    for name, report in (('startup', startup), ('update', update)):
        if (report.get('result') != 'pass' or report.get('source_sha256') != SOURCE_SHA256 or
                report.get('application_sha256') != manifest['application_sha256']):
            raise ValueError(f'{name} verification is missing, failed or for another image')
    if (startup.get('policy_cache_zeroed') is not True or
            update.get('candidate_sha256') != manifest['candidate_sha256']):
        raise ValueError('Startup state or receiver report differs from the candidate')
    url = f'https://github.com/{repository}'
    provenance = {
        'model': 'MFC-J5730DW', 'spec': '0103', 'source_firmware': 'ZA2509120535',
        'source_sha256': SOURCE_SHA256, 'candidate_sha256': manifest['candidate_sha256'],
        'repository': repository, 'commit': commit,
        'workflow_run': f'{url}/actions/runs/{run_id}',
        'hardware_validation': 'This workflow performs offline validation only',
    }
    release_manifest = dict(manifest, candidate_filename=FIRMWARE_NAME, release_build=provenance)
    data = {
        FIRMWARE_NAME: candidate,
        'manifest.json': (json.dumps(release_manifest, indent=2) + '\n').encode(),
        'LICENSE': (ROOT / 'LICENSE').read_bytes(),
    }
    notes = f'''# Experimental MFC-J5730DW ZA firmware

Target: **MFC-J5730DW, SPEC 0103**, source firmware **ZA2509120535**.
Do not use this package on another model or SPEC.

Built from [{commit}]({url}/commit/{commit}).
[Workflow run]({url}/actions/runs/{run_id}).
Candidate SHA-256: `{manifest['candidate_sha256']}`.

This build includes per-color ink calibration, persistent low/empty rules,
nine cleaning choices and the service-code catalogue. General service codes
have no remote start binding. The current web cleaning adapter still needs
its own hardware test; this workflow tests no physical printer.

Checks cover the pinned manufacturer source, full container reconstruction,
compiled/native tests, startup and receiver emulation. Physical flash writes,
full boot and recovery are outside those checks. The manifest's experimental
validation flags remain unchanged. This is not a manufacturer-signed update.

Use only the documented [TFTP procedure]({url}/blob/{commit}/docs/mfc-j5730dw-investigation.md#tftp-update-procedure-on-macos).
The tested legacy path requires a **manual power cycle after flashing**.
It currently exposes no verified external flash-completion signal. Transfer
completion, a frozen/black display and elapsed time alone do not prove flashing
has ended. Keep power connected if completion is uncertain or update progress
is displayed. See the linked procedure before using the package.

Download `{FIRMWARE_NAME}`, `manifest.json`, `LICENSE` and `SHA256SUMS`.
Verify the files with `sha256sum -c SHA256SUMS` on Linux or
`shasum -a 256 -c SHA256SUMS` on macOS. Only the `.bin` is sent to the printer;
use its full filename as the local file in the linked TFTP procedure.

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
