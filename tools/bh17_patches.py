"""Exact-image instruction corrections needed by the ZA calibration backend."""
import hashlib
from pathlib import Path

from cartridge_profile import load_profile

CARTRIDGE_PROFILE_PATH = Path(__file__).resolve().parents[1] / 'patches/mfc-j5730dw-za/cartridge.json'
CARTRIDGE_PROFILE = load_profile(CARTRIDGE_PROFILE_PATH)

APPLICATION_SHA256 = '44b91f181e369bc312615f67df2df7d33b17c3d56510746ccce36a168e4c9e96'
BASE = 0x40433E00
COUNTER_EMPTY_PATCH = (0x404D30DC, bytes.fromhex('00f00f01'), bytes.fromhex('4ff00001'))
SENSOR_ENTRY = 0x40933DF6
SENSOR_ORIGINAL = bytes.fromhex('38b504463bf1f2fa401c')
EEPROM_LOCK_FAILURE_PATCHES = (
    (0x40473CD0, bytes.fromhex('ada0'), bytes.fromhex('49e0')),
    (0x40473DC2, bytes.fromhex('97a0'), bytes.fromhex('22e0')),
)
POLICY_STATE = 0x41C00D88
POLICY_STATE_SIZE = 20
CHIP_STATE = CARTRIDGE_PROFILE.observations
if CHIP_STATE != POLICY_STATE + POLICY_STATE_SIZE + 4:
    raise ValueError('Cartridge observations must follow the ZA rule cache and maintenance token')
QUALITY_STATE = CHIP_STATE + 16
QUALITY_STATE_SIZE = 20
QUALITY_ENTRY = 0x408155E6
QUALITY_ORIGINAL = bytes.fromhex('10b503298ab0044604d0')
PJL_ENTER_SLOT = 0x412B79D8
PJL_ENTER_ORIGINAL = 0x4076C06F
RAW_QUALITY_SLOT = 0x4124B530
RAW_QUALITY_ORIGINAL = 0x4093F705
CUSTOM_STATE_SIZE = POLICY_STATE_SIZE + 4 + 16 + QUALITY_STATE_SIZE
POLICY_ZERO_PATCH = (0x404340FC, bytes.fromhex('840d0000'), (0xd84 + CUSTOM_STATE_SIZE).to_bytes(4, 'little'))
EMPTY_ENTRY = 0x404D30D4
EMPTY_ORIGINAL = bytes.fromhex('10b50446fff748ff')
CHIP_COUNT_ENTRY = CARTRIDGE_PROFILE.hooks['count'][0]
CHIP_FAULT_ENTRY = CARTRIDGE_PROFILE.hooks['faults'][0]
CHIP_RESPONSE_ENTRY = CARTRIDGE_PROFILE.hooks['response'][0]


def counter_empty_patch(continue_mask=15):
    if type(continue_mask) is not int or not 0 <= continue_mask <= 15:
        raise ValueError('Expected a four-color counter EMPTY mask')
    address, before, after = COUNTER_EMPTY_PATCH
    if continue_mask != 15:
        after = bytes.fromhex('00f0') + bytes([15 ^ continue_mask, 1])
    return address, before, after


def suppress_counter_empty(application, continue_mask=15):
    """Suppress the counter wrapper's empty output, retaining its near bits."""
    if hashlib.sha256(application).hexdigest() != APPLICATION_SHA256:
        raise ValueError('Counter policy requires the original ZA application')
    address, before, after = counter_empty_patch(continue_mask)
    offset = address - BASE
    if application[offset:offset + len(before)] != before:
        raise ValueError(f'Unexpected counter instruction at {address:#x}')
    return application[:offset] + after + application[offset + len(before):]


def guard_eeprom_locks(application):
    """Return an exact-ZA image whose EEPROM callbacks reject failed locking."""
    if hashlib.sha256(application).hexdigest() != APPLICATION_SHA256:
        raise ValueError('EEPROM corrections require the original ZA application')
    patched = bytearray(application)
    for address, before, after in EEPROM_LOCK_FAILURE_PATCHES:
        offset = address - BASE
        if patched[offset:offset + len(before)] != before:
            raise ValueError(f'Unexpected EEPROM instruction at {address:#x}')
        patched[offset:offset + len(before)] = after
    return bytes(patched)


