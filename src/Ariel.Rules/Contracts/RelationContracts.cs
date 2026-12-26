using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Ariel.Game;

/// <summary>A strongly-typed composite map key that serializes to and from a canonical JSON property name.</summary>
public interface ICanonicalStringKey<TSelf> : IComparable<TSelf>
    where TSelf : struct, ICanonicalStringKey<TSelf>
{
    string Key { get; }
    static abstract TSelf Parse(string key);
}

/// <summary>Serializes <see cref="SortedDictionary{TKey, TValue}"/> maps keyed by <see cref="ICanonicalStringKey{TSelf}"/>
/// as canonical ordinal-ordered JSON objects so in-memory maps remain allocation-free and save files remain compatible.</summary>
public sealed class CanonicalKeyMapConverterFactory : JsonConverterFactory
{
    public override bool CanConvert(Type typeToConvert)
    {
        if (!typeToConvert.IsGenericType || typeToConvert.GetGenericTypeDefinition() != typeof(SortedDictionary<,>))
            return false;
        var keyType = typeToConvert.GetGenericArguments()[0];
        return keyType.IsValueType && typeof(ICanonicalStringKey<>).MakeGenericType(keyType).IsAssignableFrom(keyType);
    }

    public override JsonConverter CreateConverter(Type typeToConvert, JsonSerializerOptions options)
    {
        var args = typeToConvert.GetGenericArguments();
        var converterType = typeof(Converter<,>).MakeGenericType(args[0], args[1]);
        return (JsonConverter)Activator.CreateInstance(converterType)!;
    }

    private sealed class Converter<TKey, TValue> : JsonConverter<SortedDictionary<TKey, TValue>>, ICanonicalOrderConverter<SortedDictionary<TKey, TValue>>
        where TKey : struct, ICanonicalStringKey<TKey>
    {
        public override SortedDictionary<TKey, TValue> Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
        {
            if (reader.TokenType != JsonTokenType.StartObject)
                throw new JsonException($"Expected object for {typeToConvert.Name}");
            var result = new SortedDictionary<TKey, TValue>();
            while (reader.Read())
            {
                if (reader.TokenType == JsonTokenType.EndObject) return result;
                if (reader.TokenType != JsonTokenType.PropertyName)
                    throw new JsonException($"Expected property name for {typeToConvert.Name}");
                string propName = reader.GetString() ?? throw new JsonException("Null map key");
                var key = TKey.Parse(propName);
                reader.Read();
                var value = JsonSerializer.Deserialize<TValue>(ref reader, options)!;
                result[key] = value;
            }
            throw new JsonException($"Unexpected end of JSON for {typeToConvert.Name}");
        }

        public override void Write(Utf8JsonWriter writer, SortedDictionary<TKey, TValue> value, JsonSerializerOptions options)
        {
            writer.WriteStartObject();
            if (value.Count == 1)
            {
                foreach (var (key, item) in value)
                {
                    writer.WritePropertyName(key.Key);
                    JsonSerializer.Serialize(writer, item, options);
                }
            }
            else if (value.Count > 1)
            {
                var entries = new (string Name, TValue Value)[value.Count];
                int i = 0;
                foreach (var (key, item) in value) entries[i++] = (key.Key, item);
                Array.Sort(entries, static (a, b) => StringComparer.Ordinal.Compare(a.Name, b.Name));
                for (int j = 0; j < entries.Length; j++)
                {
                    writer.WritePropertyName(entries[j].Name);
                    JsonSerializer.Serialize(writer, entries[j].Value, options);
                }
            }
            writer.WriteEndObject();
        }

        public void WriteCanonicalOrder(Utf8JsonWriter writer, SortedDictionary<TKey, TValue> value, JsonSerializerOptions options) =>
            Write(writer, value, options);
    }
}

