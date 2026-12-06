import { ml_dsa65 } from '@noble/post-quantum/ml-dsa.js';
import { address } from '../shared/protocol.js';
import { chromium } from 'playwright-core';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { once } from 'node:events';
import assert from 'node:assert/strict';
import { createApp } from '../server/http.js';

const folder = await mkdtemp(join(tmpdir(), 'quantum-browser-'));
const app = createApp({ file: join(folder, 'ledger.json') }).listen(0, '127.0.0.1');
await once(app, 'listening');
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, args: ['--no-sandbox'] });
try {
  const url = 'http://127.0.0.1:' + app.address().port;
  const sender = await browser.newPage({ viewport: { width: 1440, height: 1060 } });
  const receiver = await browser.newPage();
  const errors = [];
  for (const page of [sender, receiver]) {
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(url);
    await page.getByRole('button', { name: 'Set up wallet' }).click();
    await page.getByRole('button', { name: 'Create wallet', exact: true }).click();
  }
  const mainRecipient = await receiver.locator('.address code').innerText();
  await receiver.getByLabel('Receiving number').fill('7');
  await receiver.getByRole('button', { name: 'Open receiving address' }).click();
  await receiver.getByText('RECEIVING ADDRESS #7').waitFor();
  const recipient = await receiver.locator('.address code').innerText();
  assert.notEqual(recipient, mainRecipient);
  await receiver.getByRole('button', { name: 'Switch to main wallet' }).click();
  assert.equal(await receiver.locator('.address code').innerText(), mainRecipient);
  await receiver.getByRole('button', { name: 'Open receiving address' }).click();
  assert.equal(await receiver.locator('.address code').innerText(), recipient);
  const contact = receiver.waitForEvent('download');
  await receiver.getByRole('button', { name: 'Download contact card' }).click();
  const contactBytes = await readFile(await (await contact).path());
  const backup = sender.waitForEvent('download');
  const password = 'demo wallet passphrase only';
  await sender.getByLabel('Backup passphrase').fill(password);
  await sender.getByRole('button', { name: 'Export encrypted backup' }).click();
  const backupBytes = await readFile(await (await backup).path());
  const originalAddress = await sender.locator('.address code').innerText();
  await sender.getByRole('button', { name: 'Mine test block' }).click();
  await sender.getByRole('status').filter({ hasText: 'Block #1 confirmed' }).waitFor();
  await sender.getByRole('button', { name: 'Lock wallet' }).click();
  await sender.getByLabel('Encrypted backup').setInputFiles({
    name: 'wallet.json', mimeType: 'application/json', buffer: backupBytes
  });
  await sender.getByLabel('Passphrase', { exact: true }).fill(password);
  await sender.getByRole('button', { name: 'Restore wallet' }).click();
  assert.equal(await sender.locator('.address code').innerText(), originalAddress);
  await sender.getByLabel('Recipient address').fill(recipient);
  await sender.getByLabel('Amount in QL').fill('125');
  await sender.getByLabel('Private memo').fill('Test memo for receiver');
  await sender.getByLabel('Recipient contact card').setInputFiles({
    name: 'contact.json', mimeType: 'application/json', buffer: contactBytes
  });
  await sender.getByRole('button', { name: 'Review payment' }).click();
  await sender.getByRole('button', { name: 'Sign and broadcast' }).click();
  await sender.getByRole('status').filter({ hasText: 'Payment pending' }).waitFor();
  const response = await sender.request.post(url + '/api/mine', { data: { address: originalAddress } });
  if (response.status() === 429) {
    await new Promise(resolve => setTimeout(resolve, 760));
    const retry = await sender.request.post(url + '/api/mine', { data: { address: originalAddress } });
    assert.equal(retry.status(), 201);
  } else assert.equal(response.status(), 201);
  await receiver.getByRole('button', { name: 'Decrypt memo' }).click();
  await receiver.getByRole('status').filter({ hasText: 'Test memo for receiver' }).waitFor();
  assert.match(await receiver.locator('.balance h2').innerText(), /^125 QL$/);
  await sender.getByRole('button', { name: 'Explorer', exact: false }).first().click();
  await sender.getByRole('button', { name: /Block #2/ }).click();
  await sender.getByText('125 QL', { exact: true }).waitFor();
  const id = await sender.locator('.payments code').first().innerText();
  await sender.getByLabel('Find a block, payment or address').fill(id);
  await sender.getByRole('button', { name: 'Search', exact: true }).click();
  await sender.getByRole('heading', { name: 'Payment details' }).waitFor();
  await sender.getByLabel('Find a block, payment or address').fill(recipient);
  await sender.getByRole('button', { name: 'Search', exact: true }).click();
  await sender.getByRole('heading', { name: 'Address details' }).waitFor();

  await receiver.getByRole('button', { name: 'Show public key' }).click();
  const pub = await receiver.getByLabel('ML-DSA-65 public signing key').inputValue();
  assert.equal(address(pub), recipient);
  await receiver.getByRole('button', { name: 'Reveal private signing key' }).click();
  const key = Buffer.from(await receiver.getByLabel('ML-DSA-65 private signing key').inputValue(), 'hex');
  const challenge = new TextEncoder().encode('disposable wallet test');
  assert.ok(ml_dsa65.verify(ml_dsa65.sign(challenge, key), challenge, Buffer.from(pub, 'hex')));
  key.fill(0);
  await receiver.getByRole('button', { name: 'Hide private key' }).click();
  await receiver.getByRole('button', { name: 'Hide public key' }).click();
  await receiver.getByRole('button', { name: 'Start mining' }).click();
  await receiver.getByText('Mined block #4', { exact: true }).waitFor();
  await receiver.getByRole('button', { name: 'Stop mining' }).click();
  await receiver.getByText('Mining stopped', { exact: true }).waitFor();
  await new Promise(resolve => setTimeout(resolve, 1600));
  assert.equal((await (await receiver.request.get(url + '/api/status')).json()).height, 4);
  const balance = await (await receiver.request.get(url + '/api/accounts/' + recipient)).json();
  assert.equal(balance.balance, 10125);
  if (process.env.DEMO_SCREENSHOT) {
    await sender.getByRole('button', { name: 'Overview', exact: false }).first().click();
    await sender.getByRole('heading', { name: 'Recent blocks' }).waitFor();
    await sender.screenshot({ path: resolve(process.env.DEMO_SCREENSHOT), fullPage: true });
    if (process.env.DEMO_WALLET_SCREENSHOT) {
      await receiver.setViewportSize({ width: 1440, height: 1060 });
      await receiver.screenshot({ path: resolve(process.env.DEMO_WALLET_SCREENSHOT), fullPage: true });
    }
  }
  assert.deepEqual(errors, []);
  console.log('Browser passed: create, encrypted backup, restore, signed payment, two blocks, memo decryption, Explorer');
} finally {
  await browser.close();
  await new Promise(resolve => app.close(resolve));
  await rm(folder, { force: true, recursive: true });
}
