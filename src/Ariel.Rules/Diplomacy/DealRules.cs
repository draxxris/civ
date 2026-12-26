using Ariel.Game;
using Ariel.Presentation;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Diplomacy;

internal sealed partial class DiplomacyService
{
    private sealed class DealSnapshot(DiplomaticDeal[] active, DiplomaticDeal[] proposed, DiplomaticDeal[] recent)
    {
        public readonly DiplomaticDeal[] Active = active;
        public readonly DiplomaticDeal[] Proposed = proposed;
        public readonly DiplomaticDeal[] Recent = recent;
    }

    private const int RecentWindowTurns = 20;
    /// <summary>Turns after a finished deal's last activity before it is pruned from state. Exceeds the AI's
    /// repeat-proposal window (20 turns) so pruning never alters any rule or AI decision.</summary>
    internal const int FinishedDealRetentionTurns = 25;
    private static readonly ReadEpochMemo<int, DealSnapshot> Snapshots = new();

    private static DealSnapshot Snapshot(Simulation sim) =>
        Snapshots.GetOrAdd(sim, 0, 0, static (s, _, _) => BuildSnapshot(s));

    private static DealSnapshot BuildSnapshot(Simulation sim)
    {
        var deals = Read(sim).Deals;
        if (deals.Count == 0) return new DealSnapshot([], [], []);
        List<DiplomaticDeal>? active = null;
        List<DiplomaticDeal>? proposed = null;
        List<DiplomaticDeal>? recent = null;
        int turn = sim.State.Turn;
        bool sorted = true;
        int prevId = int.MinValue;
        for (int i = 0; i < deals.Count; i++)
        {
            var d = deals[i];
            if (d.Id < prevId) sorted = false;
            prevId = d.Id;
            if (d.Status == DiplomaticDealStatus.Active)
            {
                (active ??= []).Add(d);
            }
            else if (d.Status == DiplomaticDealStatus.Proposed)
            {
                (proposed ??= []).Add(d);
                (recent ??= []).Add(d);
            }
            else if (turn - d.ProposedTurn <= RecentWindowTurns)
            {
                (recent ??= []).Add(d);
            }
        }
        if (!sorted)
        {
            active?.Sort(static (a, b) => a.Id.CompareTo(b.Id));
            proposed?.Sort(static (a, b) => a.Id.CompareTo(b.Id));
            recent?.Sort(static (a, b) => a.Id.CompareTo(b.Id));
        }
        return new DealSnapshot(
            active is null ? [] : active.ToArray(),
            proposed is null ? [] : proposed.ToArray(),
            recent is null ? [] : recent.ToArray());
    }

    private static DiplomaticDeal[] ActiveDealList(Simulation sim) => Snapshot(sim).Active;

    private static DiplomaticDeal CloneDeal(DiplomaticDeal d) => new()
    {
        Id = d.Id, Proposer = d.Proposer, Recipient = d.Recipient, StartedTurn = d.StartedTurn,
        LastSettledTurn = d.LastSettledTurn, Status = d.Status, Items = new List<DiplomaticTradeItem>(d.Items),
        ProposedTurn = d.ProposedTurn, Intent = d.Intent, CounterTo = d.CounterTo,
    };

