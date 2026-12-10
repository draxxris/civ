using System.Text;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

internal sealed partial class CityUi
{
    // The right panel skeleton, created once by InitRightPanel. RefreshRight writes values in place and rebuilds a
    // section only when the text it renders changed, so reordering the queue keeps every other plate's pattern.
    private readonly VBoxContainer _queueBox = Ui.VBox(3);
    private readonly Label _queueEmpty = Ui.Text("Nothing queued. Pick something below.", 13, Ui.Bad);
    private readonly List<QueueRowView> _queueLines = new();
    private readonly QueueDropMarker _dropMarker = new();
    private readonly PopupMenu _queueMenu = new();
    private int _queueMenuOrder;
    private readonly VBoxContainer _hurryBox = Ui.VBox(6);
    private readonly VBoxContainer _conscriptBox = Ui.VBox(6);
    private readonly HFlowContainer _choiceTabs = new();
    private readonly ButtonGroup _tabGroup = new();
    private readonly List<Button> _choiceTabButtons = new();
    private readonly LineEdit _filterBox = new()
    {
        PlaceholderText = "Filter by name", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, ClearButtonEnabled = true,
    };
    private readonly Label _noMatches = Ui.Text("", 13, Ui.Dim);
    private readonly CheckBox _showBlockedCheck = new();
    private readonly VBoxContainer _choicesBox = Ui.VBox(6);
    private readonly Label _citizensHeading = Ui.Heading("");
    private readonly VBoxContainer _citizensBox = Ui.VBox(6);
    private readonly Label _buildingsText = Ui.Text("", 13, Ui.Dim);
    private int _queueCity = -1;
    private IReadOnlyList<ProductionTab> _shownTabs = [];
    private string? _shownHurryKey, _shownConscriptKey, _shownChoicesKey, _shownCitizensKey;

    // The queue menu's items, by id. Each moves or removes the order the menu was opened on.
    private const int MenuBuildNext = 0, MenuUp = 1, MenuDown = 2, MenuToEnd = 3, MenuRemove = 4;

    /// <summary>Builds the right panel's one scroll container and its fixed widgets once.</summary>
    private void InitRightPanel()
    {
        var box = Ui.VBox(6);
        box.AddChild(Ui.Heading("Production queue"));
        _queueBox.AddChild(_queueEmpty);
        box.AddChild(_queueBox);
        _hurryBox.Visible = false;
        box.AddChild(_hurryBox);
        _conscriptBox.Visible = false;
        box.AddChild(_conscriptBox);
        box.AddChild(Ui.Heading("Add to queue"));
        _filterBox.Text = _filter;
        _filterBox.TextChanged += text => { _filter = text; LocalStateChanged(); };
        box.AddChild(_filterBox);
        _choiceTabs.AddThemeConstantOverride("h_separation", 4);
        _choiceTabs.AddThemeConstantOverride("v_separation", 4);
        _showBlockedCheck.Text = "Show unavailable";
        _showBlockedCheck.ButtonPressed = _showBlocked;
        _showBlockedCheck.FocusMode = FocusModeEnum.None;
        _showBlockedCheck.Toggled += on => { _showBlocked = on; LocalStateChanged(); };
        _choiceTabs.AddChild(_showBlockedCheck);
        box.AddChild(_choiceTabs);
        _noMatches.Visible = false;
        box.AddChild(_noMatches);
        _choicesBox.Visible = false;
        box.AddChild(_choicesBox);
        box.AddChild(_citizensHeading);
        box.AddChild(_citizensBox);
        _panelDetails.Visible = false;
        box.AddChild(_panelDetails);
        box.AddChild(Ui.Heading("Buildings"));
        box.AddChild(_buildingsText);
        _right.AddChild(Ui.Scroll(box));
        InitQueueMenu();
    }

    /// <summary>The one menu every queue row opens. It offers each move a drag makes, so reordering never needs one.</summary>
    private void InitQueueMenu()
    {
        _queueMenu.Theme = Ui.Theme;
        _queueMenu.AddItem("Build next", MenuBuildNext);
        _queueMenu.AddItem("Move up", MenuUp);
        _queueMenu.AddItem("Move down", MenuDown);
        _queueMenu.AddItem("Move to end", MenuToEnd);
        _queueMenu.AddSeparator();
        _queueMenu.AddItem("Remove", MenuRemove);
        _queueMenu.IdPressed += id => QueueMenuChosen((int)id);
        AddChild(_queueMenu);
    }

