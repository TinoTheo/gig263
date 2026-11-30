"""Time tabs for the feed: Tonight, This weekend, Next 7 days, Festive, NYE.

Every window is computed in Africa/Harare local time and returned as a pair of
aware datetimes (start, end). An event is "in" a window when it overlaps it,
so an event already under way at 23:00 still shows under Tonight.
"""

from datetime import date, datetime, time, timedelta

from django.utils import timezone

TONIGHT, WEEKEND, WEEK, FESTIVE, NYE = "tonight", "weekend", "week", "festive", "nye"

WINDOWS = {
    TONIGHT: "Tonight",
    WEEKEND: "This weekend",
    WEEK: "Next 7 days",
    FESTIVE: "Festive season",
    NYE: "New Year's Eve",
}
# The italic second line of the feed headline: "What's on / this weekend."
HEADLINES = {
    TONIGHT: "tonight.",
    WEEKEND: "this weekend.",
    WEEK: "this week.",
    FESTIVE: "this festive.",
    NYE: "on NYE.",
}
DEFAULT = WEEK

# Nights out run past midnight: a "day" ends at 06:00 the next morning.
NIGHT_ENDS = time(6, 0)


def _at(day, t):
    return timezone.make_aware(datetime.combine(day, t))


def window(when: str, now: datetime | None = None) -> tuple[datetime, datetime]:
    if when not in WINDOWS:
        raise ValueError(f"Unknown time window: {when!r}")
    now = timezone.localtime(now or timezone.now())
    today = now.date()
    # Before 06:00 we are still in "last night".
    night_of = today - timedelta(days=1) if now.time() < NIGHT_ENDS else today

    if when == TONIGHT:
        return now, _at(night_of + timedelta(days=1), NIGHT_ENDS)

    if when == WEEKEND:
        # Friday 17:00 to Monday 06:00. Mon–Thu: the coming weekend.
        friday = night_of + timedelta(days=4 - night_of.weekday())
        start = max(now, _at(friday, time(17, 0)))
        return start, _at(friday + timedelta(days=3), NIGHT_ENDS)

    if when == WEEK:
        return now, _at(night_of + timedelta(days=7), NIGHT_ENDS)

    if when == FESTIVE:
        # 1 Dec – 31 Jan (until 06:00 on 1 Feb). In Feb–Nov, the coming season.
        season_year = night_of.year - 1 if night_of.month == 1 else night_of.year
        start = _at(date(season_year, 12, 1), time(0, 0))
        end = _at(date(season_year + 1, 2, 1), NIGHT_ENDS)
        return max(now, start), end

    # NYE: 31 Dec from noon until 06:00 on 1 Jan.
    start = _at(date(night_of.year, 12, 31), time(12, 0))
    end = _at(date(night_of.year + 1, 1, 1), NIGHT_ENDS)
    return max(now, start), end
