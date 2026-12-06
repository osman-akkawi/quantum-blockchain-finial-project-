import assert from 'node:assert/strict';
import { once } from 'node:events';
import { request } from 'node:http';
import test from 'node:test';
import { createApp } from '../server/http.js';

test('headless mode removes the wallet and the write quota follows the socket address', async () => {
  const app = createApp({ serveWallet: false, writesPerClient: 2, totalWrites: 10 }).listen(0, '0.0.0.0');
  await once(app, 'listening');
  const { port } = app.address();
  try {
    assert.equal((await fetch('http://127.0.0.1:' + port + '/')).status, 404);
    assert.equal((await fetch('http://127.0.0.1:' + port + '/api/health')).status, 200);
    const write = (address, forwarded, path = '/api/payments') => new Promise((resolve, reject) => {
      const req = request({ hostname: '127.0.0.1', port, path, method: 'POST', localAddress: address,
        headers: { 'Content-Type': 'application/json', 'X-Forwarded-For': forwarded } }, res => {
        res.resume();
        res.once('end', () => resolve(res.statusCode));
      });
      req.once('error', reject);
      req.end('{}');
    });
    assert.equal(await write('127.0.0.1', '192.0.2.1', '/missing'), 404);
    assert.equal(await write('127.0.0.1', '192.0.2.1'), 400);
    assert.equal(await write('127.0.0.1', '192.0.2.2'), 400);
    assert.equal(await write('127.0.0.1', '192.0.2.3'), 429);
    if (process.platform === 'linux') assert.equal(await write('127.0.0.2', '192.0.2.3'), 400);
  } finally {
    await new Promise(resolve => app.close(resolve));
  }
});
