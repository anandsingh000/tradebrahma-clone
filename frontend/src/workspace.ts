export const modules = [
  { id: 'overview', title: 'Instrument Overview', icon: '◈' },
  { id: 'watchlist', title: 'Market Analyzer', icon: '▦' },
  { id: 'chart', title: 'Chart', icon: '⌁' },
  { id: 'depth', title: 'SuperDOM', icon: '▤' },
  { id: 'flow', title: 'Order Flow', icon: '↕' },
  { id: 'tape', title: 'Time & Sales', icon: '≡' },
  { id: 'options', title: 'Options Chain', icon: '▥' },
  { id: 'paper', title: 'Paper Trading', icon: '◉' },
  { id: 'online', title: 'Online Paper Trading', icon: '◎' },
  { id: 'research', title: 'Research Book', icon: '✎' },
  { id: 'profile', title: 'Volume Profile', icon: '◒' },
  { id: 'alerts', title: 'Alerts', icon: '♧' },
  { id: 'settings', title: 'Settings', icon: '⚙' },
] as const;
export type PanelId = typeof modules[number]['id'];
export type PanelState = { id: PanelId; visible: boolean; minimized: boolean; width?: number; height?: number };
export type Layout = { name: string; panels: PanelState[] };
export type Preferences = { broker: string; threshold: number; clock: 'IST' | 'local' };
export const brokers = ['None selected', 'Upstox', 'Angel One SmartAPI', 'DhanHQ', 'Shoonya'];
export const defaults: Preferences = { broker: brokers[0], threshold: 60, clock: 'IST' };
export function initialPanels(): PanelState[] {
  return modules.map(({ id }) => ({ id, visible: id === 'options', minimized: false }));
}
export function readStored(key: string): unknown {
  try { return JSON.parse(localStorage.getItem(key) ?? 'null'); } catch { return null; }
}
function record(value: unknown): value is Record<string, unknown> { return !!value && typeof value === 'object' && !Array.isArray(value); }
export function validatePanels(value: unknown): PanelState[] | null {
  if (!Array.isArray(value) || value.length !== modules.length) return null;
  const seen = new Set<string>();
  const result: PanelState[] = [];
  for (const p of value) {
    if (!record(p) || !modules.some(m => m.id === p.id) || typeof p.visible !== 'boolean' || typeof p.minimized !== 'boolean' || seen.has(String(p.id))) return null;
    seen.add(String(p.id));
    const size = (v: unknown) => typeof v === 'number' && Number.isFinite(v) && v >= 240 && v <= 2400 ? v : undefined;
    result.push({ id: p.id as PanelId, visible: p.visible, minimized: p.minimized, width: size(p.width), height: size(p.height) });
  }
  return result;
}
export function loadLayouts(): Layout[] {
  const value = readStored('pulseflow.layouts.v1');
  if (!Array.isArray(value)) return [];
  return value.slice(0, 30).flatMap(v => {
    if (!record(v) || typeof v.name !== 'string' || !v.name.trim() || v.name.length > 60) return [];
    const panels = validatePanels(v.panels);
    return panels ? [{ name: v.name, panels }] : [];
  });
}
export function loadPreferences(): Preferences {
  const v = readStored('pulseflow.preferences.v1');
  if (!record(v)) return defaults;
  return {
    broker: typeof v.broker === 'string' && brokers.includes(v.broker) ? v.broker : defaults.broker,
    threshold: typeof v.threshold === 'number' && Number.isInteger(v.threshold) && v.threshold >= 50 && v.threshold <= 100 ? v.threshold : defaults.threshold,
    clock: v.clock === 'local' ? 'local' : 'IST',
  };
}
export function placePanel(panels: PanelState[], id: PanelId, before?: PanelId): PanelState[] {
  if (id === before) return panels.map(p => p.id === id ? { ...p, visible: true } : p);
  const moved = panels.find(p => p.id === id);
  if (!moved) return panels;
  const rest = panels.filter(p => p.id !== id);
  const index = before ? rest.findIndex(p => p.id === before) : rest.length;
  rest.splice(index < 0 ? rest.length : index, 0, { ...moved, visible: true });
  return rest;
}
