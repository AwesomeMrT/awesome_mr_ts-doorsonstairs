# Headless Fabric compatibility tests

Run the commands below from the `compatibility/` directory.

This is a separate regression-test mod and GitHub Actions harness for `stairdoors`.
Minecraft is downloaded and launched only on the CI runners. This workstation needs
neither a Minecraft installation nor a Java installation to submit changes to CI.
Original mod files are unchanged; `fixtures/` contains byte-for-byte copies under
neutral filenames. Existing metadata inside those binaries is preserved.

## Test the open-ended Minecraft declaration

The repository metadata now retains the explicit 26.1/26.1.1/26.1.2 entries and uses
`>=26.2` for 26.2 and all later Minecraft versions. The Modrinth export metadata
lists the currently released 26.3 and 26.4 versions explicitly, because that format
does not accept a Fabric version range. These file changes do not publish or edit
the existing Modrinth release.

`candidate-compatibility.yml` resolves all released stable versions after 26.2 from
Mojang's manifest and also tests 26.2 as a control. Each target gets the latest stable
matching Fabric API and Loader, locked once for both client and server checks.

The workflow creates `stairdoors-candidate.jar` from the verified published binary,
replacing only `fabric.mod.json` with the repository's updated metadata. It verifies
that no field except `depends.minecraft` changes and preserves every other JAR
entry. It tests that actual candidate without dependency overrides and uploads the
candidate plus logs as Actions artifacts. This is a metadata-only candidate; it does
not compile or test unrelated production Java source edits.

The existing sound-error gate remains active. Allowing a version to load is separate
from passing its compatibility tests. Manual dispatch is available once the workflow
is merged into the default branch:

```powershell
gh workflow run candidate-compatibility.yml
gh run watch --exit-status
```

## Check the published Modrinth release against the latest stable game

Use the separate `published-latest.yml` workflow for the current compatibility
question. It discovers the latest **stable** Minecraft release from Mojang, selects
the latest stable Fabric API release for that exact game version on Modrinth, and
selects a stable Fabric Loader. It downloads your latest stable published Modrinth
JAR, with its SHA-512 checked. Each run locks the exact release IDs and hashes before
any testing, so all jobs in the run use identical artifacts. This does not publish
anything or change Modrinth's compatibility list. No scheduled automation is enabled.

```powershell
gh workflow run published-latest.yml
gh run watch --exit-status
```

The jobs test two modes on fresh runners:

- **Published as is:** the original JAR's Minecraft dependency requirements apply.
  A loader rejection is a distribution compatibility failure.
- **Exploratory:** a disposable Fabric dependency override replaces only
  `stairdoors`' Minecraft version requirement. This probes the original code on the
  new game without changing its bytes, bypassing other dependencies, or publishing
  anything. Its result is always labeled exploratory.

Each mode gets the 13 server gameplay tests and an official Fabric client GameTest
that loads the mod, creates a singleplayer world, waits for rendered chunks and
takes a screenshot. The latest-release workflow uses the official client framework
so it can run even when MC-Runtime-Test has no build for a newly released game. The
older fixed-target workflow continues to use MC-Runtime-Test for a production-client
check. These are different levels of coverage; a client world smoke check is not a
performance benchmark or a full multiplayer synchronization test.

Interpret results before changing compatibility:

| Result | Meaning and next action |
| --- | --- |
| Published-as-is rejected; exploratory tests pass | Candidate for a metadata-only mod release; review client/network limitations first. |
| Exploratory gameplay test fails or mod crashes | Investigate and update mod code; compare against a supported target. |
| Tests do not compile or the runner cannot start | Test infrastructure/API adaptation is needed; no mod compatibility conclusion yet. |
| Both modes pass | Evidence for adding that exact version combination after reviewing coverage. |

