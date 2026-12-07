"""Exact-image instruction corrections needed by the ZA calibration backend."""
import hashlib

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
CUSTOM_STATE_SIZE = POLICY_STATE_SIZE + 4
POLICY_ZERO_PATCH = (0x404340FC, bytes.fromhex('840d0000'), (0xd84 + CUSTOM_STATE_SIZE).to_bytes(4, 'little'))
EMPTY_ENTRY = 0x404D30D4
EMPTY_ORIGINAL = bytes.fromhex('10b50446fff748ff')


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


def calibration_patches(application, sensor_entry, continue_mask=15, *, rules_entry=None):
    """Install the checked storage path and original-style ink policies."""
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
    if rules_entry is not None:
        address, before, after = POLICY_ZERO_PATCH
        if application[address - BASE:address - BASE + len(before)] != before:
            raise ValueError('Unexpected startup zero range')
        patched[address - BASE:address - BASE + len(before)] = after
        changes.append(POLICY_ZERO_PATCH)
    return bytes(patched), changes
