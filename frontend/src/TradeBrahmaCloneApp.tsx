import { useCallback, useEffect, useState } from 'react';
import TradeBrahmaDashboard, {
  type TradeBrahmaDashboardData,
  type TradeBrahmaMessage,
  type TradeBrahmaSignal,
  type TradeBrahmaWatchlistRow,
} from './TradeBrahmaDashboard';

type JsonObject = Record<string, unknown>;

type OptionsPayload = JsonObject & {
  universes?: unknown[];
  timeframes?: unknown[];
  periodSets?: unknown[];
};

type SearchPayload = JsonObject & { results?: unknown[] };
type MessagesPayload = JsonObject & { data?: unknown[]; messages?: unknown[] };

function isObject(value: unknown): value is JsonObject {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function text(value: unknown, fallback = ''): string {
  return typeof value === 'string' || typeof value === 'number' ? String(value) : fallback;
}

function numeric(value: unknown): number | undefined {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  if (typeof value === 'string' && value.trim() && Number.isFinite(Number(value))) return Number(value);
  return undefined;
}

function timestamp(value: unknown): string | null {
  const numberValue = numeric(value);
  if (numberValue !== undefined) {
    const milliseconds = numberValue < 1_000_000_000_000 ? numberValue * 1000 : numberValue;
    const parsed = new Date(milliseconds);
    return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
  }
  if (typeof value === 'string' && value.trim()) {
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? value : parsed.toISOString();
  }
  return null;
}

async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal, cache: 'no-store', headers: { Accept: 'application/json' } });
  let payload: unknown = null;
  try { payload = await response.json(); } catch { /* handled by the status below */ }
  if (!response.ok) {
    const detail = isObject(payload) && typeof payload.detail === 'string'
      ? payload.detail
      : `Clone data request failed (${response.status}).`;
    throw new Error(detail);
  }
  return payload as T;
}

function searchRows(payload: SearchPayload): TradeBrahmaWatchlistRow[] {
  const rows = Array.isArray(payload.results) ? payload.results : [];
  return rows.flatMap((value) => {
    if (!isObject(value)) return [];
    const symbol = text(value.symbol ?? value.tradingSymbol).trim();
    if (!symbol) return [];
    return [{
      symbol,
      name: text(value.name) || undefined,
      market: text(value.exchange, 'NSE'),
    }];
  }).slice(0, 25);
}

function publicMessages(payload: MessagesPayload): Array<JsonObject & { index: number }> {
  const values = Array.isArray(payload.data) ? payload.data : Array.isArray(payload.messages) ? payload.messages : [];
  return values.flatMap((value, index) => isObject(value) ? [{ ...value, index }] : []);
}

function messageTone(value: JsonObject): TradeBrahmaMessage['tone'] {
  const textValue = `${text(value.levels)} ${text(value.message)} ${text(value.script)}`.toLowerCase();
  if (textValue.includes('bear')) return 'negative';
  if (textValue.includes('bull') || textValue.includes('buy')) return 'positive';
  return 'accent';
}

function mapMessages(payload: MessagesPayload): { messages: TradeBrahmaMessage[]; signals: TradeBrahmaSignal[] } {
  const values = publicMessages(payload);
  const messages = values.map((value) => {
    const id = text(value.id, `message-${value.index}`);
    const title = text(value.message ?? value.script, 'Public market message');
    const body = [text(value.levels), text(value.urgency ? `Urgency: ${value.urgency}` : '')]
      .filter(Boolean)
      .join(' · ') || 'Published upstream message; no price claim is made by this clone.';
    return {
      id,
      title,
      body,
      timestamp: timestamp(value.updatedAt ?? value.createdAt ?? value.signalGeneratedDate),
      tone: messageTone(value),
    };
  });
  const signals = values.map((value) => {
    const symbol = text(value.tradingSymbol ?? value.script, 'MARKET');
    const title = text(value.message ?? value.script, 'Public market message');
    const levels = text(value.levels, 'Published message');
    return {
      id: text(value.id, `signal-${value.index}`),
      symbol,
      title,
      message: levels,
      timestamp: timestamp(value.updatedAt ?? value.createdAt ?? value.signalGeneratedDate),
      tone: messageTone(value),
      tag: text(value.urgency ?? value.instrumentClass, 'PUBLIC'),
    };
  });
  return { messages, signals };
}

