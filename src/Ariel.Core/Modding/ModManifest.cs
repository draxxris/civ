namespace Ariel.Modding;

/// <summary>Contents of a mod's <c>mod.json</c>.</summary>
public sealed class ModManifest
{
    /// <summary>Unqualified mod id and content namespace.</summary>
    public string Id { get; init; } = "";
    /// <summary>Display name.</summary>
    public string Name { get; init; } = "";
    /// <summary>Rules/content version included in content identity. Change it when code semantics change.</summary>
    public string Version { get; init; } = "0.0.0";
    /// <summary>Assembly file in the mod folder that contains the IMod implementation. Empty for a base module,
    /// whose code is linked into the host.</summary>
    public string Assembly { get; init; } = "";
    /// <summary>Optional assembly file in the mod folder that holds this mod's published API: the interfaces,
    /// commands, events, state and content definitions other mods and the client may compile against. It must carry
    /// <see cref="ModApiAttribute"/> naming this mod. The loader shares one copy of it across the process
    /// (<see cref="ModApis"/>). Empty when the mod publishes nothing.</summary>
    public string Api { get; init; } = "";
    /// <summary>Required mod ids loaded before this mod.</summary>
    public string[] Dependencies { get; init; } = [];
    /// <summary>Required content providers. May be cyclic; does not affect registration order.</summary>
    public string[] References { get; init; } = [];
    /// <summary>Content providers this mod names only when they are loaded: a missing one is no error, and a loaded one
    /// counts as a reference. The mod checks <see cref="IModContext.IsLoaded"/> before it registers content that names
    /// one, such as its amendments to another optional mod's rows. Does not affect registration order.</summary>
    public string[] OptionalReferences { get; init; } = [];
    /// <summary>Content catalogs this mod replaces, each as <c>modid:TypeName</c>, such as <c>research:TechDef</c>: the
    /// rows of that type in that mod's namespace are not loaded, and this mod supplies its own. Rows that attach to a
    /// replaced row go with it. Anything else that names one is a load error until it is overridden or replaced too.
    /// The named mod must be among <see cref="Dependencies"/>, and no two mods may replace one catalog.</summary>
    public string[] Replaces { get; init; } = [];
    /// <summary>Mod ids that cannot be part of the same game. The mod manager leaves them out when this mod is
    /// enabled.</summary>
    public string[] Excludes { get; init; } = [];
}
