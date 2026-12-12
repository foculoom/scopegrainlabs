"""Transactional email templates rendered with string.Template."""
from string import Template

TEMPLATES = {
    "payment_failed_update_card": (
        "Your Ledgerline payment did not go through",
        Template("Hi $name,\n\nWe could not charge the card ending in $last4. Update it here: $url\n"),
    ),
    "payment_final_notice": (
        "Your Ledgerline subscription has been cancelled",
        Template("Hi $name,\n\nAfter several attempts we cancelled plan $plan. Reactivate: $url\n"),
    ),
    "invite_member": (
        "You have been invited to $account",
        Template("$inviter invited you to join $account on Ledgerline: $url\n"),
    ),
}


def render(name, **values):
    subject, body = TEMPLATES[name]
    return Template(subject).safe_substitute(values), body.substitute(values)
