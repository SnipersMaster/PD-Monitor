from rest_framework.throttling import ScopedRateThrottle

from audit.log import client_ip


class ScopedThrottle(ScopedRateThrottle):
    """Counts signed-in people by account and everyone else by address."""

    def get_ident(self, request):
        return client_ip(request) or "unknown"
