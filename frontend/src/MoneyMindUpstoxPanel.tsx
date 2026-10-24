import { useEffect, useState } from 'react';
import { connectMoneyMindUpstox, disconnectMoneyMindUpstox, getMoneyMindUpstoxState, type OnlineState } from './api';

type MoneyMindUpstoxState = OnlineState & { mode?: string; quoteCount?: number };

export default function MoneyMindUpstoxPanel({ onStateChange }: { onStateChange?: () => void }) {
  const [token, setToken] = useState('');
  const [state, setState] = useState<MoneyMindUpstoxState | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('Paste the current Upstox Analytics Token to turn on live quote overlays.');

  const refresh = () => {
    void getMoneyMindUpstoxState().then(setState).catch(() => setNotice('Upstox connection state is unavailable. Start the backend and retry.'));
  };

  useEffect(() => { refresh(); }, []);

  const connect = async () => {
    if (!token.trim()) {
      setNotice('Paste the Upstox Analytics Token first.');
      return;
    }
    setBusy(true);
    setNotice('Testing the token and loading live NSE/BSE quotes…');
    try {
      const response = await connectMoneyMindUpstox(token.trim());
      setState(response.state);
      setToken('');
       setNotice('Connected. Live prices and index quotes are now enabled in Sab Ka Saath Sab Ka Vikas.');
      onStateChange?.();
    } catch (cause) {
      setNotice(cause instanceof Error ? cause.message : 'Upstox connection failed.');
      refresh();
    } finally {
      setBusy(false);
    }
  };

  const disconnect = async () => {
    setBusy(true);
    try {
      const response = await disconnectMoneyMindUpstox();
      setState(response.state);
      setNotice('Disconnected. The token was cleared from backend memory.');
      onStateChange?.();
    } catch (cause) {
      setNotice(cause instanceof Error ? cause.message : 'Could not disconnect Upstox.');
    } finally {
      setBusy(false);
    }
  };

  const connected = state?.status === 'CONNECTED';
  return <section className="mm-upstox-panel" aria-labelledby="mm-upstox-title">
    <div className="mm-upstox-heading">
      <div><span className="mm-eyebrow">LIVE MARKET DATA</span><h2 id="mm-upstox-title">Upstox Analytics Token</h2></div>
      <span className={`mm-upstox-status ${connected ? 'connected' : state?.status === 'ERROR' ? 'error' : ''}`}>● {state?.status ?? 'CHECKING'}</span>
    </div>
    <p className="mm-upstox-copy">Read-only Upstox quotes update LTP, daily change and index cards. ROE, EPS, strategy scores and other research fields stay clearly marked as local research data.</p>
    <div className="mm-upstox-feedback" role="status"><strong>{state?.message ?? notice}</strong><span>{notice}</span>{connected && <span>{state?.quoteCount ?? 0} live instruments cached · last update {state?.lastUpdate ? new Date(state.lastUpdate).toLocaleTimeString('en-IN') : '—'}</span>}</div>
    <label className="mm-upstox-token-label">Analytics Token<input type="password" autoComplete="off" value={token} onChange={event => setToken(event.target.value)} placeholder="Paste current Upstox Analytics Token" /></label>
    <div className="mm-upstox-actions"><button type="button" className="mm-primary-button" onClick={() => { void connect(); }} disabled={busy}>{busy ? 'Connecting…' : connected ? 'Reconnect / refresh quotes' : 'Connect Upstox'}</button><button type="button" className="mm-secondary-button" onClick={() => { void disconnect(); }} disabled={busy || !state || state.status === 'NOT_CONNECTED'}>Disconnect</button></div>
    <p className="mm-upstox-footnote">Session-only: the token is sent to the local backend over this app, never saved in browser storage, never shown in responses, and never used for orders.</p>
  </section>;
}
