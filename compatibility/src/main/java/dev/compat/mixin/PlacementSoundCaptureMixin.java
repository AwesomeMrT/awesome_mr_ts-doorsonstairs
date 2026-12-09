package dev.compat.mixin;

import dev.compat.SoundCapture;
import net.minecraft.core.Holder;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.Entity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ServerLevel.class)
public abstract class PlacementSoundCaptureMixin {
    @Inject(method = "playSeededSound(Lnet/minecraft/world/entity/Entity;DDDLnet/minecraft/core/Holder;Lnet/minecraft/sounds/SoundSource;FFJ)V", at = @At("HEAD"))
    private void capturePlacementSound(Entity except, double x, double y, double z,
                                       Holder<SoundEvent> sound, SoundSource category,
                                       float volume, float pitch, long seed, CallbackInfo callback) {
        SoundCapture.record(except, x, y, z, sound, category, volume, pitch);
    }
}
