import { useId, useState, type ReactNode } from 'react';
import './TradeBrahmaDashboard.css';

/**
 * A small, provider-agnostic view model for the dashboard.
 *
 * The component deliberately does not fetch data. The host application owns
 * transport, authentication, freshness, and error handling, then passes a
 * snapshot through these props.
 */
export type TradeBrahmaSection =
  | 'dashboard'
  | 'signals'
  | 'ema-scanner'
  | 'options'
  | 'reports'
  | 'settings';

export type TradeBrahmaStatus = 'idle' | 'loading' | 'success' | 'empty' | 'error';
export type TradeBrahmaTone = 'positive' | 'negative' | 'neutral' | 'accent';
export type TradeBrahmaValue = string | number | null | undefined;

export interface TradeBrahmaKpi {
  id: string;
  label: string;
  value?: TradeBrahmaValue;
  delta?: TradeBrahmaValue;
  caption?: string;
  tone?: TradeBrahmaTone;
}

export interface TradeBrahmaChartPoint {
  label: string;
  value: number;
}

export interface TradeBrahmaChart {
  title?: string;
  subtitle?: string;
  unit?: string;
  points: TradeBrahmaChartPoint[];
}

export interface TradeBrahmaWatchlistRow {
  symbol: string;
  name?: string;
  price?: TradeBrahmaValue;
  change?: TradeBrahmaValue;
  changePercent?: TradeBrahmaValue;
  volume?: TradeBrahmaValue;
  market?: string;
}

export interface TradeBrahmaSignal {
  id: string;
  symbol: string;
  title: string;
  message?: string;
  timestamp?: string | null;
  tone?: TradeBrahmaTone;
  tag?: string;
}

export interface TradeBrahmaMessage {
  id: string;
  title: string;
  body: string;
  timestamp?: string | null;
  tone?: TradeBrahmaTone;
}

export interface TradeBrahmaEmaResult {
  id: string;
  symbol: string;
  name?: string;
  timeframe?: string;
  price?: TradeBrahmaValue;
  fastEma?: TradeBrahmaValue;
  slowEma?: TradeBrahmaValue;
  signal?: string;
  tone?: TradeBrahmaTone;
}

export interface TradeBrahmaDashboardData {
  /** Set explicitly only when the parent has verified a live or connected source. */
  isLive?: boolean;
  lastUpdated?: string | null;
  marketLabel?: string;
  kpis?: TradeBrahmaKpi[];
  chart?: TradeBrahmaChart;
  watchlist?: TradeBrahmaWatchlistRow[];
  signals?: TradeBrahmaSignal[];
  messages?: TradeBrahmaMessage[];
  emaResults?: TradeBrahmaEmaResult[];
}

export interface TradeBrahmaEmaScanFilters {
  timeframe: string;
  fastPeriod: number;
  slowPeriod: number;
}

export interface TradeBrahmaDashboardProps {
  data?: TradeBrahmaDashboardData;
  status?: TradeBrahmaStatus;
  error?: string;
  /** Optional controlled navigation. Omit to let the component manage its own tab. */
  activeSection?: TradeBrahmaSection;
  initialSection?: TradeBrahmaSection;
  onNavigate?: (section: TradeBrahmaSection) => void;
  onRefresh?: () => void | Promise<void>;
  onSelectWatchlist?: (row: TradeBrahmaWatchlistRow) => void;
  onSelectSignal?: (signal: TradeBrahmaSignal) => void;
  onRunEmaScan?: (filters: TradeBrahmaEmaScanFilters) => void | Promise<void>;
  className?: string;
}

const NAV_ITEMS: Array<{ id: TradeBrahmaSection; label: string; icon: IconName }> = [
  { id: 'dashboard', label: 'Dashboard', icon: 'grid' },
  { id: 'signals', label: 'Signals', icon: 'pulse' },
  { id: 'ema-scanner', label: 'EMA Scanner', icon: 'scan' },
  { id: 'options', label: 'Options', icon: 'options' },
  { id: 'reports', label: 'Reports', icon: 'report' },
  { id: 'settings', label: 'Settings', icon: 'settings' },
];

const KPI_PLACEHOLDERS: Array<{ id: string; label: string; caption: string }> = [
  { id: 'portfolio', label: 'Portfolio value', caption: 'Awaiting a verified snapshot' },
  { id: 'pnl', label: 'Day P&L', caption: 'No calculation available' },
  { id: 'breadth', label: 'Market breadth', caption: 'No instruments loaded' },
  { id: 'signals', label: 'Signals available', caption: 'No scanner output yet' },
];

