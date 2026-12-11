"""Package the exact binary accepted by every release CI target."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = ['26.1', '26.1.1', '26.1.2', '26.2', '26.3', '26.4']


def main():
    root = ROOT
    source = root / 'compatibility/build/candidate/source'
    jar = source / 'stairdoors-candidate.jar'
    assert hashlib.sha256(jar.read_bytes()).hexdigest() == (source / 'candidate.sha256').read_text().strip()
    metadata_path = root / 'src/main/resources/fabric.mod.json'
    metadata = json.loads(metadata_path.read_text())
    upload = json.loads((root / 'releases/1.0.9/modrinth.json').read_text())
    with zipfile.ZipFile(jar) as archive:
        assert json.loads(archive.read('fabric.mod.json')) == metadata
        embedded = json.loads(archive.read('stairdoors.modrinth.json'))
        assert embedded['game_versions'] == VERSIONS
        assert embedded['version_number'] == '1.0.9'
        assert not any(n.startswith(('net/', 'dev/compat/')) or n.endswith('.bin') for n in archive.namelist())
        assert 'LICENSE' in archive.namelist()
    assert metadata['version'] == upload['version_number'] == '1.0.9'
    assert metadata['depends']['minecraft'] == upload['game_versions'] == VERSIONS
    assert upload['loaders'] == ['fabric']
    assert upload['dependencies'] == [{'project_id': 'P7dR8mSH', 'dependency_type': 'required'}]
    output = root / 'dist'
    output.mkdir(exist_ok=True)
    shutil.copyfile(jar, output / 'stairdoors-1.0.9.jar')
    shutil.copyfile(root / 'releases/1.0.9/modrinth.json', output / 'modrinth.json')
    shutil.copyfile(root / 'releases/1.0.9/CHANGELOG.md', output / 'CHANGELOG.md')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    (output / 'BUILD.txt').write_text('Version: 1.0.9\nCommit: ' + commit + '\nMinecraft: ' + ', '.join(VERSIONS) + '\n')
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')
    with zipfile.ZipFile(output / 'stairdoors-1.0.9-sources.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(filter(None, tracked)):
            if name.startswith('stubs/'):
                continue
            archive.write(root / name, 'stairdoors-1.0.9/' + name)
    members = sorted(output.iterdir())
    sums = ''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n' for p in members)
    (output / 'SHA256SUMS').write_text(sums)
    with zipfile.ZipFile(output / 'stairdoors-1.0.9-package.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in members + [output / 'SHA256SUMS']:
            archive.write(path, path.name)
    bundle = output / 'stairdoors-1.0.9-package.zip'
    with (output / 'SHA256SUMS').open('a') as report:
        report.write(hashlib.sha256(bundle.read_bytes()).hexdigest() + '  ' + bundle.name + '\n')
    print('Release package validated for ' + commit)


if __name__ == '__main__':
    main()
