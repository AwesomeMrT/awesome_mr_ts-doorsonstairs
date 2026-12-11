"""Tests for CI failure detection; these do not replace Minecraft GameTests."""
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from check import TEST_SOURCE, validate_inputs, validate_report, validate_log
import re


class ReportChecks(unittest.TestCase):
    def test_silent_mod_failures_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'latest.log'
            path.write_text('ERROR Offline authentication unavailable\n')
            validate_log(path)
            path.write_text('[Stair Doors] sound failed: java.lang.NoSuchMethodException\n')
            with self.assertRaisesRegex(ValueError, 'silent runtime failures'):
                validate_log(path)

    def write_report(self, directory, names, status=None):
        suite = ET.Element('testsuite')
        for name in names:
            case = ET.SubElement(suite, 'testcase', name=name)
            if status:
                ET.SubElement(case, status)
        path = Path(directory) / 'results.xml'
        ET.ElementTree(suite).write(path)
        return path

    def test_fixture_integrity(self):
        self.assertEqual(len(validate_inputs()), 2)

    def test_fail_closed(self):
        names = re.findall(r'@GameTest\s+public void (\w+)\(', TEST_SOURCE.read_text())
        self.assertEqual(len(names), 17)
        with tempfile.TemporaryDirectory() as directory:
            good = self.write_report(directory, names)
            self.assertEqual(validate_report(good, 17), 17)
            registry_names = ['stairdoors-regression:stair_door_game_tests_' +
                              re.sub(r'([a-z])([A-Z])', r'\1_\2', name).lower() for name in names]
            self.assertEqual(validate_report(self.write_report(directory, registry_names), 17), 17)
            for bad_names, status in [([], None), (['unrelated'] * 17, None),
                                      (names, 'failure'), (names, 'error'), (names, 'skipped')]:
                with self.subTest(status=status, names=bad_names[:1]):
                    with self.assertRaises(ValueError):
                        validate_report(self.write_report(directory, bad_names, status), 17)
            with self.assertRaises(FileNotFoundError):
                validate_report(Path(directory) / 'missing.xml', 17)


if __name__ == '__main__':
    unittest.main()
