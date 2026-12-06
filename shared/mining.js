import { NETWORK, digest, txId } from './protocol.js';

export function findWork(template, attempts = 100_000) {
  const header = [
    'block/v2', NETWORK, template.height, template.parent, template.time,
    template.miner, template.difficulty, template.transactions.map(txId), 0
  ];
  const start = template.nonce ?? 0;
  const prefix = '0'.repeat(template.difficulty);
  for (let nonce = start; nonce < start + attempts; nonce++) {
    header[8] = nonce;
    const hash = digest(header);
    if (hash.startsWith(prefix)) return { ...template, nonce, hash };
  }
  return null;
}

// Only the public payout address is needed by the mining client.
export async function mineNext(origin, miner, signal) {
  async function request(path, body) {
    const response = await fetch(new URL('/api/' + path, origin), {
      redirect: 'error', signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]),
      ...(body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
    });
    const value = await response.json();
    if (!response.ok) {
      const error = new Error(value.error ?? 'Node rejected the request');
      error.retryable = response.status === 429 || response.status >= 500 || value.error === 'Unexpected block position';
      error.waitMs = Math.min(60000, Math.max(1000, Number(response.headers.get('retry-after') || 1) * 1000));
      throw error;
    }
    return value;
  }
  const { network, template } = await request('mining/template?miner=' + encodeURIComponent(miner));
  if (network !== NETWORK || template?.miner !== miner) throw new Error('Template network or payout address mismatch');
  let block;
  while (!block) {
    signal.throwIfAborted();
    block = findWork(template);
    if (!block) {
      template.nonce += 100000;
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  }
  const result = await request('blocks', block);
  if (result.hash !== block.hash) throw new Error('Node acknowledged a different block hash');
  return { height: block.height, hash: block.hash };
}

export const canRetryMining = error =>
  error.retryable || error.name === 'TimeoutError' || error instanceof TypeError;
