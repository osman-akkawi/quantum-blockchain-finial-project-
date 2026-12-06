import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { spawn } from 'node:child_process';
import { appendFile, mkdtemp, readdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createApp } from '../server/http.js';
import { Ledger } from '../server/ledger.js';
import { createWallet, signPayment } from '../shared/wallet.js';

async function cli(script, ...args) {
  const child = spawn(process.execPath, ['server/' + script, ...args], { stdio: ['ignore', 'pipe', 'pipe'] });
  let output = '';
  for (const stream of [child.stdout, child.stderr]) {
    stream.setEncoding('utf8');
    stream.on('data', data => { output += data; });
  }
  const [code] = await once(child, 'close');
  return { code, output };
}

test('external miner confirms a payment and a running node can be backed up and restored', async () => {
  const directory = await mkdtemp(join(tmpdir(), 'quantum-operations-'));
  const live = join(directory, 'live');
  const snapshot = join(directory, 'snapshot');
  const restored = join(directory, 'restored');
  const app = createApp({ file: live, demoMining: false }).listen(0, '127.0.0.1');
  await once(app, 'listening');
  try {
    const origin = 'http://127.0.0.1:' + app.address().port;
    const sender = createWallet();
    const receiver = createWallet();
    const post = (path, object) => fetch(origin + '/api/' + path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(object)
    });
    assert.equal((await post('mine', { address: sender.address })).status, 404);
    const first = await cli('miner.js', origin, sender.address);
    assert.equal(first.code, 0, first.output);

    const tx = signPayment(sender, {
      to: receiver.address, amount: 75, nonce: 1, expires: 10, memo: null
    });
    const submitted = await post('payments', tx);
    assert.equal(submitted.status, 202);
    const { id } = await submitted.json();
    const second = await cli('miner.js', origin, sender.address);
    assert.equal(second.code, 0, second.output);
    const result = await fetch(origin + '/api/transactions/' + id).then(response => response.json());
    assert.equal(result.amount, 75);
    assert.equal(result.confirmations, 1);
    assert.equal(result.height, 2);
    assert.deepEqual((await fetch(origin + '/api/blocks?before=1').then(response => response.json())).map(block => block.height), [0]);
    assert.equal((await fetch(origin + '/api/health').then(response => response.json())).height, 2);
    const oversized = await fetch(origin + '/api/payments', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: ' '.repeat(420_001)
    });
    assert.equal(oversized.status, 413);

    const outstanding = signPayment(sender, {
      to: receiver.address, amount: 25, nonce: 2, expires: 10, memo: null
    });
    assert.equal((await post('payments', outstanding)).status, 202);
    const saved = await cli('snapshot.js', 'backup', live, snapshot);
    assert.equal(saved.code, 0, saved.output);
    const recovered = await cli('snapshot.js', 'restore', snapshot, restored);
    assert.equal(recovered.code, 0, recovered.output);
    const replica = new Ledger(restored);
    try {
      assert.equal(replica.tip.hash, result.block);
      assert.equal(replica.account(receiver.address).balance, 75);
      assert.equal(replica.pendingCount, 1);
      replica.mine(sender.address);
      assert.equal(replica.account(receiver.address).balance, 100);
    } finally { replica.close(); }

    await writeFile(join(restored, 'sentinel'), 'keep');
    assert.notEqual((await cli('snapshot.js', 'restore', snapshot, restored)).code, 0);
    assert.ok((await readdir(restored)).includes('sentinel'));
    await appendFile(join(snapshot, 'SHA256'), 'invalid');
    const tampered = await cli('snapshot.js', 'restore', snapshot, join(directory, 'rejected'));
    assert.notEqual(tampered.code, 0);
    assert.match(tampered.output, /checksum mismatch/);
  } finally {
    await new Promise(resolve => app.close(resolve));
    await rm(directory, { force: true, recursive: true });
  }
});
