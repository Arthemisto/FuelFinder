"""Bounded per-process request budgets and query-free access logging."""
from collections import OrderedDict, deque
import logging
from math import ceil
from time import monotonic

from starlette.responses import JSONResponse


class QueryFreeAccessLog(logging.Filter):
    def filter(self, record):
        # Uvicorn access records: client, method, request target, HTTP version, status.
        if isinstance(record.args, tuple) and len(record.args) == 5:
            args = list(record.args)
            args[2] = str(args[2]).split('?', 1)[0]
            record.args = tuple(args)
        return True


def configure_safe_logging():
    logger = logging.getLogger('uvicorn.access')
    if not any(isinstance(f, QueryFreeAccessLog) for f in logger.filters):
        logger.addFilter(QueryFreeAccessLog())
    # These libraries can log provider URLs, headers and API keys at INFO/DEBUG.
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)


class RequestBudget:
    def __init__(self, clock=monotonic, max_keys=4096):
        self.clock = clock
        self.max_keys = max_keys
        self.windows = OrderedDict()

    def check(self, limits):
        now = self.clock()
        queues = []
        for key, limit in limits:
            queue = self.windows.setdefault(key, deque())
            self.windows.move_to_end(key)
            while len(self.windows) > self.max_keys:
                # Keep the provider-wide quota even under many distinct peers.
                victim = next(k for k in self.windows if k != ('geocoding-global',))
                del self.windows[victim]
            while queue and queue[0] <= now - 60:
                queue.popleft()
            queues.append(queue)
            if len(queue) >= limit:
                return max(1, ceil(queue[0] + 60 - now))
        for queue in queues:
            queue.append(now)
        return 0


class RateLimitMiddleware:
    def __init__(self, app, api_limit=180, geocoding_limit=10, geocoding_global_limit=30, auth_limit=10):
        self.app = app
        self.api_limit = api_limit
        self.geocoding_limit = geocoding_limit
        self.geocoding_global_limit = geocoding_global_limit
        self.auth_limit = auth_limit
        self.budget = RequestBudget()

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        if scope['type'] != 'http' or scope['method'] == 'OPTIONS' or not path.startswith('/api/') or path == '/api/status':
            return await self.app(scope, receive, send)
        # Never trust a client-supplied forwarding header as an identity.
        peer = (scope.get('client') or ('unknown', 0))[0]
        limits = [(('api', peer), self.api_limit)]
        if path.rstrip('/') == '/api/geocoding/search':
            limits += [(('geocoding', peer), self.geocoding_limit), (('geocoding-global',), self.geocoding_global_limit)]
        elif path.rstrip('/') == '/api/auth/google/login':
            limits += [(('login', peer), self.auth_limit)]
        retry = self.budget.check(limits)
        if retry:
            response = JSONResponse({'detail': 'Too many requests. Please try again later.'}, status_code=429,
                                    headers={'Retry-After': str(retry), 'Cache-Control': 'no-store'})
            return await response(scope, receive, send)
        return await self.app(scope, receive, send)
