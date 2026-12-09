"""Resolve current public releases once, then download only those exact version IDs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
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


def resolve():
    manifest = read_json(MANIFEST)
    game = manifest['latest']['release']
    entry = next(v for v in manifest['versions'] if v['id'] == game)
    java = read_json(entry['url'])['javaVersion']['majorVersion']
    subject = latest_release(read_json(f'https://api.modrinth.com/v2/project/{MOD}/version'))
    query = urlencode({'loaders': json.dumps(['fabric']), 'game_versions': json.dumps([game])})
    api = latest_release(read_json(f'https://api.modrinth.com/v2/project/{API}/version?{query}'))
    loaders = read_json(f'https://meta.fabricmc.net/v2/versions/loader/{game}')
    loader = next(v['loader']['version'] for v in loaders if v['loader']['stable'])
    # Do not assume that a test mod for a different Minecraft version will work.
    releases = read_json('https://api.github.com/repos/headlesshq/mc-runtime-test-mod/releases?per_page=100')
    runtime = sorted([r for r in releases if not r['draft'] and not r['prerelease']
                      and r['tag_name'].startswith(game + '-')
                      and not r['tag_name'].endswith('-latest')],
                     key=lambda r: r['published_at'], reverse=True)
    runtime_tag = runtime[0]['tag_name'] if runtime else None
    return {
        'resolved_at': datetime.now(timezone.utc).isoformat(),
        'minecraft': game, 'java': str(java), 'loader': loader,
        'subject': file_lock(subject), 'fabric_api': file_lock(api),
        'modrinth_declares_target': game in subject['game_versions'],
        'runtime_test_tag': runtime_tag,
        'client_runner': 'fabric-client-gametest',
        'mc_runtime_test_status': 'available' if runtime_tag else 'not_available_for_target',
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


def prepare(lock, output, explore):
    output.mkdir(parents=True, exist_ok=True)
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
    target = {'minecraft': lock['minecraft'], 'java': lock['java'], 'loader': lock['loader'],
              'fabric_api': lock['fabric_api']['version']}
    (output / 'targets.json').write_text(json.dumps([target], indent=2) + '\n')
    # Test-only override; preserve the JAR and every other dependency requirement.
    if explore:
        override = {'version': 1, 'overrides': {'stairdoors': {
            '+depends': {'minecraft': lock['minecraft']}}}}
        for run in (Path('build/run/gameTest'), Path('build/run/clientGameTest'), Path('run')):
            config = run / 'config'
            config.mkdir(parents=True, exist_ok=True)
            (config / 'fabric_loader_dependencies.json').write_text(json.dumps(override, indent=2) + '\n')
    status = {'mode': 'exploratory' if explore else 'published-as-is',
              'jar_minecraft_requirement': metadata['depends']['minecraft'],
              'target': lock['minecraft'], 'runtime_result': 'not_run'}
    (output / 'metadata.json').write_text(json.dumps(status, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['resolve', 'prepare'])
    parser.add_argument('--lock', type=Path, default=Path('build/published/lock.json'))
    parser.add_argument('--output', type=Path, default=Path('build/published'))
    parser.add_argument('--explore', action='store_true')
    args = parser.parse_args()
    if args.command == 'resolve':
        lock = resolve()
        args.lock.parent.mkdir(parents=True, exist_ok=True)
        args.lock.write_text(json.dumps(lock, indent=2) + '\n')
        print(json.dumps(lock, indent=2))
    else:
        prepare(json.loads(args.lock.read_text()), args.output, args.explore)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Compatibility setup failed: {error}', file=sys.stderr)
        sys.exit(1)
