#!/usr/bin/env bash
# CI-only client launch, using the MC-Runtime-Test mod with an exact loader build.
set -euo pipefail
: "${MC_VERSION:?Set MC_VERSION}"
: "${LOADER_VERSION:?Set LOADER_VERSION}"
: "${JAVA_HOME:?Set JAVA_HOME to JDK 25}"
test -s headlessmc.jar
test -d run/mods
mkdir -p HeadlessMC
export HMC_FILES_LOCATION="$PWD/HeadlessMC"
cat > HeadlessMC/config.properties <<EOF
hmc.java.versions=$JAVA_HOME
hmc.files.game=$PWD/run
hmc.files.game-for-each-version=false
hmc.files.mc=$PWD/build/minecraft-client
hmc.jline.enabled=false
hmc.launcher.crash-report-watcher=true
hmc.updater.enabled=false
EOF
cat > run/options.txt <<EOF
onboardAccessibility:false
pauseOnLostFocus:false
narrator:0
EOF
"$JAVA_HOME/bin/java" -jar headlessmc.jar version install fabric "$MC_VERSION" "$LOADER_VERSION"
xvfb-run -a -s '-screen 0 1280x720x24 +extension GLX +render -noreset' \
  "$JAVA_HOME/bin/java" -Dhmc.xvfb.check=true -jar headlessmc.jar launch --offline \
  --jvm '-Xmx2G -Djava.awt.headless=true -Dfabric-api.gametest -DMcRuntimeGameTestMinExpectedGameTests=13 -Dstairdoors.debug=true' \
  fabric "$MC_VERSION" "$LOADER_VERSION"
# Guard against a launcher silently selecting a different loader build.
python3 - <<'PY'
import os
from pathlib import Path
text = Path('run/logs/latest.log').read_text(errors='replace')
expected = f"Loading Minecraft {os.environ['MC_VERSION']} with Fabric Loader {os.environ['LOADER_VERSION']}"
if expected not in text:
    raise SystemExit('Expected exact Minecraft/Fabric Loader versions were not logged')
PY
