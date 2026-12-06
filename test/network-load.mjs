import assert from 'node:assert/strict';
import { createServer, request } from 'node:http';
import { fork } from 'node:child_process';
import { once } from 'node:events';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { createWallet, encryptMemo, signPayment } from '../shared/wallet.js';
import { findWork } from '../shared/mining.js';
import { GENESIS, TARGET_SPACING, REWARD, MAX_TX } from '../shared/protocol.js';

const folder = await mkdtemp(join(tmpdir(), 'quantum-load-'));
const started = performance.now();
const children = new Set();
const writesPerClient = 550; // All simulated clients share one loopback source.
const peerDelay = Number(process.env.PEER_DELAY_MS ?? 0);
assert.ok(Number.isInteger(peerDelay) && peerDelay >= 0 && peerDelay <= 300);
let gateway;

async function peerEndpoint(primary) {
  if (!peerDelay) return primary.url;
  gateway = createServer(async (req, res) => {
    req.pause();
    await delay(peerDelay);
    if (res.destroyed) return;
    const upstream = request(new URL(req.url, primary.url), {
      method: req.method, headers: req.headers, signal: AbortSignal.timeout(3000)
    }, async reply => {
      await delay(peerDelay);
      if (res.destroyed) { reply.resume(); return; }
      res.writeHead(reply.statusCode, reply.headers);
      reply.pipe(res);
    });
    upstream.on('error', () => {
      if (!res.headersSent) res.writeHead(503);
      res.end();
    });
    res.on('close', () => upstream.destroy());
    req.pipe(upstream);
  });
  gateway.listen(0, '127.0.0.1');
  await once(gateway, 'listening');
  return 'http://127.0.0.1:' + gateway.address().port;
}
const rounds = Number(process.env.ROUNDS ?? 20);
assert.ok(Number.isInteger(rounds) && rounds >= 20 && rounds <= 240);
let backoffs = 0;
const wallets = Array.from({ length: MAX_TX }, createWallet);
const latencies = [];
let writes = 0;

async function start(name, peers = [], port = 0) {
  const child = fork(new URL('./fixtures/node-process.js', import.meta.url), [
    JSON.stringify({ file: join(folder, name), peers, port, writesPerClient })
  ], { stdio: ['ignore', 'ignore', 'inherit', 'ipc'] });
  children.add(child);
  const [bound] = await Promise.race([
    once(child, 'message', { signal: AbortSignal.timeout(10000) }),
    once(child, 'exit').then(() => { throw new Error('Node exited during startup'); })
  ]);
  return { child, url: 'http://127.0.0.1:' + bound, port: bound };
}

async function stop(node) {
  const exited = once(node.child, 'exit');
  node.child.kill('SIGKILL');
  await exited;
  children.delete(node.child);
}

async function api(node, path, body, retry = true) {
  const response = await fetch(node.url + '/api/' + path, {
    signal: AbortSignal.timeout(15000),
    ...(body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
  });
  if (response.status === 429 && retry) {
    backoffs++;
    const seconds = Number(response.headers.get('retry-after') ?? 1);
    await response.body.cancel();
    await delay(Math.min(60, Math.max(1, seconds)) * 1000 + 50);
    return api(node, path, body, false);
  }
  const data = await response.json();
  assert.ok(response.ok, path + ' ' + JSON.stringify(data));
  return data;
}

async function mine(node, miner, expectedCount) {
  const { template } = await api(node, 'mining/template?miner=' + miner.address);
  assert.equal(template.transactions.length, expectedCount);
  template.time = GENESIS.time + template.height * TARGET_SPACING;
  const block = findWork(template);
  assert.ok(block);
  await api(node, 'blocks', block);
  return block;
}

async function waitForTip(node, target) {
  for (let retry = 0; retry < 300; retry++) {
    const status = await api(node, 'status');
    if (status.tip === target.hash) return;
    await delay(100);
  }
  throw new Error('Replica failed to converge');
}

try {
  let primary = await start('primary');
  const peer = await peerEndpoint(primary);
  let replica = await start('replica', [peer]);
  const third = await start('third', [peer]);
  for (const wallet of wallets) await mine(primary, wallet, 0);
  let finalBlock;
  let lastIds;
  let priorBlock;
  for (let round = 1; round <= rounds; round++) {
    if (round === 5) await stop(replica);
    if (round === 15) replica = await start('replica', [peer], replica.port);
    const transactions = await Promise.all(wallets.map(async (wallet, i) => {
      const recipient = wallets[(i + 1) % wallets.length];
      const memo = await encryptMemo(recipient.contact, recipient.address, 'x'.repeat(512));
      return signPayment(wallet, { to: recipient.address, amount: 1, nonce: round,
        expires: wallets.length + round + 8, memo });
    }));
    let entry = primary;
    if (round === rounds) {
      await waitForTip(third, priorBlock);
      await stop(primary);
      entry = third;
    }
    lastIds = await Promise.all(transactions.map(async tx => {
      const before = performance.now();
      const { id } = await api(entry, 'payments', tx);
      latencies.push(performance.now() - before);
      writes++;
      return id;
    }));
    if (round === 10) {
      await stop(primary);
      primary = await start('primary', [], primary.port);
      assert.equal((await api(primary, 'status')).pending, wallets.length);
    }
    if (round === rounds) {
      primary = await start('primary', [], primary.port);
      for (let retry = 0; retry < 200; retry++) {
        if ((await api(primary, 'status')).pending === wallets.length) break;
        await delay(100);
      }
    }
    finalBlock = await mine(primary, wallets[0], wallets.length);
    priorBlock = finalBlock;
  }
  for (const node of [primary, replica, third]) {
    await waitForTip(node, finalBlock);
    assert.equal((await api(node, 'status')).pending, 0);
    for (const [i, wallet] of wallets.entries()) {
      const account = await api(node, 'accounts/' + wallet.address);
      assert.equal(account.nonce, rounds);
      assert.equal(account.balance, REWARD * (i === 0 ? 1 + rounds : 1) + (i === 0 ? (wallets.length - 1) * rounds : -rounds));
      assert.equal((await api(node, 'transactions/' + lastIds[i])).height, finalBlock.height);
    }
  }
  latencies.sort((a,b) => a-b);
  console.log(JSON.stringify({ network: 'loopback', simulatedPeerDelayEachWayMs: peerDelay, writesPerClient, nodes: 3, wallets: wallets.length, rounds, confirmedPayments: writes, rateLimitBackoffs: backoffs,
    height: finalBlock.height, memoBytesPerPayment: 512, simultaneousSubmissions: wallets.length,
    p95SubmissionMs: Math.round(latencies[Math.ceil(.95 * latencies.length)-1]),
    durationSeconds: +( (performance.now()-started)/1000 ).toFixed(2), allBalancesAndNoncesMatch: true }, null, 2));
} finally {
  await Promise.all([...children].map(child => stop({ child })));
  if (gateway) {
    gateway.close();
    gateway.closeAllConnections();
  }
  await rm(folder, { recursive: true, force: true });
}
