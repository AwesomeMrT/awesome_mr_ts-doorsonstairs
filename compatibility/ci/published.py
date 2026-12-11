"""Resolve current public releases once, then download only those exact version IDs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import zipfile

MOD = 'L0jpE4pp'
API = 'P7dR8mSH'
AGENT = 'stairdoors-compatibility/1.0'
MANIFEST = 'https://piston-meta.mojang.com/mc/game/version_manifest_v2.json'


def fetch(url):
    with urlopen(Request(url, headers={'User-Agent': AGENT}), timeout=90) as response:
        return response.read()


def read_json(url):
    return json.loads(fetch(url))


def latest_release(versions):
    releases = [v for v in versions if v['version_type'] == 'release'
                and 'fabric' in v['loaders']]
    if not releases:
        raise ValueError('No stable Fabric release available')
    return max(releases, key=lambda v: v['date_published'])


def primary(version):
    jars = [f for f in version['files'] if f['filename'].endswith('.jar')]
    chosen = [f for f in jars if f.get('primary')]
    if len(chosen or jars) != 1:
        raise ValueError('Expected exactly one primary release JAR')
    return (chosen or jars)[0]


def file_lock(version):
    return {'version_id': version['id'], 'version': version['version_number'],
            'sha512': primary(version)['hashes']['sha512']}


def release_targets_after(manifest, minimum='26.2'):
    threshold = tuple(map(int, minimum.split('.')))
    targets = [v['id'] for v in manifest['versions'] if v['type'] == 'release'
               and re.fullmatch(r'\d+(?:\.\d+)*', v['id'])
               and tuple(map(int, v['id'].split('.'))) > threshold]
    return sorted(targets, key=lambda version: tuple(map(int, version.split('.'))))


def resolve(game=None):
    manifest = read_json(MANIFEST)
    game = game or manifest['latest']['release']
    entry = next(v for v in manifest['versions'] if v['id'] == game)
    java = read_json(entry['url'])['javaVersion']['majorVersion']
    subject = latest_release(read_json(f'https://api.modrinth.com/v2/project/{MOD}/version'))
    query = urlencode({'loaders': json.dumps(['fabric']), 'game_versions': json.dumps([game])})
    api = latest_release(read_json(f'https://api.modrinth.com/v2/project/{API}/version?{query}'))
    loaders = read_json(f'https://meta.fabricmc.net/v2/versions/loader/{game}')
    loader = next(v['loader']['version'] for v in loaders if v['loader']['stable'])
    return {
        'resolved_at': datetime.now(timezone.utc).isoformat(),
        'minecraft': game, 'java': str(java), 'loader': loader,
        'subject': file_lock(subject), 'fabric_api': file_lock(api),
        'modrinth_declares_target': game in subject['game_versions'],
        'client_runner': 'fabric-client-gametest',
        'mc_runtime_test_status': 'not_required_by_latest_workflow',
        'decision': 'untested; do not add compatibility until runtime checks pass'
    }


def download_locked(item, project, output):
    version = read_json(f"https://api.modrinth.com/v2/version/{item['version_id']}")
    if version['project_id'] != project:
        raise ValueError('Version belongs to a different Modrinth project')
    file = primary(version)
    if file['hashes']['sha512'] != item['sha512']:
        raise ValueError('Published file changed since resolution')
    data = fetch(file['url'])
    if hashlib.sha512(data).hexdigest() != item['sha512']:
        raise ValueError('Downloaded JAR hash mismatch')
    output.write_bytes(data)


def replace_metadata(original, candidate, metadata):
    with zipfile.ZipFile(original) as source, zipfile.ZipFile(candidate, 'w') as destination:
        published = json.loads(source.read('fabric.mod.json'))
        before = json.loads(json.dumps(published))
        after = json.loads(json.dumps(metadata))
        before['depends'].pop('minecraft')
        after['depends'].pop('minecraft')
        if before != after:
            raise ValueError('Metadata candidate must change only depends.minecraft')
        for entry in source.infolist():
            data = (json.dumps(metadata, indent=2) + '\n').encode() if entry.filename == 'fabric.mod.json' else source.read(entry)
            destination.writestr(entry, data)


def prepare(lock, output, explore, candidate_metadata=None):
    output.mkdir(parents=True, exist_ok=True)
    if explore and candidate_metadata:
        raise ValueError('A metadata candidate must be tested without a dependency override')
    if not explore:
        for run in (Path('build/run/gameTest'), Path('build/run/clientGameTest'), Path('run')):
            if (run / 'config/fabric_loader_dependencies.json').exists():
                raise ValueError('Published-as-is mode needs a fresh run directory without dependency overrides')
    download_locked(lock['subject'], MOD, output / 'stairdoors.jar')
    download_locked(lock['fabric_api'], API, output / 'fabric-api.jar')
    with zipfile.ZipFile(output / 'stairdoors.jar') as jar:
        metadata = json.loads(jar.read('fabric.mod.json'))
    if metadata['id'] != 'stairdoors':
        raise ValueError('Unexpected subject mod ID')
    original_requirement = metadata['depends']['minecraft']
    if candidate_metadata:
        metadata = json.loads(candidate_metadata.read_text(encoding='utf-8'))
        replace_metadata(output / 'stairdoors.jar', output / 'stairdoors-candidate.jar', metadata)
    target = {'minecraft': lock['minecraft'], 'java': lock['java'], 'loader': lock['loader'],
              'fabric_api': lock['fabric_api']['version']}
    (output / 'targets.json').write_text(json.dumps([target], indent=2) + '\n')
    # Test-only override; preserve the JAR and every other dependency requirement.
    if explore:
        override = {'version': 1, 'overrides': {'stairdoors': {
            '-depends': {'minecraft': '*'},
            '+depends': {'minecraft': lock['minecraft']}}}}
        for run in (Path('build/run/gameTest'), Path('build/run/clientGameTest'), Path('run')):
            config = run / 'config'
            config.mkdir(parents=True, exist_ok=True)
            (config / 'fabric_loader_dependencies.json').write_text(json.dumps(override, indent=2) + '\n')
    status = {'mode': 'candidate-metadata' if candidate_metadata else ('exploratory' if explore else 'published-as-is'),
              'jar_minecraft_requirement': metadata['depends']['minecraft'],
              'target': lock['minecraft'], 'runtime_result': 'not_run'}
    if candidate_metadata:
        status['original_minecraft_requirement'] = original_requirement
        status['candidate_sha512'] = hashlib.sha512((output / 'stairdoors-candidate.jar').read_bytes()).hexdigest()
    (output / 'metadata.json').write_text(json.dumps(status, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['resolve', 'prepare', 'matrix'])
    parser.add_argument('--lock', type=Path, default=Path('build/published/lock.json'))
    parser.add_argument('--output', type=Path, default=Path('build/published'))
    parser.add_argument('--explore', action='store_true')
    parser.add_argument('--minecraft')
    parser.add_argument('--candidate-metadata', type=Path)
    args = parser.parse_args()
    if args.command == 'resolve':
        lock = resolve(args.minecraft)
        args.lock.parent.mkdir(parents=True, exist_ok=True)
        args.lock.write_text(json.dumps(lock, indent=2) + '\n')
        print(json.dumps(lock, indent=2))
    elif args.command == 'matrix':
        targets = ['26.1.2', '26.2'] + release_targets_after(read_json(MANIFEST))
        if not targets:
            raise ValueError('No release targets found')
        print(json.dumps({'minecraft': targets, 'side': ['server', 'client']}))
    else:
        prepare(json.loads(args.lock.read_text()), args.output, args.explore, args.candidate_metadata)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Compatibility setup failed: {error}', file=sys.stderr)
        sys.exit(1)
