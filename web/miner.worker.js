import { canRetryMining, mineNext } from '../shared/mining.js';
self.onmessage = async ({ data: address }) => {
  const signal = new AbortController().signal;
  while (true) {
    let delay = 1000;
    try {
      const block = await mineNext(self.location.origin, address, signal);
      self.postMessage({ status: 'Mined block #' + block.height });
    } catch (error) {
      if (!canRetryMining(error)) {
        self.postMessage({ error: error.message });
        return;
      }
      self.postMessage({ status: 'Retrying connection · ' + error.message });
      delay = error.waitMs || 3000;
    }
    await new Promise(resolve => setTimeout(resolve, delay));
  }
};