def calibration_patches(application, sensor_entry, continue_mask=15, *, rules_entry=None,
                        chip_entries=None, payload_bounds=None, quality_entry=None,
                        pjl_enter_entry=None, raw_quality_entry=None):
    """Install the checked storage path and original-style ink policies."""
    if rules_entry is None and chip_entries is not None:
        raise ValueError('Chip policy hooks require initialized rule state')
    if not sensor_entry & 1 or not BASE + len(application) <= (sensor_entry & ~1) < 0x41c00000:
        raise ValueError('Sensor entry must be Thumb code in the appended application')
    patched = bytearray(guard_eeprom_locks(application))
    empty_patch = counter_empty_patch(continue_mask)
    if rules_entry is not None:
        if not rules_entry & 1 or not BASE + len(application) <= (rules_entry & ~1) < 0x41c00000:
            raise ValueError('Rules entry must be Thumb code in the appended application')
        empty_patch = (EMPTY_ENTRY, EMPTY_ORIGINAL, bytes.fromhex('dff800f0') + rules_entry.to_bytes(4, 'little'))
    address, before, after = empty_patch
    if application[address - BASE:address - BASE + len(before)] != before:
        raise ValueError('Unexpected counter wrapper instructions')
    patched[address - BASE:address - BASE + len(before)] = after
    offset = SENSOR_ENTRY - BASE
    if application[offset:offset + len(SENSOR_ORIGINAL)] != SENSOR_ORIGINAL:
        raise ValueError('Unexpected original ZA sensor entry')
    veneer = bytes.fromhex('dff804f000bf') + sensor_entry.to_bytes(4, 'little')
    patched[offset:offset + len(veneer)] = veneer
    changes = [*EEPROM_LOCK_FAILURE_PATCHES, empty_patch, (SENSOR_ENTRY, SENSOR_ORIGINAL, veneer)]
    if chip_entries is not None:
        if payload_bounds is None:
            raise ValueError('Cartridge hooks require the compiled payload bounds')
        for address, before, after in CARTRIDGE_PROFILE.patches(application, chip_entries, *payload_bounds):
            offset = address - BASE
            patched[offset:offset + len(before)] = after
            changes.append((address, before, after))
    if quality_entry is not None:
        if 0x41c00004 + int.from_bytes(POLICY_ZERO_PATCH[2], 'little') != QUALITY_STATE + QUALITY_STATE_SIZE:
            raise ValueError('Quality cache differs from the startup zero extent')
        if (rules_entry is None or payload_bounds is None or not quality_entry & 1 or
                not payload_bounds[0] <= (quality_entry & ~1) < payload_bounds[1]):
            raise ValueError('Quality hook requires initialized settings and a bounded Thumb payload')
        offset = QUALITY_ENTRY - BASE
        if application[offset:offset + len(QUALITY_ORIGINAL)] != QUALITY_ORIGINAL:
            raise ValueError('Unexpected original ZA quality writer')
        veneer = bytes.fromhex('dff804f000bf') + quality_entry.to_bytes(4, 'little')
        patched[offset:offset + len(veneer)] = veneer
        changes.append((QUALITY_ENTRY, QUALITY_ORIGINAL, veneer))
    if pjl_enter_entry is not None:
        if (quality_entry is None or not pjl_enter_entry & 1 or
                not payload_bounds[0] <= (pjl_enter_entry & ~1) < payload_bounds[1]):
            raise ValueError('PJL quality hook requires the bounded quality payload')
        before = PJL_ENTER_ORIGINAL.to_bytes(4, 'little')
        slot_pointer = PJL_ENTER_SLOT.to_bytes(4, 'little')
        owners = []
        for root in range(0x412b5050, 0x412b5050 + 42 * 44, 44):
            table = int.from_bytes(application[root + 8 - BASE:root + 12 - BASE], 'little')
            count = int.from_bytes(application[root + 12 - BASE:root + 16 - BASE], 'little')
            if table <= 0x412bd32c < table + count * 32:
                owners.append(root)
        if (application[0x412b51dc - BASE:0x412b51e0 - BASE] != (15).to_bytes(4, 'little') or
                application[0x412b51e0 - BASE:0x412b51e4 - BASE] != (1).to_bytes(4, 'little') or
                application[0x412b51e4 - BASE:0x412b51e8 - BASE] != (0x412bd32c).to_bytes(4, 'little') or
                application[0x412b51e8 - BASE:0x412b51ec - BASE] != (1).to_bytes(4, 'little') or
                application[0x412bd32c - BASE:0x412bd33c - BASE] != bytes.fromhex('160000000200000040742b4117000000') or
                application[0x412bd33c - BASE:0x412bd340 - BASE] != slot_pointer or
                application.count(slot_pointer) != 1 or owners != [0x412b51dc]):
            raise ValueError('PJL language slot is not exclusive to the expected command')
        if (application[0x412b1490 - BASE:0x412b149c - BASE] != bytes.fromhex('4a9ea3410200000014070000') or
                application[0x41a39e4a - BASE:0x41a39e4d - BASE] != b'HP\0'):
            raise ValueError('Unexpected default PJL parameter scope')
        offset = PJL_ENTER_SLOT - BASE
        if (application[offset:offset + 4] != before or
                application[0x4076c06e - BASE:0x4076c07c - BASE] != bytes.fromhex('4869c068811f152900d31b207047')):
            raise ValueError('Unexpected original PJL language callback')
        after = pjl_enter_entry.to_bytes(4, 'little')
        patched[offset:offset + 4] = after
        changes.append((PJL_ENTER_SLOT, before, after))
    if raw_quality_entry is not None:
        if (quality_entry is None or not raw_quality_entry & 1 or
                not payload_bounds[0] <= (raw_quality_entry & ~1) < payload_bounds[1]):
            raise ValueError('RAW quality hook requires the bounded quality payload')
        before = RAW_QUALITY_ORIGINAL.to_bytes(4, 'little')
        offset = RAW_QUALITY_SLOT - BASE
        if (application[offset:offset + 4] != before or
                application[0x4124b52c - BASE:0x4124b53c - BASE] !=
                bytes.fromhex('f5f6934005f7934011f7934023f79340')):
            raise ValueError('Unexpected original current-quality setter')
        if (application[0x412b50a8 - BASE:0x412b50ac - BASE] != (2).to_bytes(4, 'little') or
                application[0x412b50c0 - BASE:0x412b50c4 - BASE] != (0x412b7898).to_bytes(4, 'little') or
                application[0x412b7898 - BASE:0x412b789c - BASE] != (0x4076c25d).to_bytes(4, 'little') or
                application[0x412abfb8 - BASE:0x412abfc4 - BASE] != bytes.fromhex('f191a4410300000002000000') or
                application[0x41a491f1 - BASE:0x41a491f5 - BASE] != b'SET\0'):
            raise ValueError('Unexpected native SET command binding')
        after = raw_quality_entry.to_bytes(4, 'little')
        patched[offset:offset + 4] = after
        changes.append((RAW_QUALITY_SLOT, before, after))
    if rules_entry is not None:
        address, before, after = POLICY_ZERO_PATCH
        if application[address - BASE:address - BASE + len(before)] != before:
            raise ValueError('Unexpected startup zero range')
        patched[address - BASE:address - BASE + len(before)] = after
        changes.append(POLICY_ZERO_PATCH)
    ordered = sorted(changes, key=lambda change: change[0])
    for index, (address, before, after) in enumerate(ordered):
        if len(before) != len(after):
            raise ValueError('Instruction patch changes the original extent')
        if index and address < ordered[index - 1][0] + len(ordered[index - 1][1]):
            raise ValueError('Instruction patches overlap')
    return bytes(patched), changes
