import { spawn } from 'node:child_process';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const base = Number(process.env.BASE_PORT || 4173);
if (!Number.isInteger(base) || base < 1024 || base > 65533) throw new Error('Choose a base port from 1024 to 65533');
const urls = Array.from({length: 3}, (_, i) => 'http://127.0.0.1:' + (base + i));
const workers = new Set();
let stopping = false;
function stop(code) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of workers) child.kill();
}
for (const signal of ['SIGINT', 'SIGTERM']) process.once(signal, () => stop(0));
for (const [index, url] of urls.entries()) {
  const peers = urls.filter(other => other !== url).join(',');
  const child = spawn(process.execPath, ['server/http.js'], { stdio: 'inherit', env: {
    ...process.env, HOST: '127.0.0.1', PORT: String(base + index), PEERS: peers,
    LEDGER_DIR: join(process.env.LAPTOP_DATA || 'data/testnet-3/laptop', 'node-' + (index + 1)),
    DEMO_MINING: index === 0 ? '1' : '0'
  }});
  workers.add(child);
  child.once('error', () => stop(1));
  child.once('exit', () => {
    workers.delete(child);
    if (!stopping) stop(1);
  });
}
try {
  let ready = false;
  for (let attempt = 0; attempt < 60 && !stopping; attempt++) {
    const checks = await Promise.allSettled(urls.map(async url => {
      const response = await fetch(url + '/api/status', { signal: AbortSignal.timeout(1000) });
      return response.ok && (await response.json()).peersOnline === 2;
    }));
    ready = checks.every(check => check.status === 'fulfilled' && check.value);
    if (ready) break;
    await delay(250);
  }
  if (!stopping && !ready) throw new Error('The three nodes could not connect. Check for port conflicts.');
  if (ready) console.log('Wallet and mining: ' + urls[0] + '\nReplicas: ' + urls.slice(1).join(', ') + '\nPress Ctrl+C to stop all three nodes.');
} catch (error) {
  console.error(error.message);
  stop(1);
}
