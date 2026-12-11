package dev.compat;

import net.fabricmc.fabric.api.event.player.UseBlockCallback;
import net.fabricmc.fabric.api.gametest.v1.GameTest;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DoorHingeSide;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;
import net.minecraft.world.level.block.state.properties.Half;
import net.minecraft.world.level.block.state.properties.StairsShape;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

/** Real world tests through the registered callback, without linking to mod internals. */
public final class StairDoorGameTests {
    private static final BlockPos STAIR = new BlockPos(3, 1, 3);

    private static void require(boolean condition, String message) {
        if (!condition) throw new IllegalStateException(message);
    }

    private static Player player(GameTestHelper test, boolean creative) {
        require(FabricLoader.getInstance().isModLoaded("stairdoors"), "stairdoors was not loaded");
        Player player = test.makeMockPlayer(creative ? GameType.CREATIVE : GameType.SURVIVAL);
        // Mock players may report creative mode without setting their abilities.
        player.getAbilities().instabuild = creative;
        player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(Items.OAK_DOOR, 4));
        return player;
    }

    private static void stairs(GameTestHelper test, BlockPos pos, Direction facing, Half half) {
        test.setBlock(pos.below(), Blocks.STONE);
        test.setBlock(pos, Blocks.OAK_STAIRS.defaultBlockState()
                .setValue(StairBlock.FACING, facing).setValue(StairBlock.HALF, half)
                .setValue(StairBlock.SHAPE, StairsShape.STRAIGHT));
    }

    private static InteractionResult click(GameTestHelper test, Player player, BlockPos relative) {
        BlockPos absolute = test.absolutePos(relative);
        BlockHitResult hit = new BlockHitResult(Vec3.atCenterOf(absolute), Direction.UP, absolute, false);
        return UseBlockCallback.EVENT.invoker().interact(player, test.getLevel(), InteractionHand.MAIN_HAND, hit);
    }

    private static BlockState state(GameTestHelper test, BlockPos relative) {
        return test.getLevel().getBlockState(test.absolutePos(relative));
    }

    private static void door(GameTestHelper test, BlockPos stair, Direction facing) {
        BlockState lower = state(test, stair.above());
        BlockState upper = state(test, stair.above(2));
        require(lower.is(Blocks.OAK_DOOR), "Missing lower door at " + stair);
        require(upper.is(Blocks.OAK_DOOR), "Missing upper door at " + stair);
        require(lower.getValue(DoorBlock.HALF) == DoubleBlockHalf.LOWER, "Wrong lower half");
        require(upper.getValue(DoorBlock.HALF) == DoubleBlockHalf.UPPER, "Wrong upper half");
        require(lower.getValue(DoorBlock.FACING) == facing, "Wrong lower facing");
        require(upper.getValue(DoorBlock.FACING) == facing, "Wrong upper facing");
    }

    private static void placement(GameTestHelper test, Direction facing, Half half, boolean creative) {
        stairs(test, STAIR, facing, half);
        Player player = player(test, creative);
        require(click(test, player, STAIR) != InteractionResult.PASS, "Placement unexpectedly passed through");
        door(test, STAIR, facing.getOpposite());
        require(player.getMainHandItem().getCount() == (creative ? 4 : 3), "Wrong item consumption");
        require(!state(test, STAIR.above()).getValue(DoorBlock.OPEN), "Door starts open without power");
        test.runAfterDelay(2, () -> {
            door(test, STAIR, facing.getOpposite());
            test.succeed();
        });
    }

    @GameTest public void north(GameTestHelper test) { placement(test, Direction.NORTH, Half.BOTTOM, false); }
    @GameTest public void south(GameTestHelper test) { placement(test, Direction.SOUTH, Half.BOTTOM, false); }
    @GameTest public void east(GameTestHelper test) { placement(test, Direction.EAST, Half.BOTTOM, false); }
    @GameTest public void west(GameTestHelper test) { placement(test, Direction.WEST, Half.BOTTOM, false); }
    @GameTest public void topStair(GameTestHelper test) { placement(test, Direction.NORTH, Half.TOP, false); }
    @GameTest public void creativeKeepsItems(GameTestHelper test) { placement(test, Direction.NORTH, Half.BOTTOM, true); }

    private static void obstruction(GameTestHelper test, int height) {
        stairs(test, STAIR, Direction.NORTH, Half.BOTTOM);
        test.setBlock(STAIR.above(height), Blocks.STONE);
        Player player = player(test, false);
        require(click(test, player, STAIR) == InteractionResult.PASS, "Obstruction should pass through");
        require(state(test, STAIR.above(height)).is(Blocks.STONE), "Obstruction was overwritten");
        require(state(test, STAIR.above(height == 1 ? 2 : 1)).isAir(), "Partial door left behind");
        require(player.getMainHandItem().getCount() == 4, "Rejected placement consumed item");
        test.succeed();
    }

    @GameTest public void lowerObstruction(GameTestHelper test) { obstruction(test, 1); }
    @GameTest public void upperObstruction(GameTestHelper test) { obstruction(test, 2); }

    @GameTest public void nonDoorPassesThrough(GameTestHelper test) {
        stairs(test, STAIR, Direction.NORTH, Half.BOTTOM);
        Player player = player(test, false);
        player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(Items.STICK, 4));
        require(click(test, player, STAIR) == InteractionResult.PASS, "Non-door interaction was intercepted");
        require(state(test, STAIR.above()).isAir(), "Non-door placed a block");
        require(player.getMainHandItem().getCount() == 4, "Non-door item consumed");
        test.succeed();
    }

    @GameTest public void nonStairPassesThrough(GameTestHelper test) {
        test.setBlock(STAIR, Blocks.STONE);
        Player player = player(test, false);
        require(click(test, player, STAIR) == InteractionResult.PASS, "Normal block interaction was intercepted");
        require(state(test, STAIR.above()).isAir(), "Non-stair placed a custom door");
        require(player.getMainHandItem().getCount() == 4, "Rejected placement consumed item");
        test.succeed();
    }

    @GameTest public void cornerStairPassesThrough(GameTestHelper test) {
        stairs(test, STAIR, Direction.NORTH, Half.BOTTOM);
        // Flag 2 prevents the fixture's explicit shape being recomputed by neighbor updates.
        test.getLevel().setBlock(test.absolutePos(STAIR), state(test, STAIR)
                .setValue(StairBlock.SHAPE, StairsShape.INNER_LEFT), 2);
        Player player = player(test, false);
        require(click(test, player, STAIR) == InteractionResult.PASS, "Corner stair accepted a door");
        require(state(test, STAIR.above()).isAir(), "Corner stair placed a custom door");
        require(player.getMainHandItem().getCount() == 4, "Rejected placement consumed item");
        test.succeed();
    }

    @GameTest public void doubleDoorHinges(GameTestHelper test) {
        BlockPos second = STAIR.relative(Direction.EAST);
        stairs(test, STAIR, Direction.NORTH, Half.BOTTOM);
        stairs(test, second, Direction.NORTH, Half.BOTTOM);
        Player player = player(test, false);
        require(click(test, player, STAIR) != InteractionResult.PASS, "First door failed");
        require(click(test, player, second) != InteractionResult.PASS, "Second door failed");
        door(test, STAIR, Direction.SOUTH);
        door(test, second, Direction.SOUTH);
        DoorHingeSide first = state(test, STAIR.above()).getValue(DoorBlock.HINGE);
        DoorHingeSide next = state(test, second.above()).getValue(DoorBlock.HINGE);
        require(first != next, "Double doors must have opposite hinges");
        require(state(test, STAIR.above(2)).getValue(DoorBlock.HINGE) == first, "First upper hinge differs");
        require(state(test, second.above(2)).getValue(DoorBlock.HINGE) == next, "Second upper hinge differs");
        require(player.getMainHandItem().getCount() == 2, "Double doors should consume two items");
        test.succeed();
    }

    @GameTest public void redstonePowerIsRetained(GameTestHelper test) {
        stairs(test, STAIR, Direction.NORTH, Half.BOTTOM);
        test.setBlock(STAIR.above().relative(Direction.WEST), Blocks.REDSTONE_BLOCK);
        Player player = player(test, false);
        require(click(test, player, STAIR) != InteractionResult.PASS, "Powered placement failed");
        door(test, STAIR, Direction.SOUTH);
        require(state(test, STAIR.above()).getValue(DoorBlock.POWERED), "Lower power state lost");
        require(state(test, STAIR.above(2)).getValue(DoorBlock.POWERED), "Upper power state lost");
        test.succeed();
    }

    private static void placementSoundMatchesVanilla(GameTestHelper test, Item item) {
        BlockPos solid = new BlockPos(1, 1, 1);
        test.setBlock(solid, Blocks.STONE);
        Player player = player(test, false);
        player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(item, 4));
        BlockPos absoluteSolid = test.absolutePos(solid);
        BlockHitResult hit = new BlockHitResult(Vec3.atCenterOf(absoluteSolid), Direction.UP, absoluteSolid, false);
        var vanilla = SoundCapture.during(() -> player.getMainHandItem()
                .useOn(new UseOnContext(player, InteractionHand.MAIN_HAND, hit)));
        require(state(test, solid.above()).is(((BlockItem) item).getBlock()), "Vanilla control door did not place");
        require(vanilla.size() == 1, "Vanilla control must emit exactly one sound: " + vanilla);

        stairs(test, STAIR, Direction.NORTH, Half.BOTTOM);
        player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(item, 4));
        var stair = SoundCapture.during(() -> require(click(test, player, STAIR) != InteractionResult.PASS,
                "Stair door placement passed through"));
        require(state(test, STAIR.above()).is(((BlockItem) item).getBlock()), "Stair door did not place");
        require(stair.size() == 1, "Stair placement must emit exactly one sound: " + stair);
        var expected = vanilla.getFirst();
        var actual = stair.getFirst();
        require(actual.sound().value().equals(expected.sound().value()), "Placement sound differs from vanilla");
        require(actual.category() == expected.category(), "Sound category differs from vanilla");
        require(Float.compare(actual.volume(), expected.volume()) == 0, "Sound volume differs from vanilla");
        require(Float.compare(actual.pitch(), expected.pitch()) == 0, "Sound pitch differs from vanilla");
        require(expected.except() == player, "Vanilla control should use client-predicted audio");
        require(actual.except() == null,
                "Server-confirmed sound must include the placing player, including vanilla clients");
        BlockPos vanillaDoor = test.absolutePos(solid.above());
        BlockPos stairDoor = test.absolutePos(STAIR.above());
        require(Math.abs((actual.x() - stairDoor.getX()) - (expected.x() - vanillaDoor.getX())) < 0.00001,
                "Sound X offset differs from vanilla");
        require(Math.abs((actual.y() - stairDoor.getY()) - (expected.y() - vanillaDoor.getY())) < 0.00001,
                "Sound Y offset differs from vanilla");
        require(Math.abs((actual.z() - stairDoor.getZ()) - (expected.z() - vanillaDoor.getZ())) < 0.00001,
                "Sound Z offset differs from vanilla");
        test.succeed();
    }

    @GameTest public void oakPlacementSoundMatchesVanilla(GameTestHelper test) { placementSoundMatchesVanilla(test, Items.OAK_DOOR); }
    @GameTest public void ironPlacementSoundMatchesVanilla(GameTestHelper test) { placementSoundMatchesVanilla(test, Items.IRON_DOOR); }
    @GameTest public void bambooPlacementSoundMatchesVanilla(GameTestHelper test) { placementSoundMatchesVanilla(test, Items.BAMBOO_DOOR); }
    @GameTest public void copperPlacementSoundMatchesVanilla(GameTestHelper test) {
        // The Items constant became a weathering collection; the registry ID is stable.
        placementSoundMatchesVanilla(test, BuiltInRegistries.ITEM.getValue(Identifier.parse("minecraft:copper_door")));
    }
}
