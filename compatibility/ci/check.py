"""Offline checks and fail-closed GameTest report validation. Python standard library only."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TEST_SOURCE = ROOT / 'src/main/java/dev/compat/StairDoorGameTests.java'


def validate_log(path):
    failures = [line.strip() for line in path.read_text(errors='replace').splitlines()
                if re.search(r'\[Stair Doors\].*failed:', line)]
    if failures:
        raise ValueError(f'Mod reported {len(failures)} silent runtime failures; first: {failures[0]}')


def validate_report(path, minimum):
    root = ET.parse(path).getroot()
    cases = list(root.iter('testcase'))
    if len(cases) < minimum:
        raise ValueError(f'Expected at least {minimum} tests, found {len(cases)}')
    bad = [case for case in cases if any(case.find(tag) is not None
           for tag in ('failure', 'error', 'skipped'))]
    if bad:
        raise ValueError(f'{len(bad)} tests failed, errored, or were skipped')
    # Check actual executed names, not just suite totals or unrelated vanilla tests.
    expected = re.findall(r'@GameTest\s+public void (\w+)\(', TEST_SOURCE.read_text())
    # Fabric converts camelCase methods to snake_case registry IDs in reports.
    def canonical(value):
        return re.sub(r'[^a-z0-9]', '', value.lower())
    actual = [canonical(case.get('name', '')) for case in cases]
    missing = [name for name in expected if not any(value.endswith(canonical(name)) for value in actual)]
    if missing:
        raise ValueError(f'Missing regression tests: {missing}')
    return len(cases)


def inspect_fixture(path):
    with zipfile.ZipFile(path) as jar:
        metadata = json.loads(jar.read('fabric.mod.json'))
        if any(name.startswith(('net/minecraft/', 'net/fabricmc/'))
               for name in jar.namelist()):
            raise ValueError('Fixture bundles Minecraft/Fabric classes; exclude compile-time stubs')
    # Deliberately omit identity, contact and author fields from generated inventory.
    return {key: metadata.get(key) for key in ('id', 'version', 'environment', 'depends')}


def validate_inputs():
    fixtures = json.loads((ROOT / 'ci/fixtures.json').read_text())
    inventory = []
    for version, fixture in fixtures.items():
        path = ROOT / fixture['path']
        if hashlib.sha256(path.read_bytes()).hexdigest() != fixture['sha256']:
            raise ValueError(f'Fixture hash mismatch for {version}; review and update manifest')
        metadata = inspect_fixture(path)
        if metadata['id'] != 'stairdoors' or metadata['version'] != version:
            raise ValueError(f'Unexpected mod metadata for {version}')
        inventory.append(metadata)
    targets = json.loads((ROOT / 'ci/targets.json').read_text())
    if not targets or len({t['minecraft'] for t in targets}) != len(targets):
        raise ValueError('Target matrix must be nonempty and unique')
    for target in targets:
        if not target['fabric_api'].endswith('+' + target['minecraft']):
            raise ValueError('Fabric API must match target Minecraft version')
        if target['java'] != '25':
            raise ValueError('Review Java toolchain before adding another version')
    return inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--log', type=Path)
    parser.add_argument('--minimum', type=int, default=17)
    parser.add_argument('--matrix', action='store_true')
    args = parser.parse_args()
    inventory = validate_inputs()
    if args.matrix:
        print(json.dumps({'include': json.loads((ROOT / 'ci/targets.json').read_text())}))
    elif args.report:
        print(f'Passed report gate: {validate_report(args.report, args.minimum)} tests')
        if args.log:
            validate_log(args.log)
    elif args.log:
        validate_log(args.log)
        print('No silent mod runtime failures found')
    else:
        print(json.dumps(inventory, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, ET.ParseError, zipfile.BadZipFile) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)