/// <summary>An unordered pair of teams, the key of a relation.</summary>
public readonly record struct TeamPair : ICanonicalStringKey<TeamPair>
{
    public int First { get; }
    public int Second { get; }

    public TeamPair(int a, int b)
    {
        First = Math.Min(a, b);
        Second = Math.Max(a, b);
    }

    public static TeamPair Of(int a, int b) => new(a, b);

    public static bool TryParse(string key, out TeamPair pair)
    {
        pair = default;
        int slash = key.IndexOf('/');
        if (slash <= 0 || slash == key.Length - 1 || key.IndexOf('/', slash + 1) >= 0) return false;
        if (!int.TryParse(key.AsSpan(0, slash), NumberStyles.Integer, CultureInfo.InvariantCulture, out int a)
            || !int.TryParse(key.AsSpan(slash + 1), NumberStyles.Integer, CultureInfo.InvariantCulture, out int b))
            return false;
        if (a > b) return false;
        pair = new TeamPair(a, b);
        return true;
    }

    public bool Involves(int team) => First == team || Second == team;
    public int Other(int team) => First == team ? Second : First;

    [JsonIgnore]
    public string Key => $"{First}/{Second}";

    public override string ToString() => Key;

    public int CompareTo(TeamPair other)
    {
        int cmp = First.CompareTo(other.First);
        return cmp != 0 ? cmp : Second.CompareTo(other.Second);
    }

    public static TeamPair Parse(string key)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(key);
        int slash = key.IndexOf('/');
        if (slash <= 0 || slash == key.Length - 1) throw new FormatException($"Invalid team pair key: {key}");
        return Of(
            int.Parse(key.AsSpan(0, slash), CultureInfo.InvariantCulture),
            int.Parse(key.AsSpan(slash + 1), CultureInfo.InvariantCulture));
    }
}

/// <summary>One player's view of another, the key of what the first remembers about the second.</summary>
public readonly record struct PlayerDirection : ICanonicalStringKey<PlayerDirection>
{
    public int FromPlayer { get; }
    public int TowardPlayer { get; }

    public PlayerDirection(int fromPlayer, int towardPlayer)
    {
        FromPlayer = fromPlayer;
        TowardPlayer = towardPlayer;
    }

    public static PlayerDirection Of(int from, int toward) => new(from, toward);

    public static bool TryParse(string key, out PlayerDirection direction)
    {
        direction = default;
        int slash = key.IndexOf('/');
        if (slash <= 0 || slash == key.Length - 1 || key.IndexOf('/', slash + 1) >= 0) return false;
        if (!int.TryParse(key.AsSpan(0, slash), System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out int from)
            || !int.TryParse(key.AsSpan(slash + 1), System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out int toward))
            return false;
        direction = new PlayerDirection(from, toward);
        return true;
    }

    [JsonIgnore]
    public string Key => $"{FromPlayer}/{TowardPlayer}";

    public override string ToString() => Key;

    public int CompareTo(PlayerDirection other)
    {
        int cmp = FromPlayer.CompareTo(other.FromPlayer);
        return cmp != 0 ? cmp : TowardPlayer.CompareTo(other.TowardPlayer);
    }

    public static PlayerDirection Parse(string key)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(key);
        int slash = key.IndexOf('/');
        if (slash <= 0 || slash == key.Length - 1) throw new FormatException($"Invalid player direction key: {key}");
        return Of(
            int.Parse(key.AsSpan(0, slash), CultureInfo.InvariantCulture),
            int.Parse(key.AsSpan(slash + 1), CultureInfo.InvariantCulture));
    }
}

/// <summary>Explicit pairwise diplomatic war/peace phase between two teams.</summary>
public enum RelationPhase { Unmet, Peace, BindingPeace, War }

/// <summary>How one player regards another, from worst to best: the tier of the Diplomacy module's attitude
/// (<see cref="IDiplomacyService.GetAttitude"/>).</summary>
public enum Disposition { Furious, Annoyed, Cautious, Pleased, Friendly }

