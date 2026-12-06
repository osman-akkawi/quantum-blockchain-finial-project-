import { DatabaseSync } from 'node:sqlite';
import { mkdirSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

export function openStore(directory, initialize) {
  mkdirSync(directory, { recursive: true, mode: 0o700 });
  const db = new DatabaseSync(join(directory, 'ledger.sqlite'));
  try {
    db.exec('PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL;');
    db.exec('CREATE TABLE IF NOT EXISTS blocks(height INTEGER PRIMARY KEY, body TEXT NOT NULL)');
    db.exec('CREATE TABLE IF NOT EXISTS pending(sender TEXT PRIMARY KEY, body TEXT NOT NULL)');
    db.exec('CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY)');
    if (!db.prepare("SELECT key FROM metadata WHERE key = 'initialized'").get()) {
      const files = readdirSync(directory).filter(name => /^\d{6}\.json$/.test(name)).sort();
      const legacy = files.map(name => {
        const block = JSON.parse(readFileSync(join(directory, name), 'utf8'));
        if (name !== String(block.height).padStart(6, '0') + '.json') throw new Error('Block filename mismatch');
        return block;
      });
      initialize(legacy);
      commit(0, legacy);
    } else {
      const rows = db.prepare('SELECT body FROM blocks ORDER BY height').iterate();
      initialize((function* () {
        for (const row of rows) yield JSON.parse(row.body);
      })());
    }
    return {
      commit,
      block: height => {
        const row = db.prepare('SELECT body FROM blocks WHERE height = ?').get(height);
        return row ? JSON.parse(row.body) : undefined;
      },
      queued: () => db.prepare('SELECT body FROM pending ORDER BY rowid').all().map(row => JSON.parse(row.body)),
      enqueue: (sender, tx) => db.prepare('INSERT INTO pending VALUES (?, ?)').run(sender, JSON.stringify(tx)),
      close: () => db.close()
    };
  } catch (error) {
    db.close();
    throw error;
  }

  function commit(ancestor, suffix, expected, pending = new Map()) {
    db.exec('BEGIN IMMEDIATE');
    try {
      if (expected) {
        const row = db.prepare('SELECT height, body FROM blocks ORDER BY height DESC LIMIT 1').get();
        if ((row?.height ?? 0) !== expected.height || (row && JSON.parse(row.body).hash !== expected.hash)) {
          throw new Error('Ledger updated by another process. Restart this node with its own data directory.');
        }
      }
      db.prepare('DELETE FROM blocks WHERE height > ?').run(ancestor);
      const insert = db.prepare('INSERT INTO blocks VALUES (?, ?)');
      for (const block of suffix) insert.run(block.height, JSON.stringify(block));
      db.exec('DELETE FROM pending');
      const enqueue = db.prepare('INSERT INTO pending VALUES (?, ?)');
      for (const [sender, tx] of pending) enqueue.run(sender, JSON.stringify(tx));
      db.exec("INSERT OR IGNORE INTO metadata VALUES ('initialized'); COMMIT");
    } catch (error) {
      db.exec('ROLLBACK');
      throw error;
    }
  }
}
