using Godot;

namespace Ariel.Client;

internal sealed partial class GameUi
{
    private readonly PanelContainer _governmentDialog = Ui.Panel(margin: 12);
    private readonly Dictionary<string, string> _proposedCivics = new();
    private bool _governmentOpen;
    private int _governmentRevision;
    private int _shownGovernmentRevision = -1;

    public void ToggleGovernment()
    {
        _governmentOpen = !_governmentOpen;
        if (_governmentOpen && _modalKind != Modal.None) CloseModal();
        _researchOpen = false;
        _proposedCivics.Clear();
        _governmentRevision++;
    }

    /// <summary>Puts a civic in its option of the proposed cabinet, as its button does.</summary>
    internal void ProposeCivic(string id)
    {
        _proposedCivics[_session.CivicOptionOf(id)] = id;
        _governmentRevision++;
    }

    /// <summary>Hides the dialog without clearing it while it is closed; the caller decides when to rebuild it.</summary>
    private void BuildGovernmentDialog()
    {
        _governmentDialog.Visible = _governmentOpen;
        if (!_governmentOpen) return;
        Ui.Clear(_governmentDialog);
        var proposed = _proposedCivics.Values.ToArray();
        var government = _session.Government(proposed);
        var box = Ui.VBox(8);
        var head = Ui.HBox();
        head.AddChild(Ui.Heading("Civics"));
        head.AddChild(Ui.Button("Close", ToggleGovernment));
        box.AddChild(head);
        box.AddChild(Ui.Text($"Anarchy: {government.AnarchyTurns} turns remaining   ·   Revolution cooldown: {government.CooldownTurns} turns", 14));
        var list = Ui.VBox(6);
        foreach (var group in government.Groups) AddCivicOption(list, group);
        var columns = Ui.HBox();
        var options = Ui.Scroll(list, 410);
        options.CustomMinimumSize = new Vector2(CivicOptionsWidth, 410);
        columns.AddChild(options);
        var outlook = Ui.Scroll(CivicOutlookTable(_session.Outlook(proposed)), 410);
        outlook.CustomMinimumSize = new Vector2(CivicOutlookWidth, 410);
        columns.AddChild(outlook);
        box.AddChild(columns);
        var preview = _session.PreviewCivics(proposed);
        box.AddChild(Ui.Text($"Proposed revolution: {preview.AnarchyTurns} anarchy turns, {preview.CooldownTurns} cooldown turns", 14, Ui.Accent));
        if (preview.Blocked != null) box.AddChild(Ui.Text(preview.Blocked, 13, Ui.Dim));
        box.AddChild(Ui.Button("Adopt selected civics", () =>
        {
            if (_session.AdoptCivics(proposed)) ToggleGovernment();
        }, preview.Blocked, preview.Blocked == null));
        var size = new Vector2(CivicOptionsWidth + CivicOutlookWidth + 40, 600);
        _governmentDialog.CustomMinimumSize = new Vector2(size.X, 0);
        _governmentDialog.AddChild(box);
        _governmentDialog.Position = (GetViewport().GetVisibleRect().Size - size) / 2;
    }

    private const int CivicOptionsWidth = 670, CivicOutlookWidth = 370;

    /// <summary>Now, after and the difference for everything the proposed civics would move.</summary>
    private static VBoxContainer CivicOutlookTable(CivicOutlook? outlook)
    {
        var box = Ui.VBox(4);
        box.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        box.AddChild(Ui.Heading("Effect of change"));
        if (outlook is null)
        {
            box.AddChild(Wrapped("Choose a civic to see what changing to it would do.", Ui.Dim));
            return box;
        }
        if (outlook.Anarchy is { } anarchy) box.AddChild(Wrapped(anarchy, Ui.Accent));
        Rows("Each turn", outlook.Budget);
        Rows("Cities", outlook.Cities);
        Lines("Rules that start", outlook.Gained);
        Lines("Rules that end", outlook.Lost);
        return box;

        void Rows(string title, IReadOnlyList<CivicEffectRow> rows)
        {
            if (rows.Count == 0) return;
            var grid = new GridContainer { Columns = 4 };
            grid.AddThemeConstantOverride("h_separation", 10);
            Cell(grid, title, Ui.Accent, 180);
            Cell(grid, "Now", Ui.Dim, 44);
            Cell(grid, "After", Ui.Dim, 44);
            Cell(grid, "Change", Ui.Dim, 52);
            foreach (var row in rows)
            {
                Cell(grid, row.Label, null, 180);
                Cell(grid, row.Before, Ui.Dim, 44);
                Cell(grid, row.After, null, 44);
                Cell(grid, row.Change, row.Tone > 0 ? Ui.Good : row.Tone < 0 ? Ui.Bad : null, 52);
            }
            box.AddChild(grid);
        }

        void Cell(GridContainer grid, string text, Color? color, int width)
        {
            var label = Ui.Text(text, 13, color);
            label.CustomMinimumSize = new Vector2(width, 0);
            grid.AddChild(label);
        }

        void Lines(string title, IReadOnlyList<string> lines)
        {
            if (lines.Count == 0) return;
            box.AddChild(Ui.Text(title, 13, Ui.Accent));
            foreach (var line in lines) box.AddChild(Wrapped(line, Ui.Dim));
        }

        static Label Wrapped(string text, Color color)
        {
            var label = Ui.Text(text, 13, color);
            label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            label.CustomMinimumSize = new Vector2(CivicOutlookWidth - 24, 0);
            return label;
        }
    }

    private void AddCivicOption(VBoxContainer box, CivicGroup group)
    {
        box.AddChild(Ui.Heading(group.Name));
        var grid = new GridContainer { Columns = 3 };
        foreach (var civic in group.Choices)
        {
            var button = Ui.Button(civic.Name + (civic.Active ? " (active)" : ""), () => ProposeCivic(civic.Id),
                CivicTooltip(civic), civic.Blockers.Count == 0, 13);
            button.ClipText = true;
            button.CustomMinimumSize = new Vector2(200, 0);
            button.ToggleMode = true;
            button.ButtonPressed = group.Selected == civic.Id;
            button.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            grid.AddChild(button);
        }
        box.AddChild(grid);
    }

    private static string CivicTooltip(CivicChoice civic)
    {
        if (civic.Blockers.Count > 0) return string.Join("\n", civic.Blockers);
        var help = StripMarkup(civic.Help);
        return string.Join("\n", civic.Effects.Prepend(help).Where(t => t.Length > 0));
    }
}