/// <summary>Leaders' refusal thresholds (<see cref="Ariel.Content.Schema.LeaderDef"/>'s <c>...AttitudeThreshold</c>
/// fields) name a disposition, or <c>none</c> for a leader who never refuses.</summary>
public static class DispositionThresholds
{
    /// <summary>Whether the disposition is at or below the threshold, so the leader refuses. False for <c>none</c>.</summary>
    public static bool AtOrBelow(Disposition disposition, string? threshold) =>
        Enum.TryParse<Disposition>(threshold, ignoreCase: true, out var limit) && disposition <= limit;
    /// <summary>Whether the disposition is above the threshold, for a refusal that comes from liking someone too much
    /// (a <c>...ThemRefuse...</c> threshold). False for <c>none</c>.</summary>
    public static bool Above(Disposition disposition, string? threshold) =>
        Enum.TryParse<Disposition>(threshold, ignoreCase: true, out var limit) && disposition > limit;
}

/// <summary>What two teams share since they met. Exists from first contact on; teams that never met have none.</summary>
public sealed class TeamRelation
{
    public int First { get; set; }
    public int Second { get; set; }
    public int ContactTurn { get; set; }
    /// <summary>The turn the current peace began: first contact, or the last peace treaty.</summary>
    public int PeaceStarted { get; set; }
    /// <summary>The turn of the last peace treaty, which bars a new war for <see cref="RelationRules.PeaceCooldownTurns"/>.</summary>
    public int? TreatyStarted { get; set; }
    /// <summary>The turn the current war began, or null at peace.</summary>
    public int? WarStarted { get; set; }
    public int FirstOffensiveWars { get; set; }
    public int SecondOffensiveWars { get; set; }
    /// <summary>Accumulated war attrition for <see cref="First"/> in the current war with <see cref="Second"/>; zero at peace.</summary>
    public int FirstWarAttrition { get; set; }
    /// <summary>Accumulated war attrition for <see cref="Second"/> in the current war with <see cref="First"/>; zero at peace.</summary>
    public int SecondWarAttrition { get; set; }

    [JsonIgnore]
    public bool AtWar => WarStarted is not null;

    public RelationPhase Phase(int currentTurn, int bindingTurns = RelationRules.PeaceCooldownTurns) =>
        AtWar ? RelationPhase.War : HasBindingPeace(currentTurn, bindingTurns) ? RelationPhase.BindingPeace : RelationPhase.Peace;

    public bool HasBindingPeace(int currentTurn, int bindingTurns = RelationRules.PeaceCooldownTurns) =>
        WarStarted is null && TreatyStarted is { } signed && currentTurn - signed < bindingTurns;

    /// <summary>Wars the team declared on the other one itself, not wars it was called into.</summary>
    public int OffensiveWarsBy(int team) =>
        team == First ? FirstOffensiveWars : team == Second ? SecondOffensiveWars : 0;

    /// <summary>Current war attrition suffered by <paramref name="team"/> in this war; zero at peace.</summary>
    public int AttritionOf(int team) =>
        !AtWar ? 0 : team == First ? FirstWarAttrition : team == Second ? SecondWarAttrition : 0;

    internal void AddAttrition(int team, int delta)
    {
        if (!AtWar || delta == 0) return;
        if (team == First) FirstWarAttrition = Math.Clamp(FirstWarAttrition + delta, 0, 1000);
        else if (team == Second) SecondWarAttrition = Math.Clamp(SecondWarAttrition + delta, 0, 1000);
    }

    internal void StartWar(int turn, int aggressor, bool offensive)
    {
        WarStarted = turn;
        TreatyStarted = null;
        FirstWarAttrition = 0;
        SecondWarAttrition = 0;
        if (!offensive) return;
        if (aggressor == First) FirstOffensiveWars++;
        else if (aggressor == Second) SecondOffensiveWars++;
    }

    internal void MakePeace(int turn)
    {
        WarStarted = null;
        FirstWarAttrition = 0;
        SecondWarAttrition = 0;
        PeaceStarted = turn;
        TreatyStarted = turn;
    }
}

