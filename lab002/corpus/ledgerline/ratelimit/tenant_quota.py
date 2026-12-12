"""Per account fair share of worker capacity across all API keys of that account."""
import os

SGL_ACCOUNT_SHARE = float(os.environ.get("SGL_ACCOUNT_SHARE", "0.2"))


class QuotaExhaustedError(Exception):
    def __init__(self, account_id, in_flight):
        super().__init__(f"account {account_id} already has {in_flight} requests in flight")
        self.account_id = account_id


class FairShare:
    """No single account may hold more than SGL_ACCOUNT_SHARE of the pool while others wait."""

    def __init__(self, pool_size):
        self.pool_size = pool_size
        self.in_flight = {}

    def cap_for(self, waiting_accounts):
        if waiting_accounts <= 1:
            return self.pool_size
        return max(1, int(self.pool_size * SGL_ACCOUNT_SHARE))

    def enter(self, account_id, waiting_accounts):
        current = self.in_flight.get(account_id, 0)
        if current >= self.cap_for(waiting_accounts):
            raise QuotaExhaustedError(account_id, current)
        self.in_flight[account_id] = current + 1

    def leave(self, account_id):
        self.in_flight[account_id] -= 1
        if self.in_flight[account_id] == 0:
            del self.in_flight[account_id]
