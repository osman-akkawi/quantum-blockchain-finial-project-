import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { validAddress } from '../shared/protocol.js';
import { createWallet, restoreWallet, backupWallet, signPayment, encryptMemo, decryptMemo, destroyWallet, receivingWallet } from '../shared/wallet.js';
import './style.css';
import { WalletTools } from './WalletTools.jsx';

const dimensions = [
  ['Knowledge', 'Your passphrase unlocks the encrypted backup on this device.'],
  ['Temporal', 'Each signed payment expires at a fixed block height.'],
  ['Network', 'The signed payload identifies the network to prevent cross-network replay.'],
  ['Behavioral', 'You review the payment on-device before signing.'],
  ['Contextual', 'The signature binds the recipient, amount, nonce and encrypted memo.']
];
const tabs = ['Overview', 'Wallet', 'Explorer', 'Security'];
const units = n => Number(n ?? 0).toLocaleString('en-US');
const short = s => s ? s.slice(0, 12) + '…' + s.slice(-5) : '—';

async function api(path, body) {
  const response = await fetch('/api/' + path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function download(name, content) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(content, null, 2)], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function readJson(file) {
  if (!file || file.size > 30_000) throw new Error('Choose a valid JSON file under 30 KB');
  return JSON.parse(await file.text());
}

function App() {
  const [tab, setTab] = useState('Overview');
  const [rootWallet, setRootWallet] = useState(null);
  const [wallet, setWallet] = useState(null);
  const [activeNumber, setActiveNumber] = useState(null);
  const [receiveNumber, setReceiveNumber] = useState('1');
  const [network, setNetwork] = useState(null);
  const [account, setAccount] = useState(null);
  const [blocks, setBlocks] = useState([]);
  const [selected, setSelected] = useState(null);
  const [foundPayment, setFoundPayment] = useState(null);
  const [foundAccount, setFoundAccount] = useState(null);
  const [search, setSearch] = useState('');
  const [olderBlocks, setOlderBlocks] = useState(null);
  const [backupFile, setBackupFile] = useState(null);
  const [password, setPassword] = useState('');
  const [to, setTo] = useState('');
  const [amount, setAmount] = useState('');
  const [memo, setMemo] = useState('');
  const [contactFile, setContactFile] = useState(null);
  const [review, setReview] = useState(null);
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);

  async function refresh(active = wallet) {
    const [status, rows, balance] = await Promise.all([
      api('status'), api('blocks'), active ? api('accounts/' + active.address) : null
    ]);
    setNetwork(status);
    setBlocks(rows);
    setAccount(balance);
  }

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [status, rows, balance] = await Promise.all([
          api('status'), api('blocks'), wallet ? api('accounts/' + wallet.address) : null
        ]);
        if (active) {
          setNetwork(status);
          setBlocks(rows);
          setAccount(balance);
        }
      } catch {
        if (active) setNetwork(null);
      }
    }
    load();
    const timer = setInterval(load, 4000);
    return () => { active = false; clearInterval(timer); };
  }, [wallet]);

  async function run(operation) {
    if (busy) return;
    setBusy(true);
    setMessage(null);
    try { await operation(); }
    catch (error) { setMessage({ error: true, text: error.message }); }
    finally { setBusy(false); }
  }

  function openWallet(value) {
    setAccount(null);
    setRootWallet(value);
    setWallet(value);
    setActiveNumber(null);
    setPassword('');
    setBackupFile(null);
    setTab('Wallet');
  }

  function lock() {
    if (wallet !== rootWallet) destroyWallet(wallet);
    destroyWallet(rootWallet);
    setRootWallet(null);
    setWallet(null);
    setActiveNumber(null);
    setReceiveNumber('1');
    setAccount(null);
    setReview(null);
    setPassword('');
    setTo('');
    setAmount('');
    setMemo('');
    setContactFile(null);
    setMessage(null);
  }

  function selectReceivingWallet(number) {
    const next = number === null ? rootWallet : receivingWallet(rootWallet, number);
    if (wallet !== rootWallet) destroyWallet(wallet);
    setAccount(null);
    setWallet(next);
    setActiveNumber(number);
    setReview(null);
    setTo('');
    setAmount('');
    setMemo('');
    setContactFile(null);
  }

  function prepare(event) {
    event.preventDefault();
    run(async () => {
      setReview(null);
      if (!validAddress(to) || to === wallet.address) throw new Error('Enter a different Quantum Ledger address');
      if (!/^\d+$/.test(amount) || !Number.isSafeInteger(Number(amount)) || Number(amount) < 1) throw new Error('Enter a positive whole amount');
      if (memo && !contactFile) throw new Error('Choose the recipient’s contact card to encrypt your memo');
      const [status, fresh] = await Promise.all([api('status'), api('accounts/' + wallet.address)]);
      if (fresh.pending || Number(amount) + status.minFee > fresh.balance) throw new Error('Check your confirmed funds and pending payment');
      const encrypted = memo ? await encryptMemo(await readJson(contactFile), to, memo) : null;
      setReview({ to, amount: Number(amount), fee: status.minFee, nonce: fresh.nonce + 1, expires: status.height + 12, memo: encrypted });
    });
  }

  function submit() {
    run(async () => {
      const { id } = await api('payments', signPayment(wallet, review));
      setReview(null);
      setTo('');
      setAmount('');
      setMemo('');
      setContactFile(null);
      setMessage({ text: 'Payment pending · ' + short(id) });
      await refresh();
    });
  }

  function mine() {
    run(async () => {
      const result = await api('mine', { address: wallet.address });
      setMessage({ text: 'Block #' + result.height + ' confirmed' });
      await refresh();
    });
  }

  function viewBlock(height) {
    setTab('Explorer');
    setFoundPayment(null);
    setFoundAccount(null);
    setSelected(null);
    run(async () => setSelected(await api('blocks/' + height)));
  }

  function searchExplorer(event) {
    event.preventDefault();
    run(async () => {
      setSelected(null);
      setFoundPayment(null);
      setFoundAccount(null);
      const query = search.trim().toLowerCase();
      if (validAddress(query)) {
        setFoundAccount({ address: query, ...await api('accounts/' + query + '?view=public') });
      } else if (/^[a-f0-9]{64}$/.test(query)) {
        setFoundPayment(await api('transactions/' + query));
      } else if (/^#?\d{1,13}$/.test(query)) {
        setSelected(await api('blocks/' + Number(query.replace('#', ''))));
      } else {
        throw new Error('Enter a block height, a payment ID, or a wallet address');
      }
    });
  }

  function nav(next) {
    setMessage(null);
    if (next === 'Explorer') setOlderBlocks(null);
    setTab(next);
  }

  const blockList = list => <div className="block-list">{list.map(block =>
    <button className="block-row" key={block.hash} onClick={() => viewBlock(block.height)} disabled={busy}>
      <span className="cube">◇</span><span className="row-title"><strong>Block #{block.height}</strong>
      <small>{short(block.hash)}</small></span><span className="row-count">{block.payments} {block.payments === 1 ? 'payment' : 'payments'}</span><span aria-hidden="true">›</span>
    </button>
  )}</div>;

  return <div className="app">
    <aside className="rail">
      <a className="brand" href="/" aria-label="Quantum Ledger home"><span className="brand-mark">Q</span><span>Quantum<br/>Ledger</span></a>
      <nav aria-label="Workspace">{tabs.map((name, i) =>
        <button key={name} className={tab === name ? 'active' : ''} aria-current={tab === name ? 'page' : undefined}
          onClick={() => nav(name)}><span aria-hidden="true">{['◫', '▤', '◎', '⌘'][i]}</span>{name}</button>
      )}</nav>
      <div className="network-label"><i className={network ? 'online' : ''}/>{network ? 'Testnet online' : 'Node unavailable'}</div>
    </aside>
    <main>
      <header className="top"><span>Quantum Ledger <b>/</b> {tab}</span>
        <button className="ghost" disabled={busy} onClick={() => wallet ? lock() : nav('Wallet')}>{wallet ? 'Lock wallet' : 'Open wallet'}</button>
      </header>
      <div className="content">
        {message && <div className={'notice ' + (message.error ? 'error' : '')} role={message.error ? 'alert' : 'status'}>{message.text}</div>}
        {tab === 'Overview' && <>
          <section className="hero">
            <div className="orbit" aria-hidden="true"><i/><i/><i/><i/><i/></div>
            <div className="hero-copy"><p className="eyebrow"><i/> LIVE TESTNET</p><h1>Quantum Ledger</h1>
              <p>Move testnet funds with post-quantum signatures and encrypted payment memos.</p>
              <button className="primary" onClick={() => nav('Wallet')}>{wallet ? 'Go to wallet' : 'Set up wallet'} </button>
            </div>
          </section>
          <div className="metrics">
            <section><span>Block height</span><strong>{network ? units(network.height) : '—'}</strong><small>{network?.peersOnline ? network.peersOnline + ' peers reachable' : 'Confirmed blocks'}</small></section>
            <section><span>Pending payments</span><strong>{network ? units(network.pending) : '—'}</strong><small>In the mempool</small></section>
            <section><span>Signature scheme</span><strong>ML-DSA-65</strong><small>FIPS 204</small></section>
          </div>
          <section className="panel"><div className="section-title"><h2>Recent blocks</h2><button className="link" onClick={() => nav('Explorer')}>Open explorer</button></div>{blockList(blocks)}</section>
        </>}
        {tab === 'Wallet' && <>
          <div className="page-title"><h1>Wallet</h1><p>Manage your keys and send testnet funds.</p></div>
          {!wallet ? <div className="columns">
            <section className="panel spaced"><h2>Create wallet</h2><p>Your keys are generated in this browser. Export an encrypted backup before locking.</p>
              <button className="primary" disabled={busy} onClick={() => run(async () => openWallet(createWallet()))}>Create wallet</button>
            </section>
            <form className="panel spaced" onSubmit={event => { event.preventDefault(); run(async () => openWallet(await restoreWallet(await readJson(backupFile), password))); }}>
              <h2>Restore wallet</h2><label>Encrypted backup<input type="file" accept=".json" required onChange={event => setBackupFile(event.target.files[0])}/></label>
              <label>Passphrase<input type="password" value={password} required onChange={event => setPassword(event.target.value)} /></label>
              <button className="primary" disabled={busy}>Restore wallet</button>
            </form>
          </div> : <>
            <section className="balance panel"><div><p className="eyebrow">{activeNumber === null ? 'MAIN WALLET' : 'RECEIVING ADDRESS #' + activeNumber}</p><h2>{account ? units(account.balance) : '—'} <small>QL</small></h2></div>
              <div className="address"><code>{wallet.address}</code><button className="ghost" onClick={() => run(async () => {
                await navigator.clipboard.writeText(wallet.address);
                setMessage({ text: 'Address copied' });
              })}>Copy address</button></div>
              {network?.demoMining && <button className="primary" disabled={busy} onClick={mine}>Mine test block</button>}
            </section>
            <WalletTools key={wallet.address} wallet={wallet}/>
            <div className="columns">
              <section className="panel spaced">
                <h2>Send payment</h2>
                {review ? <div className="review">
                  <h3>Review payment</h3><p><strong>{units(review.amount)} QL + {units(review.fee)} QL fee</strong> to</p><code>{review.to}</code>
                  <p>Expires at block #{review.expires}. {review.memo ? 'Includes an encrypted memo.' : ''}</p>
                  <button className="primary" disabled={busy} onClick={submit}>Sign and broadcast</button>
                  <button className="ghost" disabled={busy} onClick={() => setReview(null)}>Edit payment</button>
                </div> : <form className="form-stack" onSubmit={prepare}>
                  <label>Recipient address<input value={to} required spellCheck="false" onChange={event => setTo(event.target.value.trim())} /></label>
                  <label>Amount in QL<input inputMode="numeric" value={amount} required onChange={event => setAmount(event.target.value)} /></label>
                  <label>Private memo (optional)<textarea maxLength={512} value={memo} onChange={event => setMemo(event.target.value)} /></label>
                  {memo && <label>Recipient contact card<input type="file" accept=".json" required onChange={event => setContactFile(event.target.files[0])}/></label>}
                  {account?.pending && <p className="pending">One payment awaiting confirmation.</p>}
                  <button className="primary" disabled={busy || !account || account.pending}>Review payment</button>
                </form>}
              </section>
              <div className="form-stack">
              <section className="panel spaced">
                <h2>Fresh receiving address</h2>
                <p>Use a fresh number for each payer. Your backup and that number recover the same address.</p>
                <form className="form-stack" onSubmit={event => {
                  event.preventDefault();
                  run(async () => selectReceivingWallet(Number(receiveNumber)));
                }}>
                  <label>Receiving number<input type="number" min="1" max="1000000" step="1" required
                    value={receiveNumber} onChange={event => setReceiveNumber(event.target.value)} /></label>
                  <button className="primary" disabled={busy}>Open receiving address</button>
                </form>
                {activeNumber !== null && <button className="ghost" disabled={busy}
                  onClick={() => run(async () => selectReceivingWallet(null))}>Switch to main wallet</button>}
              </section>
              <section className="panel spaced">
                <h2>Backup and contact</h2><p>Keep your encrypted backup and passphrase somewhere safe. Share your contact card so others can encrypt memos for you.</p>
                <form className="form-stack" onSubmit={event => { event.preventDefault(); run(async () => {
                  download('quantum-wallet.json', await backupWallet(rootWallet, password));
                  setPassword('');
                  setMessage({ text: 'Encrypted backup downloaded' });
                }); }}>
                  <label>Backup passphrase<input type="password" autoComplete="new-password" minLength={14} required value={password} onChange={event => setPassword(event.target.value)} /></label>
                  <button className="primary" disabled={busy}>Export encrypted backup</button>
                </form>
                <button className="ghost" onClick={() => download('quantum-contact.json', wallet.contact)}>Download contact card</button>
              </section>
              </div>
            </div>
            <section className="panel spaced"><h2>Confirmed payments</h2>
              {account?.history.length ? <ul className="payments">{account.history.map(tx => <li key={tx.id}>
                <strong>{tx.to === wallet.address ? '+' : '−'}{units(tx.amount)} QL</strong>
                <span>{short(tx.to === wallet.address ? tx.from : tx.to)} · Block #{tx.height}</span>
                {tx.memo && tx.to === wallet.address && <button className="ghost" disabled={busy} onClick={() => run(async () => {
                  setMessage({ text: 'Private memo · ' + await decryptMemo(wallet, tx) });
                })}>Decrypt memo</button>}
              </li>)}</ul> : <p>No confirmed payments yet.</p>}
            </section>
          </>}
        </>}
        {tab === 'Explorer' && <>
          <div className="page-title"><h1>Explorer</h1><p>Browse block headers and public payments.</p></div>
          <form className="panel spaced explorer-search" onSubmit={searchExplorer}>
            <label>Find a block, payment or address<input spellCheck="false" value={search} onChange={event => setSearch(event.target.value)}
              placeholder="Block height, payment ID or wallet address" required /></label>
            <button className="primary" disabled={busy}>Search</button>
          </form>
          <div className="columns explorer">
            <section className="panel">
              <div className="section-title"><h2>{olderBlocks ? 'Older blocks' : 'Recent blocks'}</h2>
                {olderBlocks && <button className="link" onClick={() => setOlderBlocks(null)}>Back to latest</button>}
              </div>
              {blockList(olderBlocks ?? blocks)}
              {(olderBlocks ?? blocks).at(-1)?.height > 0 && <div className="section-title">
                <button className="ghost" disabled={busy} onClick={() => run(async () =>
                  setOlderBlocks(await api('blocks?before=' + (olderBlocks ?? blocks).at(-1).height)))}>Older blocks</button>
              </div>}
            </section>
            <section className="panel spaced">{foundAccount ? <>
              <h2>Address details</h2><code>{foundAccount.address}</code>
              <p><strong>{units(foundAccount.balance)} QL</strong> confirmed balance</p>
              {foundAccount.history.length ? <ul className="payments">{foundAccount.history.map(tx => <li key={tx.id}>
                <strong>{tx.to === foundAccount.address ? '+' : '−'}{units(tx.amount)} QL</strong>
                <button className="link" onClick={() => viewBlock(tx.height)} disabled={busy}>Open block #{tx.height}</button>
              </li>)}</ul> : <p>No confirmed payments yet.</p>}
            </> : foundPayment ? <>
              <h2>Payment details</h2><code>{foundPayment.id}</code>
              <p><strong>{units(foundPayment.amount)} QL</strong> · {foundPayment.confirmations} confirmations at lookup</p>
              <dl><dt>From</dt><dd><code>{foundPayment.from}</code></dd>
                <dt>To</dt><dd><code>{foundPayment.to}</code></dd></dl>
              <button className="ghost" disabled={busy} onClick={() => viewBlock(foundPayment.height)}>Open block #{foundPayment.height}</button>
            </> : selected ? <>
              <h2>Block #{selected.height}</h2><code>{selected.hash}</code>
              <p>{new Date(selected.time * 1000).toLocaleString()} · Nonce {selected.nonce}</p>
              {selected.transactions.length ? <ul className="payments">{selected.transactions.map(tx => <li key={tx.id}>
                <strong>{units(tx.amount)} QL</strong><span>{short(tx.from)} to {short(tx.to)}</span>
                <code>{tx.id}</code>{tx.encryptedMemo && <span>Encrypted memo</span>}
              </li>)}</ul> : <p>No payments in this block.</p>}
            </> : <><h2>Block details</h2><p>Select a block to see its payments and hash.</p></>}</section>
          </div>
        </>}
        {tab === 'Security' && <>
          <div className="page-title"><h1>Security</h1><p>Five controls across the wallet and ledger.</p></div>
          <div className="dimensions">{dimensions.map(([title, description]) => <section className="panel spaced" key={title}>
            <h2>{title}</h2><p>{description}</p>
          </section>)}</div>
          <section className="panel spaced"><h2>Payment visibility</h2><p>Addresses, amounts and block history are public. A fresh receiving address is derived on-device without publishing its link to your main wallet. Payments between those addresses can expose that link. ML-KEM-768 and AES-256-GCM encrypt optional memos for the recipient.</p></section>
        </>}
        <footer>Quantum Ledger <span>Development testnet · Test funds only</span></footer>
      </div>
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