    private void OpenQueueMenu(QueueRowView row, Vector2 at)
    {
        _queueMenuOrder = row.OrderId;
        int last = _queueLines.Count - 1;
        _queueMenu.SetItemDisabled(_queueMenu.GetItemIndex(MenuBuildNext), row.Index == 0);
        _queueMenu.SetItemDisabled(_queueMenu.GetItemIndex(MenuUp), row.Index == 0);
        _queueMenu.SetItemDisabled(_queueMenu.GetItemIndex(MenuDown), row.Index >= last);
        _queueMenu.SetItemDisabled(_queueMenu.GetItemIndex(MenuToEnd), row.Index >= last);
        _queueMenu.Position = (Vector2I)at;
        _queueMenu.ResetSize();
        _queueMenu.Popup();
    }

    private void QueueMenuChosen(int id)
    {
        int order = _queueMenuOrder;
        WithCity(_queueCity, city =>
        {
            int index = city.IndexOfOrder(order);
            if (index < 0) return;
            switch (id)
            {
                case MenuBuildNext: _session.MoveOrderTo(city, order, 0); break;
                case MenuUp: _session.MoveOrderTo(city, order, index - 1); break;
                case MenuDown: _session.MoveOrderTo(city, order, index + 1); break;
                case MenuToEnd: _session.MoveOrderTo(city, order, city.ProductionQueue.Count - 1); break;
                case MenuRemove: _session.RemoveOrderFromQueue(city, order); break;
            }
        });
    }

    /// <summary>
    /// Updates the right panel in place. Each section compares the text it renders against the key it last drew and
    /// only rebuilds when that moved; the queue keeps one row per position and rewrites it instead. The keys are
    /// worked out here, on the world-revision path only, never on the 60 Hz frame path.
    /// </summary>
    private void RefreshRight(City city, CityScreen c)
    {
        RefreshQueue(c);
        RefreshHurry(c);
        RefreshConscript(c);
        RefreshChoices(city, c);
        RefreshCitizens(c);
        _panelDetails.Visible = c.Panels.Details.Count > 0;
        _detailsRenderer.Show(_panelDetails, c.Panels.Details);
        Ui.Set(_buildingsText, c.Buildings.Count == 0 ? "None" : string.Join(", ", c.Buildings));
    }

    private void RefreshQueue(CityScreen c)
    {
        // Row identity is the city and the row count: a reorder rewrites the rows in place and never replaces them.
        if (_queueCity != c.Id)
        {
            foreach (var line in _queueLines) { _queueBox.RemoveChild(line); line.QueueFree(); }
            _queueLines.Clear();
            _queueCity = c.Id;
        }
        while (_queueLines.Count > c.Queue.Count)
        {
            var last = _queueLines[^1];
            _queueBox.RemoveChild(last);
            last.QueueFree();
            _queueLines.RemoveAt(_queueLines.Count - 1);
        }
        while (_queueLines.Count < c.Queue.Count) _queueBox.AddChild(NewQueueLine(c.Id));
        _queueEmpty.Visible = c.Queue.Count == 0;
        for (int i = 0; i < c.Queue.Count; i++) _queueLines[i].Show(c.Id, c.Queue[i], _icons.TextureOf(c.Queue[i].Id), c.IsPuppet);
    }

    private QueueRowView NewQueueLine(int cityId)
    {
        var line = new QueueRowView(_dropMarker)
        {
            MoveTo = (order, target) => WithCity(cityId, city => _session.MoveOrderTo(city, order, target)),
            Remove = order => WithCity(cityId, city => _session.RemoveOrderFromQueue(city, order)),
            OpenMenu = OpenQueueMenu,
        };
        _queueLines.Add(line);
        return line;
    }