const EMPTY_DATA: TradeBrahmaDashboardData = {
  isLive: false,
  kpis: [],
  watchlist: [],
  signals: [],
  messages: [],
  emaResults: [],
};

type IconName =
  | 'arrow'
  | 'bell'
  | 'chart'
  | 'chevron'
  | 'clock'
  | 'grid'
  | 'info'
  | 'options'
  | 'pulse'
  | 'refresh'
  | 'report'
  | 'scan'
  | 'search'
  | 'settings'
  | 'spark';

function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const common = {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.8,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true,
  };

  switch (name) {
    case 'arrow':
      return <svg {...common}><path d="M5 12h13" /><path d="m13 6 6 6-6 6" /></svg>;
    case 'bell':
      return <svg {...common}><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" /><path d="M10 21h4" /></svg>;
    case 'chart':
      return <svg {...common}><path d="M4 19V5" /><path d="M4 19h16" /><path d="m7 15 3-4 3 2 4-6" /></svg>;
    case 'chevron':
      return <svg {...common}><path d="m6 9 6 6 6-6" /></svg>;
    case 'clock':
      return <svg {...common}><circle cx="12" cy="12" r="8.5" /><path d="M12 7v5l3 2" /></svg>;
    case 'grid':
      return <svg {...common}><rect x="4" y="4" width="6" height="6" rx="1" /><rect x="14" y="4" width="6" height="6" rx="1" /><rect x="4" y="14" width="6" height="6" rx="1" /><rect x="14" y="14" width="6" height="6" rx="1" /></svg>;
    case 'info':
      return <svg {...common}><circle cx="12" cy="12" r="8.5" /><path d="M12 11v5" /><path d="M12 8h.01" /></svg>;
    case 'options':
      return <svg {...common}><path d="M6 4v16" /><path d="M18 4v16" /><path d="M4 8h4" /><path d="M16 16h4" /><circle cx="6" cy="8" r="2" /><circle cx="18" cy="16" r="2" /></svg>;
    case 'pulse':
      return <svg {...common}><path d="M3 12h4l2-6 4 12 2-6h6" /></svg>;
    case 'refresh':
      return <svg {...common}><path d="M20 11a8 8 0 0 0-14-4L4 9" /><path d="M4 4v5h5" /><path d="M4 13a8 8 0 0 0 14 4l2-2" /><path d="M20 20v-5h-5" /></svg>;
    case 'report':
      return <svg {...common}><path d="M6 3h9l3 3v15H6z" /><path d="M14 3v4h4" /><path d="M9 12h6" /><path d="M9 16h6" /></svg>;
    case 'scan':
      return <svg {...common}><path d="M4 8V5a1 1 0 0 1 1-1h3" /><path d="M16 4h3a1 1 0 0 1 1 1v3" /><path d="M20 16v3a1 1 0 0 1-1 1h-3" /><path d="M8 20H5a1 1 0 0 1-1-1v-3" /><path d="M7 13h3l1.5-4 2.5 7 1.5-3H17" /></svg>;
    case 'search':
      return <svg {...common}><circle cx="10.8" cy="10.8" r="6.5" /><path d="m16 16 4.5 4.5" /></svg>;
    case 'settings':
      return <svg {...common}><path d="M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z" /><path d="m19.4 15 .1.1a1.7 1.7 0 0 1-2.4 2.4l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a1.7 1.7 0 0 1-3.4 0v-.2a1.7 1.7 0 0 0-2.9-1.2l-.1.1a1.7 1.7 0 0 1-2.4-2.4l.1-.1A1.7 1.7 0 0 0 6.2 12 1.7 1.7 0 0 0 5 9.1l-.2-.1a1.7 1.7 0 0 1 0-3.4H5A1.7 1.7 0 0 0 6.2 2.7l-.1-.1a1.7 1.7 0 0 1 2.4-2.4l.1.1a1.7 1.7 0 0 0 2.9-1.2v-.2a1.7 1.7 0 0 1 3.4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a1.7 1.7 0 0 1 2.4 2.4l-.1.1A1.7 1.7 0 0 0 19.4 6c.4 0 .7.1 1 .1a1.7 1.7 0 0 1 0 3.4l-.2.1a1.7 1.7 0 0 0-.8 2.9Z" transform="translate(1.8 1.8) scale(.85)" /></svg>;
    case 'spark':
      return <svg {...common}><path d="m12 3 1.2 5.8L19 10l-5.8 1.2L12 17l-1.2-5.8L5 10l5.8-1.2Z" /><path d="m19 17 .5 2.5L22 20l-2.5.5L19 23l-.5-2.5L16 20l2.5-.5Z" /></svg>;
  }
}

