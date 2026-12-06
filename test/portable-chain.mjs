import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { Ledger } from '../server/ledger.js';
import { createWallet, encryptMemo, signPayment } from '../shared/wallet.js';
import { NETWORK, REWARD } from '../shared/protocol.js';

const [action, path] = process.argv.slice(2);
const ledger = new Ledger();
if (action === 'produce') {
  const sender = createWallet();
  const recipient = createWallet();
  const first = ledger.mine(sender.address);
  const memo = await encryptMemo(recipient.contact, recipient.address, 'Cross-platform ledger check');
  const payment = signPayment(sender, { to: recipient.address, amount: 371, nonce: 1, expires: 8, memo });
  ledger.submit(payment);
  const second = ledger.mine(sender.address);
  writeFileSync(path, JSON.stringify({ network: NETWORK, blocks: [first, second] }), { flag: 'wx' });
} else if (action === 'verify') {
  const artifact = JSON.parse(readFileSync(path));
  assert.equal(artifact.network, NETWORK);
  assert.equal(artifact.blocks.length, 2);
  for (const block of artifact.blocks) ledger.append(block);
  const tx = ledger.tip.transactions[0];
  assert.equal(ledger.account(tx.to).balance, 371);
  assert.equal(ledger.account(ledger.tip.miner).balance, 2 * REWARD - 371);
  assert.equal(ledger.account(ledger.tip.miner).nonce, 1);
  console.log('Verified both blocks, signatures, balances and nonce on ' + process.platform);
} else throw new Error('Choose produce or verify and a JSON file path');
