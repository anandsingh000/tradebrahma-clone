import type { OptionChainSnapshot } from './optionChain';

const WRITE_CAPABILITY = 'local-paper-lab-v1';

export type OnlineQuote = { quoteId?: string; provider: 'UPSTOX' | 'ANGEL_ONE' | 'DHANHQ'; symbol: string; instrumentKey: string; exchange: string; ltp: number; change: number | null; changePercent: number | null; sourceAsOf: string | null; receivedAt: string; staleAfterSeconds: number };
export type OnlineState = { provider: string | null; status: 'NOT_CONNECTED' | 'CONNECTING' | 'CONNECTED' | 'ERROR'; message: string; instrument: string | null; lastUpdate: string | null; quote: OnlineQuote | null };
export type OnlinePosition = { contractKey: string; provider: string; symbol: string; instrumentKey: string; quantity: number; averagePrice: number; realizedPnl: number };
export type OnlineAccount = { accountId: string; mode: 'PAPER_ONLINE'; initialCash: number; cash: number; orderCount: number; positions: OnlinePosition[] };
export type OnlineOrder = { id: string; idempotencyKey: string; quoteId: string; provider: string; symbol: string; instrumentKey: string; side: 'BUY' | 'SELL'; quantity: number; requestedPrice: number | null; fillPrice: number; status: string; fees: number; sourceAsOf: string | null; receivedAt: string; createdAt: string };

export type SnapshotSummary = Pick<OptionChainSnapshot, 'format' | 'symbol' | 'spot' | 'asOf' | 'rows'> & {
  snapshotId: string;
  sourceName: string;
  contentHash: string;
  importedAt: string;
  provenance?: Record<string, unknown>;
};

export type PaperPosition = {
  contractKey: string;
  symbol: string | null;
  expiry: string | null;
  strike: number;
  optionSide: 'CE' | 'PE';
  quantity: number;
  averagePrice: number;
  realizedPnl: number;
};

export type PaperAccount = {
  accountId: string;
  mode: 'PAPER';
  initialCash: number;
  cash: number;
  positions: PaperPosition[];
  orderCount: number;
};

export type PaperOrder = {
  id: string;
  idempotencyKey: string;
  snapshotId: string;
  symbol: string | null;
  expiry: string | null;
  strike: number;
  optionSide: 'CE' | 'PE';
  side: 'BUY' | 'SELL';
  quantity: number;
  requestedPrice: number | null;
  fillPrice: number | null;
  status: string;
  fees: number;
  sourceAsOf: string | null;
  createdAt: string;
};

export type ResearchNote = {
  id: string;
  snapshotId: string | null;
  symbol: string | null;
  title: string;
  body: string;
  createdAt: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    cache: 'no-store',
  });
  let payload: unknown = null;
  try { payload = await response.json(); } catch { /* handled below */ }
  if (!response.ok) {
    const detail = payload && typeof payload === 'object' && 'detail' in payload && typeof payload.detail === 'string' ? payload.detail : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return payload as T;
}

export function getSnapshots() { return request<{ snapshots: SnapshotSummary[] }>('/api/snapshots'); }
export function getSnapshot(id: string) { return request<SnapshotSummary>(`/api/snapshots/${encodeURIComponent(id)}`); }
export function getPaperAccount() { return request<{ account: PaperAccount }>('/api/paper/account'); }
export function getPaperOrders() { return request<{ orders: PaperOrder[] }>('/api/paper/orders'); }
export function getNotes() { return request<{ notes: ResearchNote[] }>('/api/research/notes'); }
export function getOnlineState() { return request<OnlineState>('/api/online/state'); }
export function getOnlineAccount() { return request<{ account: OnlineAccount }>('/api/paper/online/account'); }
export function getOnlineOrders() { return request<{ orders: OnlineOrder[] }>('/api/paper/online/orders'); }

export function connectOnline(payload: Record<string, string>) {
  return request<{ state: OnlineState; paper: OnlineAccount }>('/api/connect', {
    method: 'POST', headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY }, body: JSON.stringify(payload),
  });
}

export function disconnectOnline() {
  return request<{ state: OnlineState }>('/api/disconnect', { method: 'POST', headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY }, body: '{}' });
}

export function startUpstoxOAuth(payload: { client_id: string; client_secret: string; redirect_uri: string; instrument_key: string }) {
  return request<{ url: string }>('/api/upstox/oauth/start', { method: 'POST', headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY }, body: JSON.stringify(payload) });
}

export function getMoneyMindUpstoxState() {
  return request<OnlineState & { mode?: string; quoteCount?: number }>('/api/moneymind/upstox/state');
}

export function connectMoneyMindUpstox(access_token: string) {
  return request<{ state: OnlineState & { mode?: string; quoteCount?: number } }>('/api/moneymind/upstox/connect', {
    method: 'POST',
    headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY },
    body: JSON.stringify({ access_token }),
  });
}

export function disconnectMoneyMindUpstox() {
  return request<{ state: OnlineState & { mode?: string; quoteCount?: number } }>('/api/moneymind/upstox/disconnect', {
    method: 'POST',
    headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY },
    body: '{}',
  });
}

export function importSnapshot(sourceName: string, content: string) {
  return request<{ snapshot: SnapshotSummary }>('/api/snapshots/import', {
    method: 'POST',
    headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY },
    body: JSON.stringify({ sourceName, content, provenance: { kind: 'user_import', source: sourceName } }),
  });
}

export function createPaperOrder(payload: {
  snapshotId: string; expiry: string | null; strike: number; optionSide: 'CE' | 'PE'; side: 'BUY' | 'SELL'; quantity: number; idempotencyKey: string;
}) {
  return request<{ order: PaperOrder; account: PaperAccount }>('/api/paper/orders', {
    method: 'POST',
    headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY },
    body: JSON.stringify(payload),
  });
}

export function createNote(payload: { title: string; body: string; symbol?: string; snapshotId?: string }) {
  return request<{ note: ResearchNote }>('/api/research/notes', {
    method: 'POST',
    headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY },
    body: JSON.stringify(payload),
  });
}

export function createOnlinePaperOrder(payload: { symbol: string; instrumentKey: string; side: 'BUY' | 'SELL'; quantity: number; idempotencyKey: string }) {
  return request<{ order: OnlineOrder; account: OnlineAccount; quote: OnlineQuote }>('/api/paper/online/orders', {
    method: 'POST', headers: { 'X-Lab-Write-Token': WRITE_CAPABILITY }, body: JSON.stringify(payload),
  });
}
