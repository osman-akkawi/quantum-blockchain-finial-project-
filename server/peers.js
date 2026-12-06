import { NETWORK, MAX_HEIGHT, txId, isHex, failUnless } from '../shared/protocol.js';
import { preferred } from './ledger.js';

const BLOCK_LIMIT = 420_000;
const PEER_LIMIT = 8;

export function parsePeers(values) {
  const unique = new Set();
  for (const value of values) {
    const url = new URL(value);
    failUnless(['http:', 'https:'].includes(url.protocol) && !url.username && !url.password &&
      url.pathname === '/' && !url.search && !url.hash, 'Peer must be an HTTP(S) origin');
    unique.add(url.origin);
  }
  failUnless(unique.size <= PEER_LIMIT, 'Too many configured peers');
  return [...unique];
}

async function request(peer, path, signal, payment) {
  const response = await fetch(new URL('/api/' + path, peer), {
    redirect: 'error',
    signal: AbortSignal.any([signal, AbortSignal.timeout(4000)]),
    ...(payment ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payment) } : {})
  });
  if (!response.ok) {
    await response.body?.cancel();
    throw new Error('Peer rejected request');
  }
  const chunks = [];
  let bytes = 0;
  for await (const chunk of response.body) {
    bytes += chunk.byteLength;
    failUnless(bytes <= BLOCK_LIMIT, 'Peer response exceeds size limit');
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

export async function pullChain(ledger, peer, signal) {
  const remote = await request(peer, 'status', signal);
  failUnless(remote?.network === NETWORK && Number.isSafeInteger(remote.height) &&
    remote.height >= 0 && remote.height <= MAX_HEIGHT && isHex(remote.tip, 64) && typeof remote.work === 'string' && /^\d{1,25}$/.test(remote.work), 'Invalid peer status');
  const tip = { height: remote.height, hash: remote.tip, work: BigInt(remote.work) };
  if (!preferred(tip, { hash: ledger.tip.hash, work: ledger.work })) return false;

  // Find a common ancestor without requesting the entire inventory.
  let low = 0;
  let high = Math.min(ledger.tip.height, tip.height);
  while (low < high) {
    const middle = low + Math.ceil((high - low) / 2);
    const header = await request(peer, 'blocks/' + middle, signal);
    if (header.hash === ledger.block(middle)?.hash) low = middle;
    else high = middle - 1;
  }
  const anchor = ledger.block(low)?.hash;
  if (!anchor) return false;
  const suffix = [];
  let parent = anchor;
  // Catch up in batches. A competing branch must first exceed the current branch.
  const end = Math.min(tip.height, ledger.tip.height + 64);
  for (let height = low + 1; height <= end; height++) {
    const block = await request(peer, 'blocks/' + height + '?raw=1', signal);
    failUnless(block.height === height && block.parent === parent, 'Peer chain changed during synchronization');
    suffix.push(block);
    parent = block.hash;
  }
  if (end === tip.height) failUnless(parent === tip.hash, 'Peer tip changed during synchronization');
  return ledger.adopt(low, anchor, suffix);
}

export function peerService(ledger, peers, interval) {
  const controller = new AbortController();
  const activePeers = new Set();
  let synchronizing = false;
  let outstandingRelays = 0;
  let timer;
  const offsets = new Map();

  async function retryPending(peer) {
    const pending = ledger.pendingPayments();
    if (!pending.length) return;
    const ids = await request(peer, 'mempool/ids', controller.signal);
    failUnless(Array.isArray(ids) && ids.length <= 240 && ids.every(id => isHex(id, 64)), 'Invalid peer mempool');
    const known = new Set(ids);
    const missing = pending.filter(tx => !known.has(txId(tx)));
    if (!missing.length) return;
    const start = (offsets.get(peer) ?? 0) % missing.length;
    const count = Math.min(8, missing.length);
    offsets.set(peer, start + count);
    await Promise.allSettled(Array.from({ length: count }, (_, i) =>
      request(peer, 'payments', controller.signal, missing[(start + i) % missing.length])));
  }


  async function synchronize() {
    if (synchronizing) return;
    synchronizing = true;
    try {
      for (const peer of peers) {
        if (controller.signal.aborted) break;
        try {
          await pullChain(ledger, peer, controller.signal);
          activePeers.add(peer);
          // Older peers still synchronize blocks without pending-payment inventories.
          await retryPending(peer).catch(() => {});
        } catch {
          activePeers.delete(peer);
        }
      }
    } finally {
      synchronizing = false;
    }
  }

  return {
    start() {
      if (!peers.length) return;
      timer = setInterval(synchronize, interval);
      timer.unref();
      void synchronize();
    },
    stop() {
      clearInterval(timer);
      controller.abort();
    },
    online: () => activePeers.size,
    relay(payment) {
      if (outstandingRelays >= 16 || !peers.length) return;
      outstandingRelays++;
      void Promise.allSettled(peers.map(peer =>
        request(peer, 'payments', controller.signal, payment)
      )).finally(() => { outstandingRelays--; });
    }
  };
}