If `fabric.mod.json` excludes the new game, editing the Modrinth game-version list
alone cannot make the published JAR load there. Even if all exploratory tests pass,
publish a new JAR with an updated Minecraft dependency declaration. No gameplay
code change is necessary if testing establishes that metadata is the only issue.

As observed on 2026-12-09: Minecraft 26.4, Fabric API 0.169.2+26.4, and Fabric Loader
0.20.1 are the current stable combination; published mod 1.0.8 declares support only
through 26.2. Runtime compatibility with 26.4 has not yet been established. The live
resolution is saved in `ci/latest-observation.json`; it is an observation, not a pass
report. The workflow re-resolves current versions every time it is dispatched.

Actual CI testing subsequently established that the exploratory 26.4 server run
passes all 13 placement regressions (plus one built-in test), and the exploratory
Fabric client world-render smoke test passes. However, the server repeatedly logs
`[Stair Doors] sound failed: java.lang.NoSuchMethodException: net.minecraft.world.level.block.DoorBlock.getSoundType/0`.
The strict client and server runs are rejected by the original Minecraft version
declaration. The current recommendation is therefore **update the sound lookup and
the JAR metadata before advertising full 26.4 compatibility**. This test-only PR
does not modify production code or publish a release.

`ci/check.py --log` now rejects those silent mod errors even when gameplay assertions
pass. It ignores unrelated launcher/audio/authentication messages from an offline
CI environment; it targets the mod's own failure diagnostics with debug enabled.

To resolve public versions without starting Minecraft, use Python 3:

```sh
python3 ci/published.py resolve
```

On a disposable runner, prepare exact artifacts and probe the new target:

```sh
python3 ci/published.py prepare --explore
mkdir -p build/reports/gametest
gradle -PtargetsFile=build/published/targets.json -Ptarget=26.4 -PsubjectJar=build/published/stairdoors.jar -PapiJar=build/published/fabric-api.jar runGameTest
python3 ci/check.py --report build/reports/gametest/results.xml
```

Use the Minecraft version in the resolved lock instead of `26.4` for future releases.
The workflow does this automatically. Run strict and exploratory modes in separate
fresh workspaces; strict preparation refuses existing dependency overrides.

## Project inventory

One mod was found in the supplied local folder. Its source ZIPs contain Java source,
resources, and compile-time stubs, but no Gradle build, wrapper, or tests.
The supplied `/mnt/data/26.1.2 Modded.zip` was unavailable, so this is not an inventory
of that entire modpack or any other mods.

| Mod ID | Release | Declared Minecraft support | Loader minimum | Fabric API minimum | Java |
| --- | --- | --- | --- | --- | --- |
| stairdoors | 1.0.8 | 26.1, 26.1.1, 26.1.2, 26.2 | 0.19.2 | 0.150.0 | 25+ |
| stairdoors | 1.0.7, archived | `~26.1-` | 0.19.2 | 0.150.0 | 25+ |

These are metadata claims, not verified compatibility results. Exact build-time
Minecraft/Fabric versions cannot be recovered from the stub-only source archives.

## Run in GitHub Actions

1. Put this directory in a GitHub repository, including both fixture JARs.
2. Enable Actions. Pushing a commit or opening a pull request starts
   `.github/workflows/compatibility.yml`. The workflow also supports manual dispatch.
3. Require both server and client jobs for each Minecraft version before merging.

With GitHub CLI configured for that repository, these commands run on this client
without starting Minecraft here:

```powershell
gh workflow run compatibility.yml
gh run list --workflow compatibility.yml
gh run watch --exit-status
```

Download a particular run's logs and reports with:

```powershell
gh run download RUN_ID --dir ci-results
```

Replace `RUN_ID` with the run number shown by `gh run list`. Publishing this harness
to a repository and launching the first CI run have not been performed in this chat.

## What CI runs

`ci/targets.json` is the runtime version matrix. Both entries test release 1.0.8.