    private static bool Ongoing(DiplomaticTradeItem item) => item.Kind is TradeItemKind.Resource or TradeItemKind.GoldPerTurn or TradeItemKind.Embargo;
    private static bool Live(Simulation sim, DiplomaticDeal deal) => deal.Status == DiplomaticDealStatus.Active &&
        !sim.TeamOf(deal.Proposer).Wars.Contains(sim.TeamOf(deal.Recipient).Id);
    private static DiplomaticDeal? Deal(Simulation sim, int id)
    {
        var deals = Read(sim).Deals;
        // Deals are appended with strictly increasing Ids; binary search first, fall back to linear scan if unsorted.
        int lo = 0, hi = deals.Count - 1;
        while (lo <= hi)
        {
            int mid = lo + ((hi - lo) >> 1);
            int midId = deals[mid].Id;
            if (midId == id) return deals[mid];
            if (midId < id) lo = mid + 1;
            else hi = mid - 1;
        }
        for (int i = 0; i < deals.Count; i++)
            if (deals[i].Id == id) return deals[i];
        return null;
    }
    public IReadOnlyList<DiplomaticDeal> Deals(Simulation sim) => Read(sim).Deals.OrderBy(d => d.Id).Select(CloneDeal).ToArray();
    public IReadOnlyList<DiplomaticDeal> ActiveDeals(Simulation sim)
    {
        var active = Snapshot(sim).Active;
        if (active.Length == 0) return [];
        var result = new DiplomaticDeal[active.Length];
        for (int i = 0; i < active.Length; i++) result[i] = CloneDeal(active[i]);
        return result;
    }
    public IReadOnlyList<DiplomaticDeal> ProposedDeals(Simulation sim, int? recipient = null)
    {
        var proposed = Snapshot(sim).Proposed;
        if (proposed.Length == 0) return [];
        if (recipient is null)
        {
            var all = new DiplomaticDeal[proposed.Length];
            for (int i = 0; i < proposed.Length; i++) all[i] = CloneDeal(proposed[i]);
            return all;
        }
        int target = recipient.Value;
        List<DiplomaticDeal>? list = null;
        for (int i = 0; i < proposed.Length; i++)
            if (proposed[i].Recipient == target) (list ??= []).Add(CloneDeal(proposed[i]));
        return list is null ? [] : list.ToArray();
    }
    public IReadOnlyList<DiplomaticDeal> RecentDeals(Simulation sim, int proposer, int maxAgeTurns)
    {
        if (maxAgeTurns <= RecentWindowTurns)
        {
            var recent = Snapshot(sim).Recent;
            if (recent.Length == 0) return [];
            int turn = sim.State.Turn;
            List<DiplomaticDeal>? list = null;
            for (int i = 0; i < recent.Length; i++)
            {
                var d = recent[i];
                if (d.Proposer == proposer && (d.Status == DiplomaticDealStatus.Proposed || turn - d.ProposedTurn <= maxAgeTurns))
                    (list ??= []).Add(CloneDeal(d));
            }
            return list is null ? [] : list.ToArray();
        }
        return Deals(sim).Where(d => d.Proposer == proposer
            && (d.Status == DiplomaticDealStatus.Proposed || sim.State.Turn - d.ProposedTurn <= maxAgeTurns)).ToArray();
    }
    public string? ValidateProposal(Simulation sim, int player, int target, IReadOnlyList<DiplomaticTradeItem> items,
        DealIntent intent = DealIntent.Trade, int? counterTo = null)
    {
        var error = Participants(sim, player, target);
        if (error is not null) return error;
        int a = sim.TeamOf(player).Id, b = sim.TeamOf(target).Id;
        if (!HasMet(sim, a, b)) return "teams have not met";
        if (items.Count is 0 or > 64) return "deal requires between one and 64 items";
        if (!Enum.IsDefined(intent)) return "unknown deal intent";
        if (intent != DealIntent.Trade && items.Any(i => i.FromPlayer != target || i.Mutual))
            return "a demand or a request for help asks only for what the other side gives";
        if (counterTo is { } answered && !Answers(Deal(sim, answered), player, target))
            return "a counter-offer answers a proposal the other side made to you";
        var peace = items.Count(i => i.Kind == TradeItemKind.PeaceTreaty);
        if (peace > 1) return "duplicate peace treaty";
        if (AtWar(sim, a, b))
        {
            if (peace == 0) return "teams are at war";
            if (Relations(sim).ValidatePeace(sim, player, target) is { } peaceError) return peaceError;
            if (items.Any(i => i.Kind is TradeItemKind.OpenBorders or TradeItemKind.DefensivePact)) return "agreements are signed after peace";
        }
        else
        {
            if (peace > 0) return "teams are not at war";
            if (!Relations(sim).MayTrade(sim, a, b)) return "an embargo forbids trade between these teams";
        }
        var unlockError = ValidateTradeUnlocks(sim, a, b, items);
        if (unlockError is not null) return unlockError;
        return ValidateItems(sim, player, target, items) ?? ValidateAssets(sim, items);
    }
    private static bool Answers(DiplomaticDeal? original, int player, int target) =>
        original is { Status: DiplomaticDealStatus.Proposed } && original.Proposer == target && original.Recipient == player;
    private static string? ValidateTradeUnlocks(Simulation sim, int teamA, int teamB, IReadOnlyList<DiplomaticTradeItem> items)
    {
        bool technology = items.Any(i => i.Kind == TradeItemKind.Technology);
        if (technology && sim.IsOptionEnabled("foundation:gameoption_no_tech_trading")) return "technology trading is disabled";
        if (items.Any(i => i.Kind is TradeItemKind.Gold or TradeItemKind.GoldPerTurn) &&
            TradeTech(sim, teamA, teamB, t => t.GoldTrading, $"{Currency.Singular} trading") is { } goldError) return goldError;
        return technology ? TradeTech(sim, teamA, teamB, t => t.TechTrading, "technology trading") : null;
    }
    private static string? ValidateItems(Simulation sim, int player, int target, IReadOnlyList<DiplomaticTradeItem> items)
    {
        int openBorders = 0, defensivePact = 0;
        for (int i = 0; i < items.Count; i++)
        {
            var item = items[i];
            if (item.FromPlayer != player && item.FromPlayer != target) return "item giver is not a participant";
            if (!Enum.IsDefined(item.Kind) || item.Amount <= 0 || item.Amount > int.MaxValue) return "invalid trade item amount or kind";
            if (item.Kind != TradeItemKind.Embargo && item.Against != -1) return "only an embargo names a third party";
            if (item.Kind == TradeItemKind.OpenBorders && ++openBorders > 1) return "duplicate agreement";
            if (item.Kind == TradeItemKind.DefensivePact && ++defensivePact > 1) return "duplicate agreement";
            var itemError = ValidateItem(sim, item, item.FromPlayer == player ? target : player);
            if (itemError is not null) return itemError;
        }
        return null;
    }
    private static string? ValidateItem(Simulation sim, DiplomaticTradeItem item, int recipient)
    {
        if (item.Mutual)
        {
            if (item.Amount != 1 || item.ContentId.Length != 0) return "a treaty carries no content or amount";
            return item.Kind switch
            {
                TradeItemKind.OpenBorders => AgreementError(sim, item.FromPlayer, recipient, DiplomaticAgreement.OpenBorders),
                TradeItemKind.DefensivePact => AgreementError(sim, item.FromPlayer, recipient, DiplomaticAgreement.DefensivePact),
                _ => null,
            };
        }
        if (item.Kind == TradeItemKind.Embargo) return ValidateEmbargo(sim, item, recipient);
        if (item.Kind == TradeItemKind.Resource)
            return sim.Content.TryGet<S.BonusDef>(item.ContentId, out _) ? null : "unknown resource";
        if (item.Kind != TradeItemKind.Technology) return item.ContentId.Length == 0 ? null : $"{Currency.Singular} items cannot specify content";
        if (item.Amount != 1 || !sim.Content.TryGet<S.TechDef>(item.ContentId, out var tech) || tech.Disable || tech.Repeat) return "technology is not tradable";
        if (!sim.KnowsTech(item.FromPlayer, item.ContentId)) return "giver does not know technology";
        return sim.KnowsTech(recipient, item.ContentId) ? "recipient already knows technology" : null;
    }
    /// <summary>An embargo names a living civilization outside both participants' teams that the giver's team has met
    /// and does not already embargo. Giving or taking it takes the same technology as trading gold.</summary>
    private static string? ValidateEmbargo(Simulation sim, DiplomaticTradeItem item, int recipient)
    {
        if (item.Amount != 1 || item.ContentId.Length != 0) return "an embargo carries no content or amount";
        int against = item.Against;
        if (!sim.State.Players.Any(p => p.Id == against) || !PlayerRules.Negotiates(sim, against)) return "unknown embargo target";
        int giver = sim.TeamOf(item.FromPlayer).Id, target = sim.TeamOf(against).Id;
        if (target == giver || target == sim.TeamOf(recipient).Id) return "an embargo targets a third team";
        if (!sim.State.Cities.Any(c => sim.TeamOf(c.Owner).Id == target)) return "embargo target has no cities";
        if (!HasMet(sim, giver, target)) return "giver has not met the embargo target";
        if (EmbargoBy(sim, giver, target)) return "embargo already in force";
        return TradeTech(sim, giver, sim.TeamOf(recipient).Id, t => t.GoldTrading, "embargoes");
    }
    /// <summary>A live deal has the first team embargo the second.</summary>
    private static bool EmbargoBy(Simulation sim, int team, int target)
    {
        foreach (var d in ActiveDealList(sim))
        {
            if (!Live(sim, d)) continue;
            foreach (var i in d.Items)
                if (i.Kind == TradeItemKind.Embargo && sim.TeamOf(i.FromPlayer).Id == team && sim.TeamOf(i.Against).Id == target)
                    return true;
        }
        return false;
    }
    public bool HasEmbargo(Simulation sim, int teamA, int teamB) => EmbargoBy(sim, teamA, teamB) || EmbargoBy(sim, teamB, teamA);
    /// <summary>The player's connected city groups, members in city id order, the capital's group last so exports drain
    /// the other groups first. Membership does not depend on the resource, so one layout answers several resources, and
    /// each member's connected copies are gathered once, when first asked.</summary>
    private sealed class CityGroups
    {
        private readonly Simulation _sim;
        private readonly int _player;
        private readonly IResourceNetwork? _network;
        private readonly System.Collections.Concurrent.ConcurrentDictionary<int, IReadOnlyDictionary<string, int>> _counts = new();
        private readonly List<List<City>> _groups = [];

