import React, { useEffect, useState, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { brokers, initialPanels, loadLayouts, loadPreferences, modules, placePanel, readStored, validatePanels, type PanelId, type PanelState } from './workspace';
import OptionChainPanel from './OptionChainPanel';
import PaperTradingPanel from './PaperTradingPanel';
import ResearchPanel from './ResearchPanel';
import OnlinePaperPanel from './OnlinePaperPanel';
import ConnectionSettingsPanel from './ConnectionSettingsPanel';
import MoneyMindCloneApp from './MoneyMindCloneApp';
import './styles.css';

function useTransport(retry: number) {
  const [http, setHttp] = useState('Checking');
  const [ws, setWs] = useState('Checking');
  const [message, setMessage] = useState('Paper lab is local-only; no broker adapter is connected.');
  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 8000);
    let alive = true;
    const accept = (data: unknown) => {
      if (data && typeof data === 'object' && 'message' in data && typeof data.message === 'string') setMessage(data.message.slice(0, 500));
      if (data && typeof data === 'object' && 'state' in data && data.state && typeof data.state === 'object' && 'message' in data.state && typeof data.state.message === 'string') setMessage(data.state.message.slice(0, 500));
    };
    setHttp('Checking'); setWs('Checking');
    fetch('/api/state', { signal: controller.signal, cache: 'no-store' })
      .then(async response => { if (!response.ok) throw new Error('HTTP error'); const data: unknown = await response.json(); if (alive) { setHttp('Reachable'); accept(data); } })
      .catch(() => { if (alive) { setHttp('Unavailable'); setMessage('Local state endpoint unavailable. Start the backend and retry.'); } })
      .finally(() => clearTimeout(timeout));
    let socket: WebSocket | undefined;
    try {
      socket = new WebSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/state`);
      socket.onopen = () => { if (alive) setWs('Open · status'); };
      socket.onmessage = event => { if (alive) { try { accept(JSON.parse(event.data)); } catch { setWs('Invalid status'); } } };
      socket.onerror = () => { if (alive) setWs('Unavailable'); };
      socket.onclose = () => { if (alive) setWs('Disconnected'); };
    } catch { setWs('Unavailable'); }
    return () => { alive = false; controller.abort(); clearTimeout(timeout); socket?.close(); };
  }, [retry]);
  return { http, ws, message };
}

function Empty({ title, children }: { title: string; children: ReactNode }) {
  return <div className="empty"><span className="empty-mark" aria-hidden="true">⌁</span><strong>{title}</strong><p>{children}</p><span className="badge">REQUIRES VERIFIED DATA</span></div>;
}

function Metrics({ labels }: { labels: string[] }) {
  return <div className="metrics">{labels.map(label => <div key={label}><span>{label}</span><strong aria-label={`${label} unavailable`}>—</strong></div>)}</div>;
}

function App() {
  const [panels, setPanels] = useState(() => validatePanels(readStored('pulseflow.workspace.v1')) ?? initialPanels());
  const [preferences, setPreferences] = useState(loadPreferences);
  const [layouts, setLayouts] = useState(loadLayouts);
  const [layoutName, setLayoutName] = useState('');
  const [selectedLayout, setSelectedLayout] = useState('');
  const [notice, setNotice] = useState('Workspace changes are saved on this device.');
  const [maximized, setMaximized] = useState<PanelId | null>(null);
  const [now, setNow] = useState(() => new Date());
  const [retry, setRetry] = useState(0);
  const transport = useTransport(retry);

  useEffect(() => { const timer = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(timer); }, []);
  useEffect(() => {
    try {
      localStorage.setItem('pulseflow.workspace.v1', JSON.stringify(panels));
      localStorage.setItem('pulseflow.preferences.v1', JSON.stringify(preferences));
      localStorage.setItem('pulseflow.layouts.v1', JSON.stringify(layouts));
    } catch { setNotice('Local storage unavailable or full. Changes work for this session only.'); }
  }, [panels, preferences, layouts]);
  useEffect(() => { const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') setMaximized(null); }; window.addEventListener('keydown', escape); return () => window.removeEventListener('keydown', escape); }, []);

  const change = (id: PanelId, patch: Partial<PanelState>) => setPanels(current => current.map(panel => panel.id === id ? { ...panel, ...patch } : panel));
  const drop = (event: React.DragEvent, before?: PanelId) => { event.preventDefault(); event.stopPropagation(); const id = event.dataTransfer.getData('text/plain'); if (modules.some(module => module.id === id)) setPanels(current => placePanel(current, id as PanelId, before)); };
  const move = (id: PanelId, direction: number) => setPanels(current => {
    const visible = current.filter(panel => panel.visible); const index = visible.findIndex(panel => panel.id === id); const target = visible[index + direction]; if (!target) return current;
    const next = [...current]; const a = next.findIndex(panel => panel.id === id); const b = next.findIndex(panel => panel.id === target.id); [next[a], next[b]] = [next[b], next[a]]; return next;
  });
  const saveLayout = () => {
    const name = layoutName.trim();
    if (!name) { setNotice('Enter a layout name before saving.'); return; }
    if (layouts.some(layout => layout.name === name)) { setNotice('That layout name already exists.'); return; }
    if (layouts.length >= 30) { setNotice('Maximum 30 layouts. Delete one before saving.'); return; }
    setLayouts(current => [...current, { name, panels: panels.map(panel => ({ ...panel })) }]); setSelectedLayout(name); setLayoutName(''); setNotice(`Saved layout “${name}”.`);
  };
  const localZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const clockZone = preferences.clock === 'IST' ? 'Asia/Kolkata' : localZone;
  const body = (id: PanelId): ReactNode => {
    switch (id) {
      case 'overview': return <><div className="instrument"><span className="eyebrow">SELECTED INSTRUMENT</span><h3>No validated instrument</h3><p>Import a snapshot or connect a future read-only adapter to inspect an instrument.</p></div><Metrics labels={['LTP', 'CHANGE', 'VWAP', 'DELTA', 'VOLUME']} /></>;
      case 'watchlist': return <><div className="column-head">SYMBOL / LTP / CHANGE / VOLUME</div><Empty title="No instruments loaded">Verified quotes and instrument metadata are required.</Empty></>;
      case 'chart': return <><div className="chart-tools"><label>Chart mode<select disabled><option>Candles · REQUIRES DATA ADAPTER</option><option>Footprint · COMING LATER</option><option>Delta · COMING LATER</option></select></label></div><div className="chart-empty"><Empty title="No price series available">No candles, time axis, or price scale is fabricated.</Empty></div><Metrics labels={['OPEN', 'HIGH', 'LOW', 'CLOSE']} /></>;
      case 'depth': return <><Metrics labels={['BID TOTAL', 'ASK TOTAL', 'IMBALANCE']} /><div className="column-head">ASK QUANTITY / PRICE / BID QUANTITY</div><Empty title="Depth unavailable">Depth levels depend on a verified read-only broker adapter.</Empty></>;
      case 'flow': return <><Metrics labels={['BUYER QTY', 'SELLER QTY', 'NET DELTA', 'CUMULATIVE']} /><Empty title="Order flow unavailable">Classification requires actual trade prints and valid bid/ask context.</Empty><div className="source">Dominance threshold: {preferences.threshold}% · local preference only</div></>;
      case 'tape': return <><div className="column-head">TIME / SIDE / PRICE / QUANTITY / VALUE</div><Empty title="No trade prints">Trade timestamps and side classification require verified data.</Empty></>;
      case 'options': return <OptionChainPanel />;
      case 'paper': return <PaperTradingPanel />;
      case 'online': return <OnlinePaperPanel />;
      case 'research': return <ResearchPanel />;
      case 'profile': return <Empty title="Volume Profile · COMING LATER">Executed volume by price requires real trades; no distribution is synthesized.</Empty>;
      case 'alerts': return <div className="empty"><strong>Alerts · COMING LATER</strong><p>Alert delivery is intentionally separate from the first paper-lab release.</p></div>;
      case 'settings': return <div className="settings"><ConnectionSettingsPanel /><div className="callout"><strong>PAPER-ONLY SAFETY</strong><p>API tokens are used only for read-only online quotes. No live broker order route exists in this application.</p></div><label>Dominance threshold · {preferences.threshold}%<input type="range" min="50" max="100" step="1" value={preferences.threshold} onChange={event => setPreferences(current => ({ ...current, threshold: Number(event.target.value) }))} /></label><label>PC clock timezone<select value={preferences.clock} onChange={event => setPreferences(current => ({ ...current, clock: event.target.value === 'local' ? 'local' : 'IST' }))}><option value="IST">IST · Asia/Kolkata</option><option value="local">Local · {localZone}</option></select></label><dl><dt>State endpoint</dt><dd>/api/state · {transport.http}</dd><dt>Status WebSocket</dt><dd>/ws/state · {transport.ws}</dd><dt>Operating mode</dt><dd>PAPER_LAB + ONLINE_QUOTES · no live execution</dd><dt>Backend message</dt><dd>{transport.message}</dd></dl><button onClick={() => setRetry(value => value + 1)}>Retry local transport</button><p>Only workspace preferences are stored in browser storage. Market snapshots, notes, orders, positions, and online credentials-in-memory are handled by the backend.</p></div>;
    }
  };

  return <><a className="skip" href="#dashboard">Skip to dashboard</a><header className="topbar"><div className="brand"><span className="brand-mark">BT</span><div><h1>BHARAT TERMINAL</h1><span>INDIAN MARKET RESEARCH / PAPER LAB</span></div></div><div className="toolbar"><label>Broker · analytics only<select value={preferences.broker} onChange={event => setPreferences(current => ({ ...current, broker: event.target.value }))}>{brokers.map(broker => <option key={broker}>{broker}</option>)}</select></label><span className="badge">PAPER SAFE</span><button onClick={() => { change('settings', { visible: true, minimized: false }); setMaximized('settings'); }}>Settings</button></div></header><div className="statusbar"><strong>● PAPER LAB READY</strong><span>Source-first snapshots · no synthetic prices · no live execution</span><span>HTTP: {transport.http} · WS: {transport.ws}</span><div className="clock"><time dateTime={now.toISOString()}>PC {now.toLocaleTimeString('en-IN', { hour12: false, timeZone: clockZone })}</time><label><span className="sr-only">Clock timezone</span><select value={preferences.clock} onChange={event => setPreferences(current => ({ ...current, clock: event.target.value === 'local' ? 'local' : 'IST' }))}><option value="IST">IST</option><option value="local">Local · {localZone}</option></select></label></div></div><div className="layoutbar"><div><span className="eyebrow">LOCAL WORKSPACE</span><strong>Your terminal, your arrangement.</strong></div><label><span className="sr-only">New layout name</span><input placeholder="Name this layout" maxLength={60} value={layoutName} onChange={event => setLayoutName(event.target.value)} /></label><button onClick={saveLayout}>Save layout</button><label><span className="sr-only">Saved layouts</span><select value={selectedLayout} onChange={event => setSelectedLayout(event.target.value)}><option value="">Choose saved layout</option>{layouts.map(layout => <option key={layout.name}>{layout.name}</option>)}</select></label><button disabled={!layouts.some(layout => layout.name === selectedLayout)} onClick={() => { const layout = layouts.find(item => item.name === selectedLayout); if (layout) { setPanels(layout.panels.map(panel => ({ ...panel }))); setMaximized(null); setNotice(`Restored “${layout.name}”.`); } }}>Restore</button><button disabled={!selectedLayout} onClick={() => { setLayouts(current => current.filter(layout => layout.name !== selectedLayout)); setSelectedLayout(''); setNotice('Saved layout deleted.'); }}>Delete</button><button onClick={() => { setPanels(initialPanels()); setMaximized(null); setNotice('Default panel arrangement restored.'); }}>Reset workspace</button></div><p className="notice" role="status">{notice}</p><div className="workspace"><aside className="sidebar" aria-label="Panel library"><h2>Build your research workspace</h2><p>Place a panel, import a source snapshot, then test a paper thesis against persisted data.</p><div className="module-list">{modules.map(module => { const visible = panels.find(panel => panel.id === module.id)?.visible; return <div className="module" key={module.id} draggable onDragStart={event => { event.dataTransfer.setData('text/plain', module.id); event.dataTransfer.effectAllowed = 'move'; }}><span aria-hidden="true">{module.icon}</span><strong>{module.title}</strong><button aria-label={`${visible ? 'Hide' : 'Show'} ${module.title}`} aria-pressed={visible} onClick={() => { change(module.id, { visible: !visible }); if (maximized === module.id) setMaximized(null); }}>{visible ? 'Hide' : 'Show'}</button></div>; })}</div><div className="callout"><strong>NO SYNTHETIC DATA</strong><p>Live adapters remain opt-in. Paper fills cite an imported, persisted source.</p></div></aside><main id="dashboard" tabIndex={-1} className="dashboard" aria-label="Dashboard panels" onDragOver={event => event.preventDefault()} onDrop={event => drop(event)}>{!panels.some(panel => panel.visible) && <div className="empty dashboard-empty"><strong>Your workspace is clear</strong><p>Show a module from the sidebar or drop one here.</p></div>}{panels.filter(panel => panel.visible).map(panel => { const module = modules.find(item => item.id === panel.id)!; const localPanel = panel.id === 'paper' || panel.id === 'research' || panel.id === 'options'; return <section key={panel.id} aria-labelledby={`title-${panel.id}`} className={`panel ${panel.minimized ? 'minimized' : ''} ${maximized === panel.id ? 'maximized' : ''}`} style={maximized === panel.id ? undefined : { width: panel.width, height: panel.minimized ? undefined : panel.height }} onDragOver={event => event.preventDefault()} onDrop={event => drop(event, panel.id)} onPointerUp={event => { if (!panel.minimized && maximized !== panel.id) { const rect = event.currentTarget.getBoundingClientRect(); if (Math.abs(rect.width - (panel.width ?? 0)) > 1 || Math.abs(rect.height - (panel.height ?? 0)) > 1) change(panel.id, { width: Math.round(rect.width), height: Math.round(rect.height) }); } }}><div className="panel-head"><div className="drag-title" draggable onDragStart={event => { event.dataTransfer.setData('text/plain', panel.id); event.dataTransfer.effectAllowed = 'move'; }}><span className="eyebrow">{panel.id === 'settings' ? 'LOCAL PREFERENCES' : localPanel ? 'LOCAL DATA WORKFLOW' : 'LIVE DATA UNAVAILABLE'}</span><h2 id={`title-${panel.id}`}><span aria-hidden="true">⠿ </span>{module.title}</h2></div><div className="panel-actions"><button aria-label={`Move ${module.title} earlier`} disabled={panels.filter(item => item.visible)[0]?.id === panel.id} onClick={() => move(panel.id, -1)}>←</button><button aria-label={`Move ${module.title} later`} disabled={panels.filter(item => item.visible).at(-1)?.id === panel.id} onClick={() => move(panel.id, 1)}>→</button><button aria-label={`${panel.minimized ? 'Expand' : 'Minimize'} ${module.title}`} aria-expanded={!panel.minimized} onClick={() => { change(panel.id, { minimized: !panel.minimized }); setMaximized(null); }}>{panel.minimized ? '+' : '−'}</button><button aria-label={`${maximized === panel.id ? 'Restore size of' : 'Maximize'} ${module.title}`} onClick={() => { change(panel.id, { minimized: false }); setMaximized(maximized === panel.id ? null : panel.id); }}>{maximized === panel.id ? '⛶' : '□'}</button><button aria-label={`Hide ${module.title}`} onClick={() => { change(panel.id, { visible: false }); setMaximized(null); }}>×</button></div></div>{!panel.minimized && body(panel.id)}</section>; })}</main></div></>;
}

const legacyTerminal = new URLSearchParams(window.location.search).get('mode') === 'terminal';
document.title = 'Sab Ka Saath Sab Ka Vikas · Indian Market Research';
const canonical = document.createElement('link');
canonical.rel = 'canonical';
canonical.href = window.location.origin + window.location.pathname;
document.head.appendChild(canonical);
createRoot(document.getElementById('root')!).render(legacyTerminal ? <App /> : <MoneyMindCloneApp />);