    private void RefreshHurry(CityScreen c)
    {
        var key = new StringBuilder().Append(c.Id).Append('|').Append(c.IsPuppet);
        foreach (var option in c.Hurry)
            key.Append('\n').Append(option.Id).Append('|').Append(option.Name).Append('|').Append(option.Gold)
                .Append('|').Append(option.Population).Append('|').Append(option.Blocked);
        string identity = key.ToString();
        _hurryBox.Visible = c.Hurry.Count > 0;
        if (identity == _shownHurryKey) return;
        _shownHurryKey = identity;
        Ui.Clear(_hurryBox);
        foreach (var option in c.Hurry)
        {
            var id = option.Id;
            string cost = option.Gold > 0 ? $"{option.Gold} gold" : $"{option.Population} population";
            _hurryBox.AddChild(Ui.Button($"Hurry: {cost}", () => WithCity(c.Id, city => _session.Hurry(city, id)), option.Blocked ?? option.Name, option.Blocked == null && !c.IsPuppet, 13));
        }
    }

    private void RefreshConscript(CityScreen c)
    {
        var option = c.Conscript;
        string details = option == null ? "" : $"Minimum population: {option.MinPopulation}. Experience: {option.Experience}. "
            + $"Draft anger: {option.AngerTurns} turns. Player limit: {option.MaxPlayerDrafts} per turn.";
        string identity = option == null ? $"{c.Id}" : $"{c.Id}|{option.UnitId}|{option.Name}|{option.PopulationCost}|{option.Blocked}|{details}|{c.IsPuppet}";
        _conscriptBox.Visible = option != null;
        if (identity == _shownConscriptKey) return;
        _shownConscriptKey = identity;
        Ui.Clear(_conscriptBox);
        if (option == null) return;
        _conscriptBox.AddChild(Ui.Button($"Draft {option.Name}: {option.PopulationCost} population", () => WithCity(c.Id, city => _session.Conscript(city)),
            option.Blocked ?? details, option.Blocked == null && !c.IsPuppet, 13));
    }

    private void RefreshChoices(City city, CityScreen screen)
    {
        var tabs = _session.ProductionTabs;
        // The tabs are a record list, so the list itself is the identity: no string encoding of kind and category is
        // needed, and a new tab in the content is one comparison away from being drawn.
        if (!_shownTabs.SequenceEqual(tabs))
        {
            _shownTabs = tabs.ToArray();
            foreach (var button in _choiceTabButtons) { _choiceTabs.RemoveChild(button); button.QueueFree(); }
            _choiceTabButtons.Clear();
            for (int index = 0; index < tabs.Count; index++)
            {
                var open = tabs[index];
                var button = Ui.Button(open.Label, () => SelectTab(open), size: 13);
                button.ToggleMode = true;
                button.ButtonGroup = _tabGroup;
                _choiceTabs.AddChild(button);
                _choiceTabs.MoveChild(button, index);
                _choiceTabButtons.Add(button);
            }
        }
        // The group keeps one tab pressed, so a click on the open tab leaves it open and never clears the list.
        for (int index = 0; index < _choiceTabButtons.Count && index < tabs.Count; index++)
            if (_choiceTabButtons[index].ButtonPressed != (tabs[index] == _tab))
                _choiceTabButtons[index].ButtonPressed = tabs[index] == _tab;
        if (tabs.Count == 0) { _choicesBox.Visible = false; _noMatches.Visible = false; return; }
        var tab = tabs.FirstOrDefault(t => t == _tab) ?? tabs[0];
        // Trimming once keeps a stray space from hiding every row.
        string filter = _filter.Trim();
        var list = _session.ProductionRows(city, tab, filter, _showBlocked);
        var shown = list.Rows;
        var key = new StringBuilder().Append(screen.Id).Append('\u001f').Append(tab.Kind).Append('\u001f').Append(tab.Category)
            .Append('\u001f').Append(tab.Label).Append('\u001f').Append(filter).Append('\u001e').Append(screen.IsPuppet);
        foreach (var choice in shown)
            key.Append('\n').Append(choice.Id).Append('|').Append(choice.Name).Append('|').Append(choice.Cost).Append('|')
                .Append(choice.Turns).Append('|').Append(choice.Available).Append('|').Append(choice.IsContinuous).Append('|').Append(choice.Tooltip);
        string identity = key.ToString();
        if (identity != _shownChoicesKey)
        {
            _shownChoicesKey = identity;
            Ui.Clear(_choicesBox);
            foreach (var choice in shown) _choicesBox.AddChild(ChoiceButton(screen.Id, choice, !screen.IsPuppet));
        }
        _choicesBox.Visible = shown.Count > 0;
        // A filter that matches only blocked rows still needs an answer, or the section reads as if nothing exists.
        bool hint = shown.Count == 0 && filter.Length > 0;
        _noMatches.Visible = hint;
        if (hint) Ui.Set(_noMatches, list.Matches > 0
            ? $"Nothing available matches \u201c{filter}\u201d."
            : $"Nothing matches \u201c{filter}\u201d.");
    }

