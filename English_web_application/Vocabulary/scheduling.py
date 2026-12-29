import math
from datetime import timedelta

MIN_INTERVAL_DAYS = 1
MAX_INTERVAL_DAYS = 365


def _calculate_days(base: float, exponent: float) -> tuple[int, bool]:
    """
    Compute clamped integer days for `base ** exponent`.
    Returns (days, was_clamped). Matches JS Math.round() for positive numbers.
    """
    if (
        not isinstance(base, (int, float))
        or not isinstance(exponent, (int, float))
        or not math.isfinite(base)
        or not math.isfinite(exponent)
        or base <= 0
    ):
        return MAX_INTERVAL_DAYS, True

    try:
        raw_days = base ** exponent
    except OverflowError:
        return MAX_INTERVAL_DAYS, True

    if isinstance(raw_days, complex) or not math.isfinite(raw_days):
        return MAX_INTERVAL_DAYS, True

    if raw_days >= MAX_INTERVAL_DAYS:
        return MAX_INTERVAL_DAYS, True
    if raw_days <= MIN_INTERVAL_DAYS:
        return MIN_INTERVAL_DAYS, raw_days < MIN_INTERVAL_DAYS

    return int(math.floor(raw_days + 0.5)), False


def compute_next_review(uv, known: bool, settings_obj, today):
    """
    Calculate (new_count, next_due_date) for a UserVoc instance.
    - known=True:  new_count = count + 1, exponent = count + prize
    - known=False: new_count = max(0, count - 1), exponent = max(0, count - penalty)
    """
    current_count = max(0, int(uv.count))

    if known:
        new_count = current_count + 1
        exponent = current_count + float(settings_obj.prize)
    else:
        new_count = max(0, current_count - 1)
        exponent = max(0.0, current_count - float(settings_obj.penalty))

    days_to_add, _ = _calculate_days(float(settings_obj.base), exponent)
    return new_count, today + timedelta(days=days_to_add)


def build_interval_preview(settings_obj, max_count: int = 8) -> list[dict]:
    """Build server-side preview rows for count = 0..max_count-1."""
    base = float(settings_obj.base)
    prize = float(settings_obj.prize)
    penalty = float(settings_obj.penalty)

    rows = []
    for count in range(max_count):
        know_days, know_clamped = _calculate_days(base, count + prize)
        dont_days, dont_clamped = _calculate_days(base, max(0.0, count - penalty))
        rows.append({
            "count": count,
            "know_days": know_days,
            "know_clamped": know_clamped,
            "dont_days": dont_days,
            "dont_clamped": dont_clamped,
        })
    return rows