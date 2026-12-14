"""Compiled quality override, independent storage and original AirPrint headers."""
import json
import os
from pathlib import Path
import struct
import unittest
import zlib

from test_bh17_rules import RuleMachine, record
from test_bh17_backend import IMAGE, DEPENDENCIES, DATA
from build_bh17_diagnostic import read_payload, function_symbol
from bh17_patches import QUALITY_ENTRY, QUALITY_STATE, QUALITY_STATE_SIZE
from bh17_patches import PJL_ENTER_SLOT, RAW_QUALITY_SLOT
from extract_bh17 import inspect


def quality_record(revision, mode):
    raw = struct.pack('<III', 0x31515049, revision, mode)
    return raw + struct.pack('<I', zlib.crc32(raw))


class QualityMachine(RuleMachine):
    header_helpers = {
        0x4081484a, 0x4081504e, 0x4081507a, 0x408150d6, 0x40814b1c,
        0x40815108, 0x40814900, 0x40814b48, 0x40815782, 0x40ab3a5c,
        0x408151c4, 0x40815130, 0x40814f7c, 0x40815292, 0x40815314,
        0x40814a80, 0x4081561e, 0x40814fd6, 0x40814bd8, 0x4081569e,
        0x408156ec, 0x40815740, 0x40815668, 0x4081489e,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.emitted, self.languages = [], []
        self.header_run = False
        self.raw_run = False
        self.engine_updates = []
        self.u.mem_write(0x4283d37c, struct.pack('<I', 17))

    def write(self, uc, access, address, size, value, data):
        if self.raw_run and address in (0x42354c04, 0x42354dd0) and size == 1:
            return
        if self.raw_run and 0x423633c8 <= address < 0x423633cc:
            return
        return super().write(uc, access, address, size, value, data)

    def code(self, uc, address, size, data):
        from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_LR
        a = [uc.reg_read(r) for r in self.registers]
        if QUALITY_ENTRY <= address < QUALITY_ENTRY + 10:
            return
        if self.options.get('original_writer') and (
            QUALITY_ENTRY <= address < 0x4081561e or 0x4081512c <= address < 0x40815130
        ):
            return
        if address == 0x408147e8:
            assert a[0] == 0x1234
            self.emitted.append(bytes(uc.mem_read(a[1], a[2])).decode())
            result = self.options.get('sink_result', a[2])
        elif self.options.get('original_writer') and address == 0x40a94a5a:
            value = (self.text(a[2]) % self.text(a[3])).encode()
            assert len(value) < 40
            uc.mem_write(a[0], value + b'\0')
            result = len(value)
        elif self.header_run and address in self.header_helpers:
            if address == 0x4081489e:
                self.languages.append(self.text(a[1]))
            result = 0
        elif (self.header_run or self.options.get('original_writer')) and address == 0x40ab3954:
            result = len(self.text(a[0]))
        elif self.raw_run and address == 0x4093a8c6:
            result = self.options.get('raw_unavailable', 0)
        elif self.raw_run and address == 0x40ab36bc:
            assert a[2] <= 32
            uc.mem_write(a[0], bytes(uc.mem_read(a[1], a[2])))
            result = a[0]
        elif self.raw_run and address == 0x40a2b972:
            assert a[:2] == [17, 0x272]
            self.engine_updates.append(a[:3])
            result = 0
        elif self.raw_run and (
            0x4076f792 <= address < 0x4076f98a or 0x4076fa4a <= address < 0x4076fb78
            or 0x407700b0 <= address < 0x40770232 or 0x40580a92 <= address < 0x40580c5c
            or 0x407354f0 <= address < 0x40735720 or 0x4093f704 <= address < 0x4093f710
            or 0x4093f710 <= address < 0x4093f742 or 0x4093f6f4 <= address < 0x4093f704
            or 0x4076c11c <= address < 0x4076c2fc or 0x4076be4a <= address < 0x4076be78
            or 0x4076c318 <= address < 0x4076c320
            or 0x4076c06e <= address < 0x4076c07c
            or address in (0x4093f0ca, 0x4093e92c, 0x4093e1c2, 0x4093d9e4,
                           0x4093d28e, 0x4093cad8, 0x4093c928, 0x4093efae,
                           0x4093e7e4, 0x4093dffc, 0x4093daf2, 0x4093d320,
                           0x4093cb2c, 0x4093c35e, 0x4093bd36)
        ):
            return
        elif self.header_run and (
            0x408157b2 <= address < 0x40815980 or 0x40815b50 <= address < 0x40815b84
            or address == 0x40815666 or 0x40815310 <= address < 0x40815314
        ):
            return
        else:
            return super().code(uc, address, size, data)
        uc.reg_write(UC_ARM_REG_R0, result & 0xffffffff)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))


