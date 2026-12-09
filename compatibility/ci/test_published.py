import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from published import download_locked, latest_release, primary, prepare, release_targets_after, replace_metadata


class PublishedChecks(unittest.TestCase):
    def test_only_released_versions_after_boundary_are_selected(self):
        manifest = {'versions': [
            {'id': '26.2', 'type': 'release'},
            {'id': '26.2.1', 'type': 'release'},
            {'id': '26.3', 'type': 'release'},
            {'id': '26.4', 'type': 'release'},
            {'id': '26.5-snapshot-1', 'type': 'snapshot'},
            {'id': '1.21.11', 'type': 'release'}]}
        self.assertEqual(release_targets_after(manifest), ['26.2.1', '26.3', '26.4'])

    def test_metadata_candidate_preserves_every_other_jar_entry(self):
        original = Path(__file__).resolve().parents[1] / 'fixtures/stairdoors-1.0.8.jar'
        with zipfile.ZipFile(original) as source:
            metadata = json.loads(source.read('fabric.mod.json'))
            metadata['depends']['minecraft'] = ['26.1', '26.1.1', '26.1.2', '>=26.2']
            with tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'candidate.jar'
                replace_metadata(original, output, metadata)
                with zipfile.ZipFile(output) as candidate:
                    self.assertEqual(source.namelist(), candidate.namelist())
                    self.assertEqual(json.loads(candidate.read('fabric.mod.json'))['depends']['minecraft'][-1], '>=26.2')
                    for name in source.namelist():
                        if name != 'fabric.mod.json':
                            self.assertEqual(source.read(name), candidate.read(name))
                metadata['depends']['java'] = '>=99'
                with self.assertRaisesRegex(ValueError, 'only depends.minecraft'):
                    replace_metadata(original, output, metadata)

    def test_candidate_and_exploration_cannot_be_combined(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'without a dependency override'):
                prepare({}, Path(directory), True, Path('metadata.json'))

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
