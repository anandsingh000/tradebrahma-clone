import { useEffect, useMemo, useState } from 'react';
import { createPaperOrder, getPaperAccount, getPaperOrders, getSnapshot, getSnapshots, type PaperAccount, type PaperOrder, type SnapshotSummary } from './api';
import type { OptionChainSnapshot } from './optionChain';

const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 });
const number = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });

export default function PaperTradingPanel() {
  const [summaries, setSummaries] = useState<SnapshotSummary[]>([]);
  const [snapshot, setSnapshot] = useState<OptionChainSnapshot & { snapshotId: string } | null>(null);
  const [account, setAccount] = useState<PaperAccount | null>(null);
  const [orders, setOrders] = useState<PaperOrder[]>([]);
  const [expiry, setExpiry] = useState<string | null>(null);
  const [contract, setContract] = useState('');
  const [optionSide, setOptionSide] = useState<'CE' | 'PE'>('CE');
  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [quantity, setQuantity] = useState(1);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('Paper orders fill only from a persisted imported snapshot.');
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    const [snapshotList, accountResponse, orderResponse] = await Promise.all([getSnapshots(), getPaperAccount(), getPaperOrders()]);
    setSummaries(snapshotList.snapshots); setAccount(accountResponse.account); setOrders(orderResponse.orders);
    const first = snapshotList.snapshots[0];
    if (first) {
      const full = await getSnapshot(first.snapshotId) as OptionChainSnapshot & { snapshotId: string };
      setSnapshot(full); setExpiry(previous => previous ?? full.rows[0]?.expiry ?? null); setContract(previous => previous || String(full.rows[0]?.strike ?? ''));
    }
  };
  useEffect(() => { load().catch(cause => setError(cause instanceof Error ? cause.message : 'Could not load paper account.')); }, []);

  const expiries = useMemo(() => [...new Set(snapshot?.rows.map(row => row.expiry) ?? [])], [snapshot]);
  const rows = useMemo(() => snapshot?.rows.filter(row => row.expiry === expiry) ?? [], [snapshot, expiry]);
  const selected = rows.find(row => String(row.strike) === contract) ?? rows[0];
  const selectedPrice = selected ? optionSide === 'CE' ? selected.ceLtp : selected.peLtp : null;
  const submit = async () => {
    if (!snapshot || !selected || selectedPrice === null || selectedPrice === undefined) { setError('Choose a contract with an imported LTP first.'); return; }
    setBusy(true); setError(null);
    try {
      const key = `${snapshot.snapshotId}-${expiry ?? 'na'}-${selected.strike}-${optionSide}-${side}-${quantity}-${Date.now()}`;
      const response = await createPaperOrder({ snapshotId: snapshot.snapshotId!, expiry, strike: selected.strike, optionSide, side, quantity, idempotencyKey: key });
      setAccount(response.account); setMessage(`${side} ${quantity} ${optionSide} filled at ${money.format(response.order.fillPrice ?? selectedPrice)} from snapshot ${snapshot.snapshotId!.slice(0, 8)}…`);
      setOrders((current) => [response.order, ...current]);
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Paper order failed.'); }
    finally { setBusy(false); }
  };

  return <div className="lab-panel">
    <div className="lab-banner"><div><strong>PAPER LAB · ₹{number.format(account?.initialCash ?? 250000)} virtual capital</strong><p>No broker route. No live order. Every fill cites an imported snapshot.</p></div><span className="badge">PAPER ONLY</span></div>
    {error && <p className="lab-error" role="alert">{error}</p>}
    <p className="lab-notice" role="status">{message}</p>
    {!snapshot ? <div className="empty"><strong>Import an option snapshot first</strong><p>The paper engine refuses synthetic prices and cannot trade without a persisted source snapshot.</p></div> : <>
      <div className="lab-grid">
        <label>Snapshot<select value={snapshot.snapshotId} onChange={async event => { const next = await getSnapshot(event.target.value) as OptionChainSnapshot & { snapshotId: string }; setSnapshot(next); setExpiry(next.rows[0]?.expiry ?? null); setContract(String(next.rows[0]?.strike ?? '')); }}>
          {summaries.map(item => <option key={item.snapshotId} value={item.snapshotId}>{item.symbol ?? 'Unknown'} · {item.sourceName} · {item.snapshotId.slice(0, 8)}</option>)}
        </select></label>
        <label>Expiry<select value={expiry ?? ''} onChange={event => { setExpiry(event.target.value || null); setContract(''); }}>{expiries.map(item => <option key={item ?? 'none'} value={item ?? ''}>{item ?? 'Not supplied'}</option>)}</select></label>
        <label>Strike<select value={contract} onChange={event => setContract(event.target.value)}>{rows.map(row => <option key={row.strike} value={row.strike}>{number.format(row.strike)} · CE {row.ceLtp == null ? '—' : money.format(row.ceLtp)} · PE {row.peLtp == null ? '—' : money.format(row.peLtp)}</option>)}</select></label>
        <label>Option side<select value={optionSide} onChange={event => setOptionSide(event.target.value as 'CE' | 'PE')}><option>CE</option><option>PE</option></select></label>
        <label>Action<select value={side} onChange={event => setSide(event.target.value as 'BUY' | 'SELL')}><option>BUY</option><option>SELL</option></select></label>
        <label>Quantity<input type="number" min={1} step={1} value={quantity} onChange={event => setQuantity(Math.max(1, Number(event.target.value) || 1))} /></label>
      </div>
      <div className="lab-orderbar"><strong>Reference fill: {selectedPrice == null ? 'UNAVAILABLE' : money.format(selectedPrice)}</strong><button onClick={submit} disabled={busy || selectedPrice == null}>{busy ? 'Filling…' : `Confirm paper ${side}`}</button></div>
    </>}
    <div className="lab-summary"><div><span>Cash</span><strong>{money.format(account?.cash ?? 250000)}</strong></div><div><span>Open positions</span><strong>{account?.positions.length ?? 0}</strong></div><div><span>Orders</span><strong>{account?.orderCount ?? 0}</strong></div></div>
    {account?.positions.length ? <div className="lab-table-wrap"><table className="lab-table"><caption>Paper positions</caption><thead><tr><th>Contract</th><th>Qty</th><th>Avg price</th><th>Realized P&amp;L</th></tr></thead><tbody>{account.positions.map(position => <tr key={position.contractKey}><td>{position.symbol ?? 'UNKNOWN'} · {position.expiry ?? '—'} · {number.format(position.strike)} {position.optionSide}</td><td>{number.format(position.quantity)}</td><td>{money.format(position.averagePrice)}</td><td>{money.format(position.realizedPnl)}</td></tr>)}</tbody></table></div> : null}
    {orders.length ? <div className="lab-table-wrap"><table className="lab-table"><caption>Recent fills</caption><thead><tr><th>Side</th><th>Contract</th><th>Qty</th><th>Fill</th><th>Source time</th></tr></thead><tbody>{orders.slice(0, 8).map(order => <tr key={order.id}><td className={order.side === 'BUY' ? 'positive' : 'negative'}>{order.side}</td><td>{number.format(order.strike)} {order.optionSide}</td><td>{order.quantity}</td><td>{order.fillPrice == null ? '—' : money.format(order.fillPrice)}</td><td>{order.sourceAsOf ?? 'Not supplied'}</td></tr>)}</tbody></table></div> : null}
  </div>;
}
