import { useEffect, useId, useMemo, useRef, useState, type ChangeEvent, type KeyboardEvent } from 'react';
import {
  findAtmStrike, MAX_OPTION_CHAIN_FILE_BYTES, summarizeOptionRows,
  type OptionChainRow, type OptionChainSnapshot,
} from './optionChain';
import { getSnapshot, getSnapshots, importSnapshot } from './api';

const PAGE_SIZE = 50;
const tabs = ['Monthly Option Chain', 'PE-CE Difference'] as const;
const numberFormat = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 20 });
const ratioFormat = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const headerList = 'expiry, strike, ce_ltp, ce_oi, ce_oi_change, ce_volume, ce_iv, pe_ltp, pe_oi, pe_oi_change, pe_volume, pe_iv';

// All styles are scoped to this panel; no dependency on the host stylesheet.
const panelStyles = `
.option-chain-panel {
  --oc-bg: #111a24; --oc-surface: #172532; --oc-line: #496273;
  --oc-text: #e8eef2; --oc-muted: #b0c1ce; --oc-accent: #58d6e8;
  --oc-up: #85edba; --oc-down: #ffacba; --oc-atm: #f1c976;
  box-sizing: border-box; min-width: 0; width: 100%; max-width: 100%;
  background: var(--oc-bg); color: var(--oc-text); padding: 12px;
  font-family: Inter, "Segoe UI", system-ui, sans-serif; font-size: 14px; line-height: 1.5;
  color-scheme: dark;
}
.option-chain-panel *, .option-chain-panel *::before, .option-chain-panel *::after { box-sizing: border-box; }
.option-chain-panel p { margin: 0; color: var(--oc-muted); }
.option-chain-panel h3 { margin: 0; font-size: 18px; line-height: 1.4; }
.option-chain-panel button, .option-chain-panel select {
  min-height: 44px; min-width: 44px; max-width: 100%; margin: 0; padding: 9px 12px;
  border: 1px solid var(--oc-line); border-radius: 6px; background: var(--oc-surface);
  color: var(--oc-text); font: inherit; line-height: 1.4; cursor: pointer; touch-action: manipulation;
}
.option-chain-panel button:hover:not(:disabled) { border-color: var(--oc-accent); background: #243b4d; }
.option-chain-panel button:disabled { color: var(--oc-muted); background: var(--oc-bg); cursor: not-allowed; }
.option-chain-panel :is(button, select, summary, [tabindex]):focus-visible {
  outline: 3px solid var(--oc-accent); outline-offset: 3px;
}
.option-chain-panel .oc-header, .option-chain-panel .oc-actions, .option-chain-panel .oc-pagination {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px;
}
.option-chain-panel .oc-actions { justify-content: flex-start; }
.option-chain-panel .oc-import { background: #205362; border-color: var(--oc-accent); font-weight: 650; }
.option-chain-panel .oc-badge { display: inline-block; color: var(--oc-atm); font-size: 12px; padding: 3px 0; }
.option-chain-panel .oc-label { font-size: 12px; color: var(--oc-muted); }
.option-chain-panel .oc-notice { margin: 10px 0; overflow-wrap: anywhere; }
.option-chain-panel .oc-error { margin: 12px 0; padding: 12px; border: 1px solid var(--oc-down); border-radius: 6px; }
.option-chain-panel .oc-error strong { color: var(--oc-down); }
.option-chain-panel .oc-error p { margin-top: 4px; overflow-wrap: anywhere; }
.option-chain-panel .oc-context {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 155px), 1fr));
  align-items: start; gap: 12px; margin: 12px 0;
}
.option-chain-panel .oc-context dl { margin: 0; min-width: 0; }
.option-chain-panel .oc-context dt { color: var(--oc-muted); font-size: 12px; }
.option-chain-panel .oc-context dd { margin: 4px 0 0; font-size: 16px; font-weight: 600; overflow-wrap: anywhere; }
.option-chain-panel .oc-context label { display: flex; flex-direction: column; gap: 4px; min-width: 0; font-size: 12px; color: var(--oc-muted); }
.option-chain-panel .oc-context select { width: 100%; font-size: 16px; }
.option-chain-panel .oc-file { margin-bottom: 12px; font-size: 12px; overflow-wrap: anywhere; }
.option-chain-panel .oc-tabs { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 6px; margin: 12px 0; }
.option-chain-panel .oc-tabs button { min-width: 0; white-space: normal; font-weight: 600; }
.option-chain-panel .oc-tabs [aria-selected="true"] { background: #1b3b48; color: #a4f0fa; border-color: var(--oc-accent); box-shadow: inset 0 -3px 0 var(--oc-accent); }
.option-chain-panel .oc-summary { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 135px), 1fr)); gap: 8px; margin: 12px 0; }
.option-chain-panel .oc-summary dl { min-width: 0; margin: 0; padding: 12px; border: 1px solid var(--oc-line); border-radius: 6px; background: var(--oc-surface); }
.option-chain-panel .oc-summary dt { color: var(--oc-muted); font-size: 12px; }
.option-chain-panel .oc-summary dd { margin: 6px 0 0; font-size: 18px; font-weight: 650; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
.option-chain-panel .oc-positive { color: var(--oc-up); }
.option-chain-panel .oc-negative { color: var(--oc-down); }
.option-chain-panel .oc-empty { padding: 28px 16px; border: 1px dashed var(--oc-line); border-radius: 6px; text-align: center; }
.option-chain-panel .oc-empty strong { display: block; margin-bottom: 8px; font-size: 16px; }
.option-chain-panel .oc-table-help { margin: 8px 0; font-size: 12px; }
.option-chain-panel .oc-scroll {
  width: 100%; max-width: 100%; overflow: auto; overscroll-behavior-x: contain;
  border: 1px solid var(--oc-line); border-radius: 6px; -webkit-overflow-scrolling: touch;
}
.option-chain-panel table { width: 100%; min-width: 1100px; border-collapse: separate; border-spacing: 0; font-variant-numeric: tabular-nums; }
.option-chain-panel table.oc-difference { min-width: 820px; }
.option-chain-panel caption { text-align: left; padding: 10px 12px; color: var(--oc-muted); font-size: 12px; background: var(--oc-bg); }
.option-chain-panel th, .option-chain-panel td { padding: 10px 12px; height: 44px; text-align: right; white-space: nowrap; border-bottom: 1px solid #314656; }
.option-chain-panel thead th { font-size: 12px; font-weight: 600; color: var(--oc-muted); background: #1a2c3c; }
.option-chain-panel thead th[scope="colgroup"] { text-align: center; color: var(--oc-text); border-bottom-color: var(--oc-line); }
.option-chain-panel tbody tr:last-child > * { border-bottom: 0; }
.option-chain-panel .oc-strike { position: sticky; left: 0; z-index: 1; border-right: 1px solid var(--oc-line); background: #182c3c; color: var(--oc-text); text-align: left; }
.option-chain-panel thead .oc-strike { z-index: 2; }
.option-chain-panel .oc-atm-row td { background: #24291f; }
.option-chain-panel .oc-atm-row .oc-strike { background: #3b3522; color: var(--oc-atm); box-shadow: inset 3px 0 0 var(--oc-atm); }
.option-chain-panel .oc-atm-mark { display: block; font-size: 10px; letter-spacing: .05em; }
.option-chain-panel .oc-pe-start { border-left: 1px solid var(--oc-line); }
.option-chain-panel .oc-diff-column { font-weight: 650; background: #152b32; }
.option-chain-panel .oc-pagination { margin: 12px 0; }
.option-chain-panel .oc-pagination span { color: var(--oc-muted); font-size: 12px; }
.option-chain-panel .oc-help { border-top: 1px solid var(--oc-line); margin-top: 16px; }
.option-chain-panel .oc-help summary { display: flex; align-items: center; min-height: 44px; padding: 8px 0; cursor: pointer; font-weight: 600; list-style: none; }
.option-chain-panel .oc-help summary::before { content: "+"; margin-right: 8px; color: var(--oc-accent); }
.option-chain-panel .oc-help[open] summary::before { content: "−"; }
.option-chain-panel .oc-help summary::-webkit-details-marker { display: none; }
.option-chain-panel .oc-help p { margin: 8px 0; }
.option-chain-panel .oc-help code { display: block; padding: 10px; border-radius: 4px; background: #0d151e; color: var(--oc-text); overflow-wrap: anywhere; font-size: 12px; }
.option-chain-panel .oc-source { margin-top: 12px; font-size: 12px; }
.option-chain-panel .oc-sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; border: 0; }
@media (forced-colors: active) {
  .option-chain-panel .oc-tabs [aria-selected="true"], .option-chain-panel .oc-atm-row .oc-strike { outline: 2px solid Highlight; outline-offset: -3px; }
}
`;

