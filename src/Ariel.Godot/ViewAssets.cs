using Ariel.Client.Terrain;
using Ariel.Modding;
using Godot;

namespace Ariel.Client;

/// <summary>The inputs of a game view that depend only on the loaded content, not on a game: the terrain palette, its
/// texture layers and the cloud noise. Decoding the layers and building the noise take most of a second of processor
/// time, so they start on worker threads as soon as the catalog has loaded, while the player picks a game or the world
/// generates, and the first game view only uploads them. One instance per catalog; every game view of it (a loaded save
/// of another map builds a new view) shares the uploaded textures.</summary>
internal sealed class ViewAssets
{
    private readonly Task<Image[]> _terrainLayers;
    private readonly Task<byte[]> _cloudNoise;
    private Texture2DArray? _terrainTextures;
    private Texture3D? _cloudNoiseTexture;

    public ViewAssets(GameCatalog catalog)
    {
        var palette = Palette = new TerrainPalette(catalog);
        _terrainLayers = Task.Run(() =>
        {
            using var trace = StartupTrace.Phase("terrain texture layers");
            return Client.TerrainTextures.LoadLayers(palette);
        });
        _cloudNoise = Task.Run(() =>
        {
            using var trace = StartupTrace.Phase("cloud noise");
            return Terrain.CloudNoise.Build(HazeRenderer.NoiseSize);
        });
    }

    /// <summary>Material and scatter lookups for the loaded content.</summary>
    public TerrainPalette Palette { get; }

    /// <summary>The palette's texture layers as one mipmapped array, uploaded on first use (main thread).</summary>
    public Texture2DArray TerrainTextures => _terrainTextures ??= UploadTerrainTextures();

    /// <summary>The tiling cloud noise cube (<see cref="Terrain.CloudNoise"/>), uploaded on first use (main thread).</summary>
    public Texture3D CloudNoise => _cloudNoiseTexture ??= UploadCloudNoise();

    private Texture2DArray UploadTerrainTextures()
    {
        using var trace = StartupTrace.Phase("terrain textures wait and upload");
        return Client.TerrainTextures.Create(_terrainLayers.GetAwaiter().GetResult());
    }

    private Texture3D UploadCloudNoise()
    {
        using var trace = StartupTrace.Phase("cloud noise wait and upload");
        return HazeRenderer.NoiseTexture(_cloudNoise.GetAwaiter().GetResult());
    }
}
