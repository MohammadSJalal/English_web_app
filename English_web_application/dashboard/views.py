from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from Vocabulary.models import UserVoc
from .models import Activity, UserProfile

LEARNED_COUNT = 8
DAY_LETTERS = ("M", "T", "W", "T", "F", "S", "S")


@login_required
def dashboard(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    today = timezone.localdate()

    # Derived live from UserVoc (matches Vocabulary.LeitnerView.LEARNED_COUNT = 8)
    learned_words = UserVoc.objects.filter(
        user_id=request.user,
        count__gte=LEARNED_COUNT,
    ).count()

    # Last 7 days of activity (oldest -> today)
    start_date = today - timedelta(days=6)
    recent_rows = Activity.objects.filter(
        user=request.user,
        date__range=(start_date, today),
    )
    xp_by_date = {row.date: row.xp_earned for row in recent_rows}

    week_dates = [start_date + timedelta(days=offset) for offset in range(7)]
    max_xp = max((xp_by_date.get(d, 0) for d in week_dates), default=0)

    weekly_activity = [
        {
            "day": DAY_LETTERS[d.weekday()],
            "date": d,
            "xp": xp_by_date.get(d, 0),
            "height": round((xp_by_date.get(d, 0) / max_xp) * 100) if max_xp > 0 else 0,
            "is_today": d == today,
        }
        for d in week_dates
    ]

    daily_xp = xp_by_date.get(today, 0)
    daily_goal = profile.daily_goal
    daily_goal_percent = (
        min(100, round((daily_xp / daily_goal) * 100)) if daily_goal > 0 else 0
    )

    display_name = (request.user.full_name or "").strip() or request.user.email.split("@")[0]
    avatar_initial = display_name[0].upper() if display_name else "U"

    context = {
        "full_name": display_name,
        "email": request.user.email,
        "avatar_initial": avatar_initial,
        "is_premium": profile.is_premium,
        "streak": profile.streak,
        "level": profile.level,
        "learned_words": learned_words,
        "hours_spent": profile.hours_spent,
        "xp": profile.xp,
        "daily_xp": daily_xp,
        "daily_goal": daily_goal,
        "daily_goal_percent": daily_goal_percent,
        "weekly_activity": weekly_activity,
    }
    return render(request, "Dashboard/dashboard.html", context)