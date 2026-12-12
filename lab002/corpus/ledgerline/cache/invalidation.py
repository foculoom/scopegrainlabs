"""Drop cached entries when the underlying rows change."""
import logging

log = logging.getLogger("ledgerline.cache")
DEPENDENCIES = {
    "account": ["account:{id}", "account_members:{id}", "plan_for_account:{id}"],
    "plan": ["plan:{id}", "price_table"],
}


def keys_for(entity, entity_id):
    return [template.format(id=entity_id) for template in DEPENDENCIES.get(entity, [])]


def on_row_changed(cache, entity, entity_id):
    removed = 0
    for key in keys_for(entity, entity_id):
        cache.delete(key)
        removed += 1
    log.debug("invalidated %d keys for %s %s", removed, entity, entity_id)
    return removed


def subscribe(bus, cache):
    """Wire invalidation to the outbox relay so every host drops stale entries."""
    def handle(topic, body):
        entity = topic.split(".", 1)[0]
        on_row_changed(cache, entity, body["id"])
    bus.subscribe("account.updated", handle)
    bus.subscribe("plan.updated", handle)