function Value({ value, signed = false }: { value: number | null; signed?: boolean }) {
  if (value === null) return <><span aria-hidden="true">—</span><span className="oc-sr-only">Not supplied or unavailable</span></>;
  const sign = signed && value > 0 ? '+' : '';
  return <span className={signed ? value > 0 ? 'oc-positive' : value < 0 ? 'oc-negative' : undefined : undefined}>{sign}{numberFormat.format(value)}</span>;
}

function Strike({ row, atm }: { row: OptionChainRow; atm: number | null }) {
  return <th scope="row" className="oc-strike">
    {numberFormat.format(row.strike)}
    {row.strike === atm && <span className="oc-atm-mark" title="Nearest imported strike to the supplied spot. Ties use the lower strike.">ATM · nearest</span>}
  </th>;
}

function ChainTable({ rows, atm, difference, symbol, expiry, helpId }: {
  rows: OptionChainRow[]; atm: number | null; difference: boolean;
  symbol: string | null; expiry: string | null; helpId: string;
}) {
  return <div className="oc-scroll" role="region" tabIndex={0}
    aria-label={`${difference ? 'PE minus CE difference' : 'Option chain'} table, horizontally scrollable`} aria-describedby={helpId}>
    <table className={difference ? 'oc-difference' : undefined}>
      <caption>{symbol ?? 'Symbol not supplied'} · Expiry: {expiry ?? 'not supplied'} · Imported snapshot</caption>
      {difference ? <thead><tr>
        <th scope="col" className="oc-strike">Strike</th>
        <th scope="col">CE OI</th><th scope="col">PE OI</th><th scope="col">PE − CE OI</th>
        <th scope="col">CE ΔOI</th><th scope="col">PE ΔOI</th><th scope="col">PE − CE ΔOI</th>
      </tr></thead> : <thead>
        <tr><th scope="col" rowSpan={2} className="oc-strike">Strike</th><th scope="colgroup" colSpan={5}>CE · Calls</th><th scope="colgroup" colSpan={5} className="oc-pe-start">PE · Puts</th></tr>
        <tr>{['CE', 'PE'].map(side => ['LTP', 'OI', 'ΔOI', 'Volume', 'IV'].map((label, index) =>
          <th scope="col" key={`${side}-${label}`} className={side === 'PE' && index === 0 ? 'oc-pe-start' : undefined} aria-label={`${side} ${label}`}>{label}</th>))}</tr>
      </thead>}
      <tbody>{rows.map(row => <tr key={row.strike} className={row.strike === atm ? 'oc-atm-row' : undefined}>
        <Strike row={row} atm={atm} />
        {difference ? <>
          <td><Value value={row.ceOi} /></td><td><Value value={row.peOi} /></td>
          <td className="oc-diff-column"><Value value={row.peCeOiDiff} signed /></td>
          <td><Value value={row.ceOiChange} signed /></td><td><Value value={row.peOiChange} signed /></td>
          <td className="oc-diff-column"><Value value={row.peCeOiChange} signed /></td>
        </> : <>
          <td><Value value={row.ceLtp} /></td><td><Value value={row.ceOi} /></td><td><Value value={row.ceOiChange} signed /></td><td><Value value={row.ceVolume} /></td><td><Value value={row.ceIv} /></td>
          <td className="oc-pe-start"><Value value={row.peLtp} /></td><td><Value value={row.peOi} /></td><td><Value value={row.peOiChange} signed /></td><td><Value value={row.peVolume} /></td><td><Value value={row.peIv} /></td>
        </>}
      </tr>)}</tbody>
    </table>
  </div>;
}

