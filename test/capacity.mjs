import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Ledger } from '../server/ledger.js';
import { createWallet } from '../shared/wallet.js';
import { GENESIS, TARGET_SPACING, REWARD } from '../shared/protocol.js';

const testHeight = 2005;
const folder = mkdtempSync(join(tmpdir(), 'quantum-capacity-'));
const miner = createWallet();
let ledger = new Ledger(folder);
try {
  ledger.now = () => GENESIS.time + (ledger.tip.height + 1) * TARGET_SPACING;
  const start = performance.now();
  for (let n = 0; n < testHeight; n++) ledger.mine(miner.address);
  const mineSeconds = (performance.now() - start) / 1000;
  const tip = ledger.tip.hash;
  assert.equal(ledger.account(miner.address).balance, REWARD * testHeight);
  ledger.close();
  const replayStart = performance.now();
  ledger = new Ledger(folder);
  assert.equal(ledger.tip.hash, tip);
  assert.equal(ledger.tip.height, testHeight);
  assert.equal(ledger.account(miner.address).balance, REWARD * testHeight);
  console.log(JSON.stringify({ blocks: testHeight, paymentCount: 0, mineSeconds: +mineSeconds.toFixed(2),
    restartSeconds: +((performance.now()-replayStart)/1000).toFixed(3), pastFormerCap: true }, null, 2));
} finally {
  ledger.close();
  rmSync(folder, { recursive: true, force: true });
}