    /// <summary>Opens a tab. A click on the open tab is not a state change, so nothing rebuilds.</summary>
    private void SelectTab(ProductionTab tab)
    {
        if (_tab == tab) return;
        _tab = tab;
        LocalStateChanged();
    }

    /// <summary>One choice as a single button: icon, name over its effect summary, turns over cost at the right.</summary>
    private Control ChoiceButton(int cityId, ProductionChoice choice, bool cityCanQueue)
    {
        var row = Ui.HBox(6);
        row.AddChild(Ui.Icon(_icons.TextureOf(choice.Id), 28));
        string detail = choice.IsContinuous ? "converts production" : $"{choice.Cost}" + (choice.Turns is int t ? $" / {t}t" : "");
        var button = Ui.Button($"{choice.Name}   {detail}", () => WithCity(cityId, city => _session.Enqueue(city, choice.Kind, choice.Id, append: true)), choice.Tooltip, choice.Available && cityCanQueue, 13);
        button.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        button.Alignment = HorizontalAlignment.Left;
        button.ClipText = true;
        button.CustomMinimumSize = new Vector2(220, 0);
        row.AddChild(button);
        return row;
    }

    private void RefreshCitizens(CityScreen c)
    {
        Ui.Set(_citizensHeading, $"Citizens ({c.Citizens})");
        var key = new StringBuilder().Append(c.Id).Append('|').Append(c.IsPuppet).Append('|').Append(c.Manual).Append('|')
            .Append(c.AvoidGrowth).Append('|').Append(c.IdleCitizens);
        foreach (var tile in c.WorkedTiles)
            key.Append('\n').Append(tile.Name).Append('|').Append(tile.Food).Append('|').Append(tile.Production).Append('|').Append(tile.Commerce);
        foreach (var s in c.Specialists)
            key.Append('\n').Append(s.Id).Append('|').Append(s.Name).Append('|').Append(s.Count).Append('|').Append(s.Slots).Append('|').Append(s.Effects);
        string identity = key.ToString();
        if (identity == _shownCitizensKey) return;
        _shownCitizensKey = identity;
        Ui.Clear(_citizensBox);
        _citizensBox.AddChild(Ui.Text($"{c.WorkedTiles.Count} working tiles (click map tiles to move citizens), {c.IdleCitizens} idle.", 13, Ui.Dim));
        var controls = Ui.HBox(4);
        controls.AddChild(Ui.Button(c.Manual ? "Governor: off" : "Governor: on", () => WithCity(c.Id, city => _session.AutoAssign(city)), "Let the governor assign citizens", !c.IsPuppet && c.Manual, 13));
        controls.AddChild(Ui.Button(c.AvoidGrowth ? "Avoid growth: on" : "Avoid growth: off", () => WithCity(c.Id, city => _session.ToggleAvoidGrowth(city)), enabled: !c.IsPuppet, size: 13));
        _citizensBox.AddChild(controls);
        foreach (var tile in c.WorkedTiles)
            _citizensBox.AddChild(Ui.Text($"{tile.Name}: {tile.Food}F {tile.Production}P {tile.Commerce}C", 13, Ui.Dim));
        foreach (var s in c.Specialists) _citizensBox.AddChild(SpecialistLine(c.Id, s, !c.IsPuppet));
    }

    private Control SpecialistLine(int cityId, SpecialistRow s, bool canAssign)
    {
        var row = Ui.HBox(4);
        var id = s.Id;
        row.AddChild(Ui.Text($"{s.Name}: {s.Count}/{s.Slots}" + (s.Effects.Length > 0 ? $"  ({s.Effects})" : ""), 13));
        row.AddChild(Ui.Button("−", () => WithCity(cityId, city => _session.ChangeSpecialist(city, id, -1)), enabled: canAssign && s.Count > 0 && id != _session.CitizenSpecialist, size: 12));
        row.AddChild(Ui.Button("+", () => WithCity(cityId, city => _session.ChangeSpecialist(city, id, 1)), enabled: canAssign && s.Count < s.Slots, size: 12));
        return row;
    }
}
