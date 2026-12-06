import { openStore } from './store.js';
import { findWork } from '../shared/mining.js';
import {
  GENESIS, blockWork, nextDifficulty, MAX_HEIGHT, MAX_TX, applyBlock, applyPayment, verifyPayment,
  failUnless, validAddress, txId, address
} from '../shared/protocol.js';

export class Ledger {
  #store;
  #chain = [GENESIS];
  #work = [0n];
  #accounts = new Map();
  #pending = new Map();
  #transactions = new Map();
  #history = new Map();

  constructor(file) {
    if (file) this.#store = openStore(file, blocks => {
      for (const block of blocks) {
        this.#accounts = applyBlock(this.#accounts, block, this.tip, this.now(), height => this.#chain[height]);
        this.#chain.push(this.#header(block, Boolean(file)));
        this.#work.push(this.work + blockWork(block));
        this.#index(block);
      }
    });
    if (this.#store) {
      try {
        const saved = this.#store.queued();
        failUnless(saved.length <= 240, 'Invalid saved mempool');
        for (const tx of saved) verifyPayment(tx);
        this.#pending = this.#eligible(saved, this.#accounts, this.tip.height);
        failUnless(this.#pending.size === saved.length, 'Inconsistent saved mempool');
      } catch (error) {
        this.#store.close();
        throw error;
      }
    }
  }

  close() { this.#store?.close(); }
  hashes() { return this.#chain.map(block => block.hash); }
  pendingPayments() { return [...this.#pending.values()]; }

  now() { return Math.floor(Date.now() / 1000); }
  get tip() { return this.#chain.at(-1); }
  get work() { return this.#work.at(-1); }
  get pendingCount() { return this.#pending.size; }

  block(height) {
    return height > 0 && this.#store ? this.#store.block(height) : this.#chain[height];
  }

  summaries(before = this.tip.height + 1, limit = 15) {
    const end = Math.min(before, this.#chain.length);
    return this.#chain.slice(Math.max(0, end - limit), end).reverse().map(block => this.#header(block, true));
  }

  #header(block, compact) {
    if (!compact || !block.transactions) return block;
    const { transactions, ...header } = block;
    return { ...header, payments: transactions.length };
  }

  transaction(id) {
    const at = this.#transactions.get(id);
    if (!at) return;
    const block = this.block(at.height);
    return { payment: block.transactions[at.position], height: at.height, block: block.hash };
  }

  #index(block) {
    // Group within a block so the API retains canonical transaction order at each height.
    const byAddress = new Map();
    for (const [position, payment] of block.transactions.entries()) {
      const id = txId(payment);
      const from = address(payment.publicKey);
      this.#transactions.set(id, { position, height: block.height });
      const entry = id;
      for (const wallet of [from, payment.to]) {
        if (!byAddress.has(wallet)) byAddress.set(wallet, []);
        byAddress.get(wallet).push(entry);
      }
    }
    for (const [wallet, entries] of byAddress) {
      this.#history.set(wallet, [...entries, ...(this.#history.get(wallet) ?? [])].slice(0, 25));
    }
  }

  account(wallet) {
    failUnless(validAddress(wallet), 'Invalid address');
    const account = this.#accounts.get(wallet) ?? { balance: 0, nonce: 0 };
    const history = (this.#history.get(wallet) ?? []).map(id => {
      const { payment, height } = this.transaction(id);
      return { ...payment, id, from: address(payment.publicKey), height };
    });
    return { ...account, history, pending: this.#pending.has(wallet) };
  }

  submit(tx) {
    failUnless(this.tip.height < MAX_HEIGHT, 'Testnet reached its block limit');
    verifyPayment(tx);
    const sender = address(tx.publicKey);
    const id = txId(tx);
    const existing = this.#pending.get(sender);
    if (existing && txId(existing) === id) return id;
    failUnless(!existing && this.#pending.size < 240, 'Mempool full or sender already has a pending payment');
    applyPayment(new Map(this.#accounts), tx, this.tip.height + 1);
    this.#store?.enqueue(sender, tx);
    this.#pending.set(sender, tx);
    return id;
  }

  append(block) {
    const next = applyBlock(this.#accounts, block, this.tip, this.now(), height => this.#chain[height]);
    const pending = this.#eligible(this.#pending.values(), next, block.height);
    this.#store?.commit(this.tip.height, [block], this.tip, pending);
    this.#chain.push(this.#header(block, Boolean(this.#store)));
    this.#work.push(this.work + blockWork(block));
    this.#index(block);
    this.#accounts = next;
    this.#pending = pending;
    return block;
  }

  adopt(ancestor, anchor, suffix) {
    failUnless(this.block(ancestor)?.hash === anchor, 'Local chain changed during synchronization');
    const candidate = suffix.at(-1);
    if (!candidate) return false;
    failUnless(suffix.length <= MAX_HEIGHT - ancestor, 'Candidate exceeds the height limit');

    const now = this.now();
    const prefix = this.#chain.slice(0, ancestor + 1);
    const extension = ancestor === this.tip.height;
    const nextWork = this.#work.slice(0, ancestor + 1);
    let state = extension ? this.#accounts : new Map();
    let previous = extension ? this.tip : GENESIS;
    const startHeight = extension ? ancestor + 1 : 1;
    for (let height = startHeight; height <= candidate.height; height++) {
      const block = height <= ancestor ? this.block(height) : suffix[height - ancestor - 1];
      state = applyBlock(state, block, previous, now, index =>
        index <= ancestor ? prefix[index] : suffix[index - ancestor - 1]);
      if (height > ancestor) nextWork.push(nextWork.at(-1) + blockWork(block));
      previous = block;
    }
    if (!preferred({ hash: candidate.hash, work: nextWork.at(-1) }, { hash: this.tip.hash, work: this.work })) return false;
    const orphaned = this.#chain.slice(ancestor + 1).flatMap(block => this.block(block.height).transactions);
    const pending = this.#eligible([...orphaned, ...this.#pending.values()], state, candidate.height);
    this.#store?.commit(ancestor, suffix, this.tip, pending);
    this.#chain = [...prefix, ...suffix.map(block => this.#header(block, Boolean(this.#store)))];
    this.#work = nextWork;
    if (!extension) {
      this.#history.clear();
      this.#transactions.clear();
    }
    for (const block of extension ? suffix : this.#chain) this.#index(this.block(block.height));
    this.#accounts = state;
    this.#pending = pending;
    return true;
  }

  #eligible(candidates, accounts, height) {
    const pending = new Map();
    for (const tx of candidates) {
      if (height >= MAX_HEIGHT || pending.size >= 240) break;
      const sender = address(tx.publicKey);
      if (pending.has(sender)) continue;
      try {
        applyPayment(new Map(accounts), tx, height + 1);
        pending.set(sender, tx);
      } catch {
        // Already confirmed, expired or incompatible with the current chain.
      }
    }
    return pending;
  }

  template(miner) {
    failUnless(validAddress(miner), 'Invalid mining address');
    failUnless(this.tip.height < MAX_HEIGHT, 'Testnet reached its block limit');
    return {
      height: this.tip.height + 1, parent: this.tip.hash, time: Math.max(this.now(), this.tip.time),
      difficulty: nextDifficulty(this.tip, height => this.block(height)),
      miner, transactions: this.pendingPayments().sort((a, b) => b.fee - a.fee).slice(0, MAX_TX), nonce: 0
    };
  }

  mine(miner) {
    const block = findWork(this.template(miner));
    failUnless(block, 'Mining attempt exhausted. Retry in a moment.');
    return this.append(block);
  }
}

export function preferred(candidate, current) {
  return candidate.work > current.work ||
    (candidate.work === current.work && candidate.hash < current.hash);
}
