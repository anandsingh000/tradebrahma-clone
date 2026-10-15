import { useEffect, useState } from 'react';
import { connectOnline, disconnectOnline, getOnlineState, startUpstoxOAuth, type OnlineState } from './api';

const empty = { access_token: '', token: '', api_key: '', client_id: '', instrument_key: '', exchange: 'NSE', symbol_token: '', exchange_segment: 'NSE_EQ', security_id: '', client_secret: '', redirect_uri: 'http://127.0.0.1:8797/oauth/upstox/callback' };
type Fields = typeof empty;

const safe = (value: string) => value.trim().length > 0 && value.length <= 8192 && !/[\u0000-\u001f]/.test(value);

export default function ConnectionSettingsPanel() {
  const [provider, setProvider] = useState<'UPSTOX' | 'ANGEL_ONE' | 'DHANHQ' | 'SHOONYA'>('UPSTOX');
  const [fields, setFields] = useState<Fields>(empty);
  const [state, setState] = useState<OnlineState | null>(null);
  const [query, setQuery] = useState('');
  const [instrumentResults, setInstrumentResults] = useState<Array<{ symbol: string; name: string; exchange: string; token: string; expiry?: string; strike?: string }>>([]);
  const [searchMessage, setSearchMessage] = useState('Search the official Angel instrument master.');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('API credentials are session-only. They are cleared from this form after connection attempts.');

  const refresh = () => { getOnlineState().then(setState).catch(() => setNotice('Online state unavailable. Start the backend and retry.')); };
  useEffect(() => { refresh(); }, []);
  useEffect(() => {
    if (provider !== 'ANGEL_ONE' || query.trim().length < 2) { setInstrumentResults([]); return; }
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setSearchMessage('Searching official instrument master…');
      try {
        const response = await fetch(`/api/instruments?${new URLSearchParams({ q: query.trim(), exchange: fields.exchange })}`, { signal: controller.signal, cache: 'no-store' });
        const data = await response.json();
        if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Search failed.');
        setInstrumentResults(Array.isArray(data.instruments) ? data.instruments : []);
        setSearchMessage(data.instruments?.length ? 'Select the official exchange/token pair below.' : 'No official instrument matched.');
      } catch (cause) { if (!controller.signal.aborted) setSearchMessage(cause instanceof Error ? cause.message : 'Instrument search failed.'); }
    }, 350);
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [provider, query, fields.exchange]);
  const set = (key: keyof Fields, value: string) => setFields(current => ({ ...current, [key]: value }));
  const clear = () => setFields(empty);
  const connect = async () => {
    setBusy(true); setNotice('Sending credentials to the local backend for a read-only quote test…');
    try {
      const payload: Record<string, string> = provider === 'UPSTOX' ? { provider, access_token: fields.access_token, instrument_key: fields.instrument_key } : provider === 'ANGEL_ONE' ? { provider, token: fields.token, api_key: fields.api_key, client_id: fields.client_id, exchange: fields.exchange, symbol_token: fields.symbol_token } : { provider, access_token: fields.access_token, client_id: fields.client_id, exchange_segment: fields.exchange_segment, security_id: fields.security_id };
      const response = await connectOnline(payload);
      setState(response.state); setNotice('Online quote connected. No broker order API is called; paper orders use refreshed quotes.'); clear();
    } catch (cause) { setNotice(cause instanceof Error ? cause.message : 'Online connection failed.'); refresh(); }
    finally { setBusy(false); }
  };
  const oauth = async () => {
    if (![fields.client_id, fields.client_secret, fields.redirect_uri].every(safe)) { setNotice('Enter Upstox client ID, client secret, and a localhost redirect URI.'); return; }
    try { const response = await startUpstoxOAuth({ client_id: fields.client_id, client_secret: fields.client_secret, redirect_uri: fields.redirect_uri, instrument_key: fields.instrument_key }); setNotice('Opening official Upstox OAuth authorization…'); window.location.assign(response.url); } catch (cause) { setNotice(cause instanceof Error ? cause.message : 'Could not start Upstox OAuth.'); }
  };
  const disconnect = async () => { setBusy(true); try { const response = await disconnectOnline(); setState(response.state); clear(); setNotice('Disconnected. Server memory and this form were cleared.'); } catch (cause) { setNotice(cause instanceof Error ? cause.message : 'Disconnect failed.'); } finally { setBusy(false); } };
  return <div className="connection-panel">
    <div className="lab-banner"><div><strong>ONLINE DATA / API CONFIGURATION</strong><p>Read-only quote connection for online paper trading. Never paste secrets into source code, screenshots, or chat.</p></div><span className="badge">SESSION ONLY</span></div>
    <div className="connection-feedback" role="status"><strong>{state?.status ?? 'CHECKING'}</strong><p>{state?.message ?? notice}</p>{state?.quote && <p>{state.quote.provider} · {state.quote.symbol} · LTP ₹{state.quote.ltp.toLocaleString('en-IN')} · received {new Date(state.quote.receivedAt).toLocaleTimeString('en-IN')}</p>}</div>
    <div className="connection-fields"><label>Provider<select value={provider} onChange={event => { setProvider(event.target.value as typeof provider); clear(); }}><option value="UPSTOX">Upstox</option><option value="ANGEL_ONE">Angel One SmartAPI</option><option value="DHANHQ">DhanHQ</option><option value="SHOONYA">Shoonya · adapter pending</option></select></label>
      {provider === 'UPSTOX' && <>
        <label>Upstox daily access token<input type="password" autoComplete="off" value={fields.access_token} onChange={event => set('access_token', event.target.value)} placeholder="Paste current access token" /></label>
        <label>Upstox instrument key<input value={fields.instrument_key} onChange={event => set('instrument_key', event.target.value)} placeholder="NSE_EQ|INE002A01018" /></label>
        <details><summary>OAuth login (optional)</summary><div className="connection-fields"><label>Client ID<input autoComplete="off" value={fields.client_id} onChange={event => set('client_id', event.target.value)} /></label><label>Client secret<input type="password" autoComplete="off" value={fields.client_secret} onChange={event => set('client_secret', event.target.value)} /></label><label>Registered localhost redirect URI<input value={fields.redirect_uri} onChange={event => set('redirect_uri', event.target.value)} /></label><button type="button" onClick={oauth} disabled={busy}>Login with Upstox OAuth</button></div></details>
      </>}
      {provider === 'ANGEL_ONE' && <>
        <label>Angel JWT / access token<input type="password" autoComplete="off" value={fields.token} onChange={event => set('token', event.target.value)} /></label><label>Angel API key<input type="password" autoComplete="off" value={fields.api_key} onChange={event => set('api_key', event.target.value)} /></label><label>Angel client code<input type="password" autoComplete="off" value={fields.client_id} onChange={event => set('client_id', event.target.value)} /></label><label>Exchange<select value={fields.exchange} onChange={event => { set('exchange', event.target.value); setQuery(''); }}><option>NSE</option><option>NFO</option><option>BSE</option><option>BFO</option><option>MCX</option></select></label><label>Search official instrument<input type="search" maxLength={64} value={query} onChange={event => setQuery(event.target.value)} placeholder="Symbol or company name" /></label><p role="status">{searchMessage}</p><div className="instrument-results">{instrumentResults.map(item => <button type="button" key={`${item.exchange}:${item.token}`} onClick={() => { set('exchange', item.exchange); set('symbol_token', item.token); setQuery(item.symbol); setSearchMessage(`Selected ${item.symbol} · ${item.name} · ${item.exchange} / ${item.token}`); }}>{item.symbol} · {item.name} · {item.exchange} / {item.token}{item.expiry ? ` · expiry ${item.expiry}` : ''}{item.strike ? ` · strike ${item.strike}` : ''}</button>)}</div><label>Official symbol token<input inputMode="numeric" value={fields.symbol_token} onChange={event => set('symbol_token', event.target.value)} placeholder="Use official instrument master token" /></label>
      </>}
      {provider === 'DHANHQ' && <><label>DhanHQ access token<input type="password" autoComplete="off" value={fields.access_token} onChange={event => set('access_token', event.target.value)} /></label><label>DhanHQ client ID<input type="password" autoComplete="off" value={fields.client_id} onChange={event => set('client_id', event.target.value)} /></label><label>Exchange segment<input value={fields.exchange_segment} onChange={event => set('exchange_segment', event.target.value)} placeholder="NSE_EQ" /></label><label>Security ID<input inputMode="numeric" value={fields.security_id} onChange={event => set('security_id', event.target.value)} /></label></>}
      {provider === 'SHOONYA' && <div className="callout"><strong>Shoonya adapter pending</strong><p>The API/token section is reserved, but no unverified Shoonya network call is enabled in this release.</p></div>}
      <div className="connection-actions"><button type="button" onClick={connect} disabled={busy || provider === 'SHOONYA'}>{busy ? 'Connecting…' : 'Connect / test online quote'}</button><button type="button" onClick={disconnect} disabled={busy}>Disconnect and clear</button></div>
    </div>
    <p className="source">{notice} Online paper trading is simulated locally; no live order placement is implemented.</p>
  </div>;
}
