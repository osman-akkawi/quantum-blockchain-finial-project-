import { createServer } from 'node:http';
import { createServer as createSecureServer } from 'node:https';
import { createReadStream, existsSync, readFileSync, statSync } from 'node:fs';
import { resolve, extname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Ledger } from './ledger.js';
import { peerService, parsePeers } from './peers.js';
import { NETWORK, MIN_FEE, subsidy, MAX_HEIGHT, address, failUnless, isHex, txId } from '../shared/protocol.js';

const dist = fileURLToPath(new URL('../dist', import.meta.url));
const types = { '.html': 'text/html;charset=utf-8', '.css': 'text/css;charset=utf-8', '.js': 'text/javascript;charset=utf-8' };

function send(res, code, value) {
  res.writeHead(code, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(value));
}

const MAX_BODY_BYTES = 420_000;

function publicPayment(tx) {
  return { id: txId(tx), from: address(tx.publicKey), to: tx.to, amount: tx.amount, fee: tx.fee, encryptedMemo: tx.memo !== null };
}

async function input(req) {
  failUnless(req.headers['content-type']?.split(';')[0] === 'application/json', 'Expected JSON');
  const parts = [];
  let size = 0;
  for await (const part of req.iterator({ destroyOnReturn: false })) {
    size += part.length;
    if (size > MAX_BODY_BYTES) {
      req.resume();
      throw Object.assign(new Error('Request exceeds size limit'), { status: 413 });
    }
    parts.push(part);
  }
  return JSON.parse(Buffer.concat(parts).toString());
}

