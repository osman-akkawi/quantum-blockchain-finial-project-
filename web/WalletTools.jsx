import React, { useEffect, useRef, useState } from 'react';
import { hex } from '../shared/protocol.js';

export function WalletTools({ wallet }) {
  const [showPublic, setShowPublic] = useState(false);
  const [showPrivate, setShowPrivate] = useState(false);
  const [running, setRunning] = useState(false);
  const [message, setMessage] = useState('');
  const active = useRef(null);
  useEffect(() => () => { active.current?.terminate(); }, []);
  useEffect(() => {
    if (!showPrivate) return;
    const hide = () => setShowPrivate(false);
    const timer = setTimeout(hide, 30000);
    window.addEventListener('blur', hide);
    return () => { clearTimeout(timer); window.removeEventListener('blur', hide); };
  }, [showPrivate]);

  function stop(status) {
    active.current?.terminate();
    active.current = null;
    setRunning(false);
    setMessage(status);
  }
  function start() {
    if (active.current) return;
    try {
      const worker = new Worker(new URL('./miner.worker.js', import.meta.url), { type: 'module' });
      active.current = worker;
      worker.onmessage = ({ data }) => data.error ? stop(data.error) : setMessage(data.status);
      worker.onerror = () => stop('Mining worker failed to start or stopped unexpectedly');
      worker.postMessage(wallet.address);
      setRunning(true);
      setMessage('Mining to the current receiving address');
    } catch (error) { stop(error.message); }
  }

  return <div className="columns">
    <section className="panel spaced"><h2>Wallet keys</h2>
      <button className="ghost" onClick={() => setShowPublic(!showPublic)}>{showPublic ? 'Hide public key' : 'Show public key'}</button>
      {showPublic && <label>ML-DSA-65 public signing key<textarea readOnly value={wallet.publicKey}/></label>}
      <p>Anyone holding the private signing key can spend funds from this address. Use your encrypted backup for recovery.</p>
      <button className="ghost" onClick={() => setShowPrivate(!showPrivate)}>{showPrivate ? 'Hide private key' : 'Reveal private signing key'}</button>
      {showPrivate && <label>ML-DSA-65 private signing key<textarea readOnly spellCheck={false} value={hex(wallet.signing.secretKey)}/></label>}
    </section>
    <section className="panel spaced"><h2>Continuous mining</h2>
      <p>Earn test rewards at this address while this wallet screen is open. Closing it stops the miner.</p>
      <button className="primary" onClick={running ? () => stop('Mining stopped') : start}>{running ? 'Stop mining' : 'Start mining'}</button>
      {message && <p aria-live="polite">{message}</p>}
    </section>
  </div>;
}