function universeCount(options: OptionsPayload): number {
  const universes = Array.isArray(options.universes) ? options.universes : [];
  return universes.reduce<number>((total, value) => {
    if (!isObject(value)) return total;
    return total + (numeric(value.count) ?? 0);
  }, 0);
}

function buildData(options: OptionsPayload, search: SearchPayload, messagesPayload: MessagesPayload): TradeBrahmaDashboardData {
  const watchlist = searchRows(search);
  const mappedMessages = mapMessages(messagesPayload);
  const universes = Array.isArray(options.universes) ? options.universes.length : 0;
  const instruments = numeric(search.count) ?? watchlist.length;
  const publicUniverseSize = universeCount(options);
  return {
    // Public metadata and announcement endpoints are not a live quote stream.
    isLive: false,
    lastUpdated: new Date().toISOString(),
    marketLabel: 'Testing mode · TradeBrahma public metadata',
    kpis: [
      { id: 'universes', label: 'Scanner universes', value: universes || '—', delta: 'PUBLIC', caption: `${publicUniverseSize.toLocaleString('en-IN')} instruments listed`, tone: 'accent' },
      { id: 'messages', label: 'Public messages', value: mappedMessages.messages.length || '—', delta: 'UPSTREAM', caption: 'Published announcements only', tone: 'neutral' },
      { id: 'instruments', label: 'Search matches', value: instruments || '—', delta: 'RELIANCE', caption: 'Metadata search result count', tone: 'positive' },
      { id: 'access', label: 'Private data access', value: 'OFF', delta: 'HONEST', caption: 'No auth bypass or fake quotes', tone: 'neutral' },
    ],
    chart: { title: 'Market price canvas', subtitle: 'Authenticated quote history is not available to the public clone.', points: [] },
    watchlist,
    signals: mappedMessages.signals,
    messages: mappedMessages.messages,
    emaResults: [],
  };
}

export default function TradeBrahmaCloneApp() {
  const [data, setData] = useState<TradeBrahmaDashboardData>();
  const [status, setStatus] = useState<'loading' | 'success' | 'error'>('loading');
  const [error, setError] = useState<string>();
  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE');

  const load = useCallback(async (signal?: AbortSignal) => {
    setStatus('loading');
    setError(undefined);
    try {
      const [options, messages, search] = await Promise.all([
        requestJson<OptionsPayload>('/api/clone/ema/options', signal),
        requestJson<MessagesPayload>('/api/clone/messages?limit=50', signal),
        requestJson<SearchPayload>('/api/clone/ema/search?q=RELIANCE&limit=25', signal),
      ]);
      setData(buildData(options, search, messages));
      setStatus('success');
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === 'AbortError') return;
      setStatus('error');
      setError(cause instanceof Error ? cause.message : 'Could not load public clone data.');
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const refresh = useCallback(() => load(), [load]);

  const runPublicSearch = useCallback(async () => {
    const query = selectedSymbol.trim() || 'RELIANCE';
    const search = await requestJson<SearchPayload>(`/api/clone/ema/search?q=${encodeURIComponent(query)}&limit=25`);
    setData((current) => current ? {
      ...current,
      lastUpdated: new Date().toISOString(),
      watchlist: searchRows(search),
      kpis: current.kpis?.map((kpi) => kpi.id === 'instruments'
        ? { ...kpi, value: numeric(search.count) ?? searchRows(search).length, delta: query.toUpperCase(), caption: 'Public instrument metadata matches' }
        : kpi),
    } : current);
  }, [selectedSymbol]);

  const selectWatchlist = useCallback((row: TradeBrahmaWatchlistRow) => {
    setSelectedSymbol(row.symbol);
  }, []);

  const selectSignal = useCallback((signal: TradeBrahmaSignal) => {
    setSelectedSymbol(signal.symbol);
  }, []);

  return (
    <TradeBrahmaDashboard
      data={data}
      status={status}
      error={error}
      onRefresh={refresh}
      onSelectWatchlist={selectWatchlist}
      onSelectSignal={selectSignal}
      onRunEmaScan={runPublicSearch}
    />
  );
}