/// <summary>Saved relations between teams and what players remember of each other. No caches and no RNG.</summary>
public sealed class RelationsState
{
    /// <summary>Relations of teams that have met or are at war, keyed by <see cref="TeamPair"/>.</summary>
    [JsonConverter(typeof(CanonicalKeyMapConverterFactory))]
    public SortedDictionary<TeamPair, TeamRelation> Relations { get; set; } = new();
    /// <summary>Counts per memory kind id, keyed by <see cref="PlayerDirection"/> of the remembering player.</summary>
    [JsonConverter(typeof(CanonicalKeyMapConverterFactory))]
    public SortedDictionary<PlayerDirection, SortedDictionary<string, int>> Memories { get; set; } = new();
    /// <summary>The last turn memories faded. Turn 0 never fades.</summary>
    public int LastFadeTurn { get; set; }

    public TeamRelation? GetRelation(int teamA, int teamB) => Relations.GetValueOrDefault(TeamPair.Of(teamA, teamB));
    public SortedDictionary<string, int>? GetMemories(int fromPlayer, int towardPlayer) =>
        Memories.GetValueOrDefault(PlayerDirection.Of(fromPlayer, towardPlayer));
}

/// <summary>Numbers every war and peace obeys.</summary>
public static class RelationRules
{
    /// <summary>Turns a war must last before peace can be made.</summary>
    public const int MinimumWarTurns = 12;
    /// <summary>Turns a peace treaty bars a new war between the same teams.</summary>
    public const int PeaceCooldownTurns = 10;
}

/// <summary>Memory kinds the base game records. Their decay and default attitude weight are data
/// (<c>Relations/data/memory-kind.json</c>).</summary>
public static class BaseMemories
{
    /// <summary>Remembered by every member of the defending team toward every member of the aggressor's.</summary>
    public const string DeclaredWar = "relations:declared_war";
    /// <summary>Remembered by third parties at least <see cref="Disposition.Pleased"/> with a defender.</summary>
    public const string DeclaredWarOnFriend = "relations:declared_war_on_friend";
    /// <summary>Remembered by the player a razed city was captured from.</summary>
    public const string RazedCity = "relations:razed_city";
}

/// <summary>Two teams met.</summary>
public sealed record TeamsMet(int FirstTeam, int SecondTeam) : DomainEvent;
/// <summary>A war started. <paramref name="Offensive"/> is false for a team called into a war by an agreement.</summary>
public sealed record WarDeclared(int AggressorTeam, int DefenderTeam, bool Offensive) : DomainEvent;
/// <summary>A war ended in a peace treaty.</summary>
public sealed record PeaceSigned(int FirstTeam, int SecondTeam) : DomainEvent;

/// <summary>Relations between teams and what players remember of each other: the base game's diplomacy. Contact,
/// war and peace, border passage and the memory ledger live here; agreements and attitudes are the Diplomacy module's
/// (<see cref="IDiplomacyService"/>), which this service asks. Queries are RNG-free and do not mutate state. Team
/// ids are not player ids.</summary>
public interface IRelationsService
{
    bool HasMet(Simulation sim, int teamA, int teamB);
    /// <summary>Teams meet. Barbarians meet no one, and a team always knows itself.</summary>
    void EstablishContact(Simulation sim, int teamA, int teamB);
    /// <summary>Every team meets the teams whose units or borders it currently sees or touches.</summary>
    void DiscoverContacts(Simulation sim);
    /// <summary>The relation of two teams that have met or are at war, or null.</summary>
    TeamRelation? Relation(Simulation sim, int teamA, int teamB);
    /// <summary>Current pairwise diplomatic war/peace phase between two teams.</summary>
    RelationPhase Phase(Simulation sim, int teamA, int teamB) =>
        Relation(sim, teamA, teamB) is { } relation ? relation.Phase(sim.State.Turn) : RelationPhase.Unmet;

