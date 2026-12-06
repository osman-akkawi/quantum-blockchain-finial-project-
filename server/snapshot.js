import { backup, DatabaseSync } from 'node:sqlite';
import { mkdir, readFile, writeFile, unlink, rmdir, chmod, lstat, readdir } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { once } from 'node:events';
import { createReadStream } from 'node:fs';
import { createHash } from 'node:crypto';
import { Ledger } from './ledger.js';
import { failUnless } from '../shared/protocol.js';

async function fingerprint(path) {
  const hash = createHash('sha256');
  const stream = createReadStream(path);
  stream.on('data', chunk => hash.update(chunk));
  await once(stream, 'end');
  return hash.digest('hex');
}

async function readSnapshot(path) {
  const database = join(path, 'ledger.sqlite');
  failUnless((await lstat(database)).isFile(), 'Snapshot database must be a regular file');
  const db = new DatabaseSync(database, { readOnly: true });
  try {
    const check = db.prepare('PRAGMA integrity_check').all();
    failUnless(check.length === 1 && check[0].integrity_check === 'ok', 'SQLite integrity check failed');
    const statement = db.prepare('SELECT key FROM metadata WHERE key = ?');
    failUnless(statement.get('initialized'), 'Unrecognized ledger database');
    return { db, database };
  } catch (error) {
    db.close();
    throw error;
  }
}

const [action, sourceArg, targetArg] = process.argv.slice(2);
failUnless(['backup', 'restore'].includes(action) && sourceArg && targetArg,
  'Usage: npm run snapshot -- backup|restore SOURCE_DIRECTORY NEW_DESTINATION_DIRECTORY');
const source = resolve(sourceArg);
const dest = resolve(targetArg);
if (action === 'restore') {
  const entries = await readdir(source);
  failUnless(!entries.some(name => /^ledger\.sqlite-(wal|shm|journal)$/.test(name)),
    'Restore requires a sealed snapshot without SQLite sidecars');
}
const input = await readSnapshot(source);
try {
  await mkdir(dest, { mode: 0o700 });
  try {
    if (action === 'restore') {
      const expected = (await readFile(join(source, 'SHA256'), 'utf8')).trim();
      failUnless(await fingerprint(input.database) === expected, 'Snapshot checksum mismatch');
    }
    const output = join(dest, 'ledger.sqlite');
    await backup(input.db, output);
    await chmod(output, 0o600);
    const ledger = new Ledger(dest);
    const tip = ledger.tip;
    ledger.close();
    if (action === 'backup') {
      const sealed = new DatabaseSync(output);
      try { sealed.exec('PRAGMA journal_mode = DELETE;'); }
      finally { sealed.close(); }
      await writeFile(join(dest, 'SHA256'), (await fingerprint(output)) + '\n', { flag: 'wx', mode: 0o600 });
    }
    console.log(action + ' verified at block #' + tip.height + ' ' + tip.hash);
  } catch (error) {
    await Promise.allSettled(['ledger.sqlite', 'ledger.sqlite-wal', 'ledger.sqlite-shm', 'ledger.sqlite-journal', 'SHA256']
      .map(name => unlink(join(dest, name))));
    await rmdir(dest).catch(() => {});
    throw error;
  }
} finally {
  input.db.close();
}
