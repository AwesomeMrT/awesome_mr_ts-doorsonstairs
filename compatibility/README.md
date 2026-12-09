# Headless Fabric compatibility tests

Run these commands from the repository's `compatibility/` directory. Minecraft and
Java are installed only on disposable CI runners, not on this workstation.

## Current mod changes

Release 1.0.9 explicitly declares Minecraft 26.1, 26.1.1, 26.1.2, 26.2, 26.3 and
26.4 in both Fabric and Modrinth metadata. The GitHub release workflow verifies the
same compiled JAR on 26.2, 26.3 and 26.4 before publishing the release package.
Modrinth upload metadata is included; publishing to Modrinth is a separate step.

The placement sound follows vanilla `BlockItem`: it uses the item's placement-sound
lookup, the placed door's sound settings, the blocks category, and vanilla volume
and pitch. Minecraft 26.4 resolves a data-driven `BlockSoundSet` through
`BlockState.getSounds(level)`; older supported versions use `SoundType`. A missing
placement sound remains intentionally silent, matching vanilla.

The mod supports server-only installation. Its client callback does not predict
audio; after successful placement the server broadcasts the vanilla placement sound
once to everyone, including the placing player. This avoids both missing sound for
vanilla clients and duplicate sound for modded clients. Door opening/closing logic
is unchanged.

## Workflows

| Workflow | Purpose |
| --- | --- |
| `release.yml` | Build, test and publish version 1.0.9 from `release/1.0.9`; produces the JAR, sources, checksums and Modrinth upload metadata. |
| `candidate-compatibility.yml` | Compile current production sources once against 26.1.2, then test that identical JAR on 26.1.2, 26.2 and every stable release after 26.2. |
| `compatibility.yml` | Test current sources on pinned supported-version controls; includes MC-Runtime-Test production-client startup/world loading. |
| `published-latest.yml` | Test the actual latest Modrinth release against the latest stable game, both as published and with a labeled test-only Minecraft dependency override. |

The candidate workflow locks exact Minecraft, Fabric API and Loader versions once
per target. All matrix jobs download the same source-built JAR and check its SHA-256.
Production Java sources and resources come from `../src/main`; the archive's
compile-time stubs are excluded. Test classes and test mixins are a separate mod
and are not packaged in the candidate. Candidate JARs, reports, screenshots and logs
are uploaded as Actions artifacts.

The metadata-only candidate helper remains available for comparing a changed
Minecraft declaration with unchanged published bytecode. Source candidate CI builds
the production code and does not use that metadata-only helper.

Published-release checks may stay red until a fixed release is published, even when
the source-built candidate passes. The original published 1.0.8 JAR rejects 26.4 and
its old sound lookup fails there. Those historical fixtures are never overwritten.

## Regression coverage

The dedicated server runs 17 named regressions:

- Placement facing in all four directions, both stair halves, survival consumption
  and creative inventory preservation.
- Both obstruction heights without partial doors; non-door, non-stair and corner
  stair pass-through; double-door hinges and redstone power.
- Oak, iron, bamboo and copper placement sounds compared with the same door placed
  by vanilla on a solid block in the real game.

Sound tests capture real engine emissions and compare the sound event, category,
volume, pitch and location offset. They also verify that the server-confirmed sound
includes the placing player, since the mod does not predict client audio. Each
placement must emit exactly one sound. They do not compare against a copied implementation of
vanilla's sound calculation. Test-only observation mixins do not cancel or change
the sound call.

The report gate requires every named test, no skips/errors/failures, and a nonempty
JUnit report. Minecraft may also run a built-in test. Debug logging is enabled, and
`ci/check.py --log` rejects silent failures reported by the mod, including sound
lookup failures. Unrelated offline authentication or unavailable audio-device logs
are not treated as mod failures.

The latest candidate's client test loads the mod, creates a singleplayer world,
waits for rendered chunks and saves a screenshot. The fixed-target production
client check uses HeadlessMC/MC-Runtime-Test with `McRuntimeGameTest=false` because
version 5.0.1 did not discover production GameTests on 26.2. Gameplay assertions
remain required on dedicated servers. These are not audible listening tests,
performance benchmarks, or separate-client multiplayer synchronization tests.

## Run CI

Push changes to the review branch to run pull-request CI. After the workflows are
merged to the default branch, manual dispatch is available:

```powershell
gh workflow run candidate-compatibility.yml
gh run watch --exit-status
```

Run the published-release comparison separately with:

```powershell
gh workflow run published-latest.yml
```

Download reports and candidate JARs using `gh run download RUN_ID --dir ci-results`.
Replace `RUN_ID` with the run shown by `gh run list`.

## Commands for a disposable runner

Use JDK 25 and Gradle 9.8.0. These commands download Minecraft on that runner:

```sh
python3 -m unittest discover -s ci -p 'test_*.py' -v
python3 ci/published.py resolve --minecraft 26.4
python3 ci/published.py prepare
mkdir -p build/reports/gametest
gradle --no-daemon -PbuildSubject=true -Ptarget=26.4 -PtargetsFile=build/published/targets.json -PapiJar=build/published/fabric-api.jar runGameTest
python3 ci/check.py --report build/reports/gametest/results.xml --log build/run/gameTest/logs/latest.log
```

The candidate JAR is `build/subject/stairdoors-candidate.jar`. The automated candidate
workflow builds it once on the oldest test target instead of rebuilding per target.
Use fresh workspaces so test worlds, override files and staged JARs cannot leak
between modes or versions. No dependency override is used for source candidates.

## Upgrading

New stable game releases enter the candidate matrix automatically. If the game
requires newer Java, Gradle, Loom or test APIs, update those explicitly and distinguish
an infrastructure failure from a mod regression. The current tools are Loom 1.19.7,
Gradle 9.8.0 and Java 25. For 26.x, the build uses `net.fabricmc.fabric-loom` and no
Yarn or Mojang mappings dependency.

Allowing a version to load does not certify future compatibility. Review both
server and client results before publishing compatibility claims. Add a regression
for each confirmed bug, and update the expected test count in `ci/check.py` and
`ci/test_checks.py` when adding tests. Keep the published fixtures for comparisons.

## References

- [Fabric automated testing](https://docs.fabricmc.net/26.1.2/develop/automatic-testing)
- [Minecraft 26.4 block sound sets](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-4)
- [Fabric 26.4 toolchain guidance](https://fabricmc.net/2026/12/08/264.html)
- [Fabric dependency overrides](https://docs.fabricmc.net/players/troubleshooting/dependency-overrides)
- [MC-Runtime-Test](https://github.com/headlesshq/mc-runtime-test)
- [HeadlessMC launch targets](https://headlesshq.github.io/headlessmc/launch/)
- [Modrinth API](https://docs.modrinth.com/api/)