    /// <summary>Records an always-at-war state (such as barbarians or rebels joining) through the centralized relations
    /// store so <see cref="Team.Wars"/> and <see cref="TeamRelation"/> remain synchronized.</summary>
    void StartAlwaysWar(Simulation sim, int teamA, int teamB);

    string? ValidateWar(Simulation sim, int player, int target);
    /// <summary>The player's team declares war on the target's. Teams an agreement obliges (<see cref="IDiplomacyService.CallToArms"/>)
    /// join the defender; the defenders and the aggressor's friends remember it.</summary>
    void DeclareWar(Simulation sim, int player, int target);
    string? ValidatePeace(Simulation sim, int player, int target);
    void MakePeace(Simulation sim, int player, int target);

    /// <summary>Whether the team's units may enter the other team's territory in peace: its own, or by an agreement.</summary>
    bool MayEnter(Simulation sim, int team, int ownerTeam);
    /// <summary>Whether an agreement pledges the two teams to defend each other.</summary>
    bool Allied(Simulation sim, int teamA, int teamB);
    /// <summary>Whether the two teams may trade at all: they are at peace, no deal's embargo stands between them, and no
    /// mod's terms (<see cref="ITradeTerms"/>) forbid it. A team always trades with itself. Deals and trade routes both
    /// ask this.</summary>
    bool MayTrade(Simulation sim, int teamA, int teamB);
    /// <summary>Whether the two teams' cities may trade without an agreement opening their borders, because a mod's
    /// terms (<see cref="ITradeTerms.FreeTrade"/>) say so. Embargoes still apply: ask <see cref="MayTrade"/> first.</summary>
    bool FreeTrade(Simulation sim, int teamA, int teamB);
    /// <summary>How one player regards another: the tier of the Diplomacy module's attitude.</summary>
    Disposition DispositionToward(Simulation sim, int fromPlayer, int towardPlayer);

    /// <summary>The player remembers one more act of this kind by the other. Teammates and barbarians remember nothing of
    /// each other, and a kind with a <see cref="Ariel.Content.Schema.MemoryKindDef.Limit"/> stops counting there. The kind
    /// must be a registered <see cref="Ariel.Content.Schema.MemoryKindDef"/>.</summary>
    void Remember(Simulation sim, int fromPlayer, int towardPlayer, string kind);
    /// <summary>Remembered counts by memory kind id, in ordinal id order; empty when nothing is remembered.</summary>
    IReadOnlyDictionary<string, int> Memories(Simulation sim, int fromPlayer, int towardPlayer);

    /// <summary>Current war attrition suffered by <paramref name="team"/> in its war against <paramref name="enemyTeam"/>; zero at peace.</summary>
    int WarAttrition(Simulation sim, int team, int enemyTeam);
    /// <summary>Total war attrition suffered by <paramref name="team"/> across all active wars.</summary>
    int TotalWarAttrition(Simulation sim, int team);
}

/// <summary>Terms of trade between teams that mods set beyond war, borders and deals: sanctions a world council
/// imposed, or free trade it granted. Every registered instance is asked (through <see cref="IRelationsService.MayTrade"/>
/// and <see cref="IRelationsService.FreeTrade"/>); without one, teams at peace trade as their borders and deals allow.
/// Answers are RNG-free and never change state.</summary>
public interface ITradeTerms
{
    /// <summary>Whether these terms forbid the two (different) teams to trade: no deals, no trade routes.</summary>
    bool Embargoed(Simulation sim, int teamA, int teamB);
    /// <summary>Whether these terms let the two (different) teams' cities trade without open borders.</summary>
    bool FreeTrade(Simulation sim, int teamA, int teamB);
}

/// <summary>Declare war on another player's team. The one way a war starts.</summary>
public sealed class DeclareWarCommand : GameCommand
{
    public int Target { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().Relations.ValidateWar(sim, Player, Target);
    public override void Apply(Simulation sim) => sim.Rules().Relations.DeclareWar(sim, Player, Target);
}