@unittest.skipUnless(IMAGE and DEPENDENCIES and os.environ.get('BROTHER_BH17_CONTROL_DIR'),
                     'Requires private ZA source and a compiled control build')
class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(os.environ['BROTHER_BH17_CONTROL_DIR'])
        cls.application = (directory / 'patched-ZlibRo.bin').read_bytes()
        cls.original = inspect(Path(IMAGE).read_bytes())[0]['ZlibRo']
        elf = (directory / 'diagnostic.elf').read_bytes()
        cls.payload, cls.entry = read_payload(elf)
        cls.get = function_symbol(elf, 'bh17_quality_get')
        cls.save = function_symbol(elf, 'bh17_quality_save')
        cls.rules_save = function_symbol(elf, 'bh17_rules_save')
        cls.raw_enter = struct.unpack_from('<I', cls.application, PJL_ENTER_SLOT - 0x40433e00)[0]
        cls.raw_setter = struct.unpack_from('<I', cls.application, RAW_QUALITY_SLOT - 0x40433e00)[0]
        cls.manifest = json.loads((directory / 'manifest.json').read_text())

    def machine(self, **options):
        return QualityMachine(self.application, self.payload, self.entry, **options)

    def get_quality(self, m):
        m.call(self.get, DATA)
        return struct.unpack('<II', m.u.mem_read(DATA, 8))

    def save_quality(self, m, mode, expected=None):
        expected = self.get_quality(m) if expected is None else expected
        m.u.mem_write(DATA, struct.pack('<III', mode, *expected))
        return m.call(self.save, DATA)

    def enter_language(self, m, language=19):
        m.u.mem_write(DATA, bytes(0x80))
        m.u.mem_write(DATA + 0x14, struct.pack('<I', DATA + 0x40))
        m.u.mem_write(DATA + 0x40, struct.pack('<5I', 0x16, 1, 2, language, 0))
        return m.call(self.raw_enter, 0, DATA)

    def test_cold_print_loads_saved_mode_without_web_access(self):
        for mode in (0, 1):
            for requested in (0, 3, 4, 5, 99):
                m = self.machine(files={0: record(4, 252), 2: quality_record(7, mode)})
                before = bytes(m.physical)
                expected = 'HIGH' if mode or requested == 5 else 'DRAFT' if requested == 3 else 'NORMAL'
                line = f'@PJL SET PRINTQUALITY={expected}\n'
                self.assertEqual(m.call(QUALITY_ENTRY, 0x1234, requested), len(line))
                self.assertEqual(m.emitted, [line])
                self.assertEqual(m.physical, before)
                self.assertEqual(m.files, m.durable_files)
                self.assertFalse(m.fs_locks or m.handles or m.writes)
                reads = len(m.file_ops)
                m.call(QUALITY_ENTRY, 0x1234, requested)
                self.assertEqual(len(m.file_ops), reads)

    def test_native_airprint_header_uses_compiled_override(self):
        for mode in (0, 1):
            for requested in (3, 4, 5):
                for kind, language in ((0, 'AIRPRINT'), (5, 'JPEG'), (6, 'PDF'), (0x3f1, 'PWGRASTER')):
                    m = self.machine(files={2: quality_record(2, mode)})
                    m.header_run = True
                    m.u.mem_write(DATA, bytes(0x400))
                    m.u.mem_write(DATA + 0x3ad, bytes([requested]))
                    m.u.mem_write(DATA + 0x3b8, struct.pack('<H', kind))
                    value = 'HIGH' if mode or requested == 5 else 'DRAFT' if requested == 3 else 'NORMAL'
                    line = f'@PJL SET PRINTQUALITY={value}\n'
                    self.assertEqual(m.call(0x408157b2, DATA, 0x1234), len(line))
                    self.assertEqual(m.emitted, [line])
                    self.assertEqual(m.languages, [language])
                    self.assertEqual(bytes(m.u.mem_read(DATA + 0x3ad, 1)), bytes([requested]))

    def test_application_mode_matches_unpatched_writer_for_every_quality_byte(self):
        for kind in (0, 5, 6, 0x3f1):
            original = QualityMachine(self.original, self.payload, self.entry, original_writer=True)
            patched = self.machine()
            for m in (original, patched):
                m.header_run = True
                m.u.mem_write(DATA, bytes(0x400))
                m.u.mem_write(DATA + 0x3b8, struct.pack('<H', kind))
            for requested in range(256):
                results = []
                for m in (original, patched):
                    m.emitted.clear(); m.languages.clear()
                    m.u.mem_write(DATA + 0x3ad, bytes([requested]))
                    results.append(m.call(0x408157b2, DATA, 0x1234))
                self.assertEqual(patched.emitted, original.emitted)
                self.assertEqual(results[0], results[1])
                self.assertEqual(patched.languages, original.languages)

    def test_raw_language_handoff_forces_native_current_quality_only(self):
        for mode in (0, 1):
            for requested in (0, 1, 2):
                m = self.machine(files={2: quality_record(3, mode)})
                m.raw_run = True
                m.u.mem_write(0x42354dd0, b'\x01')
                m.u.mem_write(0x42354c04, bytes([requested]))
                self.assertEqual(self.enter_language(m), 19)
                self.assertEqual(bytes(m.u.mem_read(0x42354c04, 1)), bytes([2 if mode else requested]))
                self.assertEqual(bytes(m.u.mem_read(0x42354dd0, 1)), b'\x01')
                self.assertEqual(m.physical, m.before)
                self.assertEqual(m.files, m.durable_files)
                self.assertEqual(m.engine_updates, [])

    def test_raw_handoff_remains_valid_if_settings_or_native_parameter_is_unavailable(self):
        for options in ({'unmounted': True}, {'take_failure': 21}, {'raw_unavailable': 1}):
            m = self.machine(files={2: quality_record(3, 1)}, **options)
            m.raw_run = True
            self.assertEqual(self.enter_language(m), 19)
            self.assertEqual(bytes(m.u.mem_read(0x42354c04, 1)), b'\x00')

    def test_raw_current_setter_preserves_defaults_input_and_update_semantics(self):
        for mode in (0, 1):
            for requested in (0, 1, 2, 3, 255):
                for update in (1, 2):
                    m = self.machine(files={2: quality_record(3, mode)})
                    m.raw_run = True
                    m.u.mem_write(0x42354dd0, b'\x01')
                    m.u.mem_write(DATA, bytes([requested]))
                    self.assertEqual(m.call(self.raw_setter, 0x4124d26c, 4, DATA, update), 0)
                    expected = 2 if mode and requested <= 2 else requested
                    self.assertEqual(bytes(m.u.mem_read(0x42354c04, 1)), bytes([expected]))
                    self.assertEqual(bytes(m.u.mem_read(0x42354dd0, 1)), b'\x01')
                    self.assertEqual(bytes(m.u.mem_read(DATA, 1)), bytes([requested]))
                    self.assertEqual(m.engine_updates, [])

    def test_raw_pjl_set_dispatch_cannot_restore_normal_when_forced(self):
        for mode in (0, 1):
            for requested in (0, 1, 2):
                m = self.machine(files={2: quality_record(3, mode)})
                m.raw_run = True
                m.u.mem_write(DATA, struct.pack('<I', requested))
                self.assertEqual(m.call(0x4076f920, 0x34c, 0x714, DATA, 4), 0)
                self.assertEqual(bytes(m.u.mem_read(0x42354c04, 1)), bytes([2 if mode else requested]))
                self.assertEqual(m.engine_updates, [])

    def test_native_set_and_default_command_bindings_have_distinct_effects(self):
        base = 0x40433e00
        for command, row in (('DEFAULT', 0x412b5050), ('SET', 0x412b50a8)):
            key = struct.unpack_from('<I', self.application, row - base)[0]
            dictionary = 0x412abfa0 + key * 12 - base
            name, length, identifier = struct.unpack_from('<III', self.application, dictionary)
            self.assertEqual(self.application[name - base:name - base + length], command.encode())
            self.assertEqual(identifier, key)
            slot = struct.unpack_from('<I', self.application, row + 0x18 - base)[0]
            entry = struct.unpack_from('<I', self.application, slot - base)[0]
            for mode in (0, 1):
                for requested in (0, 1, 2):
                    m = self.machine(files={2: quality_record(3, mode)})
                    m.raw_run = True
                    m.u.mem_write(0x42354c04, b'\x01')
                    m.u.mem_write(0x42354dd0, b'\x01')
                    m.u.mem_write(DATA, bytes(0x80))
                    m.u.mem_write(DATA + 0x14, struct.pack('<I', DATA + 0x40))
                    m.u.mem_write(DATA + 0x40, struct.pack('<5I', 0x34c, 1, 2, requested, 0))
                    self.assertEqual(m.call(entry, 0, DATA, 0, 0), 4)
                    current = 2 if mode else requested
                    self.assertEqual(bytes(m.u.mem_read(0x42354c04, 1)), bytes([current if command == 'SET' else 1]))
                    self.assertEqual(bytes(m.u.mem_read(0x42354dd0, 1)), bytes([requested if command == 'DEFAULT' else 1]))
                    self.assertEqual(m.engine_updates, [[17, 0x272, requested]] if command == 'DEFAULT' else [])
                    for getter, expected in ((0x4093f6f4, current if command == 'SET' else 1),
                                             (0x4093f710, requested if command == 'DEFAULT' else 1)):
                        m.u.mem_write(DATA, b'\xaa' * 8)
                        self.assertEqual(m.call(getter, 0, 4, DATA, 0), 0)
                        self.assertEqual(struct.unpack('<I', m.u.mem_read(DATA + 4, 4))[0], expected)

    def test_enter_parameter_binding_preserves_all_language_results(self):
        base = 0x40433e00
        root = 0x412b51dc
        self.assertEqual(struct.unpack_from('<I', self.application, root - base)[0], 15)
        parameter = struct.unpack_from('<I', self.application, root + 8 - base)[0]
        key, kind, table, count, slot = struct.unpack_from('<5I', self.application, parameter - base)
        self.assertEqual((key, kind, table, count, slot), (22, 2, 0x412b7440, 23, PJL_ENTER_SLOT))
        self.assertEqual(self.application[0x412b78d0 - base:0x412b78d4 - base],
                         self.original[0x412b78d0 - base:0x412b78d4 - base])
        cases = [struct.unpack_from('<II', self.application, table + i * 8 - base)[1] for i in range(count)]
        self.assertEqual(set(cases), set(range(6, 27)))
        for mode in (0, 1):
            for language in cases + [0, 5, 27, 99, 0xffffffff]:
                m = self.machine(files={2: quality_record(3, mode)})
                m.raw_run = True
                m.u.mem_write(0x42354c00, b'\xa5' * 12)
                m.u.mem_write(0x42354dcc, b'\x5a' * 12)
                m.u.mem_write(0x42354c04, b'\x01')
                m.u.mem_write(0x42354dd0, b'\x00')
                expected = language if 6 <= language <= 26 else 27
                self.assertEqual(self.enter_language(m, language), expected)
                self.assertEqual(bytes(m.u.mem_read(0x42354c04, 1)), bytes([2 if mode and expected != 27 else 1]))
                self.assertEqual(bytes(m.u.mem_read(0x42354dd0, 1)), b'\x00')
                self.assertEqual(bytes(m.u.mem_read(0x42354c00, 12)),
                                 b'\xa5' * 4 + bytes([2 if mode and expected != 27 else 1]) + b'\xa5' * 7)
                self.assertEqual(bytes(m.u.mem_read(0x42354dcc, 12)), b'\x5a' * 4 + b'\x00' + b'\x5a' * 7)
                self.assertEqual(m.engine_updates, [])
                self.assertEqual(m.files, m.durable_files)
                self.assertNotIn(0x404ff02c, m.file_ops)
                if expected == 27:
                    self.assertEqual(m.file_ops, [])
        m = self.machine(files={2: quality_record(3, 1)})
        m.raw_run = True
        self.get_quality(m)
        m.u.mem_write(QUALITY_STATE + 16, struct.pack('<I', 6))
        m.u.mem_write(0x42354c04, b'\x01')
        operations = len(m.file_ops)
        self.assertEqual(self.enter_language(m), 19)
        self.assertEqual(bytes(m.u.mem_read(0x42354c04, 1)), b'\x01')
        self.assertEqual(len(m.file_ops), operations)

    def test_sink_errors_are_propagated(self):
        for result in (-1, -5, 0, 12):
            m = self.machine(files={2: quality_record(1, 1)}, sink_result=result)
            self.assertEqual(m.call(QUALITY_ENTRY, 0x1234, 4), result & 0xffffffff)

    def test_quality_save_retains_ink_files_and_survives_restart(self):
        m = self.machine(files={0: record(4, 252)})
        for mode, revision in ((1, 1), (0, 2), (1, 3)):
            self.assertEqual(self.save_quality(m, mode), 0)
            self.assertEqual(self.get_quality(m), (mode, revision))
            self.assertEqual(m.files[0], record(4, 252))
            self.assertNotIn(1, m.files)
            reboot = self.machine(files=m.durable_files)
            self.assertEqual(self.get_quality(reboot), (mode, revision))
            self.assertEqual(m.physical, m.before)
        saved = dict(m.durable_files)
        m.u.mem_write(DATA, struct.pack('<5I', 0, 1, 1, 252, 4))
        self.assertEqual(m.call(self.rules_save, DATA), 0)
        self.assertEqual({k: m.durable_files[k] for k in (2, 3)}, {k: saved[k] for k in (2, 3)})
        self.assertEqual(self.get_quality(m), (1, 3))

    def test_missing_damaged_or_unavailable_quality_falls_back_to_application(self):
        for files in ({}, {2: b'partial'}, {2: quality_record(1, 2)},
                      {2: quality_record(1, 1) + b'extra'}, {2: record(1, 1)}):
            m = self.machine(files=files)
            self.assertEqual(self.get_quality(m), (0, 0))
            m.call(QUALITY_ENTRY, 0x1234, 4)
            self.assertEqual(m.emitted, ['@PJL SET PRINTQUALITY=NORMAL\n'])
        for options in ({'unmounted': True}, {'take_failure': 21}, {'open_error': 5}):
            m = self.machine(files={2: quality_record(1, 1)}, **options)
            m.call(QUALITY_ENTRY, 0x1234, 4)
            self.assertEqual(m.emitted, ['@PJL SET PRINTQUALITY=NORMAL\n'])
            m.options.clear()
            m.u.mem_write(0x428546d4, struct.pack('<I', 1))
            m.call(QUALITY_ENTRY, 0x1234, 4)
            self.assertEqual(m.emitted[-1], '@PJL SET PRINTQUALITY=HIGH\n')

    def test_stale_invalid_and_idempotent_saves(self):
        m = self.machine(files={2: quality_record(4, 1)})
        for mode, expected, result in ((0, (1, 3), 2), (2, (1, 4), 4), (1, (2, 4), 4)):
            self.assertEqual(self.save_quality(m, mode, expected), result)
            self.assertEqual(m.durable_files, {2: quality_record(4, 1)})
        self.assertEqual(self.save_quality(m, 1), 0)
        self.assertNotIn(0x404ff02c, m.file_ops)

    def test_torn_writes_and_commit_failures_do_not_touch_ink_records(self):
        for options in ([{'short_write': n} for n in range(16)] +
                        [{'corrupt_write': True}, {'commit_error': True}, {'close_error': True}]):
            m = self.machine(files={0: record(4, 252), 2: quality_record(2, 0)})
            self.get_quality(m)
            m.options.update(options)
            self.assertEqual(self.save_quality(m, 1, (0, 2)), 5)
            self.assertEqual(m.files[0], record(4, 252))
            m.options.clear()
            operations = len(m.file_ops)
            self.assertEqual(self.save_quality(m, 1, (0, 2)), 5)
            m.call(QUALITY_ENTRY, 0x1234, 4)
            self.assertEqual(m.emitted, ['@PJL SET PRINTQUALITY=NORMAL\n'])
            self.assertEqual(len(m.file_ops), operations)
            self.assertEqual(self.get_quality(self.machine(files=m.durable_files)), (0, 2))

    def test_uncertain_shared_locks_block_both_settings_stores(self):
        for semaphore in (21, 22):
            m = self.machine(files={0: record(4, 252), 2: quality_record(2, 1)}, give_failure=semaphore)
            m.call(QUALITY_ENTRY, 0x1234, 4)
            self.assertEqual(m.emitted, ['@PJL SET PRINTQUALITY=NORMAL\n'])
            operations = len(m.file_ops)
            m.u.mem_write(DATA, struct.pack('<5I', 0, 1, 1, 252, 4))
            self.assertEqual(m.call(self.rules_save, DATA), 5)
            self.assertEqual(len(m.file_ops), operations)

    def test_damaged_quality_slots_preserve_ink_rules_and_use_last_valid_quality(self):
        for slots, expected in (({2: b'partial'}, (0, 0)),
                                ({2: quality_record(2, 0), 3: quality_record(2, 1)}, (0, 0)),
                                ({2: quality_record(2, 1), 3: b'partial'}, (1, 2))):
            m = self.machine(files={0: record(4, 252), **slots})
            self.assertEqual(self.get_quality(m), expected)
            m.u.mem_write(DATA, bytes(8))
            m.call(0x404d30d4, DATA)
            self.assertEqual(bytes(m.u.mem_read(DATA + 2, 2)), b'\x00\x0f')
            self.assertEqual(m.native_counter_calls, 1)
            self.assertEqual(m.files[0], record(4, 252))

    def test_failed_ink_write_disables_quality_override_without_more_io(self):
        m = self.machine(files={0: record(4, 252), 2: quality_record(2, 1)})
        self.get_quality(m)
        m.options['short_write'] = 3
        m.u.mem_write(DATA, struct.pack('<5I', 0, 1, 1, 252, 4))
        self.assertEqual(m.call(self.rules_save, DATA), 5)
        operations = len(m.file_ops)
        m.call(QUALITY_ENTRY, 0x1234, 4)
        self.assertEqual(m.emitted, ['@PJL SET PRINTQUALITY=NORMAL\n'])
        self.assertEqual(len(m.file_ops), operations)
        self.assertEqual(m.files[2], quality_record(2, 1))

    def test_authenticated_web_save_and_rejections(self):
        body = b'cfw_action=set_quality&cfw_quality=1&cfw_quality_expect=0&cfw_quality_revision=3'
        m = self.machine(files={0: record(4, 252), 2: quality_record(3, 0)}, body=body)
        html = m.render()
        self.assertIn('Print quality saved and read back.', html)
        self.assertIn('value=1 selected>Force High', html)
        self.assertIn('Quality revision: 4.', html)
        self.assertLess(len(html), 16384)
        self.assertEqual(m.files[0], record(4, 252))
        self.assertEqual(m.physical, m.before)
        for options in ({'method': 'GET'}, {'logged': 0}, {'origin': 'http://other.local'},
                        {'body': body + b'&cfw_quality=0'}, {'body': body.replace(b'quality=1', b'quality=2')},
                        {'body': body.replace(b'revision=3', b'revision=4294967296')},
                        {'body': body + b'&'}, {'body': body + b'&extra=1'}):
            m = self.machine(files={2: quality_record(3, 0)}, **dict({'body': body}, **options))
            self.assertNotIn('Print quality saved and read back.', m.render())
            self.assertEqual(m.durable_files, {2: quality_record(3, 0)})
            self.assertNotIn(0x404ff02c, m.file_ops)

    def test_manifest_has_the_reserved_cache_and_hook(self):
        quality = self.manifest['print_quality']
        self.assertEqual((quality['cache_address'], quality['cache_size']), (QUALITY_STATE, QUALITY_STATE_SIZE))
        self.assertEqual(quality['native_writer_hook'], QUALITY_ENTRY)


if __name__ == '__main__':
    unittest.main()