function valueText(value: TradeBrahmaValue, fallback = '—') {
  if (value === null || value === undefined || value === '') return fallback;
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return fallback;
    return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value);
  }
  return value;
}

function signedText(value: TradeBrahmaValue, suffix = '') {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return '—';
    const sign = value > 0 ? '+' : '';
    return `${sign}${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value)}${suffix}`;
  }
  return value;
}

function toneForNumber(value: TradeBrahmaValue): TradeBrahmaTone {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'neutral';
  if (value > 0) return 'positive';
  if (value < 0) return 'negative';
  return 'neutral';
}

function formatTimestamp(value?: string | null) {
  if (!value) return 'Timestamp unavailable';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsed);
}

function hasUsefulData(data: TradeBrahmaDashboardData | undefined) {
  if (!data) return false;
  return Boolean(
    data.kpis?.some((kpi) => kpi.value !== null && kpi.value !== undefined && kpi.value !== '')
      || data.chart?.points?.length
      || data.watchlist?.length
      || data.signals?.length
      || data.messages?.length
      || data.emaResults?.length,
  );
}

function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="tb-empty-state">
      <span className="tb-empty-icon" aria-hidden="true"><Icon name="spark" size={17} /></span>
      <strong>{title}</strong>
      <p>{body}</p>
      {action}
    </div>
  );
}

function PanelHeader({
  eyebrow,
  title,
  action,
}: {
  eyebrow?: string;
  title: string;
  action?: ReactNode;
}) {
  return (
    <div className="tb-panel-header">
      <div>
        {eyebrow && <span className="tb-eyebrow">{eyebrow}</span>}
        <h3>{title}</h3>
      </div>
      {action}
    </div>
  );
}

function KpiCard({
  metric,
  placeholder,
}: {
  metric?: TradeBrahmaKpi;
  placeholder: (typeof KPI_PLACEHOLDERS)[number];
}) {
  const tone = metric?.tone ?? toneForNumber(metric?.delta);
  return (
    <article className="tb-kpi-card">
      <div className="tb-kpi-label"><span>{metric?.label ?? placeholder.label}</span><Icon name="chart" size={15} /></div>
      <strong className="tb-kpi-value">{valueText(metric?.value)}</strong>
      <div className="tb-kpi-foot">
        {metric?.delta !== undefined ? <span className={`tb-tone-${tone}`}>{signedText(metric.delta)}</span> : <span className="tb-data-muted">—</span>}
        <span>{metric?.caption ?? placeholder.caption}</span>
      </div>
    </article>
  );
}

