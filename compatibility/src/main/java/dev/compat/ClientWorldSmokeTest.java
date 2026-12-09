package dev.compat;

import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.loader.api.FabricLoader;

/** Client startup/world-render smoke check; gameplay assertions run on the server. */
@SuppressWarnings("UnstableApiUsage")
public final class ClientWorldSmokeTest implements FabricClientGameTest {
    @Override
    public void runTest(ClientGameTestContext context) {
        if (!FabricLoader.getInstance().isModLoaded("stairdoors")) {
            throw new IllegalStateException("Published stairdoors mod was not loaded");
        }
        try (TestSingleplayerContext singleplayer = context.worldBuilder().create()) {
            singleplayer.getConnection().waitForChunksRender();
            context.takeScreenshot("stairdoors-world-loaded");
        }
    }
}