/** Mount with <OptionChainPanel />. The backend persists an immutable local snapshot. */
export function OptionChainPanel() {
  const id = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const importRequest = useRef(0);
  const [snapshot, setSnapshot] = useState<OptionChainSnapshot | null>(null);
  const [sourceName, setSourceName] = useState('');
  const [expiry, setExpiry] = useState<string | null>(null);
  const [tab, setTab] = useState(0);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState('No snapshot loaded. Import a licensed or user-provided file.');
  useEffect(() => {
    let alive = true;
    getSnapshots().then(({ snapshots }) => {
      const latest = snapshots[0];
      if (!latest || !alive) return;
      return getSnapshot(latest.snapshotId).then(next => {
        if (!alive) return;
        setSnapshot(next as OptionChainSnapshot);
        setSourceName(next.sourceName);
        setExpiry(next.rows[0]?.expiry ?? null);
        setNotice(`Restored persisted snapshot ${next.snapshotId.slice(0, 8)}…`);
      });
    }).catch(() => { if (alive) setNotice('Backend snapshot store unavailable. You can retry the import.'); });
    return () => { alive = false; };
  }, []);
  useEffect(() => () => { importRequest.current++; }, []);

  const expiries = useMemo(() => [...new Set(snapshot?.rows.map(row => row.expiry) ?? [])], [snapshot]);
  const rows = useMemo(() => snapshot?.rows.filter(row => row.expiry === expiry) ?? [], [snapshot, expiry]);
  const summary = useMemo(() => rows.length ? summarizeOptionRows(rows) : null, [rows]);
  const atm = useMemo(() => findAtmStrike(rows, snapshot?.spot ?? null), [rows, snapshot?.spot]);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const visibleRows = rows.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = ''; // Permit retrying the same file after a validation error.
    if (!file) return;
    const request = ++importRequest.current;
    setLoading(true); setError(null); setNotice('Reading local file…');
    try {
      if (file.size > MAX_OPTION_CHAIN_FILE_BYTES) throw new Error('File is too large. Choose a CSV or JSON file up to 5 MB.');
      let text: string;
      try { text = await file.text(); }
      catch { throw new Error('Could not read this file. Choose a readable CSV or JSON file again.'); }
      if (request !== importRequest.current) return;
      const response = await importSnapshot(file.name, text);
      const next = response.snapshot as OptionChainSnapshot;
      setSnapshot(next); setSourceName(next.sourceName ?? file.name); setExpiry(next.rows[0]?.expiry ?? null); setPage(0);
      setNotice(`Persisted ${numberFormat.format(next.rows.length)} option rows · snapshot ${next.snapshotId?.slice(0, 8) ?? 'saved'}…`);
    } catch (cause) {
      if (request !== importRequest.current) return;
      setError(cause instanceof Error ? cause.message : 'Import failed. Check the file format and try again.');
      setNotice('Import not applied.');
    } finally {
      if (request === importRequest.current) setLoading(false);
    }
  }

  function clear() {
    importRequest.current++;
    setSnapshot(null); setSourceName(''); setExpiry(null); setPage(0);
    setError(null); setLoading(false); setNotice('Snapshot cleared from this view. The persisted record remains available after refresh.');
  }

  function handleTabKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next: number;
    if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
    else if (event.key === 'ArrowLeft') next = (index + tabs.length - 1) % tabs.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = tabs.length - 1;
    else return;
    event.preventDefault(); setTab(next); tabRefs.current[next]?.focus();
  }

  return <section className="option-chain-panel" aria-labelledby={`${id}-title`}>
    <style>{panelStyles}</style>
    <div className="oc-header">
      <div><h3 id={`${id}-title`}>Options workspace</h3><span className="oc-badge">LOCAL SNAPSHOT · NOT LIVE</span></div>
      <div className="oc-actions">
        <button type="button" className="oc-import" onClick={() => inputRef.current?.click()} disabled={loading} aria-describedby={`${id}-import-help`}>{loading ? 'Reading file…' : 'Import CSV / JSON'}</button>
        <input ref={inputRef} type="file" hidden accept=".csv,.json,text/csv,application/json" aria-label="Choose an option-chain CSV or JSON file" onChange={importFile} />
        <button type="button" onClick={clear} disabled={!snapshot && !error && !loading}>Clear</button>
      </div>
    </div>
     <p id={`${id}-import-help`} className="oc-label">Up to 5 MB · validated and persisted by the local backend · no live feed</p>
    <p className="oc-notice" role="status" aria-live="polite" aria-atomic="true">{notice}</p>
    {error && <div role="alert" className="oc-error"><strong>Unable to import</strong><p>{error}</p>{snapshot && <p>The previous snapshot is still shown below.</p>}</div>}

    <div className="oc-context">
      <dl><dt>Symbol</dt><dd>{snapshot?.symbol ?? 'Not supplied'}</dd></dl>
      <label htmlFor={`${id}-expiry`}>Expiry · verify monthly
        <select id={`${id}-expiry`} value={expiry ?? ''} disabled={!snapshot} onChange={event => { setExpiry(event.target.value || null); setPage(0); }}>
          {expiries.length ? expiries.map(value => <option key={value ?? ''} value={value ?? ''}>{value ?? 'Not supplied'}</option>) : <option value="">No expiry loaded</option>}
        </select>
      </label>
      <dl><dt>Spot · from file</dt><dd><Value value={snapshot?.spot ?? null} /></dd></dl>
    </div>
    {snapshot && <p className="oc-file">Source file: {snapshot.sourceName ?? sourceName} · {snapshot.format.toUpperCase()}{snapshot.asOf ? ` · Source time: ${snapshot.asOf}` : ' · Source time not supplied'}{snapshot.snapshotId ? ` · ID: ${snapshot.snapshotId.slice(0, 10)}…` : ''}</p>}

    <div role="tablist" aria-label="Option analysis views" className="oc-tabs">
      {tabs.map((title, index) => <button key={title} type="button" role="tab" id={`${id}-tab-${index}`}
        ref={node => { tabRefs.current[index] = node; }}
        aria-selected={tab === index} aria-controls={`${id}-panel-${index}`} tabIndex={tab === index ? 0 : -1}
        onClick={() => setTab(index)} onKeyDown={event => handleTabKey(event, index)}>{title}</button>)}
    </div>

    {tabs.map((title, index) => <div key={title} role="tabpanel" id={`${id}-panel-${index}`} aria-labelledby={`${id}-tab-${index}`} hidden={tab !== index} tabIndex={0}>
      {tab === index && (snapshot && summary ? <>
        <p className="oc-label">{numberFormat.format(summary.strikes)} strikes · Totals for selected expiry, all pages</p>
        <div className="oc-summary">
          <dl><dt>CE OI · Calls</dt><dd><Value value={summary.ceOi} /></dd></dl>
          <dl><dt>PE OI · Puts</dt><dd><Value value={summary.peOi} /></dd></dl>
          <dl><dt>PE − CE OI</dt><dd><Value value={summary.peCeOiDiff} signed /></dd></dl>
          <dl><dt>PE − CE ΔOI</dt><dd><Value value={summary.peCeOiChange} signed /></dd></dl>
          <dl><dt>OI PCR · PE / CE</dt><dd>{summary.oiPcr === null ? <Value value={null} /> : ratioFormat.format(summary.oiPcr)}</dd></dl>
        </div>
        <p className="oc-table-help" id={`${id}-table-help-${index}`}>Swipe or scroll sideways. Strike stays visible. OI = open interest; ΔOI = OI change; — = unavailable.</p>
        {index === 1 && <p className="oc-table-help">PE − CE = put value minus call value. Positive means more PE; negative means more CE. Not a trade signal.</p>}
        <ChainTable rows={visibleRows} atm={atm} difference={index === 1} symbol={snapshot.symbol} expiry={expiry} helpId={`${id}-table-help-${index}`} />
        <div className="oc-pagination" aria-label="Strike pages">
          <span role="status">Rows {numberFormat.format(page * PAGE_SIZE + 1)}–{numberFormat.format(Math.min((page + 1) * PAGE_SIZE, rows.length))} of {numberFormat.format(rows.length)} · Page {page + 1} of {pages}</span>
          {pages > 1 && <div className="oc-actions"><button type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)} aria-label="Previous strike page">Previous</button><button type="button" disabled={page >= pages - 1} onClick={() => setPage(value => value + 1)} aria-label="Next strike page">Next</button></div>}
        </div>
        <p className="oc-table-help">{snapshot.spot === null ? 'ATM unavailable: no spot supplied.' : 'ATM marks the nearest imported strike to spot; ties use the lower strike.'} Missing OI changes make the change total unavailable. PCR is unavailable when CE OI is zero.</p>
      </> : <div className="oc-empty"><strong>{index === 0 ? 'Import an option snapshot' : 'No PE-CE differences yet'}</strong><p>Choose a CSV or JSON file with strike, CE OI and PE OI. Both views use the same local snapshot. No market values are preloaded.</p></div>)}
    </div>)}

    <details className="oc-help"><summary>File format and validation</summary>
      <p>CSV headers or JSON row fields:</p><code>{headerList}</code>
      <p>Required: strike, ce_oi and pe_oi. All other fields are optional; missing values remain unavailable. Invalid rows reject the entire import.</p>
      <p>JSON accepts a row array, or an object with a rows (or data) array. Optional metadata: symbol, expiry, spot, as_of. CSV may include those columns. One symbol and one snapshot per file.</p>
      <p>Case, spaces, underscores and camelCase are accepted. Explicit aliases include strike_price, call_oi and put_oi. Quote CSV numbers containing commas. OI and volume must be non-negative integer counts; OI changes may be negative.</p>
      <p>Keep expiry labels consistent. Choose a monthly expiry from your source; monthly status is not inferred. One CE/PE row per strike and expiry, up to 10,000 rows.</p>
      <p>LTP = last traded price; IV = implied volatility. LTP, IV and count units stay as supplied; no percentage or lot-size conversion is applied. Use the same units for CE and PE.</p>
    </details>
    <p className="oc-source">StockMojo live scraping is not built in. Only user-provided or licensed data is accepted. Imported values are not independently verified.</p>
  </section>;
}

export default OptionChainPanel;