function ChartPanel({ chart, dataIsLive }: { chart?: TradeBrahmaChart; dataIsLive: boolean }) {
  const gradientId = `tb-chart-gradient-${useId().replace(/:/g, '')}`;
  const points = (chart?.points ?? []).filter((point) => Number.isFinite(point.value));
  const values = points.map((point) => point.value);
  const hasPoints = values.length > 0;
  const width = 760;
  const height = 280;
  const horizontalPad = 22;
  const verticalPad = 24;
  const min = hasPoints ? Math.min(...values) : 0;
  const max = hasPoints ? Math.max(...values) : 1;
  const spread = max - min || Math.max(Math.abs(max) * 0.02, 1);
  const lower = min - spread * 0.12;
  const upper = max + spread * 0.12;
  const xFor = (index: number) => horizontalPad + (index / Math.max(points.length - 1, 1)) * (width - horizontalPad * 2);
  const yFor = (value: number) => height - verticalPad - ((value - lower) / Math.max(upper - lower, 1)) * (height - verticalPad * 2);
  const linePath = points.map((point, index) => `${index === 0 ? 'M' : 'L'} ${xFor(index).toFixed(2)} ${yFor(point.value).toFixed(2)}`).join(' ');
  const areaPath = hasPoints
    ? `${linePath} L ${xFor(points.length - 1).toFixed(2)} ${height - verticalPad} L ${xFor(0).toFixed(2)} ${height - verticalPad} Z`
    : '';

  return (
    <article className="tb-panel tb-chart-panel">
      <PanelHeader
        eyebrow="PRICE ACTION"
        title={chart?.title ?? 'Selected instrument'}
        action={<span className="tb-panel-meta">{dataIsLive ? 'Parent source' : 'Testing canvas'}</span>}
      />
      <div className="tb-chart-subhead">
        <span>{chart?.subtitle ?? 'A verified price series will appear here.'}</span>
        {chart?.unit && <span className="tb-chart-unit">{chart.unit}</span>}
      </div>
      <div className={`tb-chart-wrap${hasPoints ? '' : ' tb-chart-wrap--empty'}`}>
        <svg className="tb-market-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={hasPoints ? `${chart?.title ?? 'Market'} price chart` : 'Price chart unavailable'}>
          <defs>
            <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="var(--tb-accent)" stopOpacity=".26" />
              <stop offset="100%" stopColor="var(--tb-accent)" stopOpacity="0" />
            </linearGradient>
          </defs>
          {[0, 1, 2, 3, 4].map((line) => {
            const y = verticalPad + (line / 4) * (height - verticalPad * 2);
            return <line key={`h-${line}`} x1={horizontalPad} x2={width - horizontalPad} y1={y} y2={y} className="tb-chart-grid" />;
          })}
          {[0, 1, 2, 3, 4, 5].map((line) => {
            const x = horizontalPad + (line / 5) * (width - horizontalPad * 2);
            return <line key={`v-${line}`} x1={x} x2={x} y1={verticalPad} y2={height - verticalPad} className="tb-chart-grid tb-chart-grid--vertical" />;
          })}
          {hasPoints && <path d={areaPath} fill={`url(#${gradientId})`} className="tb-chart-area" />}
          {hasPoints && <path d={linePath} className="tb-chart-line" vectorEffect="non-scaling-stroke" />}
          {hasPoints && <circle cx={xFor(points.length - 1)} cy={yFor(points[points.length - 1].value)} r="4" className="tb-chart-last-point" />}
        </svg>
        {!hasPoints && <div className="tb-chart-empty-copy"><Icon name="chart" size={21} /><strong>No price series available</strong><span>Connect a verified read-only data source to plot this instrument.</span></div>}
      </div>
      {hasPoints ? (
        <div className="tb-chart-axis" aria-hidden="true">
          <span>{points[0].label}</span>
          <span>{points[Math.floor((points.length - 1) / 2)].label}</span>
          <span>{points[points.length - 1].label}</span>
        </div>
      ) : (
        <p className="tb-chart-footnote">No synthetic candles or values are generated by this testing component.</p>
      )}
    </article>
  );
}

