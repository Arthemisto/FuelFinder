import asyncio
import logging

import httpx
from fastapi import FastAPI

from app.security import QueryFreeAccessLog, RateLimitMiddleware, RequestBudget


def test_access_log_discards_entire_query():
    record = logging.LogRecord('uvicorn.access', 20, '', 0, '%s - "%s %s HTTP/%s" %d',
                               ('client', 'GET', '/api/auth/google/callback?code=private&access_token=private&state=private', '1.1', 303), None)
    QueryFreeAccessLog().filter(record)
    assert record.args[2] == '/api/auth/google/callback'
    assert 'private' not in record.getMessage()


def test_budget_expires_and_is_bounded_even_when_rejected():
    now = [0.0]
    budget = RequestBudget(clock=lambda: now[0], max_keys=4)
    assert budget.check([(('geocoding-global',), 1)]) == 0
    for i in range(20):
        assert budget.check([(('api', str(i)), 10), (('geocoding-global',), 1)]) == 60
        assert len(budget.windows) <= 4
    now[0] = 60.0
    assert budget.check([(('geocoding-global',), 1)]) == 0


def test_geo_quota_blocks_forwarded_ip_spoofing_and_returns_retry_after():
    app = FastAPI()
    calls = []

    @app.get('/api/geocoding/search')
    def endpoint():
        calls.append(True)
        return {'results': []}

    app.add_middleware(RateLimitMiddleware, geocoding_limit=2, geocoding_global_limit=3)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=('peer1', 1)), base_url='http://test') as c:
            for i in range(2):
                assert (await c.get('/api/geocoding/search', headers={'X-Forwarded-For': str(i)})).status_code == 200
            response = await c.get('/api/geocoding/search', headers={'X-Forwarded-For': 'another'})
            assert response.status_code == 429
            assert int(response.headers['retry-after']) > 0
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=('peer2', 1)), base_url='http://test') as c:
            assert (await c.get('/api/geocoding/search')).status_code == 200
            assert (await c.get('/api/geocoding/search')).status_code == 429
        assert len(calls) == 3

    asyncio.run(scenario())
