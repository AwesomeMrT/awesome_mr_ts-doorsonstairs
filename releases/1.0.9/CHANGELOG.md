# Doors on Stairs 1.0.9

- Restore vanilla door placement sounds, including Minecraft 26.4's block sound sets.
- Match the placed door's sound event, volume and pitch.
- Broadcast the placement sound once, including to the placing player, with optional client installation.
- Preserve door placement, double-door hinges, redstone and opening/closing behavior.

Supported Minecraft versions: 26.1, 26.1.1, 26.1.2, 26.2, 26.3 and 26.4.
Requires Java 25, Fabric Loader 0.19.2 or newer, and a Fabric API release for the selected Minecraft version.

Install `stairdoors-1.0.9.jar` in the server's mods directory alongside Fabric API.
Client installation is optional. The source archive and release bundle are not installable mods.

Release CI tests one compiled JAR on 26.2, 26.3 and 26.4 with dedicated-server regressions
and headless client world checks. Placement sound tests compare oak, iron, bamboo
and copper against vanilla placement on solid blocks.
