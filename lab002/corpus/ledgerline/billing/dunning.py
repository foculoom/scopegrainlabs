"""Collections schedule after a declined renewal charge."""
import os
from datetime import timedelta

SGL_DUNNING_BACKOFF_HOURS = [int(h) for h in os.environ.get("SGL_DUNNING_BACKOFF_HOURS", "24,72,168").split(",")]
FINAL_NOTICE_TEMPLATE = "payment_final_notice"


def next_attempt(first_failure_at, attempts_made):
    """Return when to charge again, or None once the schedule is exhausted."""
    if attempts_made >= len(SGL_DUNNING_BACKOFF_HOURS):
        return None
    return first_failure_at + timedelta(hours=SGL_DUNNING_BACKOFF_HOURS[attempts_made])


def on_charge_declined(subscription, mailer, now):
    subscription.failed_attempts += 1
    when = next_attempt(subscription.first_failure_at or now, subscription.failed_attempts - 1)
    if subscription.first_failure_at is None:
        subscription.first_failure_at = now
    if when is None:
        subscription.status = "past_due_cancelled"
        mailer.send(subscription.owner_email, FINAL_NOTICE_TEMPLATE)
    else:
        subscription.next_charge_at = when
        mailer.send(subscription.owner_email, "payment_failed_update_card")
    return when
