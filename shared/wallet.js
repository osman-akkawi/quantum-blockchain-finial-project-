import { hkdf } from '@noble/hashes/hkdf.js';
import { sha512 } from '@noble/hashes/sha2.js';
import { ml_dsa65 } from '@noble/post-quantum/ml-dsa.js';
import { ml_kem768 } from '@noble/post-quantum/ml-kem.js';
import { MIN_FEE, NETWORK, address, failUnless, hex, isHex, signingBytes, text, unhex } from './protocol.js';

const random = size => crypto.getRandomValues(new Uint8Array(size));
const decoder = new TextDecoder('utf-8', { fatal: true });
const iterations = 600000;
const backupAAD = text('quantum-ledger-wallet/v1');

export function walletFromSeeds(signingSeed, encryptionSeed) {
  const signing = ml_dsa65.keygen(signingSeed);
  const encryption = ml_kem768.keygen(encryptionSeed);
  const publicKey = hex(signing.publicKey);
  return { signingSeed, encryptionSeed, signing, encryption, publicKey, address: address(publicKey),
    contact: { network: NETWORK, address: address(publicKey), publicKey, encryptionKey: hex(encryption.publicKey),
      signature: hex(ml_dsa65.sign(text(JSON.stringify(['contact/v1', NETWORK, publicKey, hex(encryption.publicKey)])), signing.secretKey)) } };
}

export const createWallet = () => walletFromSeeds(random(32), random(64));

export function receivingWallet(root, number) {
  failUnless(Number.isInteger(number) && number >= 1 && number <= 1_000_000, 'Choose a receiving number from 1 to 1,000,000');
  const salt = text(NETWORK);
  const signing = hkdf(sha512, root.signingSeed, salt, text('receiving/sign/v1/' + number), 32);
  const encryption = hkdf(sha512, root.encryptionSeed, salt, text('receiving/encrypt/v1/' + number), 64);
  return walletFromSeeds(signing, encryption);
}

async function backupKey(password, salt) {
  const material = await crypto.subtle.importKey('raw', text(password), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'PBKDF2', salt, iterations, hash: 'SHA-256' },
    material, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}

export async function backupWallet(wallet, password) {
  failUnless(password.length >= 14, 'Use a backup passphrase with at least 14 characters');
  const salt = random(16);
  const iv = random(12);
  const key = await backupKey(password, salt);
  const data = text(JSON.stringify([hex(wallet.signingSeed), hex(wallet.encryptionSeed)]));
  const body = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: backupAAD }, key, data);
  return { version: 1, salt: hex(salt), iv: hex(iv), body: hex(new Uint8Array(body)) };
}

export async function restoreWallet(backup, password) {
  failUnless(backup?.version === 1 && isHex(backup.salt, 32) && isHex(backup.iv, 24) && isHex(backup.body, 430), 'Invalid wallet backup');
  const key = await backupKey(password, unhex(backup.salt));
  let plain;
  try {
    plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: unhex(backup.iv), additionalData: backupAAD }, key, unhex(backup.body));
  } catch {
    throw new Error('Wrong passphrase or damaged backup');
  }
  const [signingSeed, encryptionSeed] = JSON.parse(decoder.decode(plain));
  failUnless(isHex(signingSeed, 64) && isHex(encryptionSeed, 128), 'Invalid wallet seeds');
  return walletFromSeeds(unhex(signingSeed), unhex(encryptionSeed));
}

async function memoKey(secret) {
  return crypto.subtle.importKey('raw', secret, 'AES-GCM', false, ['encrypt', 'decrypt']);
}

export async function encryptMemo(contact, recipient, message) {
  failUnless(contact?.network === NETWORK && contact.address === recipient && isHex(contact.publicKey, 3904) &&
    address(contact.publicKey) === recipient && isHex(contact.encryptionKey, 2368) && isHex(contact.signature, 6618), 'Invalid recipient contact');
  const binding = text(JSON.stringify(['contact/v1', NETWORK, contact.publicKey, contact.encryptionKey]));
  failUnless(ml_dsa65.verify(unhex(contact.signature), binding, unhex(contact.publicKey)), 'Contact authentication failed');
  const data = text(message);
  failUnless(data.length > 0 && data.length <= 512, 'Private memo must contain 1–512 UTF-8 bytes');
  const { cipherText, sharedSecret } = ml_kem768.encapsulate(unhex(contact.encryptionKey));
  const iv = random(12);
  const body = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: text(recipient) }, await memoKey(sharedSecret), data);
  return { key: contact.encryptionKey, kem: hex(cipherText), iv: hex(iv), body: hex(new Uint8Array(body)) };
}

export async function decryptMemo(wallet, tx) {
  failUnless(tx.to === wallet.address && tx.memo?.key === wallet.contact.encryptionKey, 'Memo belongs to another wallet');
  const secret = ml_kem768.decapsulate(unhex(tx.memo.kem), wallet.encryption.secretKey);
  return decoder.decode(await crypto.subtle.decrypt({
    name: 'AES-GCM', iv: unhex(tx.memo.iv), additionalData: text(wallet.address)
  }, await memoKey(secret), unhex(tx.memo.body)));
}

export function signPayment(wallet, details) {
  const tx = { network: NETWORK, publicKey: wallet.publicKey, fee: MIN_FEE, ...details };
  return { ...tx, signature: hex(ml_dsa65.sign(signingBytes(tx), wallet.signing.secretKey)) };
}

export function destroyWallet(wallet) {
  for (const data of [wallet.signingSeed, wallet.encryptionSeed, wallet.signing.secretKey, wallet.encryption.secretKey]) data.fill(0);
}
