"""Tests for CI failure detection; these do not replace Minecraft GameTests."""
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from check import TEST_SOURCE, validate_inputs, validate_report
import re


class ReportChecks(unittest.TestCase):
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
        self.assertEqual(len(names), 13)
        with tempfile.TemporaryDirectory() as directory:
            good = self.write_report(directory, names)
            self.assertEqual(validate_report(good, 13), 13)
            registry_names = ['stairdoors-regression:stair_door_game_tests_' +
                              re.sub(r'([a-z])([A-Z])', r'\1_\2', name).lower() for name in names]
            self.assertEqual(validate_report(self.write_report(directory, registry_names), 13), 13)
            for bad_names, status in [([], None), (['unrelated'] * 13, None),
                                      (names, 'failure'), (names, 'error'), (names, 'skipped')]:
                with self.subTest(status=status, names=bad_names[:1]):
                    with self.assertRaises(ValueError):
                        validate_report(self.write_report(directory, bad_names, status), 13)
            with self.assertRaises(FileNotFoundError):
                validate_report(Path(directory) / 'missing.xml', 13)


if __name__ == '__main__':
    unittest.main()
