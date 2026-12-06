import { NETWORK, MAX_HEIGHT, failUnless } from '../shared/protocol.js';

const [sourceArg, targetArg] = process.argv.slice(2);
if (!sourceArg || !targetArg) throw new Error('Usage: npm run sync -- http://source:4173 http://target:4174');
const source = new URL(sourceArg);
const target = new URL(targetArg);

async function request(base, path, body) {
  const response = await fetch(new URL('/api/' + path, base), {
    signal: AbortSignal.timeout(10_000),
    redirect: 'error',
    ...(body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
  });
  const value = await response.json();
  failUnless(response.ok, value.error ?? 'Peer request failed');
  return value;
}

const [from, to] = await Promise.all([request(source, 'status'), request(target, 'status')]);
failUnless(from.network === NETWORK && to.network === NETWORK, 'Peer network mismatch');
failUnless([from.height, to.height].every(height => Number.isSafeInteger(height) && height >= 0 && height <= MAX_HEIGHT), 'Invalid peer height');
failUnless(from.height >= to.height, 'Source peer is behind target');
const anchor = await request(source, 'blocks/' + to.height + '?raw=1');
failUnless(anchor.hash === to.tip, 'Peers have divergent histories');
for (let height = to.height + 1; height <= from.height; height++) {
  const block = await request(source, 'blocks/' + height + '?raw=1');
  await request(target, 'blocks', block);
}
console.log('Target verified through block #' + from.height);
