FREE_VOCAB_LIMIT = 500
FREE_HISTORY_DAYS = 7


def get_user_limits(user) -> dict:
    """
    Return the effective entitlements for `user`.
    Reads `Account.User.plan` and `User.is_premium` as the single source of truth.
    """
    plan = getattr(user, "plan", None)
    is_premium = bool(getattr(user, "is_premium", False))

    if is_premium and plan is not None:
        return {
            "is_premium": True,
            "plan_name": plan.display_name,
            "vocab_limit": plan.vocab_limit,                      # None = unlimited
            "can_access_lessons": plan.can_access_lessons,
            "activity_history_days": plan.activity_history_days,  # None = all days
        }

    # If user is on an active free plan row, respect its configured values;
    # if plan is None or a paid plan has expired, fall back to safe Free defaults.
    if plan is not None and not plan.is_paid:
        return {
            "is_premium": False,
            "plan_name": plan.display_name,
            "vocab_limit": plan.vocab_limit if plan.vocab_limit is not None else FREE_VOCAB_LIMIT,
            "can_access_lessons": plan.can_access_lessons,
            "activity_history_days": (
                plan.activity_history_days
                if plan.activity_history_days is not None
                else FREE_HISTORY_DAYS
            ),
        }

    return {
        "is_premium": False,
        "plan_name": "Free",
        "vocab_limit": FREE_VOCAB_LIMIT,
        "can_access_lessons": False,
        "activity_history_days": FREE_HISTORY_DAYS,
    }