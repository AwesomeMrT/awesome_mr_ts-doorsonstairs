package dev.compat;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.Holder;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.Entity;

/** Observes real engine sound emissions only while a test performs an action. */
public final class SoundCapture {
    public record Emission(Entity except, double x, double y, double z,
                           Holder<SoundEvent> sound, SoundSource category, float volume, float pitch) {}
    private static final ThreadLocal<List<Emission>> ACTIVE = new ThreadLocal<>();

    private SoundCapture() {}

    public static List<Emission> during(Runnable action) {
        if (ACTIVE.get() != null) throw new IllegalStateException("Nested sound capture");
        List<Emission> emissions = new ArrayList<>();
        ACTIVE.set(emissions);
        try {
            action.run();
            return List.copyOf(emissions);
        } finally {
            ACTIVE.remove();
        }
    }

    public static void record(Entity except, double x, double y, double z,
                              Holder<SoundEvent> sound, SoundSource category, float volume, float pitch) {
        List<Emission> emissions = ACTIVE.get();
        if (emissions != null) emissions.add(new Emission(except, x, y, z, sound, category, volume, pitch));
    }
}