| Minecraft | Loader | Fabric API | Java |
| --- | --- | --- | --- |
| 26.1.2 | 0.19.3 | 0.155.4+26.1.2 | 25 |
| 26.2 | 0.19.3 | 0.161.1+26.2 | 25 |

Gradle 9.8.0 and Loom 1.19.7 are fixed in the workflow/build. The 26.x build uses
`net.fabricmc.fabric-loom`, plain `implementation` dependencies, and no mappings
dependency. It compiles the tests against the actual game API, excluding all source
archive stubs. The existing mod is loaded as a runtime dependency, not recompiled.

The server job runs Loom's dedicated GameTest runner. JUnit XML must contain all
13 named regressions with no failures, errors, or skipped tests. An absent or empty
report fails the job. `build` and `check` also invoke server GameTests through Loom.

The fixed-target client job stages the exact subject JAR and Fabric API, and launches
a production Fabric client with HeadlessMC and MC-Runtime-Test. It uses Xvfb, Mesa
software rendering, real assets and a new singleplayer world. This is explicitly a
startup/world-load smoke check (`McRuntimeGameTest=false`); all gameplay regressions
are required in the dedicated server jobs. MC-Runtime-Test 5.0.1 found zero registered
tests in production on 26.2 during validation, even with the Fabric GameTest module
present, so this harness does not claim production-client GameTest coverage.
MC-Runtime-Test handles completion and the failure exit status. A 30-minute timeout
bounds hangs. Logs and crash reports are uploaded even after failure.

The launch is implemented in `ci/run-client.sh` rather than the convenience
`headlesshq/mc-runtime-test` Action: its current Action inputs do not expose an exact
Fabric Loader version. This runner supplies that version explicitly and checks the
loader startup line. HeadlessMC and MC-Runtime-Test mod versions are also fixed in
the matrix. Change these pins deliberately; missing releases fail CI.

This tests a dedicated server and a client with an integrated server. It does not
connect a separate client to the dedicated server. Gameplay assertions run in the
dedicated server; client startup, world loading, and runtime linkage are exercised
by the client jobs. Client prediction, audible placement sounds,
rendered appearance, and multiplayer synchronization still need dedicated client or
network scenarios before claiming coverage for those behaviors.

## Regression coverage

The tests call `UseBlockCallback.EVENT.invoker()` after the real mod initializes.
They do not call a copied placement implementation or rely on the mod's internal
package names. This catches missing callback registration as well as reflective API
calls that silently return `PASS` after an upgrade.

The 13 tests cover north/south/east/west facing, top stairs, survival consumption,
creative inventory preservation, both obstruction heights without partial doors,
non-door and non-stair pass-through, corner-stair rejection, double-door hinge
agreement between both halves, and retained redstone power. Direction tests also
check both halves remain present after two ticks. Rejected placements preserve the
held item. Mock creative players explicitly get creative abilities.

These assert the behavior described by the inspected source. A failure should be
investigated against the original release; it is not evidence by itself that the
new Minecraft version caused the problem. No production behavior has been changed
to make a test pass.

## Commands for a disposable runner

The following commands are for CI or a disposable machine with JDK 25 and Gradle
9.8.0. They download Minecraft there. They are not needed on this workstation.

```sh
python3 ci/check.py
python3 -m unittest discover -s ci -p 'test_*.py' -v
mkdir -p build/reports/gametest
gradle --no-daemon -Ptarget=26.1.2 runGameTest
python3 ci/check.py --report build/reports/gametest/results.xml
gradle --no-daemon -Ptarget=26.2 runGameTest
python3 ci/check.py --report build/reports/gametest/results.xml
```

To compare the archived release, use a fresh checkout/run directory and run:

```sh
gradle --no-daemon -Ptarget=26.1.2 -Pfixture=1.0.7 runGameTest
python3 ci/check.py --report build/reports/gametest/results.xml
```

