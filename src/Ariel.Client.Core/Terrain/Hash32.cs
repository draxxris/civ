namespace Ariel.Client.Terrain;

/// <summary>Integer hashing for deterministic procedural detail. The meshers, planners and renderers all draw
/// from the same finalizer, so a seed lays out the same detail on every machine.</summary>
public static class Hash32
{
    /// <summary>The lowbias32 finalizer: each input bit flips each output bit with probability near one half.</summary>
    public static uint Mix(uint h)
    {
        h ^= h >> 16; h *= 0x7feb352du;
        h ^= h >> 15; h *= 0x846ca68bu;
        return h ^ (h >> 16);
    }

    /// <summary>A value in [0, 1) with 24 bits of precision, for a seed and a salt naming what it decides.</summary>
    public static float Unit(uint seed, uint salt) => (Mix(seed ^ (salt * 0x9E3779B9u)) >> 8) / (float)(1 << 24);

    /// <summary>A value in [0, 1] with 16 bits of precision, for a seed and the index of what it perturbs.</summary>
    public static float Jitter(uint seed, int k) => (Mix(seed ^ (uint)k * 0x9E3779B9u) & 0xffff) / 65535f;
}
