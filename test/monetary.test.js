import assert from 'node:assert/strict';
import test from 'node:test';
import { Ledger, preferred } from '../server/ledger.js';
import { findWork } from '../shared/mining.js';
import { createWallet, signPayment } from '../shared/wallet.js';
import { GENESIS, HALVING_INTERVAL, MAX_AMOUNT, REWARD, RETARGET_INTERVAL, subsidy } from '../shared/protocol.js';

test('fast blocks increase the next target requirement and fork choice uses verified work', () => {
  const ledger = new Ledger();
  ledger.now = () => GENESIS.time + ledger.tip.height + 1;
  const miner = createWallet();
  for (let h = 0; h < RETARGET_INTERVAL; h++) ledger.mine(miner.address);
  const next = ledger.template(miner.address);
  assert.equal(next.difficulty, 4);
  const falseWork = findWork({ ...next, difficulty: 3 });
  assert.throws(() => ledger.append(falseWork), /Incorrect difficulty/);
  let accepted;
  for (let nonce = 0; !accepted && nonce <= 1000000; nonce += 100000) {
    accepted = findWork({ ...next, nonce });
  }
  assert.ok(accepted);
  const work = ledger.work;
  ledger.append(accepted);
  assert.equal(ledger.work - work, 16n ** 4n);
  assert.equal(preferred({ height: 1, work: 5000n }, { height: 9, work: 4000n }), true);
});

test('issuance halves and fees are signed, debited, and transferred to the miner', () => {
  assert.equal(subsidy(HALVING_INTERVAL), REWARD);
  assert.equal(subsidy(HALVING_INTERVAL + 1), REWARD / 2);
  assert.equal(subsidy(13 * HALVING_INTERVAL + 1), 0);
  let total = 0;
  for (let i = 0; i < 13; i++) total += HALVING_INTERVAL * subsidy(i * HALVING_INTERVAL + 1);
  assert.equal(total, MAX_AMOUNT);
  const ledger = new Ledger();
  const sender = createWallet();
  const recipient = createWallet();
  const miner = createWallet();
  ledger.mine(sender.address);
  const pay = fee => signPayment(sender, { to: recipient.address, amount: 100, fee, nonce: 1, expires: 10, memo: null });
  assert.throws(() => ledger.submit(pay(0)), /Invalid fee/);
  assert.throws(() => ledger.submit({ ...pay(5), fee: 1 }), /Invalid signature/);
  ledger.submit(pay(5));
  ledger.mine(miner.address);
  assert.equal(ledger.account(sender.address).balance, REWARD - 105);
  assert.equal(ledger.account(recipient.address).balance, 100);
  assert.equal(ledger.account(miner.address).balance, REWARD + 5);
});
