import { useEffect, useState } from 'react';
import { getMoneyMindUpstoxState, type OnlineState } from './api';

type MoneyMindUpstoxState = OnlineState & { mode?: string; quoteCount?: number };

export default function MoneyMindUpstoxPanel() {
  const [state, setState] = useState<MoneyMindUpstoxState | null>(null);
  const [notice, setNotice] = useState('Checking the server-managed Upstox data feed…');

  const refresh = () => {
    setNotice('Refreshing server-managed Upstox status…');
    void getMoneyMindUpstoxState()
      .then(next => { setState(next); setNotice(next.message); })
      .catch(() => setNotice('Upstox connection state is unavailable.'));
  };

  useEffect(() => { refresh(); }, []);

  const connected = state?.status === 'CONNECTED';
  const configured = Boolean(state?.provider || state?.mode);
  return <section className="mm-upstox-panel" aria-labelledby="mm-upstox-title">
    <div className="mm-upstox-heading">
      <div><span className="mm-eyebrow">SERVER-MANAGED LIVE DATA</span><h2 id="mm-upstox-title">Upstox Analytics</h2></div>
      <span className={`mm-upstox-status ${connected ? 'connected' : state?.status === 'ERROR' ? 'error' : ''}`}>● {state?.status ?? 'CHECKING'}</span>
    </div>
    <p className="mm-upstox-copy">Upstox is configured only in the deployment environment. The Analytics Token is never requested in this webpage, never stored in browser storage, and never returned by the API.</p>
    <div className="mm-upstox-feedback" role="status"><strong>{connected ? 'Live quotes are enabled for all users.' : configured ? state?.message : 'Server token is not configured yet.'}</strong><span>{notice}</span>{connected && <span>{state?.quoteCount ?? 0} live instruments cached · last update {state?.lastUpdate ? new Date(state.lastUpdate).toLocaleTimeString('en-IN') : '—'}</span>}</div>
    {!connected && <p className="mm-upstox-footnote">Administrator action required: set <code>UPSTOX_ANALYTICS_TOKEN</code> as a secret environment variable in Render, then redeploy or restart the service.</p>}
    <div className="mm-upstox-actions"><button type="button" className="mm-secondary-button" onClick={refresh}>↻ Refresh server status</button></div>
    <p className="mm-upstox-footnote">Read-only market data only. No token input or live order route is exposed to users.</p>
  </section>;
}
