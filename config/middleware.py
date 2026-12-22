import time

from prometheus_client import Counter, Histogram

REQUEST_TIME = Histogram(
    "pd_request_seconds", "Time to answer a request", ["method", "route"], buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10)
)
REQUESTS = Counter("pd_requests_total", "Requests answered", ["method", "route", "status"])

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


class MetricsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        response = self.get_response(request)
        # The route pattern, not the address, so no record number ends up in a metric.
        match = request.resolver_match
        route = match.route if match else "unknown"
        method = request.method if request.method in ("GET", "POST", "PUT", "PATCH", "DELETE") else "other"
        REQUEST_TIME.labels(method, route).observe(time.perf_counter() - started)
        REQUESTS.labels(method, route, response.status_code).inc()
        return response


class PrivacyHeadersMiddleware:
    """Pages and answers may hold health records: nothing stores them, and pages load only our own files."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Cache-Control", "private, no-store")
        response.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        return response