export function createApp({ file, demoMining = true, peers = [], peerInterval = 5000, serveWallet = true, writesPerClient = 120, totalWrites = 600, tls } = {}) {
  const configured = parsePeers(peers);
  const ledger = new Ledger(file);
  const network = peerService(ledger, configured, peerInterval);
  let lastMine = 0;
  let writeWindow = 0;
  let writes = 0;
  const clientWrites = new Map();

  const listen = tls ? createSecureServer : createServer;
  const app = listen({ ...tls, requestTimeout: 15000, headersTimeout: 10000, keepAliveTimeout: 5000 }, async (req, res) => {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
    try {
      const url = new URL(req.url, 'http://localhost');
      const path = url.pathname;
      if (req.method === 'GET') {
        if (path === '/api/mempool/ids') return send(res, 200, ledger.pendingPayments().map(txId));
        if (path === '/api/health') return send(res, 200, { ready: true, network: NETWORK, height: ledger.tip.height });
        if (path === '/api/status') return send(res, 200, {
          network: NETWORK, height: ledger.tip.height, tip: ledger.tip.hash, pending: ledger.pendingCount, work: String(ledger.work), minFee: MIN_FEE, reward: subsidy(ledger.tip.height + 1), demoMining, peersOnline: network.online()
        });
        if (path === '/api/chain/hashes') return send(res, 200, { network: NETWORK, hashes: ledger.hashes() });
        if (path === '/api/mining/template') {
          return send(res, 200, { network: NETWORK, template: ledger.template(url.searchParams.get('miner')) });
        }
        if (path === '/api/blocks') {
          const before = Number(url.searchParams.get('before') ?? (ledger.tip.height + 1));
          failUnless(Number.isSafeInteger(before) && before >= 0 && before <= MAX_HEIGHT + 1, 'Invalid block cursor');
          return send(res, 200, ledger.summaries(before));
        }
        if (path.startsWith('/api/transactions/')) {
          const id = path.split('/').at(-1);
          failUnless(isHex(id, 64), 'Invalid transaction id');
          const tx = ledger.transaction(id);
          if (!tx) return send(res, 404, { error: 'Confirmed payment not found' });
          return send(res, 200, { ...publicPayment(tx.payment), height: tx.height, block: tx.block,
            confirmations: ledger.tip.height - tx.height + 1 });
        }
        if (/^\/api\/blocks\/\d+$/.test(path)) {
          const block = ledger.block(Number(path.split('/').at(-1)));
          if (!block) return send(res, 404, { error: 'Block not found' });
          if (url.searchParams.get('raw') === '1') return send(res, 200, block);
          return send(res, 200, { ...block, transactions: block.transactions.map(publicPayment) });
        }
        if (path.startsWith('/api/accounts/')) {
          const account = ledger.account(path.split('/').at(-1));
          if (url.searchParams.get('view') === 'public') {
            return send(res, 200, { balance: account.balance, history: account.history.map(tx => ({
              ...publicPayment(tx), height: tx.height
            })) });
          }
          return send(res, 200, account);
        }
        const asset = path === '/' ? resolve(dist, 'index.html') : resolve(dist, '.' + path);
        if (serveWallet && asset.startsWith(dist + sep) && types[extname(asset)] && existsSync(asset) && statSync(asset).isFile()) {
          res.writeHead(200, { 'Content-Type': types[extname(asset)] });
          return createReadStream(asset).pipe(res);
        }
      }
      const writeRoute = path === '/api/payments' || path === '/api/blocks' || (path === '/api/mine' && demoMining);
      if (req.method === 'POST' && writeRoute) {
        req.setTimeout(10000, () => req.destroy());
        const minute = Math.floor(Date.now() / 60000);
        if (writeWindow !== minute) {
          writeWindow = minute;
          writes = 0;
          clientWrites.clear();
        }
        // Use the connection address. Client-supplied forwarding headers cannot create new quotas.
        const client = req.socket.remoteAddress;
        const used = clientWrites.get(client) ?? 0;
        if (used >= writesPerClient || writes >= totalWrites) {
          res.setHeader('Retry-After', 60 - Math.floor(Date.now() / 1000) % 60);
          return send(res, 429, { error: 'Node write request limit reached' });
        }
        clientWrites.set(client, used + 1);
        writes++;
        if (Number(req.headers['content-length']) > MAX_BODY_BYTES) {
          res.setHeader('Connection', 'close');
          return send(res, 413, { error: 'Request exceeds size limit' });
        }
        const origin = req.headers.origin;
        if (origin) failUnless(new URL(origin).host === req.headers.host, 'Origin mismatch');
        if (path === '/api/payments') {
          const payment = await input(req);
          const before = ledger.pendingCount;
          const id = ledger.submit(payment);
          if (ledger.pendingCount > before) network.relay(payment);
          return send(res, 202, { id });
        }
        if (path === '/api/blocks') return send(res, 201, { hash: ledger.append(await input(req)).hash });
        if (path === '/api/mine' && demoMining) {
          const { address: miner } = await input(req);
          if (Date.now() - lastMine < 750) return send(res, 429, { error: 'Wait a moment before mining again' });
          lastMine = Date.now();
          const block = ledger.mine(miner);
          return send(res, 201, { height: block.height, hash: block.hash });
        }
      }
      send(res, 404, { error: 'Route not found' });
    } catch (error) {
      if (!res.headersSent && !res.destroyed) {
        if (error.status === 413) res.setHeader('Connection', 'close');
        if (error.code?.startsWith('ERR_SQLITE')) {
          console.error(error);
          return send(res, 503, { error: 'Ledger storage temporarily unavailable' });
        }
        send(res, error.status ?? 400, { error: error instanceof SyntaxError ? 'Malformed JSON' : error.message });
      }
    }
  });
  app.once('listening', () => network.start());
  app.once('close', () => { network.stop(); ledger.close(); });
  return app;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const host = process.env.HOST || '127.0.0.1';
  const port = Number(process.env.PORT || 4173);
  const keyPath = process.env.TLS_KEY_FILE;
  const certPath = process.env.TLS_CERT_FILE;
  failUnless(Boolean(keyPath) === Boolean(certPath), 'Set both TLS_KEY_FILE and TLS_CERT_FILE');
  const tls = keyPath ? { key: readFileSync(keyPath), cert: readFileSync(certPath) } : undefined;
  const app = createApp({ tls, file: process.env.LEDGER_DIR || 'data/testnet-3/blocks', demoMining: process.env.DEMO_MINING !== '0', serveWallet: process.env.SERVE_WALLET !== '0',
    peers: (process.env.PEERS ?? '').split(',').map(value => value.trim()).filter(Boolean) })
    .listen(port, host, () => console.log(`Quantum Ledger available at ${tls ? 'https' : 'http'}://${host}:${port}`));
  for (const signal of ['SIGTERM', 'SIGINT']) process.once(signal, () => {
    app.close();
    setTimeout(() => app.closeAllConnections(), 5000).unref();
  });
}
