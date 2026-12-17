import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { once } from 'node:events'
import test from 'node:test'
import { requestWithTimeout } from '../src/api/request.ts'

test('a stalled response body times out, and a subsequent request succeeds', async () => {
  const server = createServer((req, res) => {
    res.setHeader('Content-Type', 'application/json')
    if (req.url === '/stalled') {
      res.writeHead(200)
      res.write('{"user":')
    } else res.end('{"user":null}')
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  const base = `http://127.0.0.1:${server.address().port}`
  try {
    await assert.rejects(
      requestWithTimeout(`${base}/stalled`, {}, (r) => r.json(), 150),
      /Request timed out/,
    )
    assert.deepEqual(await requestWithTimeout(base, {}, (r) => r.json()), { user: null })
  } finally {
    server.closeAllConnections()
    await new Promise((resolve) => server.close(resolve))
  }
})
