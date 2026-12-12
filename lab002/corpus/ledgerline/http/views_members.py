"""Account member management views."""
from ..auth import csrf, permissions
from ..cache import invalidation
from ..config import feature_flags
from ..jobs import queue
from ..storage import outbox
from ..util.ids import new_id


def invite_member(ctx, request):
    permissions.require(request.member, "members:write")
    problem = csrf.check_request(request.method, request.headers, request.form, request.session, ctx.origins)
    if problem:
        return 403, {"error": problem}
    invite_id = new_id("account")
    outbox.record_event(ctx.db, "member.invited", {"id": invite_id, "email": request.form["email"]})
    queue.enqueue(ctx.db, "send_invite_email", {"invite_id": invite_id})
    return 201, {"invite": invite_id}


def remove_member(ctx, request, target):
    permissions.require(request.member, "members:write")
    if not permissions.can_remove(request.member, target):
        return 403, {"error": "cannot_remove"}
    ctx.db.execute("DELETE FROM members WHERE user_id = ?", (target.user_id,))
    invalidation.on_row_changed(ctx.cache, "account", request.account_id)
    return 204, None


def member_page_options(ctx, request):
    return {"bulk_invite": feature_flags.is_enabled(ctx.flags, "bulk_invite", request.account_id)}
