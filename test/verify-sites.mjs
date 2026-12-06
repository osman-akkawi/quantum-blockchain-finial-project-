import assert from 'node:assert/strict';
import { Ledger } from '../server/ledger.js';
import { NETWORK, isHex } from '../shared/protocol.js';

const origins = process.argv.slice(2).map(value => new URL(value).origin);
assert.ok(new Set(origins).size === origins.length && origins.length >= 2, 'Give at least two distinct node origins');

async function read(origin, path) {
  const response = await fetch(origin + '/api/' + path, {
    redirect: 'error', signal: AbortSignal.timeout(10000)
  });
  assert.ok(response.ok, origin + ': HTTP ' + response.status);
  return response.json();
}

const statuses = await Promise.all(origins.map(origin => read(origin, 'status')));
for (const status of statuses) {
  assert.equal(status.network, NETWORK);
  assert.ok(Number.isSafeInteger(status.height) && status.height >= 1 && isHex(status.tip, 64));
}
const height = Math.min(...statuses.map(status => status.height));
const chains = origins.map(() => new Ledger());
for (let i = 0; i <= height; i++) {
  const blocks = await Promise.all(origins.map(origin => read(origin, 'blocks/' + i + '?raw=1')));
  assert.ok(blocks.every(block => block.hash === blocks[0].hash), 'Divergence at height ' + i);
  for (const [index, block] of blocks.entries()) {
    if (i === 0) assert.equal(block.hash, chains[index].tip.hash);
    else chains[index].append(block);
  }
}
console.log(JSON.stringify({ endpoints: origins, verifiedThrough: height, hash: chains[0].tip.hash }, null, 2));
