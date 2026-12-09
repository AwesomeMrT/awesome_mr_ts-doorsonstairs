import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from published import download_locked, latest_release, primary, prepare


class PublishedChecks(unittest.TestCase):
    def test_exploration_preserves_jar_and_changes_only_game_requirement(self):
        fixture = Path(__file__).resolve().parents[1] / 'fixtures/stairdoors-1.0.8.jar'
        payload = fixture.read_bytes()
        lock = {'subject': {}, 'fabric_api': {'version': '0.169.2+26.4'},
                'minecraft': '26.4', 'java': '25', 'loader': '0.20.1'}
        def fake_download(item, project, output):
            output.write_bytes(payload)
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                with patch('published.download_locked', side_effect=fake_download):
                    prepare(lock, Path('build/published'), True)
                    self.assertEqual(Path('build/published/stairdoors.jar').read_bytes(), payload)
                    override = json.loads(Path('run/config/fabric_loader_dependencies.json').read_text())
                    self.assertEqual(override['overrides'], {'stairdoors': {
                        '-depends': {'minecraft': '*'}, '+depends': {'minecraft': '26.4'}}})
                    with self.assertRaisesRegex(ValueError, 'fresh run directory'):
                        prepare(lock, Path('build/published'), False)
            finally:
                os.chdir(previous)

    def test_selects_stable_fabric_release_by_date(self):
        versions = [
            {'version_type': 'release', 'loaders': ['fabric'], 'date_published': '2026-01-01'},
            {'version_type': 'beta', 'loaders': ['fabric'], 'date_published': '2026-12-01'},
            {'version_type': 'release', 'loaders': ['neoforge'], 'date_published': '2026-12-02'},
        ]
        self.assertEqual(latest_release(versions), versions[0])

    def test_rejects_ambiguous_jars(self):
        with self.assertRaises(ValueError):
            primary({'files': [{'filename': 'one.jar'}, {'filename': 'two.jar'}]})

    def test_verifies_download_and_project_identity(self):
        expected = b'expected published bytes'
        digest = hashlib.sha512(expected).hexdigest()
        item = {'version_id': 'release-id', 'sha512': digest}
        version = {'project_id': 'project-id', 'files': [
            {'filename': 'mod.jar', 'primary': True, 'hashes': {'sha512': digest}, 'url': 'https://example.invalid/mod.jar'}
        ]}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'mod.jar'
            with patch('published.read_json', return_value=version), patch('published.fetch', return_value=expected):
                download_locked(item, 'project-id', output)
                self.assertEqual(output.read_bytes(), expected)
            with patch('published.read_json', return_value=version), patch('published.fetch', return_value=b'changed'):
                with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                    download_locked(item, 'project-id', output)
            with patch('published.read_json', return_value=version):
                with self.assertRaisesRegex(ValueError, 'different Modrinth project'):
                    download_locked(item, 'another-project', output)


if __name__ == '__main__':
    unittest.main()