function WatchlistPanel({
  rows,
  onSelect,
}: {
  rows: TradeBrahmaWatchlistRow[];
  onSelect?: (row: TradeBrahmaWatchlistRow) => void;
}) {
  return (
    <article className="tb-panel tb-watchlist-panel">
      <PanelHeader
        eyebrow="MARKET LIST"
        title="Watchlist"
        action={<span className="tb-count-pill">{rows.length || '—'} symbols</span>}
      />
      {rows.length === 0 ? (
        <EmptyState title="Watchlist is empty" body="Add symbols through the parent data adapter to see verified quotes." />
      ) : (
        <div className="tb-table-scroll">
          <table className="tb-data-table">
            <caption className="tb-sr-only">Watchlist market data</caption>
            <thead><tr><th scope="col">Symbol</th><th scope="col">Last</th><th scope="col">Change</th><th scope="col">Volume</th></tr></thead>
            <tbody>
              {rows.map((row) => {
                const tone = toneForNumber(row.changePercent ?? row.change);
                return (
                  <tr key={`${row.market ?? 'market'}-${row.symbol}`}>
                    <th scope="row">
                      {onSelect ? <button type="button" className="tb-symbol-button" onClick={() => onSelect(row)}>{row.symbol}</button> : <span className="tb-symbol-text">{row.symbol}</span>}
                      {row.name && <span className="tb-symbol-name">{row.name}</span>}
                    </th>
                    <td className="tb-tabular">{valueText(row.price)}</td>
                    <td className={`tb-tabular tb-tone-${tone}`}>
                      <span>{signedText(row.change)}</span>
                      {row.changePercent !== undefined && <small>{signedText(row.changePercent, '%')}</small>}
                    </td>
                    <td className="tb-tabular tb-data-muted">{valueText(row.volume)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}

function SignalsPanel({
  signals,
  messages,
  onSelect,
  full = false,
}: {
  signals: TradeBrahmaSignal[];
  messages: TradeBrahmaMessage[];
  onSelect?: (signal: TradeBrahmaSignal) => void;
  full?: boolean;
}) {
  return (
    <article className={`tb-panel tb-signals-panel${full ? ' tb-signals-panel--full' : ''}`}>
      <PanelHeader
        eyebrow="SIGNAL DESK"
        title="Signals & messages"
        action={<span className="tb-panel-meta">{signals.length ? `${signals.length} available` : 'Awaiting scan'}</span>}
      />
      <div className="tb-signals-layout">
        <div className="tb-signal-column">
          {signals.length === 0 ? (
            <EmptyState title="No signals yet" body="Verified scanner output will be shown here without inventing a recommendation." />
          ) : (
            <ul className="tb-signal-list">
              {signals.map((signal) => (
                <li key={signal.id} className="tb-signal-item">
                  <span className={`tb-signal-dot tb-tone-bg-${signal.tone ?? 'neutral'}`} aria-hidden="true" />
                  <div className="tb-signal-content">
                    <div className="tb-signal-heading"><strong>{signal.symbol}</strong>{signal.tag && <span className="tb-tag">{signal.tag}</span>}</div>
                    <span className="tb-signal-title">{signal.title}</span>
                    {signal.message && <p>{signal.message}</p>}
                    <span className="tb-signal-time">{formatTimestamp(signal.timestamp)}</span>
                  </div>
                  {onSelect && <button type="button" className="tb-icon-button tb-signal-action" aria-label={`Open ${signal.symbol} signal`} onClick={() => onSelect(signal)}><Icon name="arrow" size={16} /></button>}
                </li>
              ))}
            </ul>
          )}
        </div>
        <aside className="tb-message-column" aria-label="Market messages">
          <div className="tb-message-heading"><span className="tb-eyebrow">MESSAGE PANEL</span><Icon name="bell" size={16} /></div>
          {messages.length === 0 ? (
            <div className="tb-message-empty"><Icon name="info" size={16} /><span>No provider message has been received.</span></div>
          ) : (
            <ul className="tb-message-list">
              {messages.map((message) => (
                <li key={message.id} className={`tb-message-item tb-message-item--${message.tone ?? 'neutral'}`}>
                  <strong>{message.title}</strong>
                  <p>{message.body}</p>
                  <span>{formatTimestamp(message.timestamp)}</span>
                </li>
              ))}
            </ul>
          )}
        </aside>
      </div>
    </article>
  );
}

function EmaScannerPanel({
  results,
  onRun,
  full = false,
}: {
  results: TradeBrahmaEmaResult[];
  onRun?: (filters: TradeBrahmaEmaScanFilters) => void | Promise<void>;
  full?: boolean;
}) {
  const [timeframe, setTimeframe] = useState('15m');
  const [fastPeriod, setFastPeriod] = useState('20');
  const [slowPeriod, setSlowPeriod] = useState('50');
  const [running, setRunning] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const fast = Number(fastPeriod);
  const slow = Number(slowPeriod);
  const validPeriods = Number.isInteger(fast) && fast > 0 && Number.isInteger(slow) && slow > 0 && fast < slow;

  const submit = async () => {
    if (!validPeriods) {
      setFeedback('Use positive whole numbers and keep the fast EMA below the slow EMA.');
      return;
    }
    if (!onRun) {
      setFeedback('Scanner callback is not connected; no request was sent.');
      return;
    }
    setFeedback(null);
    setRunning(true);
    try {
      await onRun({ timeframe, fastPeriod: fast, slowPeriod: slow });
      setFeedback('Scan requested. Results will appear when the parent data updates.');
    } catch (cause) {
      setFeedback(cause instanceof Error ? cause.message : 'The scanner request failed.');
    } finally {
      setRunning(false);
    }
  };

  return (
    <article className={`tb-panel tb-ema-panel${full ? ' tb-ema-panel--full' : ''}`}>
      <PanelHeader
        eyebrow="TECHNICAL SCANNER"
        title="EMA Scanner"
        action={<span className="tb-panel-meta">Read-only analysis</span>}
      />
      <form className="tb-scanner-controls" onSubmit={(event) => { event.preventDefault(); void submit(); }}>
        <label>
          <span>Timeframe</span>
          <select value={timeframe} onChange={(event) => setTimeframe(event.target.value)}>
            <option value="5m">5 minutes</option>
            <option value="15m">15 minutes</option>
            <option value="1h">1 hour</option>
            <option value="1d">1 day</option>
          </select>
        </label>
        <label>
          <span>Fast EMA</span>
          <input type="number" min="1" step="1" inputMode="numeric" value={fastPeriod} onChange={(event) => setFastPeriod(event.target.value)} />
        </label>
        <label>
          <span>Slow EMA</span>
          <input type="number" min="2" step="1" inputMode="numeric" value={slowPeriod} onChange={(event) => setSlowPeriod(event.target.value)} />
        </label>
        <button className="tb-primary-button tb-scan-button" type="submit" disabled={running || !onRun}>
          <Icon name={running ? 'pulse' : 'scan'} size={16} />
          {running ? 'Requesting…' : 'Run scan'}
        </button>
      </form>
      {!validPeriods && <p className="tb-field-error" role="alert">Fast EMA must be a positive whole number below the slow EMA.</p>}
      {feedback && <p className="tb-inline-feedback" role="status">{feedback}</p>}
      {results.length === 0 ? (
        <EmptyState title="No scan results" body="Run a scan through the parent callback to populate this table." />
      ) : (
        <div className="tb-table-scroll">
          <table className="tb-data-table tb-ema-table">
            <caption className="tb-sr-only">EMA scanner results</caption>
            <thead><tr><th scope="col">Symbol</th><th scope="col">Last</th><th scope="col">Fast EMA</th><th scope="col">Slow EMA</th><th scope="col">Signal</th></tr></thead>
            <tbody>
              {results.map((result) => (
                <tr key={result.id}>
                  <th scope="row"><span className="tb-symbol-text">{result.symbol}</span>{result.name && <span className="tb-symbol-name">{result.name}</span>}</th>
                  <td className="tb-tabular">{valueText(result.price)}</td>
                  <td className="tb-tabular">{valueText(result.fastEma)}</td>
                  <td className="tb-tabular">{valueText(result.slowEma)}</td>
                  <td><span className={`tb-result-badge tb-result-badge--${result.tone ?? 'neutral'}`}>{result.signal ?? 'Unavailable'}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}

function LoadingView() {
  return (
    <div className="tb-loading-view" role="status" aria-label="Loading dashboard data">
      <div className="tb-kpi-grid">{KPI_PLACEHOLDERS.map((placeholder) => <div className="tb-skeleton tb-skeleton--kpi" key={placeholder.id} />)}</div>
      <div className="tb-content-grid"><div className="tb-skeleton tb-skeleton--chart" /><div className="tb-skeleton tb-skeleton--list" /></div>
      <span className="tb-loading-label"><Icon name="pulse" size={16} />Waiting for the parent data source…</span>
    </div>
  );
}

function DataErrorView({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <div className="tb-state-card tb-state-card--error" role="alert">
      <span className="tb-state-icon"><Icon name="info" size={20} /></span>
      <div><strong>Market data could not be loaded</strong><p>{message ?? 'The parent data source returned an unknown error.'}</p><span className="tb-state-note">No prices or recommendations are shown while data is unavailable.</span></div>
      {onRetry && <button type="button" className="tb-secondary-button" onClick={onRetry}>Try again</button>}
    </div>
  );
}

function PlaceholderPage({
  icon,
  eyebrow,
  title,
  description,
  items,
}: {
  icon: IconName;
  eyebrow: string;
  title: string;
  description: string;
  items: string[];
}) {
  return (
    <section className="tb-placeholder-page" aria-labelledby="tb-placeholder-title">
      <div className="tb-placeholder-hero"><span className="tb-placeholder-icon"><Icon name={icon} size={22} /></span><span className="tb-eyebrow">{eyebrow}</span><h2 id="tb-placeholder-title">{title}</h2><p>{description}</p></div>
      <div className="tb-placeholder-grid">
        {items.map((item) => <div className="tb-placeholder-card" key={item}><span className="tb-placeholder-card-icon"><Icon name="spark" size={16} /></span><strong>{item}</strong><span>Needs a verified parent data callback</span></div>)}
      </div>
      <div className="tb-demo-callout"><Icon name="info" size={17} /><span>This testing clone is intentionally data-honest. It will not fabricate market values or imply a broker connection.</span></div>
    </section>
  );
}

function SettingsPage({ dataIsLive, lastUpdated }: { dataIsLive: boolean; lastUpdated?: string | null }) {
  return (
    <section className="tb-settings-page" aria-labelledby="tb-settings-title">
      <div className="tb-page-section-heading"><div><span className="tb-eyebrow">WORKSPACE</span><h2 id="tb-settings-title">Settings</h2><p>Display and data-source context for this testing mode.</p></div></div>
      <div className="tb-settings-grid">
        <article className="tb-panel tb-settings-card"><PanelHeader eyebrow="DATA SOURCE" title="Connection boundary" /><div className="tb-setting-row"><span>Status</span><strong className={dataIsLive ? 'tb-tone-positive' : 'tb-tone-neutral'}>{dataIsLive ? 'Parent source connected' : 'No live source connected'}</strong></div><div className="tb-setting-row"><span>Last verified update</span><strong>{formatTimestamp(lastUpdated)}</strong></div><p className="tb-setting-help">This component receives data through props and never stores credentials or calls an endpoint directly.</p></article>
        <article className="tb-panel tb-settings-card"><PanelHeader eyebrow="DISPLAY" title="Interface defaults" /><div className="tb-setting-row"><span>Theme</span><strong>Dark trading canvas</strong></div><div className="tb-setting-row"><span>Density</span><strong>Comfortable</strong></div><div className="tb-setting-row"><span>Accessibility</span><strong>Keyboard and screen-reader labels</strong></div><p className="tb-setting-help">Host applications can wrap these panels with their own preferences without changing the data contract.</p></article>
      </div>
    </section>
  );
}

export default function TradeBrahmaDashboard({
  data,
  status,
  error,
  activeSection,
  initialSection = 'dashboard',
  onNavigate,
  onRefresh,
  onSelectWatchlist,
  onSelectSignal,
  onRunEmaScan,
  className,
}: TradeBrahmaDashboardProps) {
  const [internalSection, setInternalSection] = useState<TradeBrahmaSection>(initialSection);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshFeedback, setRefreshFeedback] = useState<string | null>(null);
  const resolvedData = data ?? EMPTY_DATA;
  const resolvedStatus: TradeBrahmaStatus = status ?? (hasUsefulData(data) ? 'success' : 'empty');
  const section = activeSection ?? internalSection;
  const sourceLabel = resolvedData.isLive ? 'SOURCE CONNECTED' : 'TESTING MODE · PUBLIC DATA';
  const marketLabel = resolvedData.marketLabel ?? 'Indian markets';

  const navigate = (nextSection: TradeBrahmaSection) => {
    if (activeSection === undefined) setInternalSection(nextSection);
    onNavigate?.(nextSection);
  };

  const refresh = async () => {
    if (!onRefresh) {
      setRefreshFeedback('Refresh callback is not connected; no request was sent.');
      return;
    }
    setRefreshing(true);
    setRefreshFeedback(null);
    try {
      await onRefresh();
      setRefreshFeedback('Refresh requested. The parent data source will update this view.');
    } catch (cause) {
      setRefreshFeedback(cause instanceof Error ? cause.message : 'Refresh failed.');
    } finally {
      setRefreshing(false);
    }
  };

  const dashboardContent = () => {
    if (resolvedStatus === 'loading') return <LoadingView />;
    if (resolvedStatus === 'error') return <DataErrorView message={error} onRetry={onRefresh ? () => { void refresh(); } : undefined} />;

    return (
      <>
        <section className="tb-section" aria-labelledby="tb-market-overview-title">
          <div className="tb-page-section-heading"><div><span className="tb-eyebrow">OVERVIEW</span><h2 id="tb-market-overview-title">Market overview</h2><p>{marketLabel} · source-first workspace</p></div><span className="tb-updated"><Icon name="clock" size={14} />{formatTimestamp(resolvedData.lastUpdated)}</span></div>
          <div className="tb-kpi-grid">{KPI_PLACEHOLDERS.map((placeholder, index) => <KpiCard key={placeholder.id} metric={resolvedData.kpis?.[index]} placeholder={placeholder} />)}</div>
          <div className="tb-content-grid"><ChartPanel chart={resolvedData.chart} dataIsLive={Boolean(resolvedData.isLive)} /><WatchlistPanel rows={resolvedData.watchlist ?? []} onSelect={onSelectWatchlist} /></div>
        </section>
        <div className="tb-content-grid tb-content-grid--lower"><SignalsPanel signals={resolvedData.signals ?? []} messages={resolvedData.messages ?? []} onSelect={onSelectSignal} /><EmaScannerPanel results={resolvedData.emaResults ?? []} onRun={onRunEmaScan} /></div>
      </>
    );
  };

  const activeContent = () => {
    if (section === 'dashboard') return dashboardContent();
    if (section === 'signals') {
      if (resolvedStatus === 'loading') return <LoadingView />;
      if (resolvedStatus === 'error') return <DataErrorView message={error} onRetry={onRefresh ? () => { void refresh(); } : undefined} />;
      return <SignalsPanel full signals={resolvedData.signals ?? []} messages={resolvedData.messages ?? []} onSelect={onSelectSignal} />;
    }
    if (section === 'ema-scanner') {
      if (resolvedStatus === 'loading') return <LoadingView />;
      if (resolvedStatus === 'error') return <DataErrorView message={error} onRetry={onRefresh ? () => { void refresh(); } : undefined} />;
      return <EmaScannerPanel full results={resolvedData.emaResults ?? []} onRun={onRunEmaScan} />;
    }
    if (section === 'options') return <PlaceholderPage icon="options" eyebrow="DERIVATIVES" title="Options workspace" description="Build an options view around an authorised, verified chain supplied by the host application." items={['Option chain', 'Open interest map', 'Greeks & payoff']} />;
    if (section === 'reports') return <PlaceholderPage icon="report" eyebrow="RESEARCH OUTPUT" title="Reports" description="Turn source-linked snapshots and paper activity into reviewable reports when the parent provides the records." items={['Performance summary', 'Trade journal', 'Signal review']} />;
    return <SettingsPage dataIsLive={Boolean(resolvedData.isLive)} lastUpdated={resolvedData.lastUpdated} />;
  };

  const sectionTitle = NAV_ITEMS.find((item) => item.id === section)?.label ?? 'Dashboard';
  const dashboardClassName = ['tb-dashboard', className].filter(Boolean).join(' ');

  return (
    <div className={dashboardClassName}>
      <a className="tb-skip-link" href="#tb-dashboard-main">Skip to dashboard content</a>
      <aside className="tb-sidebar">
        <div className="tb-sidebar-brand">
          <span className="tb-logo-mark" aria-hidden="true"><span>T</span><span>B</span></span>
          <div><strong>TRADEBRAHMA</strong><span>TESTING MODE / READ-ONLY</span></div>
        </div>
        <div className="tb-sidebar-status"><span className="tb-status-dot" aria-hidden="true" />{sourceLabel}</div>
        <nav className="tb-navigation" aria-label="Primary navigation">
          <span className="tb-nav-label">WORKSPACE</span>
          {NAV_ITEMS.map((item) => (
            <button key={item.id} type="button" className={`tb-nav-item${section === item.id ? ' tb-nav-item--active' : ''}`} aria-current={section === item.id ? 'page' : undefined} onClick={() => navigate(item.id)}>
              <Icon name={item.icon} size={18} /><span>{item.label}</span>{item.id === 'signals' && resolvedData.signals?.length ? <span className="tb-nav-count">{resolvedData.signals.length}</span> : null}
            </button>
          ))}
        </nav>
        <div className="tb-sidebar-footer"><div className="tb-sidebar-footer-icon"><Icon name="info" size={15} /></div><div><strong>Data-honest by default</strong><p>Prices appear only when the host supplies them.</p></div></div>
      </aside>

      <div className="tb-shell">
        <header className="tb-topbar">
          <div className="tb-topbar-heading"><div><span className="tb-eyebrow">{sectionTitle.toUpperCase()}</span><h1>{sectionTitle}</h1></div></div>
          <div className="tb-topbar-actions">
            <span className={`tb-source-chip${resolvedData.isLive ? ' tb-source-chip--live' : ''}`}><span className="tb-status-dot" aria-hidden="true" />{sourceLabel}</span>
            <button type="button" className="tb-secondary-button tb-refresh-button" onClick={() => { void refresh(); }} disabled={refreshing || !onRefresh} aria-label={onRefresh ? 'Refresh dashboard data' : 'Refresh unavailable without a callback'}><Icon name="refresh" size={16} />{refreshing ? 'Refreshing…' : 'Refresh'}</button>
            <div className="tb-avatar" aria-label="Testing workspace">QA</div>
          </div>
        </header>

        <main id="tb-dashboard-main" className="tb-main" aria-busy={resolvedStatus === 'loading'}>
          <div className="tb-demo-banner"><div className="tb-demo-banner-icon"><Icon name="spark" size={18} /></div><div><strong>TradeBrahma-inspired testing dashboard</strong><span>Testing mode uses public metadata · authenticated quotes and broker execution are not connected</span></div><span className="tb-demo-banner-badge">TESTING</span></div>
          {refreshFeedback && <div className="tb-inline-feedback tb-refresh-feedback" role="status">{refreshFeedback}</div>}
          {resolvedStatus === 'empty' && section !== 'settings' && <div className="tb-data-notice" role="status"><Icon name="info" size={17} /><span><strong>Waiting for verified data.</strong> This view stays empty until the host passes a snapshot through its callback props.</span></div>}
          {resolvedStatus === 'idle' && section !== 'settings' && <div className="tb-data-notice" role="status"><Icon name="clock" size={17} /><span><strong>Data source is idle.</strong> Connect a parent adapter when you are ready to populate the dashboard.</span></div>}
          {activeContent()}
        </main>
      </div>
    </div>
  );
}