        /// <param name="sim">The simulation.</param>
        /// <param name="player">The player whose connected city groups are gathered.</param>
        /// <param name="known">A member's connected copies the caller has already gathered, if any.</param>
        public CityGroups(Simulation sim, int player, (int City, IReadOnlyDictionary<string, int> Counts)? known = null)
        {
            (_sim, _player, _network) = (sim, player, sim.Rules().Resources);
            var connections = sim.Rules().CityConnections;
            if (_network is null || connections is null) return;
            if (known is { } seed) _counts[seed.City] = seed.Counts;
            foreach (var group in connections.PlayerGroups(sim, player)) _groups.Add(group.Select(sim.State.CityById).ToList());
            var capital = Root(sim, player);
            _groups = _groups.OrderBy(g => capital is not null && g.Contains(capital) ? 1 : 0).ToList();
        }

        public IReadOnlyList<List<City>> Groups => _groups;

        /// <summary>A group's copies. Members may sit on different tiles, so the largest count stands in for the group.</summary>
        public long Copies(List<City> group, string resource)
        {
            long copies = 0;
            foreach (var city in group) copies = Math.Max(copies, Count(city, resource));
            return copies;
        }

        private int Count(City city, string resource)
        {
            if (!_counts.TryGetValue(city.Id, out var counts))
                _counts[city.Id] = counts = _network!.ConnectedCounts(_sim, _player, city.Id);
            return counts.GetValueOrDefault(resource);
        }
    }
    /// <summary>The player's layout, kept for the rest of a read epoch or span: every city's resource query with exports
    /// asks it, and building it floods once per group. Outside one it is built afresh. Threads that join one read span,
    /// as the parallel city reads of one player do, share a layout, so its lazily gathered member counts are kept in a
    /// concurrent map.</summary>
    private static CityGroups Layout(Simulation sim, int player, (int City, IReadOnlyDictionary<string, int> Counts)? known = null) =>
        Layouts.GetOrAdd(sim, player, known, static (sim, player, known) => new CityGroups(sim, player, known));
    private static readonly ReadEpochMemo<int, CityGroups> Layouts = new();
    private static long PhysicalCopies(Simulation sim, int player, string resource)
    {
        var layout = Layout(sim, player);
        return layout.Groups.Sum(g => layout.Copies(g, resource));
    }
    /// <summary>The capital, or the oldest city when the player has no capital building.</summary>
    private static City? Root(Simulation sim, int player)
    {
        var cities = sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id).ToArray();
        return cities.FirstOrDefault(c => c.Buildings.Any(b => sim.Content.Get<S.BuildingDef>(b).Capital)) ?? cities.FirstOrDefault();
    }
    private static bool ConnectedToRoot(Simulation sim, int player, City city)
    {
        var root = Root(sim, player);
        return root is not null && (root.Id == city.Id || sim.Rules().CityConnections?.Connected(sim, root.Id, city.Id) == true);
    }
    private static long Exports(Simulation sim, int player, string resource, int excludedDeal = 0)
    {
        long total = 0;
        foreach (var d in ActiveDealList(sim))
        {
            if (d.Id == excludedDeal || !Live(sim, d)) continue;
            foreach (var i in d.Items)
                if (i.FromPlayer == player && i.Kind == TradeItemKind.Resource && i.ContentId == resource)
                    total += i.Amount;
        }
        return total;
    }
    private static string? ValidateAssets(Simulation sim, IReadOnlyList<DiplomaticTradeItem> items, int excludedDeal = 0)
    {
        foreach (var group in items.Where(i => i.Kind is TradeItemKind.Gold or TradeItemKind.GoldPerTurn).GroupBy(i => i.FromPlayer))
            if (sim.State.PlayerById(group.Key).Treasury < group.Sum(i => i.Amount)) return $"insufficient {Currency.Plural}";
        foreach (var group in items.Where(i => i.Kind == TradeItemKind.Resource).GroupBy(i => (i.FromPlayer, i.ContentId)))
            if (PhysicalCopies(sim, group.Key.FromPlayer, group.Key.ContentId) - Exports(sim, group.Key.FromPlayer, group.Key.ContentId, excludedDeal) < group.Sum(i => i.Amount)) return "insufficient unreserved resource copies";
        if (items.Where(i => i.Kind == TradeItemKind.Technology).GroupBy(i => (sim.TeamOf(i.FromPlayer).Id, i.ContentId)).Any(g => g.Count() > 1)) return "duplicate technology item";
        return null;
    }
    /// <summary>A counter-offer replaces the proposal it answers, which is withdrawn without being remembered as refused.</summary>
    public int ProposeDeal(Simulation sim, int player, int target, IReadOnlyList<DiplomaticTradeItem> items,
        DealIntent intent = DealIntent.Trade, int? counterTo = null)
    {
        var state = Edit(sim);
        int id = state.NextDealId++;
        int nextItemId = 1;
        var canonicalItems = items.Select(i => i with { Id = nextItemId++ }).ToList();
        if (counterTo is { } answered) Deal(sim, answered)!.Status = DiplomaticDealStatus.Cancelled;
        state.Deals.Add(new()
        {
            Id = id, Proposer = player, Recipient = target, Items = canonicalItems, Status = DiplomaticDealStatus.Proposed,
            ProposedTurn = sim.State.Turn, Intent = intent, CounterTo = counterTo,
        });
        return id;
    }
    public string? ValidateExecution(Simulation sim, int player, int deal)
    {
        var d = Deal(sim, deal);
        if (d is null || d.Status != DiplomaticDealStatus.Proposed) return "unknown or non-proposed deal";
        if (player != d.Recipient) return "only the recipient can accept a deal";
        return ValidateProposal(sim, d.Proposer, d.Recipient, d.Items);
    }
    public void ExecuteDeal(Simulation sim, int deal)
    {
        var d = Deal(sim, deal)!;
        // Peace first: the rest of the deal is between teams at peace.
        if (d.Items.Any(i => i.Kind == TradeItemKind.PeaceTreaty)) Relations(sim).MakePeace(sim, d.Proposer, d.Recipient);
        d.StartedTurn = sim.State.Turn;
        d.Status = d.Items.Any(Ongoing) ? DiplomaticDealStatus.Active : DiplomaticDealStatus.Completed;
        TransferGold(sim, d, TradeItemKind.Gold);
        foreach (var item in d.Items.Where(i => i.Kind is TradeItemKind.OpenBorders or TradeItemKind.DefensivePact))
            Sign(sim, d.Proposer, d.Recipient,
                item.Kind == TradeItemKind.OpenBorders ? DiplomaticAgreement.OpenBorders : DiplomaticAgreement.DefensivePact);
        foreach (var item in d.Items.Where(i => i.Kind == TradeItemKind.Embargo)) LayEmbargo(sim, d, item);
        foreach (var item in d.Items.Where(i => i.Kind == TradeItemKind.Technology))
        {
            var recipient = sim.TeamOf(item.FromPlayer == d.Proposer ? d.Recipient : d.Proposer);
            if (recipient.Techs.Add(item.ContentId)) sim.Events.Publish(new TechDiscovered(recipient.Id, item.ContentId));
        }
        RememberDeal(sim, d);
    }
    private static void TransferGold(Simulation sim, DiplomaticDeal deal, TradeItemKind kind)
    {
        foreach (var item in deal.Items.Where(i => i.Kind == kind))
        {
            var giver = sim.State.PlayerById(item.FromPlayer);
            var receiver = sim.State.PlayerById(item.FromPlayer == deal.Proposer ? deal.Recipient : deal.Proposer);
            giver.Treasury -= item.Amount; receiver.Treasury += item.Amount;
        }
    }
    public string? ValidateCancellation(Simulation sim, int player, int deal)
    {
        var d = Deal(sim, deal);
        if (d is null || d.Status is DiplomaticDealStatus.Completed or DiplomaticDealStatus.Cancelled) return "unknown or finished deal";
        if (player != d.Proposer && player != d.Recipient) return "not a deal participant";
        return d.Status == DiplomaticDealStatus.Active && sim.State.Turn - d.StartedTurn < BindingTurns ? "deal is binding for ten turns" : null;
    }
    /// <summary>Withdrawing a proposal is not remembered. Declining one is when it was a demand, a request for help or a
    /// request to stop trading with someone; stopping an active trade always is.</summary>
    public void CancelDeal(Simulation sim, int player, int deal)
    {
        var d = Deal(sim, deal)!;
        if (d.Status == DiplomaticDealStatus.Active)
        {
            // Ending an active deal changes live resource/gold flows and writes a relation memory.
            sim.WidenWriteWindow();
            RememberStoppedTrading(sim, d, player);
        }
        else if (player == d.Recipient && WouldRememberRefusal(d))
        {
            sim.WidenWriteWindow();
            RememberRefusal(sim, d);
        }
        d.Status = DiplomaticDealStatus.Cancelled;
    }

    private static bool WouldRememberRefusal(DiplomaticDeal deal) =>
        deal.Intent is DealIntent.Demand or DealIntent.Request
        || deal.Items.Any(i => i.Kind == TradeItemKind.Embargo && i.FromPlayer == deal.Recipient);
    /// <summary>The giver's team stops trading with the target's: every deal between them, running or proposed, ends,
    /// and the target remembers both who stopped and who asked for it.</summary>
    private static void LayEmbargo(Simulation sim, DiplomaticDeal deal, DiplomaticTradeItem item)
    {
        int giver = sim.TeamOf(item.FromPlayer).Id, target = sim.TeamOf(item.Against).Id;
        int asker = item.FromPlayer == deal.Proposer ? deal.Recipient : deal.Proposer;
        foreach (var other in Read(sim).Deals.Where(o => o.Id != deal.Id && o.Status is DiplomaticDealStatus.Active or DiplomaticDealStatus.Proposed))
            if (Pair(sim.TeamOf(other.Proposer).Id, sim.TeamOf(other.Recipient).Id) == Pair(giver, target))
                other.Status = DiplomaticDealStatus.Cancelled;
        RememberEmbargo(sim, item.FromPlayer, asker, target);
    }
    public string? ValidateCancelTradeItem(Simulation sim, int player, int dealId, int itemId)
    {
        var d = Deal(sim, dealId);
        if (d is null || d.Status is DiplomaticDealStatus.Completed or DiplomaticDealStatus.Cancelled) return "unknown or finished deal";
        if (player != d.Proposer && player != d.Recipient) return "not a deal participant";
        if (d.Status != DiplomaticDealStatus.Active) return "deal is not active";
        if (sim.State.Turn - d.StartedTurn < BindingTurns) return "deal is binding for ten turns";
        var item = d.FindItem(itemId);
        if (item is null) return "unknown trade item";
        if (!Ongoing(item)) return "only ongoing items can be cancelled individually";
        return null;
    }
    public void CancelTradeItem(Simulation sim, int player, int dealId, int itemId)
    {
        if (ValidateCancelTradeItem(sim, player, dealId, itemId) is { } error)
            throw new InvalidOperationException(error);
        var d = Deal(sim, dealId)!;
        d.RemoveItem(itemId);
        RememberStoppedTrading(sim, d, player);
        if (!d.Items.Any(Ongoing))
            d.Status = DiplomaticDealStatus.Completed;
        sim.Events.Publish(new TradeItemCancelled(dealId, itemId, player));
    }
    /// <summary>Resources in the player's active deals, whether or not a war suspends them: their counts need the full
    /// answer of <see cref="AvailableResourceCount"/>.</summary>
    public IReadOnlyCollection<string> ExchangedResources(Simulation sim, int player)
    {
        HashSet<string>? result = null;
        foreach (var d in ActiveDealList(sim))
        {
            if (d.Proposer != player && d.Recipient != player) continue;
            foreach (var i in d.Items)
                if (i.Kind == TradeItemKind.Resource) (result ??= new(StringComparer.Ordinal)).Add(i.ContentId);
        }
        return result ?? (IReadOnlyCollection<string>)Array.Empty<string>();
    }
    /// <summary>Gold per turn the player's live deals promise; <see cref="SettleDeals"/> pays it after every player's
    /// Gold phase.</summary>
    public (long Income, long Expenses) GoldPerTurn(Simulation sim, int player)
    {
        long income = 0, expenses = 0;
        foreach (var deal in ActiveDealList(sim))
        {
            if (deal.Proposer != player && deal.Recipient != player) continue;
            if (sim.TeamOf(deal.Proposer).Wars.Contains(sim.TeamOf(deal.Recipient).Id)) continue;
            foreach (var item in deal.Items)
            {
                if (item.Kind != TradeItemKind.GoldPerTurn) continue;
                if (item.FromPlayer == player) expenses += item.Amount;
                else income += item.Amount;
            }
        }
        return (income, expenses);
    }
    public long ResourceBalance(Simulation sim, int player, string resource)
    {
        long balance = 0;
        foreach (var d in ActiveDealList(sim))
        {
            if ((d.Proposer != player && d.Recipient != player) || !Live(sim, d)) continue;
            foreach (var i in d.Items)
                if (i.Kind == TradeItemKind.Resource && i.ContentId == resource)
                    balance += i.FromPlayer == player ? -i.Amount : i.Amount;
        }
        return balance;
    }
    /// <summary>The city's own network copies, capped by what exports leave in its group, plus imports when the city is linked to the capital.</summary>
    public long AvailableResourceCount(Simulation sim, int player, int city, string resource) =>
        AvailableResourceCounts(sim, player, city, [resource]).GetValueOrDefault(resource);
    public IReadOnlyDictionary<string, long> AvailableResourceCounts(Simulation sim, int player, int city, IReadOnlyCollection<string> resources)
    {
        var result = new SortedDictionary<string, long>(StringComparer.Ordinal);
        var target = sim.State.FindCity(city);
        if (target is null || target.Owner != player)
        {
            foreach (var resource in resources) result[resource] = 0;
            return result;
        }
        // One connectivity query covers every resource; only the export/import arithmetic is per resource.
        var connected = sim.Rules().Resources?.ConnectedCounts(sim, player, city)
            ?? new Dictionary<string, int>();
        bool rooted = false;
        CityGroups? groups = null;
        var flows = ResourceFlows(sim, player);
        foreach (var resource in resources.Distinct(StringComparer.Ordinal))
        {
            long own = connected.GetValueOrDefault(resource);
            long exports = flows.Exports.GetValueOrDefault(resource);
            long physical = exports == 0 ? own
                : Math.Min(own, Remaining(target, resource, exports, groups ??= Layout(sim, player, (city, connected))));
            long imports = flows.Imports.GetValueOrDefault(resource);
            if (imports == 0) { result[resource] = physical; continue; }
            if (!rooted) rooted = ConnectedToRoot(sim, player, target);
            result[resource] = rooted ? physical + imports : physical;
        }
        return result;
    }
    private static readonly Dictionary<string, long> NoFlow = new(StringComparer.Ordinal);
    /// <summary>The player's resource exports (from every live deal) and imports (arriving from the other side of each
    /// live deal the player takes part in) by resource, in one pass over the deals.</summary>
    private static (IReadOnlyDictionary<string, long> Exports, IReadOnlyDictionary<string, long> Imports) ResourceFlows(Simulation sim, int player)
    {
        Dictionary<string, long>? exports = null, imports = null;
        foreach (var deal in ActiveDealList(sim))
        {
            if (!Live(sim, deal)) continue;
            bool party = deal.Proposer == player || deal.Recipient == player;
            foreach (var item in deal.Items)
            {
                if (item.Kind != TradeItemKind.Resource) continue;
                if (item.FromPlayer == player) Add(ref exports, item);
                else if (party) Add(ref imports, item);
            }
        }
        return (exports ?? NoFlow, imports ?? NoFlow);

        static void Add(ref Dictionary<string, long>? flows, DiplomaticTradeItem item)
        {
            flows ??= new(StringComparer.Ordinal);
            flows[item.ContentId] = flows.GetValueOrDefault(item.ContentId) + item.Amount;
        }
    }
    /// <summary>Exports leave the empire pool in group order. Returns the copies that stay in the target's group.</summary>
    private static long Remaining(City target, string resource, long exports, CityGroups layout)
    {
        long pending = exports;
        foreach (var group in layout.Groups)
        {
            long copies = layout.Copies(group, resource);
            long taken = Math.Min(copies, pending);
            pending -= taken;
            if (group.Contains(target)) return copies - taken;
        }
        return 0;
    }
    private static bool CanSettle(Simulation sim, DiplomaticDeal deal)
    {
        bool hasResource = false;
        long proposerNet = 0, recipientNet = 0;
        for (int i = 0; i < deal.Items.Count; i++)
        {
            var item = deal.Items[i];
            if (item.Kind == TradeItemKind.Resource) hasResource = true;
            else if (item.Kind == TradeItemKind.GoldPerTurn)
            {
                if (item.FromPlayer == deal.Proposer) { proposerNet -= item.Amount; recipientNet += item.Amount; }
                else { recipientNet -= item.Amount; proposerNet += item.Amount; }
            }
        }
        if (hasResource)
        {
            var resources = deal.Items.Where(i => i.Kind == TradeItemKind.Resource).ToArray();
            if (ValidateAssets(sim, resources, deal.Id) is not null) return false;
        }
        // Both sides transfer together. Incoming gold can fund the other side of this deal.
        if (proposerNet < 0 && sim.State.PlayerById(deal.Proposer).Treasury + proposerNet < 0) return false;
        if (recipientNet < 0 && sim.State.PlayerById(deal.Recipient).Treasury + recipientNet < 0) return false;
        return true;
    }
    private static bool IsExpiredFinished(DiplomaticDeal d, int turn) =>
        d.Status is DiplomaticDealStatus.Completed or DiplomaticDealStatus.Cancelled
        && turn - Math.Max(d.ProposedTurn, Math.Max(d.StartedTurn, d.LastSettledTurn)) > FinishedDealRetentionTurns;

    internal void SettleDeals(Simulation sim)
    {
        var active = ActiveDealList(sim);
        for (int i = 0; i < active.Length; i++)
        {
            var d = active[i];
            if (d.LastSettledTurn == sim.State.Turn) continue;
            // Terms laid since the deal was signed (an embargo, a council's sanctions) end it like a war does.
            if (!Live(sim, d) || !CanSettle(sim, d)
                || !Relations(sim).MayTrade(sim, sim.TeamOf(d.Proposer).Id, sim.TeamOf(d.Recipient).Id))
            {
                d.Status = DiplomaticDealStatus.Cancelled;
                continue;
            }
            TransferGold(sim, d, TradeItemKind.GoldPerTurn);
            d.LastSettledTurn = sim.State.Turn;
        }
        var deals = Read(sim).Deals;
        int turn = sim.State.Turn;
        for (int i = 0; i < deals.Count; i++)
        {
            if (IsExpiredFinished(deals[i], turn))
            {
                Edit(sim).Deals.RemoveAll(d => IsExpiredFinished(d, turn));
                break;
            }
        }
    }
}
