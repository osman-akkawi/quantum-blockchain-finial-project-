import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { createApp } from '../server/http.js';
import { Ledger } from '../server/ledger.js';
import { GENESIS, REWARD } from '../shared/protocol.js';
import { backupWallet, createWallet, receivingWallet, restoreWallet, signPayment } from '../shared/wallet.js';

test('fork choice rejects invalid branches and requeues an orphaned payment after restart-safe reorganization', () => {
  const directory = mkdtempSync(join(tmpdir(), 'quantum-fork-'));
  const sender = createWallet();
  const recipient = createWallet();
  const other = createWallet();
  const source = new Ledger();
  let local;
  try {
    const anchor = source.mine(sender.address);
    writeFileSync(join(directory, '000001.json'), JSON.stringify(anchor));
    local = new Ledger(directory);
    const tx = signPayment(sender, { to: recipient.address, amount: 125, nonce: 1, expires: 12, memo: null });
    local.submit(tx);
    local.mine(sender.address);
    const remoteA = source.mine(other.address);
    const remoteB = source.mine(other.address);

    assert.throws(() => local.adopt(1, anchor.hash, [
      remoteA, { ...remoteB, hash: '0'.repeat(64) }
    ]), /Block hash mismatch/);
    assert.equal(local.account(recipient.address).balance, 125);
    assert.equal(local.adopt(1, anchor.hash, [remoteA, remoteB]), true);
    assert.equal(local.account(recipient.address).balance, 0);
    assert.deepEqual(local.account(recipient.address).history, []);
    assert.equal(local.account(sender.address).pending, true);
    local.close();
    local = new Ledger(directory);
    assert.equal(local.tip.hash, remoteB.hash);
    assert.equal(local.account(sender.address).pending, true);
    assert.equal(local.account(other.address).balance, REWARD * 2);
  } finally {
    local?.close();
    rmSync(directory, { recursive: true, force: true });
  }
});

test('a configured peer automatically replaces a divergent chain with the preferred valid branch', async () => {
  const directory = mkdtempSync(join(tmpdir(), 'quantum-peers-'));
  const owner = createWallet();
  const other = createWallet();
  const source = createApp().listen(0, '127.0.0.1');
  let target;
  await once(source, 'listening');
  try {
    const sourceUrl = 'http://127.0.0.1:' + source.address().port;
    const expected = new Ledger();
    expected.mine(owner.address);
    const winner = expected.mine(owner.address);
    for (const height of [1, 2]) {
      const result = await fetch(sourceUrl + '/api/blocks', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(expected.block(height))
      });
      assert.equal(result.status, 201);
    }
    const divergent = new Ledger(directory);
    divergent.mine(other.address);
    divergent.close();
    target = createApp({ file: directory, demoMining: false, peers: [sourceUrl], peerInterval: 50 }).listen(0, '127.0.0.1');
    await once(target, 'listening');
    const targetUrl = 'http://127.0.0.1:' + target.address().port;
    let status;
    for (let attempt = 0; attempt < 30; attempt++) {
      status = await fetch(targetUrl + '/api/status').then(response => response.json());
      if (status.tip === winner.hash) break;
      await setTimeout(50);
    }
    assert.equal(status.tip, winner.hash);
    assert.equal(status.peersOnline, 1);
    const tx = signPayment(owner, { to: other.address, amount: 50, nonce: 1, expires: 10, memo: null });
    const response = await fetch(targetUrl + '/api/payments', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(tx)
    });
    assert.equal(response.status, 202);
    let pending = 0;
    for (let attempt = 0; attempt < 30; attempt++) {
      ({ pending } = await fetch(sourceUrl + '/api/status').then(result => result.json()));
      if (pending === 1) break;
      await setTimeout(50);
    }
    assert.equal(pending, 1);
  } finally {
    await Promise.all([source, target].filter(Boolean).map(app => new Promise(resolve => app.close(resolve))));
    rmSync(directory, { recursive: true, force: true });
  }
});

test('equal-work chains converge deterministically', () => {
  const a = new Ledger();
  const b = new Ledger();
  const first = a.mine(createWallet().address);
  const second = b.mine(createWallet().address);
  const [winner, loser] = first.hash < second.hash ? [a, b] : [b, a];
  assert.equal(loser.adopt(0, GENESIS.hash, [winner.tip]), true);
  assert.equal(loser.tip.hash, winner.tip.hash);
});

test('fresh receiving accounts recover from the root backup and can independently spend', async () => {
  const root = createWallet();
  const fresh = receivingWallet(root, 7);
  assert.notEqual(fresh.address, root.address);
  assert.notEqual(fresh.address, receivingWallet(root, 8).address);
  const passphrase = 'backup recovery test phrase';
  const restored = await restoreWallet(await backupWallet(root, passphrase), passphrase);
  assert.equal(receivingWallet(restored, 7).address, fresh.address);
  const ledger = new Ledger();
  ledger.mine(fresh.address);
  ledger.submit(signPayment(receivingWallet(restored, 7), {
    to: root.address, amount: 50, nonce: 1, expires: 10, memo: null
  }));
  ledger.mine(fresh.address);
  assert.equal(ledger.account(root.address).balance, 50);
});
