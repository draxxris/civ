using System.Globalization;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Rules.Foundation;

/// <summary>CvDate schedules in months, or plain calendar schedules in days,, derived without a mutable simulation clock.</summary>
internal sealed class GameCalendar : IGameCalendar
{
    private sealed record Step(long EndTurn, long EndMonth, int Months);

    public CalendarDate? GetDate(Simulation sim, int? elapsedTurns = null)
    {
        int elapsed = elapsedTurns ?? checked(sim.State.Turn - 1);
        ArgumentOutOfRangeException.ThrowIfNegative(elapsed);
        if (!sim.Content.TryGet<GameSpeedDef>(sim.Settings.GameSpeed, out var speed)) return null;
        int startYear = sim.Content.Get<RuleConstantsDef>().All.SingleOrDefault()?.Values.StartYear ?? 0;
        int percent = sim.Content.TryGet<EraDef>(sim.Settings.StartingEra, out var era) ? era.CalendarPercent ?? era.StartPercent : 0;
        if (percent is < 0 or > 100) throw new InvalidDataException("Calendar starting-era percentage must be between 0 and 100");
        if (InDays(speed)) return DayDate(speed, startYear, percent, elapsed);
        var steps = BuildSchedule(speed, startYear);
        if (steps.Length == 0) return null;
        long offset = (long)((Int128)steps[^1].EndTurn * percent / 100);
        return DateAt(steps, checked(offset + elapsed), startYear);
    }

    private static bool InDays(GameSpeedDef speed) => !speed.TurnIncrements.IsEmpty && speed.TurnIncrements[0].Days != 0;

    /// <summary>The date of a turn on a schedule in days, counted from 1 January of the start year. The last step
    /// carries on past the schedule, and the calendar stops at the end of year 9999.</summary>
    private static CalendarDate DayDate(GameSpeedDef speed, int startYear, int percent, int elapsed)
    {
        if (startYear is < 1 or > 9999) throw new InvalidDataException($"A schedule in days needs a start year from 1 to 9999: {speed.Id}");
        ValidateDays(speed);
        long turn = speed.TurnIncrements.Sum(s => (long)s.Turns) * percent / 100 + elapsed;
        long days = 0;
        var step = speed.TurnIncrements[0];
        foreach (var next in speed.TurnIncrements)
        {
            step = next;
            long within = Math.Min(turn, next.Turns);
            days += within * next.Days;
            turn -= within;
            if (turn == 0) break;
        }
        days += turn * step.Days;
        var start = new DateOnly(startYear, 1, 1);
        var date = DateOnly.FromDayNumber((int)Math.Min(DateOnly.MaxValue.DayNumber, start.DayNumber + days));
        var season = Season(date.Month);
        // Steps of days show the day; long ones read as their month, season or year, as monthly steps do.
        var precision = step.Days < 28 ? CalendarPrecision.Day : step.Days < 90 ? CalendarPrecision.Month
            : step.Days < 360 ? CalendarPrecision.Season : CalendarPrecision.Year;
        var format = CultureInfo.InvariantCulture.DateTimeFormat;
        string label = date.Year.ToString(CultureInfo.InvariantCulture) + " CE";
        string formatted = precision switch
        {
            CalendarPrecision.Day => date.Day.ToString(CultureInfo.InvariantCulture) + " " + format.GetMonthName(date.Month) + ", " + label,
            CalendarPrecision.Month => format.GetMonthName(date.Month) + ", " + label,
            CalendarPrecision.Season => season + ", " + label,
            _ => label,
        };
        return new(date.Year, date.Month, date.Day, season, precision, formatted);
    }

    private static void ValidateDays(GameSpeedDef speed)
    {
        if (speed.TurnIncrements.Any(s => s.Turns <= 0 || s.Days <= 0 || s.Months != 0))
            throw new InvalidDataException($"A schedule in days needs positive turns and days in every step and no months: {speed.Id}");
    }

    internal void ValidateShipped(GameSpeedDef speed)
    {
        if (InDays(speed))
        {
            ValidateDays(speed);
            return;
        }
        // Increments are positive, so the largest possible start year gives the strictest upper bound.
        // Validate without capturing raw constants; queries validate again against effective content.
        if (BuildSchedule(speed, int.MaxValue).Length == 0)
            throw new InvalidDataException($"Calendar schedule is empty: {speed.Id}");
    }

    private static Step[] BuildSchedule(GameSpeedDef speed, int startYear)
    {
        var steps = new List<Step>();
        long turn = 0, month = (long)startYear * 12 + 1; // CvDate starts in February, with zero-based month 1.
        int previousMonths = speed.TurnIncrements.IsEmpty ? 0 : speed.TurnIncrements[0].Months;
        try
        {
            foreach (var increment in speed.TurnIncrements)
            {
                if (increment.Turns <= 0 || increment.Months <= 0 || increment.Days != 0)
                    throw new InvalidDataException($"Calendar durations and month increments must be positive: {speed.Id}");
                // CvDate selects the previous increment at its inclusive date endpoint.
                month = checked(month + previousMonths + (increment.Turns - 1L) * increment.Months);
                turn = checked(turn + increment.Turns);
                steps.Add(new(turn, month, increment.Months));
                previousMonths = increment.Months;
            }
            // All supported elapsed-turn queries, including a 100-percent era start, must fit.
            _ = checked(turn + int.MaxValue);
            _ = checked(month + (long)int.MaxValue * previousMonths);
        }
        catch (OverflowException error)
        {
            throw new InvalidDataException($"Calendar schedule exceeds the supported integer range: {speed.Id}", error);
        }
        return steps.ToArray();
    }

    private static CalendarDate DateAt(Step[] steps, long turn, int startYear)
    {
        long previousTurn = 0, previousMonth = (long)startYear * 12 + 1;
        int previousMonths = steps[0].Months;
        foreach (var step in steps)
        {
            if (turn <= step.EndTurn)
            {
                long remaining = turn - previousTurn;
                long month = remaining == 0 ? previousMonth
                    : checked(previousMonth + previousMonths + (remaining - 1) * step.Months);
                return Describe(month, step.Months);
            }
            previousTurn = step.EndTurn;
            previousMonth = step.EndMonth;
            previousMonths = step.Months;
        }
        // CvDate's random-access tail uses an uninitialized local. Continue its last live increment instead.
        return Describe(checked(previousMonth + (turn - previousTurn) * previousMonths), previousMonths);
    }

    private static CalendarDate Describe(long totalMonths, int incrementMonths)
    {
        long year = Math.DivRem(totalMonths, 12, out long remainder);
        if (remainder < 0) { year--; remainder += 12; }
        int month = (int)remainder + 1;
        var season = Season(month);
        var precision = incrementMonths % 12 == 0 || incrementMonths >= 24 ? CalendarPrecision.Year
            : incrementMonths >= 3 ? CalendarPrecision.Season : CalendarPrecision.Month;
        string label = year < 0 ? (-year).ToString(CultureInfo.InvariantCulture) + " BCE"
            : year.ToString(CultureInfo.InvariantCulture) + " CE";
        string formatted = precision switch
        {
            CalendarPrecision.Season => season + ", " + label,
            CalendarPrecision.Month => CultureInfo.InvariantCulture.DateTimeFormat.GetMonthName(month) + ", " + label,
            _ => label,
        };
        return new(year, month, 1, season, precision, formatted);
    }

    private static CalendarSeason Season(int month) => month switch
    {
        <= 2 or 12 => CalendarSeason.Winter,
        <= 5 => CalendarSeason.Spring,
        <= 8 => CalendarSeason.Summer,
        _ => CalendarSeason.Autumn,
    };
}
