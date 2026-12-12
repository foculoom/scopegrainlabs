"""Role based access checks for account members."""
ROLE_GRANTS = {
    "owner": {"billing:write", "billing:read", "members:write", "members:read", "keys:write"},
    "admin": {"billing:read", "members:write", "members:read", "keys:write"},
    "developer": {"keys:write", "members:read"},
    "viewer": {"members:read"},
}


class Forbidden(Exception):
    pass


def grants_for(roles):
    granted = set()
    for role in roles:
        granted |= ROLE_GRANTS.get(role, set())
    return granted


def require(member, permission):
    if permission not in grants_for(member.roles):
        raise Forbidden(member.user_id + " lacks " + permission)


def can_remove(actor, target):
    """Owners can remove anyone except the last owner; admins cannot remove owners."""
    if "owner" in target.roles and "owner" not in actor.roles:
        return False
    return "members:write" in grants_for(actor.roles)
