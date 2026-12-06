import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Ledger } from '../server/ledger.js';
import { REWARD } from '../shared/protocol.js';
import { backupWallet, createWallet, decryptMemo, encryptMemo, restoreWallet, signPayment } from '../shared/wallet.js';

test('wallet recovery, signed payments, memo privacy and independent block verification', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'quantum-test-'));
  const file = join(folder, 'ledger.json');
  let ledger = new Ledger(file);
  try {
    const peer = new Ledger();
    const sender = createWallet();
    const recipient = createWallet();
    const password = 'a wallet backup passphrase';
    const backup = await backupWallet(sender, password);
    await assert.rejects(restoreWallet(backup, 'another password'), /Wrong passphrase/);
    const recovered = await restoreWallet(backup, password);
    assert.equal(recovered.address, sender.address);
    const funding = ledger.mine(sender.address);
    peer.append(funding);

    const memo = await encryptMemo(recipient.contact, recipient.address, 'For the recipient');
    const payment = signPayment(recovered, { to: recipient.address, amount: 125, nonce: 1, expires: 12, memo });
    assert.equal(await decryptMemo(recipient, payment), 'For the recipient');
    await assert.rejects(decryptMemo(sender, payment), /another wallet/);
    assert.throws(() => ledger.submit({ ...payment, amount: 126 }), /Invalid signature/);
    assert.throws(() => ledger.submit(signPayment(sender, { to: recipient.address, amount: REWARD + 1, nonce: 1, expires: 12, memo: null })), /Insufficient/);
    ledger.submit(payment);
    const confirmed = ledger.mine(sender.address);
    assert.throws(() => peer.append({ ...confirmed, hash: '0'.repeat(64) }), /Block hash mismatch/);
    peer.append(confirmed);
    assert.throws(() => ledger.submit(payment), /Incorrect account nonce/);
    assert.equal(peer.account(recipient.address).balance, 125);
    ledger.close();
    ledger = new Ledger(file);
    assert.equal(ledger.account(sender.address).balance, REWARD * 2 - 125);
  } finally {
    ledger.close();
    rmSync(folder, { recursive: true, force: true });
  }
});
