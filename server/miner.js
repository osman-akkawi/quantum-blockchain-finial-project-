import { setTimeout as pause } from 'node:timers/promises';
import { canRetryMining, mineNext } from '../shared/mining.js';
import { MAX_HEIGHT, validAddress, failUnless } from '../shared/protocol.js';

const [origin, miner, countText = '1'] = process.argv.slice(2);
const continuous = countText === '--continuous';
const count = continuous ? Infinity : Number(countText);
failUnless(origin && validAddress(miner) && (continuous || (Number.isSafeInteger(count) && count > 0 && count <= MAX_HEIGHT)),
  'Usage: npm run mine -- NODE_URL QL_ADDRESS [COUNT | --continuous]');
const node = new URL(origin);
failUnless(['http:', 'https:'].includes(node.protocol) && !node.username && !node.password, 'Use an HTTP(S) node');
const controller = new AbortController();
for (const sig of ['SIGINT', 'SIGTERM']) process.once(sig, () => controller.abort());

try {
  let done = 0;
  while (!controller.signal.aborted && done < count) {
    try {
      const block = await mineNext(node, miner, controller.signal);
      console.log('Mined block #' + block.height + ' ' + block.hash);
      done++;
      if (continuous) await pause(1000, undefined, { signal: controller.signal });
    } catch (error) {
      if (controller.signal.aborted) break;
      if (!continuous || !canRetryMining(error)) throw error;
      console.error('Retrying: ' + error.message);
      await pause(error.waitMs || 3000, undefined, { signal: controller.signal });
    }
  }
} catch (error) {
  if (!controller.signal.aborted) throw error;
}
