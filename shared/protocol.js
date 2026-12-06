import { sha256 } from '@noble/hashes/sha2.js';
import { ml_dsa65 } from '@noble/post-quantum/ml-dsa.js';

export const NETWORK = 'quantum-ledger-testnet-3';
export const ZERO = '0'.repeat(64);
export const INITIAL_DIFFICULTY = 3;
export const RETARGET_INTERVAL = 20;
export const TARGET_SPACING = 30;
export const HALVING_INTERVAL = 100000;
export const MIN_FEE = 1;
export const REWARD = 5000;
export const MAX_TX = 24;
export const MAX_HEIGHT = Number.MAX_SAFE_INTEGER - 32;
export const MAX_AMOUNT = HALVING_INTERVAL * [5000,2500,1250,625,312,156,78,39,19,9,4,2,1].reduce((a,b) => a+b);
export function subsidy(height) {
  const epoch = Math.floor((height - 1) / HALVING_INTERVAL);
  return epoch >= 13 ? 0 : Math.floor(REWARD / 2 ** epoch);
}

export function nextDifficulty(previous, blockAt) {
  const height = previous.height + 1;
  if (height === 1) return INITIAL_DIFFICULTY;
  if ((height - 1) % RETARGET_INTERVAL !== 0) return previous.difficulty;
  const start = blockAt(height - RETARGET_INTERVAL);
  const expected = TARGET_SPACING * (RETARGET_INTERVAL - 1);
  const elapsed = previous.time - start.time;
  if (elapsed < expected / 2) return Math.min(7, previous.difficulty + 1);
  if (elapsed > expected * 2) return Math.max(2, previous.difficulty - 1);
  return previous.difficulty;
}
export const blockWork = block => block.height === 0 ? 0n : 16n ** BigInt(block.difficulty);
export const text = value => new TextEncoder().encode(value);
export const hex = bytes => Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
export const unhex = value => Uint8Array.from(value.match(/../g) ?? [], byte => parseInt(byte, 16));
export const digest = value => hex(sha256(text(JSON.stringify(value))));
export const address = publicKey => 'ql3_' + digest(['wallet', NETWORK, publicKey]);
export const validAddress = value => typeof value === 'string' && /^ql3_[0-9a-f]{64}$/.test(value);
export const isHex = (value, length) => typeof value === 'string' && value.length === length && /^[0-9a-f]+$/.test(value);
export const signingBytes = tx => text(JSON.stringify([
  'payment/v2', NETWORK, tx.publicKey, tx.to, tx.amount, tx.fee, tx.nonce, tx.expires, tx.memo === null ? null : [tx.memo.key, tx.memo.kem, tx.memo.iv, tx.memo.body]
]));
export const txId = tx => digest([hex(signingBytes(tx)), tx.signature]);
export const blockHash = block => digest([
  'block/v2', NETWORK, block.height, block.parent, block.time, block.miner, block.difficulty,
  block.transactions.map(txId), block.nonce
]);
const genesis = { height: 0, difficulty: 0, parent: ZERO, time: 1767225600, miner: '', transactions: [], nonce: 0 };
export const GENESIS = Object.freeze({ ...genesis, hash: blockHash(genesis), transactions: Object.freeze([]) });

export function failUnless(condition, message) {
  if (!condition) throw new Error(message);
}

function keysMatch(value, fields) {
  return value && typeof value === 'object' && Object.keys(value).length === fields.length &&
    fields.every(field => Object.hasOwn(value, field));
}

export function verifyPayment(tx) {
  failUnless(keysMatch(tx, ['network', 'publicKey', 'to', 'amount', 'fee', 'nonce', 'expires', 'memo', 'signature']), 'Invalid payment fields');
  failUnless(tx.network === NETWORK && validAddress(tx.to), 'Wrong network or recipient');
  failUnless(isHex(tx.publicKey, 3904) && isHex(tx.signature, 6618), 'Invalid ML-DSA encoding');
  failUnless(Number.isSafeInteger(tx.amount) && tx.amount > 0 && tx.amount <= MAX_AMOUNT, 'Invalid amount');
  failUnless(Number.isSafeInteger(tx.fee) && tx.fee >= MIN_FEE && tx.fee <= MAX_AMOUNT - tx.amount, 'Invalid fee');
  failUnless(Number.isSafeInteger(tx.nonce) && tx.nonce > 0 && Number.isSafeInteger(tx.expires), 'Invalid nonce or expiry');
  // Optional encrypted memo: recipient KEM public key and AES-GCM envelope.
  if (tx.memo !== null) {
    failUnless(keysMatch(tx.memo, ['key', 'kem', 'iv', 'body']) &&
      isHex(tx.memo.key, 2368) && isHex(tx.memo.kem, 2176) && isHex(tx.memo.iv, 24) &&
      typeof tx.memo.body === 'string' && tx.memo.body.length >= 34 && tx.memo.body.length <= 1056 &&
      tx.memo.body.length % 2 === 0 && isHex(tx.memo.body, tx.memo.body.length), 'Invalid encrypted memo');
  }
  failUnless(ml_dsa65.verify(unhex(tx.signature), signingBytes(tx), unhex(tx.publicKey)), 'Invalid signature');
}

export function applyPayment(accounts, tx, height) {
  const from = address(tx.publicKey);
  const source = accounts.get(from) ?? { balance: 0, nonce: 0 };
  failUnless(tx.to !== from, 'Cannot pay the same wallet');
  failUnless(tx.expires >= height && tx.expires <= height + 30, 'Payment expiry is outside the allowed window');
  failUnless(tx.nonce === source.nonce + 1, 'Incorrect account nonce');
  failUnless(source.balance >= tx.amount + tx.fee, 'Insufficient confirmed funds');
  const target = accounts.get(tx.to) ?? { balance: 0, nonce: 0 };
  accounts.set(from, { balance: source.balance - tx.amount - tx.fee, nonce: tx.nonce });
  accounts.set(tx.to, { ...target, balance: target.balance + tx.amount });
}

export function applyBlock(accounts, block, previous, now, blockAt) {
  failUnless(keysMatch(block, ['height', 'parent', 'time', 'miner', 'transactions', 'nonce', 'difficulty', 'hash']), 'Invalid block fields');
  failUnless(block.height === previous.height + 1 && block.height <= MAX_HEIGHT && block.parent === previous.hash, 'Unexpected block position');
  failUnless(Number.isSafeInteger(block.time) && block.time >= previous.time && block.time <= now + 120, 'Invalid block time');
  failUnless(validAddress(block.miner) && Number.isSafeInteger(block.nonce) && block.nonce >= 0, 'Invalid block header');
  failUnless(Array.isArray(block.transactions) && block.transactions.length <= MAX_TX, 'Block exceeds payment limit');
  failUnless(block.difficulty === nextDifficulty(previous, blockAt), 'Incorrect difficulty');
  failUnless(isHex(block.hash, 64) && block.hash.startsWith('0'.repeat(block.difficulty)), 'Invalid proof of work');
  for (const tx of block.transactions) verifyPayment(tx);
  failUnless(blockHash(block) === block.hash, 'Block hash mismatch');

  const next = new Map(accounts);
  for (const tx of block.transactions) applyPayment(next, tx, block.height);
  const miner = next.get(block.miner) ?? { balance: 0, nonce: 0 };
  next.set(block.miner, { ...miner, balance: miner.balance + subsidy(block.height) + block.transactions.reduce((fees, tx) => fees + tx.fee, 0) });
  return next;
}
