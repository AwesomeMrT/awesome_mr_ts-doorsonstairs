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
            waitForChunks(singleplayer);
            context.takeScreenshot("stairdoors-world-loaded");
        }
    }

    private static void waitForChunks(TestSingleplayerContext singleplayer) {
        // Fabric renamed this accessor between the supported API generations.
        try {
            java.lang.reflect.Method accessor;
            try {
                accessor = TestSingleplayerContext.class.getMethod("getConnection");
            } catch (NoSuchMethodException olderApi) {
                accessor = TestSingleplayerContext.class.getMethod("getClientLevel");
            }
            Object connection = accessor.invoke(singleplayer);
            java.lang.reflect.Method wait = accessor.getReturnType().getMethod("waitForChunksRender");
            wait.invoke(connection);
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException("Fabric client test API could not wait for rendered chunks", failure);
        }
    }
}