Client staging is `gradle -Ptarget=26.2 stageClient`. The workflow then obtains
the pinned HeadlessMC and MC-Runtime-Test artifacts and runs `bash ci/run-client.sh`
with `MC_VERSION`, `LOADER_VERSION`, and `JAVA_HOME` set. Use a fresh checkout per
target so no mod JARs or worlds from an earlier target can leak into the next run.

## Upgrade workflow

1. Keep the currently supported matrix entries as comparison runs.
2. Review the official Fabric porting notes for the new game release. Add a target
   with exact Minecraft, Loader, Fabric API, Java, HeadlessMC and runtime-test pins.
   Update Loom/Gradle together if the target requires newer versions. Do not use
   moving `latest` or snapshot versions for required compatibility checks.
3. Confirm the mod metadata allows the new version. A loader rejection is a valid
   compatibility failure; do not bypass dependency checks to get a green result.
4. Build the actual mod in its source repository against the new API and copy its
   release JAR into `fixtures/` under a neutral filename. Update `ci/fixtures.json`
   with the reviewed SHA-256 and metadata version. Change the default fixture in
   `build.gradle` when promoting a new release. Never include the archive's stub
   classes in a runtime JAR.
5. Run all client and server jobs. Compare old and new targets, read uploaded XML,
   debug logs and crash reports, and fix the production mod in its own repository.
   Add a regression for every confirmed gameplay bug. The original source folder
   is outside this harness and remains unchanged.
6. Expand client/network coverage when a change touches sound, rendering or packet
   synchronization. Only then update the mod's supported-version declaration.

When adding a GameTest, increase the expected count in `ci/check.py` and
`ci/test_checks.py`. All named tests must appear in server
XML; unrelated vanilla tests cannot satisfy that requirement.

For a future source repository with a build job, stage that job's release artifact
instead of a checked-in fixture and retain the same GameTests. The source archives
found here are not a complete Gradle project; this harness does not invent their
original build configuration.

## Verification status

Offline fixture integrity/inventory, download verification, override preservation,
report-gate and silent-error checks pass on this workstation. The failure checks
include missing/empty reports, unrelated tests, failures, errors and skips. Actual
CI server gameplay checks passed on 26.1.2 and 26.2. The 26.4 exploratory run passed
gameplay and the client world smoke check, but exposed the sound regression described
above. Strict 26.4 runs rejected the published metadata as expected. No local game
or Java installation was made. The production-client smoke configuration is being
validated separately after diagnosing MC-Runtime-Test's test discovery limitation.

## Official and upstream references

Checked on 2026-12-09:

- [Fabric automated testing](https://docs.fabricmc.net/26.1.2/develop/automatic-testing)
- [Fabric 26.1 toolchain changes](https://fabricmc.net/2026/03/14/261.html)
- [Fabric 26.2 toolchain changes](https://fabricmc.net/2026/06/15/262.html)
- [Fabric 26.4 toolchain changes](https://fabricmc.net/2026/12/08/264.html)
- [Fabric dependency overrides](https://docs.fabricmc.net/players/troubleshooting/dependency-overrides)
- [Modrinth project/version API](https://docs.modrinth.com/api/)
- [Fabric API releases](https://github.com/FabricMC/fabric-api/releases)
- [Loom releases in Fabric Maven](https://maven.fabricmc.net/net/fabricmc/fabric-loom/)
- [Fabric GameTest annotation source](https://github.com/FabricMC/fabric-api/blob/26.2/fabric-gametest-api-v1/src/main/java/net/fabricmc/fabric/api/gametest/v1/GameTest.java)
- [MC-Runtime-Test setup and minimum-count option](https://github.com/headlesshq/mc-runtime-test)
- [MC-Runtime-Test mod releases](https://github.com/headlesshq/mc-runtime-test-mod/releases)
- [HeadlessMC launch targets and loader build argument](https://headlesshq.github.io/headlessmc/launch/)

MC-Runtime-Test and HeadlessMC are third-party projects; the test registration and
dedicated runner use Fabric's official API.
