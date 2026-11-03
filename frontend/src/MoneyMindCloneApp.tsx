import { useCallback, useEffect, useMemo, useState, type ChangeEvent, type FormEvent, type ReactNode } from 'react';
import './MoneyMindClone.css';
import MoneyMindUpstoxPanel from './MoneyMindUpstoxPanel';
import OptionChainPanel from './OptionChainPanel';

type ViewId =
  | 'sector_screener'
  | 'strategy'
  | 'swing'
  | 'long_term'
  | 'bullish_trend'
  | 'growth_factor'
  | 'value_factor'
  | 'momentum_factor'
  | 'quality_factor'
  | 'period_10'
  | 'period_20'
  | 'period_30'
  | 'lt_1y'
  | 'lt_3y'
  | 'lt_5y'
  | 'investor_screener'
  | 'analyzer'
  | 'options'
  | 'portfolio'
  | 'my_watchlist'
  | 'screener_performance'
  | 'mos_screener'
  | 'common_picks'
  | 'budget_allocation'
  | 'guidance_positive'
  | 'guidance_negative'
  | 'famous_strategies'
  | 'multibagger'
  | 'undervalued_ema'
  | 'growth_quality'
  | 'short_term_trading'
  | 'sme_screener'
  | 'stocks_breakout'
  | 'chart_patterns_combo'
  | 'market_analysis'
  | 'most_traded'
  | 'all_instruments'
  | 'universe'
  | 'profile';

type Tone = 'positive' | 'negative' | 'neutral' | 'accent' | 'blue' | 'purple' | 'green' | 'red' | 'amber' | 'teal' | 'pink';

type Fundamentals = {
  status: 'VERIFIED' | 'REJECTED' | 'UNAVAILABLE' | string;
  source?: string | null;
  unit?: string | null;
  metrics?: Record<string, number>;
  rejected?: string[];
  message?: string;
};

type Stock = {
  symbol: string;
  name: string;
  sector: string;
  industry: string;
  marketCap: 'Large' | 'Mid' | 'Small' | 'Micro';
  marketCapCr?: number | null;
  score: number;
  signal: string;
  price: number;
  change: number;
  pe: number | null;
  pb?: number | null;
  ps?: number | null;
  forwardPe: number | null;
  eps: number | null;
  roe: number | null;
  roa?: number | null;
  grossMargin?: number | null;
  operatingMargin?: number | null;
  netMargin?: number | null;
  debtToEquity?: number | null;
  currentRatio?: number | null;
  revenueGrowth: number | null;
  earningsGrowth: number | null;
  quarterRevenueGrowth?: number | null;
  quarterEarningsGrowth?: number | null;
  revenueCr?: number | null;
  netIncomeCr?: number | null;
  freeCashFlowCr?: number | null;
  rsi: number;
  adx: number;
  volume: number;
  actualVolume?: number | null;
  trend: string;
  strategies: string[];
  stopLoss: number | null;
  target: number | null;
  high52: number;
  low52: number;
  allTimeHigh?: number | null;
  allTimeLow?: number | null;
  percentBelowAllTimeHigh?: number | null;
  percentAboveAllTimeLow?: number | null;
  valuationStatus?: string | null;
  isLive?: boolean;
  liveVolume?: number | null;
  quoteReceivedAt?: string | null;
  instrumentKey?: string;
  fundamentals?: Fundamentals;
  technicalScore?: number | null;
  fundamentalScore?: number | null;
  technicalRating?: number | null;
  technicalRatingLabel?: string | null;
  macd?: number | null;
  macdSignal?: number | null;
  sma20?: number | null;
  sma50?: number | null;
  sma200?: number | null;
  ema20?: number | null;
  position52w?: number | null;
  dataSource?: string;
  researchStatus?: string;
};

type AnalyzerCriterion = {
  label: string;
  passed: boolean | null;
  actual: string;
  required: string;
  explanation: string;
};

type AnalyzerIndicator = {
  key: string;
  label: string;
  value?: number | null;
  signalValue?: number | null;
  histogram?: number | null;
  display: string;
  signal: string;
  points: number;
  analysis: string;
};

type AnalyzerStrategy = {
  id: string;
  name: string;
  framework: string;
  status: string;
  score: number | null;
  summary: string;
  criteria: AnalyzerCriterion[];
};

type AnalyzerTechnical = {
  status: string;
  source?: string | null;
  ticker?: string;
  fetchedAt?: string;
  price?: number | null;
  changePercent?: number | null;
  historyPoints?: number;
  overallScore?: number | null;
  overallSignal?: string;
  trend?: string;
  indicators: AnalyzerIndicator[];
  movingAverages: Array<{ key: string; label: string; value?: number | null; display: string; deltaPercent?: number | null; signal: string; relation: string }>;
  strategies: AnalyzerStrategy[];
  levels?: { atr14?: number | null; support20?: number | null; resistance20?: number | null; high52?: number | null; low52?: number | null; position52w?: number | null };
  history: Array<{ date: string; close: number | null; volume: number }>;
  message?: string;
};

type AnalyzerStatement = {
  period: string;
  revenue: number | null;
  grossProfit: number | null;
  ebitda: number | null;
  ebit: number | null;
  netProfit: number | null;
  eps: number | null;
  derived?: Record<string, string>;
};

type AnalyzerFinancials = {
  status: string;
  source?: string | null;
  fetchedAt?: string;
  unit?: string;
  annual: AnalyzerStatement[];
  quarterly: AnalyzerStatement[];
  metrics: Record<string, number | string | null>;
  shareholding?: { period?: string | null; promoters?: number | null; fiis?: number | null; diis?: number | null };
  message?: string;
};

type AnalyzerNews = {
  status: string;
  source?: string | null;
  fetchedAt?: string;
  items: Array<{ title: string; url: string; source?: string | null; publishedAt?: string | null }>;
  message?: string;
};

type StockAnalysis = {
  symbol: string;
  fetchedAt?: string;
  technical: AnalyzerTechnical;
  financials: AnalyzerFinancials;
  news: AnalyzerNews;
  sources?: Array<{ name: string; status: string; role: string }>;
  errors?: string[];
};

type ResearchAgentStatus = {
  runId?: string | null;
  status: 'IDLE' | 'RUNNING' | 'COMPLETED' | 'FAILED' | string;
  startedAt?: string | null;
  completedAt?: string | null;
  lastUpdated?: string | null;
  force?: boolean;
  universeCount: number;
  updatedRows: number;
  message: string;
  agents: Array<{ id: string; name: string; description: string; status: string; updatedRows: number; coverage: number; message: string }>;
};

type UniverseRow = {
  symbol: string;
  name: string;
  exchange: string;
  exchanges: string[];
  isin: string | null;
  instrumentKey: string;
  instrumentType?: string | null;
  instrumentClass?: string | null;
  segment?: string | null;
  assetType?: string | null;
  underlyingType?: string | null;
  underlyingSymbol?: string | null;
  expiry?: number | null;
  expiryDate?: string | null;
  strikePrice?: number | null;
  lotSize?: number | null;
  minimumLot?: number | null;
  tickSize?: number | null;
  qtyMultiplier?: number | null;
  weekly?: boolean | null;
  securityType?: string | null;
  priceQuoteUnit?: string | null;
  price?: number | null;
  researchPrice?: number | null;
  change?: number | null;
  high52?: number | null;
  low52?: number | null;
  allTimeHigh?: number | null;
  allTimeLow?: number | null;
  percentBelowAllTimeHigh?: number | null;
  percentAboveAllTimeLow?: number | null;
  valuationStatus?: string | null;
  liveVolume?: number | null;
  isLive?: boolean;
  quoteReceivedAt?: string | null;
};

type MarketTicker = { symbol: string; value: number; changePercent: number };
type MarketSnapshot = {
  lastUpdated: string;
  dataSource: string;
  isLive: boolean;
  marketStatus: 'OPEN' | 'CLOSED' | string;
  tickers: MarketTicker[];
  liveError?: string;
  onlineState?: { status?: string; message?: string; quoteCount?: number };
};
type DashboardSnapshot = { market: MarketSnapshot; stocks: Stock[]; universeCount: number; universeSource?: string };
type UniversePayload = {
  rows: UniverseRow[];
  exchange: string;
  count: number;
  total: number;
  page: number;
  pageSize: number;
  universeCount: number;
  dataSource: string;
  isLive: boolean;
  lastUpdated: string;
  liveError?: string;
};
type InstrumentPayload = {
  rows: UniverseRow[];
  exchange: string;
  segment: string;
  category: string;
  instrumentType: string;
  count: number;
  total: number;
  page: number;
  pageSize: number;
  catalogCount: number;
  availableSegments: string[];
  availableCategories: string[];
  dataSource: string;
  isLive: boolean;
  lastUpdated: string;
  liveError?: string;
};
type FeedStatus = 'loading' | 'ready' | 'error';

type NavItem = { id: ViewId; label: string; icon: string; badge?: string };
type NavGroup = { label: string; items: NavItem[] };

const NAV_GROUPS: NavGroup[] = [
  { label: 'Overview', items: [{ id: 'sector_screener', label: 'Sector Screener', icon: '🏭' }, { id: 'universe', label: 'All NSE/BSE Stocks', icon: '🧾', badge: 'LIVE' }, { id: 'all_instruments', label: 'All Instruments', icon: '🗂️', badge: 'MASTER' }] },
  {
    label: 'Strategy Screeners',
    items: [
      { id: 'strategy', label: 'All Strategies', icon: '🎯' },
      { id: 'swing', label: 'Short Term', icon: '🔀' },
      { id: 'long_term', label: 'Long Term', icon: '📈' },
      { id: 'bullish_trend', label: 'Bullish Trend', icon: '🟢' },
    ],
  },
  {
    label: 'Factor Screeners',
    items: [
      { id: 'growth_factor', label: 'Growth', icon: '🚀', badge: 'NEW' },
      { id: 'value_factor', label: 'Value', icon: '💰', badge: 'NEW' },
      { id: 'momentum_factor', label: 'Momentum', icon: '⚡', badge: 'NEW' },
      { id: 'quality_factor', label: 'Quality', icon: '🏆', badge: 'NEW' },
    ],
  },
  {
    label: 'Time Horizon Screener',
    items: [
      { id: 'period_10', label: '10 Day Trade', icon: '📅', badge: 'Short' },
      { id: 'period_20', label: '20 Day Trade', icon: '📅', badge: 'Medium' },
      { id: 'period_30', label: '30 Day Trade', icon: '📅', badge: 'Long' },
      { id: 'lt_1y', label: '1-Year Invest', icon: '📊', badge: '1Y' },
      { id: 'lt_3y', label: '3-Year Invest', icon: '📊', badge: '3Y' },
      { id: 'lt_5y', label: '5-Year Invest', icon: '🏆', badge: '5Y' },
      { id: 'investor_screener', label: 'Investor Screener', icon: '💎', badge: 'NEW' },
    ],
  },
  {
    label: 'Tools',
    items: [
      { id: 'analyzer', label: 'Stock Analyzer', icon: '🔬', badge: 'NEW' },
      { id: 'options', label: 'Options Workspace', icon: '🧮', badge: 'SNAPSHOT' },
      { id: 'portfolio', label: 'Portfolio Analyzer', icon: '📊', badge: 'NEW' },
      { id: 'my_watchlist', label: 'My Watchlist', icon: '⭐' },
      { id: 'screener_performance', label: 'Screener Performance', icon: '📈', badge: 'NEW' },
      { id: 'mos_screener', label: 'MoS Screener', icon: '🛡️', badge: 'NEW' },
      { id: 'common_picks', label: 'Common Picks', icon: '🎯', badge: 'NEW' },
      { id: 'budget_allocation', label: 'Budget Allocation', icon: '🏛', badge: 'NEW' },
      { id: 'guidance_positive', label: 'Positive Guidance', icon: '📢', badge: 'NEW' },
      { id: 'guidance_negative', label: 'Negative Guidance', icon: '⚠️', badge: 'NEW' },
      { id: 'famous_strategies', label: 'Famous Strategies', icon: '📚', badge: 'NEW' },
      { id: 'multibagger', label: 'Multibagger Screener', icon: '💎', badge: 'NEW' },
    ],
  },
  {
    label: 'New Screeners',
    items: [
      { id: 'undervalued_ema', label: '200 EMA/DMA Breakout', icon: '🎯', badge: 'NEW' },
      { id: 'growth_quality', label: 'EPS + ROE/ROCE Top 100', icon: '🏅', badge: 'NEW' },
      { id: 'short_term_trading', label: 'Short-Term Trading', icon: '⚡', badge: 'NEW' },
      { id: 'sme_screener', label: 'SME Screener', icon: '🧪', badge: 'NEW' },
      { id: 'stocks_breakout', label: 'Stocks Breakout', icon: '🚨', badge: 'NEW' },
      { id: 'chart_patterns_combo', label: 'Chart Patterns Combo', icon: '🧩', badge: 'NEW' },
    ],
  },
  {
    label: 'Market Intelligence',
    items: [
      { id: 'market_analysis', label: 'Market Analysis', icon: '📊', badge: 'NEW' },
      { id: 'most_traded', label: 'Most Traded', icon: '🔥', badge: 'NEW' },
    ],
  },
  { label: 'Account', items: [{ id: 'profile', label: 'Profile', icon: '⚙️' }] },
];

const SECTOR_OPTIONS = [
  ['banking_all', '🏦 Banking — All'],
  ['banking_psu', '🏛️ Banking — PSU'],
  ['banking_private', '🏦 Banking — Private'],
  ['nbfc', '💳 NBFC & Finance'],
  ['insurance', '🛡️ Insurance'],
  ['it', '💻 IT & Technology'],
  ['education', '📚 Education & Edtech'],
  ['pharma', '💊 Pharma'],
  ['healthcare', '🏥 Healthcare & Hospitals'],
  ['auto', '🚗 Auto & Ancillaries'],
  ['ev_green', '⚡ EV & Green Energy'],
  ['fmcg', '🛒 FMCG & Consumer'],
  ['retail', '🏪 Retail'],
  ['paints', '🎨 Paints & Coatings'],
  ['cement', '🏗️ Cement & Building'],
  ['metals', '⚙️ Metals & Mining'],
  ['infra', '🌉 Infrastructure'],
  ['defence', '🛡️ Defence & Aerospace'],
  ['oil_gas', '🛢️ Oil & Gas'],
  ['power', '⚡ Power & Energy'],
  ['agri', '🌾 Agriculture & Agrochem'],
  ['realestate', '🏢 Real Estate'],
  ['chemicals', '🧪 Chemicals & Specialty'],
  ['textiles', '🧵 Textiles & Apparel'],
  ['gems', '💎 Gems & Jewellery'],
  ['aviation', '✈️ Aviation'],
  ['shipping', '🚢 Shipping & Ports'],
  ['logistics', '🚚 Logistics & Transport'],
  ['media', '📺 Media & Entertainment'],
  ['telecom', '📡 Telecom'],
  ['hotels', '🏨 Hotels & Hospitality'],
  ['psu', '🏭 PSU — All Public Sector'],
];

const FALLBACK_STOCKS: Stock[] = [
  {
    symbol: 'SMCGLOBAL', name: 'SMC Global Securities', sector: 'Financial Services', industry: 'Financial Services',
    marketCap: 'Small', score: 79, signal: 'NEUTRAL', price: 110.11, change: 1.55, pe: 22.9, forwardPe: null,
    eps: 4.8, roe: 7.7, revenueGrowth: 24.8, earningsGrowth: 23.2, rsi: 61.9, adx: 68.4, volume: 0.5,
    trend: 'Strong Uptrend', strategies: ['swing', 'long_term', 'growth'], stopLoss: 93.59, target: 129.25, high52: 138, low52: 64,
  },
  {
    symbol: 'ASHOKAMET', name: 'Ashoka Metcast', sector: 'Basic Materials', industry: 'Steel', marketCap: 'Small', score: 100,
    signal: 'STRONG BULLISH', price: 15.43, change: -1.41, pe: 2.2, forwardPe: null, eps: 6.99, roe: 10.23,
    revenueGrowth: -25.4, earningsGrowth: 186.7, rsi: 57.4, adx: 39.5, volume: 3.7, trend: 'Strong Uptrend',
    strategies: ['swing', 'long_term', 'growth', 'bullish_trend'], stopLoss: 13.7, target: 17.42, high52: 19.4, low52: 12.13,
  },
  {
    symbol: 'ANGELONE', name: 'Angel One', sector: 'Financial Services', industry: 'Capital Markets', marketCap: 'Small', score: 94,
    signal: 'BULLISH', price: 300, change: -4.15, pe: 24.27, forwardPe: 17.26, eps: 12.36, roe: 18.42,
    revenueGrowth: 15.8, earningsGrowth: 57.2, rsi: 52.3, adx: 30.1, volume: 3.32, trend: 'Strong Uptrend',
    strategies: ['swing', 'long_term', 'value', 'bullish_trend'], stopLoss: 266.26, target: 323.74, high52: 360.45, low52: 208.63,
  },
  {
    symbol: 'AURUM', name: 'Aurum PropTech', sector: 'Real Estate', industry: 'Real Estate Services', marketCap: 'Mid', score: 94,
    signal: 'BULLISH', price: 232.37, change: -2.81, pe: 62.8, forwardPe: 110.65, eps: 3.7, roe: 5.6,
    revenueGrowth: 63.5, earningsGrowth: null, rsi: 53.4, adx: 58.3, volume: 10.66, trend: 'Strong Uptrend',
    strategies: ['swing', 'long_term', 'growth', 'value'], stopLoss: 200.16, target: 264.58, high52: 268.38, low52: 151.9,
  },
  {
    symbol: 'E2E', name: 'E2E Networks', sector: 'Technology', industry: 'Software - Infrastructure', marketCap: 'Mid', score: 94,
    signal: 'BULLISH', price: 694.85, change: -2.26, pe: 121.05, forwardPe: null, eps: 5.74, roe: 6.83,
    revenueGrowth: 334.1, earningsGrowth: null, rsi: 56.5, adx: 31.9, volume: 2.93, trend: 'Strong Uptrend',
    strategies: ['swing', 'long_term', 'growth', 'value'], stopLoss: 607.69, target: 782.01, high52: 765, low52: 183.36,
  },
  {
    symbol: 'TCS', name: 'Tata Consultancy Services', sector: 'Technology', industry: 'Information Technology', marketCap: 'Large', score: 87,
    signal: 'BULLISH', price: 3_982.2, change: 0.84, pe: 28.6, forwardPe: 25.8, eps: 139.1, roe: 52.4,
    revenueGrowth: 6.2, earningsGrowth: 8.9, rsi: 58.1, adx: 24.8, volume: 1.15, trend: 'Uptrend',
    strategies: ['long_term', 'quality', 'growth'], stopLoss: 3_640, target: 4_380, high52: 4_592, low52: 3_056,
  },
  {
    symbol: 'RELIANCE', name: 'Reliance Industries', sector: 'Energy', industry: 'Oil & Gas Integrated', marketCap: 'Large', score: 83,
    signal: 'BULLISH', price: 2_870.6, change: 1.21, pe: 25.4, forwardPe: 23.4, eps: 113.0, roe: 9.3,
    revenueGrowth: 11.3, earningsGrowth: 15.1, rsi: 62.4, adx: 26.1, volume: 1.62, trend: 'Uptrend',
    strategies: ['long_term', 'growth', 'value'], stopLoss: 2_602, target: 3_152, high52: 3_217, low52: 2_180,
  },
  {
    symbol: 'HDFCBANK', name: 'HDFC Bank', sector: 'Banking', industry: 'Private Banking', marketCap: 'Large', score: 81,
    signal: 'NEUTRAL', price: 1_782.45, change: -0.27, pe: 19.8, forwardPe: 17.2, eps: 90.1, roe: 16.4,
    revenueGrowth: 14.2, earningsGrowth: 8.4, rsi: 49.7, adx: 19.5, volume: 0.92, trend: 'Sideways',
    strategies: ['long_term', 'quality', 'value'], stopLoss: 1_650, target: 1_980, high52: 1_880, low52: 1_363,
  },
];

const VIEW_COPY: Partial<Record<ViewId, { title: string; icon: string; description: string }>> = {
  universe: { title: 'All NSE/BSE Stocks', icon: '🧾', description: 'The complete public equity instrument universe, paginated and quote-enriched on demand.' },
  all_instruments: { title: 'All Instruments', icon: '🗂️', description: 'The literal public NSE/BSE master: equities, ETFs, funds, bonds, indexes, derivatives, currency and commodity contracts.' },
  strategy: { title: 'All Strategies', icon: '🎯', description: 'A combined view of the strongest technical and fundamental setups.' },
  swing: { title: 'Short Term', icon: '🔀', description: 'Short-term setups using trend, momentum, volume and risk filters.' },
  long_term: { title: 'Long Term', icon: '📈', description: 'Long-term candidates with durable growth, quality and trend alignment.' },
  bullish_trend: { title: 'Bullish Trend', icon: '🟢', description: 'Stocks trading with a confirmed bullish technical structure.' },
  growth_factor: { title: 'Growth Factor', icon: '🚀', description: 'Revenue and earnings growth leaders across the tracked universe.' },
  value_factor: { title: 'Value Factor', icon: '💰', description: 'Stocks ranked by valuation, cash generation and downside awareness.' },
  momentum_factor: { title: 'Momentum Factor', icon: '⚡', description: 'Relative-strength and volume momentum signals.' },
  quality_factor: { title: 'Quality Factor', icon: '🏆', description: 'High quality businesses with profitability and balance-sheet filters.' },
  period_10: { title: '10 Day Trade', icon: '📅', description: 'Short holding-period ideas with defined entry and target levels.' },
  period_20: { title: '20 Day Trade', icon: '📅', description: 'Medium-term trade setups with a 20-day horizon.' },
  period_30: { title: '30 Day Trade', icon: '📅', description: 'Longer trade setups with a 30-day horizon.' },
  lt_1y: { title: '1-Year Invest', icon: '📊', description: 'One-year investment ideas and fundamental context.' },
  lt_3y: { title: '3-Year Invest', icon: '📊', description: 'Three-year compounding candidates.' },
  lt_5y: { title: '5-Year Invest', icon: '🏆', description: 'Long-horizon businesses for patient research.' },
  investor_screener: { title: 'Investor Screener', icon: '💎', description: 'A broad filter for quality, valuation, growth and durability.' },
  screener_performance: { title: 'Screener Performance', icon: '📈', description: 'Compare local screener signal quality, hit-rate context and recent outcomes.' },
  mos_screener: { title: 'MoS Screener', icon: '🛡️', description: 'Margin-of-safety candidates with valuation context.' },
  common_picks: { title: 'Common Picks', icon: '🎯', description: 'Stocks shared by multiple strategies and signal families.' },
  guidance_positive: { title: 'Positive Guidance', icon: '📢', description: 'Companies with positive management guidance signals.' },
  guidance_negative: { title: 'Negative Guidance', icon: '⚠️', description: 'Companies with cautionary or negative guidance signals.' },
  famous_strategies: { title: 'Famous Strategies', icon: '📚', description: 'Explore classic investing frameworks and their screenable traits.' },
  multibagger: { title: 'Multibagger Screener', icon: '💎', description: 'High-growth research candidates. Validate every assumption independently.' },
  undervalued_ema: { title: '200 EMA/DMA Breakout Setup', icon: '🎯', description: 'Breakout candidates near their long-term moving averages.' },
  growth_quality: { title: 'EPS + ROE/ROCE Top 100', icon: '🏅', description: 'A compact ranking of growth and return-on-capital traits.' },
  short_term_trading: { title: 'Short-Term Trading', icon: '⚡', description: 'Volume breakout, squeeze, pullback and momentum setups.' },
  sme_screener: { title: 'SME Screener', icon: '🧪', description: 'Small and medium enterprise research universe.' },
  stocks_breakout: { title: 'Stocks Breakout', icon: '🚨', description: 'Stocks showing price, volume or pattern breakout conditions.' },
  chart_patterns_combo: { title: 'Chart Patterns Combo', icon: '🧩', description: 'Confluence of common chart patterns and technical readings.' },
};

function formatNumber(value: number | null | undefined, digits = 2) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return value.toLocaleString('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

function formatPercent(value: number | null | undefined) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return `${value >= 0 ? '+' : ''}${value.toFixed(2)}%`;
}

function percentBelowHigh(price: number | null | undefined, high: number | null | undefined) {
  if (price === null || price === undefined || high === null || high === undefined || !Number.isFinite(price) || !Number.isFinite(high) || high <= 0) return null;
  return ((high - price) / high) * 100;
}

function percentAboveLow(price: number | null | undefined, low: number | null | undefined) {
  if (price === null || price === undefined || low === null || low === undefined || !Number.isFinite(price) || !Number.isFinite(low) || low <= 0) return null;
  return ((price - low) / low) * 100;
}

function formatDistanceBelowHigh(price: number | null | undefined, high: number | null | undefined) {
  const distance = percentBelowHigh(price, high);
  if (distance === null) return '—';
  return Math.abs(distance) < 0.05 ? 'At high' : `${formatNumber(Math.abs(distance), 1)}% below`;
}

function formatDistanceAboveLow(price: number | null | undefined, low: number | null | undefined) {
  const distance = percentAboveLow(price, low);
  if (distance === null) return '—';
  return Math.abs(distance) < 0.05 ? 'At low' : `${formatNumber(Math.abs(distance), 1)}% above`;
}

function formatRupee(value: number | null | undefined, digits = 2) {
  return value === null || value === undefined || !Number.isFinite(value) ? '—' : `₹${formatNumber(value, digits)}`;
}

type ValuationStatus = 'UNDERVALUED' | 'NEUTRAL' | 'OVERVALUED' | 'UNAVAILABLE';

function valuationStatusFor(row: { valuationStatus?: string | null; pe?: number | null; pb?: number | null }): ValuationStatus {
  const explicit = String(row.valuationStatus ?? '').toUpperCase();
  if (explicit === 'UNDERVALUED' || explicit === 'NEUTRAL' || explicit === 'OVERVALUED') return explicit;
  const multiple = row.pe !== null && row.pe !== undefined && Number.isFinite(row.pe) && row.pe > 0
    ? row.pe
    : row.pb !== null && row.pb !== undefined && Number.isFinite(row.pb) && row.pb > 0 ? row.pb : null;
  if (multiple === null) return 'UNAVAILABLE';
  if (row.pe !== null && row.pe !== undefined && Number.isFinite(row.pe) && row.pe > 0) {
    return multiple <= 15 ? 'UNDERVALUED' : multiple <= 30 ? 'NEUTRAL' : 'OVERVALUED';
  }
  return multiple <= 1.5 ? 'UNDERVALUED' : multiple <= 3 ? 'NEUTRAL' : 'OVERVALUED';
}

function prettyValuationStatus(value: string | null | undefined) {
  return value === 'UNDERVALUED' ? 'Undervalued' : value === 'OVERVALUED' ? 'Overvalued' : value === 'NEUTRAL' ? 'Neutral' : 'Unavailable';
}

function valuationClass(value: string | null | undefined) {
  return `mm-valuation ${String(value ?? 'UNAVAILABLE').toLowerCase()}`;
}

function formatExpiry(value: string | number | null | undefined) {
  if (value === null || value === undefined || value === '') return '—';
  const date = typeof value === 'number' ? new Date(value) : new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: '2-digit', timeZone: 'UTC' });
}

function formatInstrumentClass(value: string | null | undefined) {
  if (!value) return 'Other';
  return value.replaceAll('_', ' ').replace(/\b\w/g, character => character.toUpperCase());
}

async function requestMoneyMind<T>(path: string, signal?: AbortSignal, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, signal, cache: 'no-store', headers: { Accept: 'application/json', ...(init?.headers ?? {}) } });
  let payload: unknown = null;
  try { payload = await response.json(); } catch { /* handled below */ }
  if (!response.ok) {
    const detail = payload && typeof payload === 'object' && 'detail' in payload && typeof payload.detail === 'string'
      ? payload.detail
      : `MoneyMind data request failed (${response.status}).`;
    throw new Error(detail);
  }
  return payload as T;
}

type ScreenerPayload = {
  view: string;
  rows: Stock[];
  count: number;
  universeCount?: number;
  lastUpdated: string;
  dataSource: string;
  isLive: boolean;
  researchStatus?: string;
  message?: string;
};

function useMoneyMindScreener(view: ViewId, filters: Record<string, string>, fallbackRows: Stock[]) {
  const query = useMemo(() => {
    const params = new URLSearchParams({ view });
    Object.entries(filters).forEach(([key, value]) => { if (value && value !== 'all') params.set(key, value); });
    return params.toString();
  }, [filters, view]);
  const [rows, setRows] = useState<Stock[]>(fallbackRows);
  const [status, setStatus] = useState<FeedStatus>('loading');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [lastUpdated, setLastUpdated] = useState('');
  const [dataSource, setDataSource] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setStatus('loading');
      setError('');
      setMessage('');
      void requestMoneyMind<ScreenerPayload>(`/api/moneymind/research/screener?${query}`, controller.signal)
        .then(payload => {
          if (controller.signal.aborted) return;
          setRows(payload.rows);
          setLastUpdated(payload.lastUpdated);
          setDataSource(payload.dataSource);
          setMessage(payload.message ?? '');
          setStatus('ready');
        })
        .catch(cause => {
          if (controller.signal.aborted) return;
          setRows(fallbackRows);
          setStatus('error');
          setMessage('');
          setError(cause instanceof Error ? cause.message : 'Screener data unavailable.');
        });
    }, 120);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [fallbackRows, query, reloadKey]);

  const refresh = useCallback(() => setReloadKey(value => value + 1), []);
  return { rows, status, error, lastUpdated, dataSource, message, refresh };
}

function ScreenerStatus({ status, error, lastUpdated, dataSource, message, onRetry }: { status: FeedStatus; error: string; lastUpdated: string; dataSource: string; message?: string; onRetry: () => void }) {
  if (status === 'loading') return <div className="mm-screener-status loading">◌ Loading screener results from API…</div>;
  if (status === 'error') return <div className="mm-screener-status error">⚠ {error || 'Screener API unavailable; showing last local snapshot.'}<button type="button" onClick={onRetry}>Retry</button></div>;
  return <div className="mm-screener-status ready">● {dataSource || 'API source'} · Updated {lastUpdated ? new Date(lastUpdated).toLocaleTimeString('en-IN') : 'just now'}{message ? ` · ${message}` : ''}</div>;
}

function toneFor(value: number): Tone {
  return value > 0 ? 'positive' : value < 0 ? 'negative' : 'neutral';
}

function copyFor(view: ViewId) {
  return VIEW_COPY[view] ?? { title: 'Market Screener', icon: '📊', description: 'Research candidates from the local clean-room dataset.' };
}

const UTILITY_VIEWS: ViewId[] = ['budget_allocation', 'famous_strategies', 'short_term_trading'];

function matchesView(stock: Stock, view: ViewId) {
  switch (view) {
    case 'strategy': return true;
    case 'swing': return stock.strategies.includes('swing');
    case 'long_term': return stock.strategies.includes('long_term') && stock.score >= 85;
    case 'bullish_trend': return stock.strategies.includes('bullish_trend');
    case 'growth_factor': return stock.strategies.includes('growth') || (stock.revenueGrowth ?? 0) >= 20;
    case 'value_factor': return stock.strategies.includes('value') || (stock.pe !== null && stock.pe <= 20);
    case 'momentum_factor': return stock.strategies.includes('momentum') || stock.rsi >= 55 || stock.volume >= 2;
    case 'quality_factor': return stock.strategies.includes('quality') || (stock.roe ?? 0) >= 15;
    case 'period_10': return stock.strategies.includes('swing');
    case 'period_20': return stock.strategies.includes('swing') && stock.score >= 90;
    case 'period_30': return stock.strategies.includes('long_term') && stock.score >= 80;
    case 'lt_1y': return (stock.roe ?? 0) >= 10;
    case 'lt_3y': return stock.score >= 85 && ((stock.revenueGrowth ?? 0) > 0 || stock.strategies.includes('quality'));
    case 'lt_5y': return stock.strategies.includes('quality') || (stock.roe ?? 0) >= 15;
    case 'investor_screener': return stock.score >= 80 && ((stock.roe ?? 0) >= 10 || (stock.revenueGrowth ?? 0) > 10);
    case 'screener_performance': return stock.score >= 80 && stock.strategies.length >= 2;
    case 'mos_screener': return stock.score >= 80 && stock.pe !== null && stock.pe <= 25;
    case 'common_picks': return stock.strategies.length >= 4;
    case 'guidance_positive': return (stock.revenueGrowth ?? 0) > 0 && (stock.earningsGrowth ?? 0) > 0;
    case 'guidance_negative': return (stock.revenueGrowth ?? 0) < 0 || (stock.earningsGrowth ?? 0) < 0;
    case 'multibagger': return stock.score >= 90 && ((stock.revenueGrowth ?? 0) >= 20 || (stock.earningsGrowth ?? 0) >= 50);
    case 'undervalued_ema': return stock.trend.includes('Uptrend') && stock.score >= 80;
    case 'growth_quality': return stock.score >= 85 && (stock.roe ?? 0) >= 15 && (stock.revenueGrowth ?? 0) > 10;
    case 'short_term_trading': return stock.volume >= 1.5 || stock.rsi >= 55;
    case 'sme_screener': return stock.marketCap === 'Small' || stock.marketCap === 'Micro';
    case 'stocks_breakout': return stock.trend.includes('Uptrend') && stock.volume >= 2;
    case 'chart_patterns_combo': return stock.adx >= 25 && stock.rsi >= 50 && stock.volume >= 1;
    default: return true;
  }
}

function LoginScreen({ onLogin }: { onLogin: (username: string) => void }) {
  const [tab, setTab] = useState<'login' | 'signup'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [signupUser, setSignupUser] = useState('');
  const [signupPassword, setSignupPassword] = useState('');
  const [error, setError] = useState('');

  const submitLogin = (event: FormEvent) => {
    event.preventDefault();
    if (!username.trim() || !password) {
      setError('Enter username and password');
      return;
    }
    onLogin(username.trim());
  };

  const submitSignup = (event: FormEvent) => {
    event.preventDefault();
    if (!fullName.trim() || signupUser.trim().length < 3 || signupPassword.length < 6) {
      setError('Enter a name, a username with 3+ characters and a password with 6+ characters');
      return;
    }
    setError('');
    onLogin(signupUser.trim());
  };

  return (
    <div className="mm-login-screen">
      <div className="mm-login-box">
        <div className="mm-login-logo-wrap">
          <div className="mm-login-logo-mark" aria-hidden="true">SV</div>
          <div className="mm-login-logo">Sab Ka Saath Sab Ka Vikas</div>
          <div className="mm-login-tagline">Sab Ka Saath · Sab Ka Vikas</div>
        </div>

        <div className="mm-login-tabs" role="tablist" aria-label="Account access">
          <button type="button" className={tab === 'login' ? 'active' : ''} onClick={() => { setTab('login'); setError(''); }}>Sign In</button>
          <button type="button" className={tab === 'signup' ? 'active' : ''} onClick={() => { setTab('signup'); setError(''); }}>Sign Up</button>
        </div>

        {tab === 'login' ? (
          <form onSubmit={submitLogin} className="mm-form" noValidate>
            <label>Username<input autoComplete="username" value={username} onChange={event => setUsername(event.target.value)} placeholder="Enter username" /></label>
            <label>Password<input autoComplete="current-password" type="password" value={password} onChange={event => setPassword(event.target.value)} placeholder="Enter password" /></label>
            <button className="mm-primary-button" type="submit">Sign In →</button>
            <div className="mm-login-error" role="status">{error}</div>
          </form>
        ) : (
          <form onSubmit={submitSignup} className="mm-form" noValidate>
            <label>Full Name<input value={fullName} onChange={event => setFullName(event.target.value)} placeholder="Your full name" /></label>
            <label>Username<input value={signupUser} onChange={event => setSignupUser(event.target.value)} placeholder="Choose a username" /></label>
            <label>Password<input type="password" value={signupPassword} onChange={event => setSignupPassword(event.target.value)} placeholder="Min 6 characters" /></label>
            <button className="mm-primary-button" type="submit">Create Free Account →</button>
            <div className="mm-login-error" role="status">{error}</div>
          </form>
        )}

        <div className="mm-login-disclaimer"><span>⚠️</span><span><strong>For Educational &amp; Informational Purposes Only.</strong> This tool is not registered with SEBI and does not constitute financial or investment advice.</span></div>
      </div>
    </div>
  );
}

function Header({
  username,
  now,
  mobileOpen,
  market,
  feedStatus,
  onToggleMenu,
  onRefresh,
  onNotifications,
  onLogout,
}: {
  username: string;
  now: Date;
  mobileOpen: boolean;
  market: MarketSnapshot | null;
  feedStatus: FeedStatus;
  onToggleMenu: () => void;
  onRefresh: () => Promise<void>;
  onNotifications: () => void;
  onLogout: () => void;
}) {
  const [refreshing, setRefreshing] = useState(false);
  const refreshTicker = async () => {
    setRefreshing(true);
    try { await onRefresh(); } finally { window.setTimeout(() => setRefreshing(false), 350); }
  };
  const tickers = market?.tickers ?? [];

  return (
    <header className="mm-header">
      <div className="mm-header-brand-row">
        <button type="button" className="mm-menu-toggle" aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'} onClick={onToggleMenu}>☰</button>
        <div className="mm-brand">
          <div className="mm-logo-mark" aria-hidden="true">SV</div>
          <div><div className="mm-brand-title">Sab Ka Saath Sab Ka Vikas</div><div className="mm-brand-subtitle">Sab Ka Saath · Sab Ka Vikas</div></div>
        </div>
      </div>
      <div className="mm-market-ticker">
        {tickers.length ? tickers.map(ticker => <div key={ticker.symbol}><strong>{ticker.symbol}</strong><span>{formatNumber(ticker.value)} <em className={toneFor(ticker.changePercent)}>{formatPercent(ticker.changePercent)}</em></span></div>) : <div><strong>{feedStatus === 'loading' ? 'Loading market data…' : 'Market data unavailable'}</strong></div>}
        <button type="button" className={`mm-ticker-refresh ${refreshing ? 'spinning' : ''}`} onClick={() => { void refreshTicker(); }} title="Refresh market data">↻ <span>{refreshing ? 'Fetching…' : 'Refresh'}</span></button>
      </div>
      <div className="mm-header-right">
        <time className="mm-datetime" dateTime={now.toISOString()}>{now.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })} {now.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</time>
        <span className={`mm-market-status ${market?.marketStatus === 'OPEN' ? 'open' : 'closed'}`}>● {market?.marketStatus ?? (feedStatus === 'loading' ? 'LOADING' : 'CLOSED')}</span>
        <button type="button" className="mm-user-pill" onClick={onNotifications} title="Open notifications"><span className="mm-avatar">{username.slice(0, 1).toUpperCase()}</span><span>{username}</span><b>user</b></button>
        <button type="button" className="mm-icon-button" onClick={onNotifications} aria-label="Notifications">🔔<span className="mm-notification-dot">3</span></button>
        <button type="button" className="mm-logout-button" onClick={onLogout}>Logout</button>
      </div>
    </header>
  );
}

function Sidebar({ view, open, onNavigate, market, onConnect }: { view: ViewId; open: boolean; onNavigate: (view: ViewId) => void; market: MarketSnapshot | null; onConnect: () => void }) {
  return (
    <>
      {open && <button className="mm-sidebar-backdrop" aria-label="Close navigation" onClick={() => onNavigate(view)} />}
      <aside className={`mm-sidebar ${open ? 'open' : ''}`} aria-label="Main navigation">
        <div className="mm-sidebar-scroll">
          {NAV_GROUPS.map(group => (
            <div className="mm-nav-group" key={group.label}>
              <div className="mm-nav-label">{group.label}</div>
              {group.items.map(item => (
                <button type="button" key={item.id} className={`mm-nav-item ${view === item.id ? 'active' : ''}`} onClick={() => onNavigate(item.id)}>
                  <span className="mm-nav-icon" aria-hidden="true">{item.icon}</span><span>{item.label}</span>{item.badge && <small>{item.badge}</small>}
                </button>
              ))}
            </div>
          ))}
        </div>
         <div className={`mm-sidebar-foot ${market?.isLive ? 'live' : ''}`}><strong>{market?.isLive ? 'UPSTOX LIVE QUOTES' : 'NO LIVE QUOTE'}</strong><span>{market?.isLive ? 'LTP and daily changes are refreshed from the server-managed Upstox feed.' : 'Upstox is configured by the administrator in the server environment.'}</span>{!market?.isLive && <button type="button" onClick={onConnect}>View Upstox status →</button>}</div>
      </aside>
    </>
  );
}

function SectionHeader({ title, icon, description, action }: { title: string; icon?: string; description: string; action?: ReactNode }) {
  return <div className="mm-section-header"><div><h1>{icon && <span>{icon} </span>}{title}</h1><p>{description}</p></div>{action}</div>;
}

type RangeFilterState = {
  min52wHigh: string;
  max52wHigh: string;
  min52wLow: string;
  max52wLow: string;
  maxBelowAllTimeHigh: string;
  minAboveAllTimeLow: string;
};

type StockFilterState = RangeFilterState & {
  valuationStatuses: string[];
  marketCaps: string[];
  signals: string[];
  trends: string[];
  strategies: string[];
  changeDirections: string[];
  minScore: string;
  minRoe: string;
  maxPe: string;
  liveOnly: boolean;
};

const EMPTY_STOCK_FILTERS: StockFilterState = {
  valuationStatuses: [],
  min52wHigh: '',
  max52wHigh: '',
  min52wLow: '',
  max52wLow: '',
  maxBelowAllTimeHigh: '',
  minAboveAllTimeLow: '',
  marketCaps: [],
  signals: [],
  trends: [],
  strategies: [],
  changeDirections: [],
  minScore: '',
  minRoe: '',
  maxPe: '',
  liveOnly: false,
};

const EMPTY_RANGE_FILTERS: RangeFilterState = {
  min52wHigh: '',
  max52wHigh: '',
  min52wLow: '',
  max52wLow: '',
  maxBelowAllTimeHigh: '',
  minAboveAllTimeLow: '',
};

const STOCK_CAP_OPTIONS = ['Large', 'Mid', 'Small', 'Micro'];
const VALUATION_OPTIONS = ['UNDERVALUED', 'NEUTRAL', 'OVERVALUED', 'UNAVAILABLE'];

function uniqueFilterOptions(values: Array<string | null | undefined>) {
  return [...new Set(values.filter((value): value is string => Boolean(value)).map(value => value.trim()).filter(Boolean))].sort((a, b) => a.localeCompare(b));
}

function prettyFilterLabel(value: string) {
  return value.replaceAll('_', ' ').toLowerCase().replace(/\b\w/g, character => character.toUpperCase());
}

function numericFilterValue(value: string) {
  if (value === '') return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : Number.NaN;
}

function rangeFilterCount(filters: RangeFilterState) {
  return Object.values(filters).filter(value => value !== '').length;
}

function matchesValuationFilter(row: { valuationStatus?: string | null; pe?: number | null; pb?: number | null }, selected: string[]) {
  return !selected.length || selected.includes(valuationStatusFor(row));
}

function matchesRangeFilters(row: { price?: number | null; researchPrice?: number | null; high52?: number | null; low52?: number | null; allTimeHigh?: number | null; allTimeLow?: number | null }, filters: RangeFilterState) {
  const min52wHigh = numericFilterValue(filters.min52wHigh);
  const max52wHigh = numericFilterValue(filters.max52wHigh);
  const min52wLow = numericFilterValue(filters.min52wLow);
  const max52wLow = numericFilterValue(filters.max52wLow);
  const maxBelowAllTimeHigh = numericFilterValue(filters.maxBelowAllTimeHigh);
  const minAboveAllTimeLow = numericFilterValue(filters.minAboveAllTimeLow);
  const price = row.price ?? row.researchPrice;
  const belowAllTimeHigh = percentBelowHigh(price, row.allTimeHigh);
  const aboveAllTimeLow = percentAboveLow(price, row.allTimeLow);
  if (min52wHigh !== null && (!Number.isFinite(min52wHigh) || row.high52 === null || row.high52 === undefined || row.high52 < min52wHigh)) return false;
  if (max52wHigh !== null && (!Number.isFinite(max52wHigh) || row.high52 === null || row.high52 === undefined || row.high52 > max52wHigh)) return false;
  if (min52wLow !== null && (!Number.isFinite(min52wLow) || row.low52 === null || row.low52 === undefined || row.low52 < min52wLow)) return false;
  if (max52wLow !== null && (!Number.isFinite(max52wLow) || row.low52 === null || row.low52 === undefined || row.low52 > max52wLow)) return false;
  if (maxBelowAllTimeHigh !== null && (!Number.isFinite(maxBelowAllTimeHigh) || belowAllTimeHigh === null || belowAllTimeHigh > maxBelowAllTimeHigh)) return false;
  if (minAboveAllTimeLow !== null && (!Number.isFinite(minAboveAllTimeLow) || aboveAllTimeLow === null || aboveAllTimeLow < minAboveAllTimeLow)) return false;
  return true;
}

function RangeFilterInputs({ filters, onChange }: { filters: RangeFilterState; onChange: (next: RangeFilterState) => void }) {
  const update = (key: keyof RangeFilterState, value: string) => onChange({ ...filters, [key]: value });
  return <div className="mm-filter-numeric mm-range-filter-numeric">
    <label>Min 52W high ₹<input type="number" min="0" step="0.01" value={filters.min52wHigh} onChange={event => update('min52wHigh', event.target.value)} placeholder="Any" /></label>
    <label>Max 52W high ₹<input type="number" min="0" step="0.01" value={filters.max52wHigh} onChange={event => update('max52wHigh', event.target.value)} placeholder="Any" /></label>
    <label>Min 52W low ₹<input type="number" min="0" step="0.01" value={filters.min52wLow} onChange={event => update('min52wLow', event.target.value)} placeholder="Any" /></label>
    <label>Max 52W low ₹<input type="number" min="0" step="0.01" value={filters.max52wLow} onChange={event => update('max52wLow', event.target.value)} placeholder="Any" /></label>
    <label>Max below ATH %<input type="number" min="0" step="0.1" value={filters.maxBelowAllTimeHigh} onChange={event => update('maxBelowAllTimeHigh', event.target.value)} placeholder="Any" /></label>
    <label>Min above ATL %<input type="number" min="0" step="0.1" value={filters.minAboveAllTimeLow} onChange={event => update('minAboveAllTimeLow', event.target.value)} placeholder="Any" /></label>
  </div>;
}

function useStockFilters(sourceRows: Stock[], query: string) {
  const [filters, setFilters] = useState<StockFilterState>(EMPTY_STOCK_FILTERS);
  const [open, setOpen] = useState(false);
  const filteredRows = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const minScore = filters.minScore === '' ? null : Number(filters.minScore);
    const minRoe = filters.minRoe === '' ? null : Number(filters.minRoe);
    const maxPe = filters.maxPe === '' ? null : Number(filters.maxPe);
    return sourceRows.filter(stock => {
      if (needle && !`${stock.symbol} ${stock.name} ${stock.industry} ${stock.sector}`.toLowerCase().includes(needle)) return false;
      if (filters.marketCaps.length && !filters.marketCaps.includes(stock.marketCap)) return false;
      if (!matchesValuationFilter(stock, filters.valuationStatuses)) return false;
      if (filters.signals.length && !filters.signals.includes(stock.signal)) return false;
      if (filters.trends.length && !filters.trends.includes(stock.trend)) return false;
      if (filters.strategies.length && !filters.strategies.some(strategy => stock.strategies.includes(strategy))) return false;
      if (filters.changeDirections.length) {
        const direction = stock.change > 0 ? 'positive' : stock.change < 0 ? 'negative' : 'unchanged';
        if (!filters.changeDirections.includes(direction)) return false;
      }
      if (minScore !== null && (!Number.isFinite(minScore) || stock.score < minScore)) return false;
      if (minRoe !== null && (!Number.isFinite(minRoe) || stock.roe === null || stock.roe === undefined || stock.roe < minRoe)) return false;
      if (maxPe !== null && (!Number.isFinite(maxPe) || stock.pe === null || stock.pe === undefined || stock.pe > maxPe)) return false;
      if (!matchesRangeFilters(stock, filters)) return false;
      if (filters.liveOnly && !stock.isLive) return false;
      return true;
    });
  }, [filters, query, sourceRows]);

  const activeCount = useMemo(() => {
    return filters.valuationStatuses.length + filters.marketCaps.length + filters.signals.length + filters.trends.length + filters.strategies.length + filters.changeDirections.length
      + (filters.minScore !== '' ? 1 : 0) + (filters.minRoe !== '' ? 1 : 0) + (filters.maxPe !== '' ? 1 : 0)
      + rangeFilterCount(filters) + (filters.liveOnly ? 1 : 0) + (query.trim() ? 1 : 0);
  }, [filters, query]);

  const reset = useCallback(() => setFilters(EMPTY_STOCK_FILTERS), []);
  return { filters, setFilters, filteredRows, activeCount, open, setOpen, reset };
}

function StockFilterMenu({
  sourceRows,
  query,
  onQueryChange,
  filters,
  onFiltersChange,
  activeCount,
  open,
  onToggle,
  onReset,
}: {
  sourceRows: Stock[];
  query: string;
  onQueryChange: (value: string) => void;
  filters: StockFilterState;
  onFiltersChange: (next: StockFilterState) => void;
  activeCount: number;
  open: boolean;
  onToggle: () => void;
  onReset: () => void;
}) {
  const signals = uniqueFilterOptions(sourceRows.map(stock => stock.signal));
  const trends = uniqueFilterOptions(sourceRows.map(stock => stock.trend));
  const strategies = uniqueFilterOptions(sourceRows.flatMap(stock => stock.strategies));
  const toggleOption = (key: 'valuationStatuses' | 'marketCaps' | 'signals' | 'trends' | 'strategies' | 'changeDirections', value: string, checked: boolean) => {
    const current = filters[key];
    onFiltersChange({ ...filters, [key]: checked ? [...current, value] : current.filter(item => item !== value) });
  };
  const options = (key: 'valuationStatuses' | 'marketCaps' | 'signals' | 'trends' | 'strategies', values: string[]) => (
    <div className="mm-filter-options">{values.length ? values.map(value => <label key={value}><input type="checkbox" checked={filters[key].includes(value)} onChange={event => toggleOption(key, value, event.target.checked)} /><span>{prettyFilterLabel(value)}</span></label>) : <span className="mm-filter-empty">No values in this tab</span>}</div>
  );

  return <div className="mm-filter-menu">
    <button type="button" className={`mm-secondary-button mm-filter-trigger ${activeCount ? 'active' : ''}`} onClick={onToggle} aria-expanded={open} aria-haspopup="dialog">☷ Filters{activeCount ? ` · ${activeCount}` : ''}</button>
    {open && <div className="mm-filter-panel" role="dialog" aria-label="Filter this tab">
      <div className="mm-filter-panel-heading"><div><strong>Filter this tab</strong><small>Tick or untick options. Results update automatically.</small></div><button type="button" className="mm-modal-close" onClick={onToggle} aria-label="Close filters">✕</button></div>
       <label className="mm-filter-search">Search symbol or company<input value={query} onChange={event => onQueryChange(event.target.value)} placeholder="RELIANCE, Tata, HDFC…" /></label>
       <div className="mm-filter-section"><span className="mm-filter-label">Valuation</span>{options('valuationStatuses', VALUATION_OPTIONS)}</div>
       <div className="mm-filter-section"><span className="mm-filter-label">Market Cap</span>{options('marketCaps', STOCK_CAP_OPTIONS)}</div>
      <div className="mm-filter-section"><span className="mm-filter-label">Signal</span>{options('signals', signals)}</div>
      <div className="mm-filter-section"><span className="mm-filter-label">Trend</span>{options('trends', trends)}</div>
       <div className="mm-filter-section"><span className="mm-filter-label">Strategy tags</span>{options('strategies', strategies)}</div>
       <div className="mm-filter-section"><span className="mm-filter-label">Daily change</span><div className="mm-filter-options"><label><input type="checkbox" checked={filters.changeDirections.includes('positive')} onChange={event => toggleOption('changeDirections', 'positive', event.target.checked)} /><span>Gainers</span></label><label><input type="checkbox" checked={filters.changeDirections.includes('negative')} onChange={event => toggleOption('changeDirections', 'negative', event.target.checked)} /><span>Losers</span></label><label><input type="checkbox" checked={filters.changeDirections.includes('unchanged')} onChange={event => toggleOption('changeDirections', 'unchanged', event.target.checked)} /><span>Unchanged</span></label></div></div>
       <div className="mm-filter-numeric"><label>Min score<input type="number" min="0" max="100" step="1" value={filters.minScore} onChange={event => onFiltersChange({ ...filters, minScore: event.target.value })} placeholder="Any" /></label><label>Min ROE %<input type="number" step="0.1" value={filters.minRoe} onChange={event => onFiltersChange({ ...filters, minRoe: event.target.value })} placeholder="Any" /></label><label>Max P/E<input type="number" min="0" step="0.1" value={filters.maxPe} onChange={event => onFiltersChange({ ...filters, maxPe: event.target.value })} placeholder="Any" /></label></div>
       <div className="mm-filter-section"><span className="mm-filter-label">52-week and all-time range</span><RangeFilterInputs filters={filters} onChange={next => onFiltersChange({ ...filters, ...next })} /></div>
       <label className="mm-filter-check"><input type="checkbox" checked={filters.liveOnly} onChange={event => onFiltersChange({ ...filters, liveOnly: event.target.checked })} /><span>Show only live-quote rows</span></label>
      <div className="mm-filter-panel-actions"><button type="button" className="mm-secondary-button" onClick={onReset}>Clear all</button><span>{activeCount ? `${activeCount} active filters` : 'No filters selected'} · {sourceRows.length} source rows</span></div>
    </div>}
  </div>;
}

function DirectoryFilterMenu({
  options,
  valuationStatuses,
  onValuationStatusesChange,
  rangeFilters,
  onRangeFiltersChange,
  activeCount,
  open,
  onToggle,
  onReset,
}: {
  options: Array<{ label: string; checked: boolean; onChange: (checked: boolean) => void }>;
  valuationStatuses?: string[];
  onValuationStatusesChange?: (next: string[]) => void;
  rangeFilters?: RangeFilterState;
  onRangeFiltersChange?: (next: RangeFilterState) => void;
  activeCount: number;
  open: boolean;
  onToggle: () => void;
  onReset: () => void;
}) {
  const toggleValuation = (value: string, checked: boolean) => {
    if (!valuationStatuses || !onValuationStatusesChange) return;
    onValuationStatusesChange(checked ? [...valuationStatuses, value] : valuationStatuses.filter(item => item !== value));
  };
  return <div className="mm-filter-menu">
    <button type="button" className={`mm-secondary-button mm-filter-trigger ${activeCount ? 'active' : ''}`} onClick={onToggle} aria-expanded={open} aria-haspopup="dialog">☷ Filters{activeCount ? ` · ${activeCount}` : ''}</button>
    {open && <div className="mm-filter-panel mm-directory-filter-panel" role="dialog" aria-label="Filter this tab">
       <div className="mm-filter-panel-heading"><div><strong>Filter this tab</strong><small>Tick or untick the directory options.</small></div><button type="button" className="mm-modal-close" onClick={onToggle} aria-label="Close filters">✕</button></div>
       <div className="mm-filter-section"><span className="mm-filter-label">Directory options</span><div className="mm-filter-options">{options.map(option => <label key={option.label}><input type="checkbox" checked={option.checked} onChange={event => option.onChange(event.target.checked)} /><span>{option.label}</span></label>)}</div></div>
       {valuationStatuses && onValuationStatusesChange && <div className="mm-filter-section"><span className="mm-filter-label">Valuation</span><div className="mm-filter-options">{VALUATION_OPTIONS.map(value => <label key={value}><input type="checkbox" checked={valuationStatuses.includes(value)} onChange={event => toggleValuation(value, event.target.checked)} /><span>{prettyFilterLabel(value)}</span></label>)}</div></div>}
       {rangeFilters && onRangeFiltersChange && <div className="mm-filter-section"><span className="mm-filter-label">52-week and all-time range</span><RangeFilterInputs filters={rangeFilters} onChange={onRangeFiltersChange} /></div>}
       <div className="mm-filter-panel-actions"><button type="button" className="mm-secondary-button" onClick={onReset}>Clear all</button><span>{activeCount ? `${activeCount} active filters` : 'No filters selected'}</span></div>
    </div>}
  </div>;
}

function DisclaimerBar({ onOpen }: { onOpen: () => void }) {
  return <div className="mm-disclaimer-bar"><span className="mm-disclaimer-icon">⚠️</span><span><strong>Disclaimer:</strong> This tool is for educational &amp; informational purposes only and is <strong>NOT registered with SEBI</strong> as a Research Analyst or Investment Adviser. It does not constitute investment advice. <button type="button" onClick={onOpen}>Read full disclaimer</button></span></div>;
}

function StatCard({ label, value, subtitle, tone = 'accent' }: { label: string; value: string | number; subtitle: string; tone?: Tone }) {
  return <div className={`mm-stat-card ${tone}`}><div className="mm-stat-label">{label}</div><div className="mm-stat-value">{value}</div><div className="mm-stat-subtitle">{subtitle}</div></div>;
}

function StockTable({ rows, onSelect }: { rows: Stock[]; onSelect: (stock: Stock) => void }) {
  const [sortKey, setSortKey] = useState<keyof Stock>('score');
  const [descending, setDescending] = useState(true);
  const sorted = useMemo(() => [...rows].sort((a, b) => {
    const av = a[sortKey];
    const bv = b[sortKey];
    const result = typeof av === 'number' && typeof bv === 'number' ? av - bv : String(av).localeCompare(String(bv));
    return result * (descending ? -1 : 1);
  }), [rows, sortKey, descending]);

  const sort = (key: keyof Stock) => {
    if (key === sortKey) setDescending(value => !value);
    else { setSortKey(key); setDescending(true); }
  };

  const header = (key: keyof Stock, label: string) => <th><button type="button" onClick={() => sort(key)}>{label} {sortKey === key ? (descending ? '▼' : '▲') : '⇅'}</button></th>;

  return <div className="mm-table-wrap"><table className="mm-stock-table"><thead><tr><th>#</th>{header('symbol', 'Symbol')}{header('score', 'Score')}<th>Signal</th>{header('price', 'Price')}{header('change', '1D %')}{header('marketCap', 'Mkt Cap')}{header('high52', '52W High')}{header('low52', '52W Low')}<th>ATH / ATL distance</th>{header('pe', 'P/E')}<th>Valuation</th><th>ROE</th><th>RSI</th><th>ADX</th><th>Vol</th><th>Trend</th><th>Strategies</th><th>SL / T1</th><th>Target</th></tr></thead><tbody>{sorted.map((stock, index) => <tr key={stock.symbol} onClick={() => onSelect(stock)}><td><span className="mm-rank">{index + 1}</span></td><td><button type="button" className="mm-symbol-button" onClick={event => { event.stopPropagation(); onSelect(stock); }}>{stock.symbol}<small>{stock.industry}</small><em>{stock.isLive ? 'LIVE · ' : ''}{stock.marketCap}</em></button></td><td><strong className={(stock.score ?? 0) >= 90 ? 'positive' : 'accent-text'}>{stock.score ?? '—'}</strong></td><td><span className={`mm-signal ${stock.signal.toLowerCase().replace(' ', '-')}`}>{stock.signal}</span></td><td>{formatRupee(stock.price)}</td><td className={toneFor(stock.change)}>{formatPercent(stock.change)}</td><td>{stock.marketCapCr ? `₹${formatNumber(stock.marketCapCr, 0)} Cr` : '—'}</td><td>{formatRupee(stock.high52)}</td><td>{formatRupee(stock.low52)}</td><td className="mm-range-cell"><div><span>ATH {formatRupee(stock.allTimeHigh)}</span><small>{formatDistanceBelowHigh(stock.price, stock.allTimeHigh)}</small></div><div><span>ATL {formatRupee(stock.allTimeLow)}</span><small>{formatDistanceAboveLow(stock.price, stock.allTimeLow)}</small></div></td><td>{stock.pe === null ? '—' : `${formatNumber(stock.pe, 1)}x`}</td><td><span className={valuationClass(valuationStatusFor(stock))}>{prettyValuationStatus(valuationStatusFor(stock))}</span></td><td>{stock.roe === null ? '—' : `${formatNumber(stock.roe, 1)}%`}</td><td>{formatNumber(stock.rsi, 1)}</td><td>{formatNumber(stock.adx, 1)}</td><td>{stock.actualVolume !== null && stock.actualVolume !== undefined ? formatNumber(stock.actualVolume, 0) : `${formatNumber(stock.volume, 1)}x`}</td><td><span className="mm-trend">💪↑ {stock.trend}</span></td><td><div className="mm-tag-list">{stock.strategies.slice(0, 3).map(strategy => <span key={strategy}>{strategy}</span>)}</div></td><td><small>SL: {stock.stopLoss === null || stock.stopLoss === undefined ? '—' : `₹${formatNumber(stock.stopLoss)}`}<br />T1: {stock.target === null || stock.target === undefined ? '—' : `₹${formatNumber(stock.target)}`}</small></td><td>{stock.target === null || stock.target === undefined ? '—' : `₹${formatNumber(stock.target)}`}</td></tr>)}</tbody></table>{rows.length === 0 && <div className="mm-empty-state">No stocks match these filters.</div>}</div>;
}

function UniverseTable({ rows }: { rows: UniverseRow[] }) {
  return <div className="mm-table-wrap"><table className="mm-stock-table mm-universe-table"><thead><tr><th>#</th><th>Symbol</th><th>Company</th><th>Exchange</th><th>Price</th><th>1D %</th><th>52W High</th><th>52W Low</th><th>ATH / ATL distance</th><th>Valuation</th><th>Instrument</th><th>ISIN</th></tr></thead><tbody>{rows.map((row, index) => { const displayPrice = row.price ?? row.researchPrice; const valuation = valuationStatusFor(row); return <tr key={`${row.instrumentKey}-${row.symbol}`}><td><span className="mm-rank">{index + 1}</span></td><td><strong>{row.symbol}</strong>{row.isLive && <small className="positive"> LIVE</small>}{!row.isLive && row.researchPrice !== null && row.researchPrice !== undefined && <small className="mm-muted"> RESEARCH</small>}</td><td>{row.name}</td><td>{row.exchanges.join(' / ')}</td><td>{formatRupee(displayPrice)}</td><td className={toneFor(row.change ?? 0)}>{formatPercent(row.change)}</td><td>{formatRupee(row.high52)}</td><td>{formatRupee(row.low52)}</td><td className="mm-range-cell"><div><span>ATH {formatRupee(row.allTimeHigh)}</span><small>{formatDistanceBelowHigh(displayPrice, row.allTimeHigh)}</small></div><div><span>ATL {formatRupee(row.allTimeLow)}</span><small>{formatDistanceAboveLow(displayPrice, row.allTimeLow)}</small></div></td><td><span className={valuationClass(valuation)}>{prettyValuationStatus(valuation)}</span></td><td>{row.instrumentType ?? 'EQ'}</td><td className="mm-muted">{row.isin ?? '—'}</td></tr>; })}</tbody></table>{rows.length === 0 && <div className="mm-empty-state">No NSE/BSE instruments match this search.</div>}</div>;
}

function UniverseView() {
  const [query, setQuery] = useState('');
  const [exchanges, setExchanges] = useState<string[]>([]);
  const [liveOnly, setLiveOnly] = useState(false);
  const [filterOpen, setFilterOpen] = useState(false);
  const [valuationStatuses, setValuationStatuses] = useState<string[]>([]);
  const [rangeFilters, setRangeFilters] = useState<RangeFilterState>(EMPTY_RANGE_FILTERS);
  const [page, setPage] = useState(1);
  const [payload, setPayload] = useState<UniversePayload | null>(null);
  const [status, setStatus] = useState<FeedStatus>('loading');
  const [error, setError] = useState('');
  const pageSize = 50;
  const exchange = exchanges.length === 1 ? exchanges[0] : 'all';

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setStatus('loading');
      setError('');
      const params = new URLSearchParams({ page: String(page), page_size: String(pageSize), exchange });
      if (query.trim()) params.set('q', query.trim());
      void requestMoneyMind<UniversePayload>(`/api/moneymind/universe?${params}`, controller.signal)
        .then(next => { if (!controller.signal.aborted) { setPayload(next); setStatus('ready'); } })
        .catch(cause => { if (!controller.signal.aborted) { setStatus('error'); setError(cause instanceof Error ? cause.message : 'Universe unavailable.'); } });
    }, 180);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [exchange, page, query]);

  const totalPages = Math.max(1, Math.ceil((payload?.total ?? 0) / pageSize));
  const changePage = (next: number) => setPage(Math.min(totalPages, Math.max(1, next)));
  const onQuery = (value: string) => { setQuery(value); setPage(1); };
  const onExchange = (value: string, checked: boolean) => { setExchanges(current => checked ? [...new Set([...current, value])] : current.filter(item => item !== value)); setPage(1); };
  const visibleRows = payload?.rows.filter(row => !liveOnly || row.isLive) ?? [];
  const filteredRows = visibleRows.filter(row => matchesRangeFilters(row, rangeFilters) && matchesValuationFilter(row, valuationStatuses));
  const resetFilters = () => { setExchanges([]); setLiveOnly(false); setValuationStatuses([]); setRangeFilters(EMPTY_RANGE_FILTERS); setFilterOpen(false); setPage(1); };

  return <>
     <SectionHeader title="All NSE/BSE Stocks" icon="🧾" description="Full public equity universe · valuation, 52W and all-time context when the research feed matches" action={<DirectoryFilterMenu options={[{ label: 'NSE listings', checked: exchanges.includes('NSE'), onChange: checked => onExchange('NSE', checked) }, { label: 'BSE listings', checked: exchanges.includes('BSE'), onChange: checked => onExchange('BSE', checked) }, { label: 'Live quotes only on this page', checked: liveOnly, onChange: checked => setLiveOnly(checked) }]} valuationStatuses={valuationStatuses} onValuationStatusesChange={setValuationStatuses} rangeFilters={rangeFilters} onRangeFiltersChange={setRangeFilters} activeCount={valuationStatuses.length + exchanges.length + (liveOnly ? 1 : 0) + rangeFilterCount(rangeFilters)} open={filterOpen} onToggle={() => setFilterOpen(value => !value)} onReset={resetFilters} />} />
    <div className="mm-control-card">
      <div className="mm-control-row"><label>Search symbol or company<input value={query} onChange={event => onQuery(event.target.value)} placeholder="RELIANCE, Tata, HDFC…" /></label></div>
       <div className="mm-control-actions"><button type="button" className="mm-secondary-button" onClick={() => { setQuery(''); resetFilters(); }}>Reset filters</button><span className="mm-filter-count">{filteredRows.length} rows on this page · {payload?.total ?? '—'} matching listings · universe {payload?.universeCount ?? '—'}</span></div>
    </div>
    {status === 'loading' && <div className="mm-screener-status loading">◌ Loading the complete NSE/BSE instrument master…</div>}
    {status === 'error' && <div className="mm-screener-status error">⚠ {error}</div>}
    {status === 'ready' && payload && <>
      <div className="mm-stat-row"><StatCard label="Universe" value={payload.universeCount.toLocaleString('en-IN')} subtitle="Public equity instruments" tone="accent" /><StatCard label="Matching" value={payload.total.toLocaleString('en-IN')} subtitle={`${payload.exchange === 'ALL' ? 'NSE + BSE' : payload.exchange} filter`} tone="blue" /><StatCard label="Page" value={`${payload.page}/${totalPages}`} subtitle={`${payload.count} rows shown`} tone="teal" /><StatCard label="Quote mode" value={payload.isLive ? 'LIVE' : 'LIST'} subtitle={payload.isLive ? 'Visible page quoted' : 'Connect Upstox for LTP'} tone="green" /></div>
      <div className="mm-inline-disclaimer">ℹ️ Instrument identity comes from the public Upstox NSE/BSE master. Fundamental scores, RSI, trend and strategy tags are not invented for rows where a research dataset is unavailable.</div>
       <UniverseTable rows={filteredRows} />
      <div className="mm-pagination"><button type="button" className="mm-secondary-button" disabled={payload.page <= 1} onClick={() => changePage(payload.page - 1)}>‹ Previous</button><span>Page {payload.page} of {totalPages}</span><button type="button" className="mm-secondary-button" disabled={payload.page >= totalPages} onClick={() => changePage(payload.page + 1)}>Next ›</button></div>
    </>}
  </>;
}

function LegacyAllInstrumentsTable({ rows }: { rows: UniverseRow[] }) {
  return <div className="mm-table-wrap"><table className="mm-stock-table mm-universe-table mm-instrument-table"><thead><tr><th>#</th><th>Symbol / Contract</th><th>Name</th><th>Exchange</th><th>Segment</th><th>Class</th><th>Type</th><th>Expiry</th><th>Strike</th><th>Lot</th><th>Price</th><th>1D %</th><th>52W High</th><th>52W Low</th><th>ATH / ATL distance</th><th>ISIN</th></tr></thead><tbody>{rows.map((row, index) => { const displayPrice = row.price ?? row.researchPrice; return <tr key={row.instrumentKey}><td><span className="mm-rank">{index + 1}</span></td><td><strong>{row.symbol}</strong>{row.weekly && <small className="mm-muted"> WEEKLY</small>}{row.isLive && <small className="positive"> LIVE</small>}{!row.isLive && row.researchPrice !== null && row.researchPrice !== undefined && <small className="mm-muted"> RESEARCH</small>}<small className="mm-muted">{row.underlyingSymbol ? `Underlying: ${row.underlyingSymbol}` : row.instrumentKey}</small></td><td>{row.name}</td><td>{row.exchange}</td><td>{row.segment ?? '—'}</td><td><span className="mm-instrument-class">{formatInstrumentClass(row.instrumentClass)}</span></td><td>{row.instrumentType ?? '—'}</td><td>{formatExpiry(row.expiryDate ?? row.expiry)}</td><td>{formatNumber(row.strikePrice)}</td><td>{formatNumber(row.lotSize, 0)}</td><td>{formatRupee(displayPrice)}</td><td className={toneFor(row.change ?? 0)}>{formatPercent(row.change)}</td><td>{formatRupee(row.high52)}</td><td>{formatRupee(row.low52)}</td><td className="mm-range-cell"><div><span>ATH {formatRupee(row.allTimeHigh)}</span><small>{formatDistanceBelowHigh(displayPrice, row.allTimeHigh)}</small></div><div><span>ATL {formatRupee(row.allTimeLow)}</span><small>{formatDistanceAboveLow(displayPrice, row.allTimeLow)}</small></div></td><td className="mm-muted">{row.isin ?? '—'}</td></tr>; })}</tbody></table>{rows.length === 0 && <div className="mm-empty-state">No public instruments match these filters.</div>}</div>;
}

function AllInstrumentsTable({ rows }: { rows: UniverseRow[] }) {
  return <div className="mm-table-wrap"><table className="mm-stock-table mm-universe-table mm-instrument-table"><thead><tr><th>#</th><th>Symbol / Contract</th><th>Name</th><th>Exchange</th><th>Segment</th><th>Class</th><th>Type</th><th>Expiry</th><th>Strike</th><th>Lot</th><th>Price</th><th>1D %</th><th>52W High</th><th>52W Low</th><th>ATH / ATL distance</th><th>Valuation</th><th>ISIN</th></tr></thead><tbody>{rows.map((row, index) => { const displayPrice = row.price ?? row.researchPrice; const valuation = valuationStatusFor(row); return <tr key={row.instrumentKey}><td><span className="mm-rank">{index + 1}</span></td><td><strong>{row.symbol}</strong>{row.weekly && <small className="mm-muted"> WEEKLY</small>}{row.isLive && <small className="positive"> LIVE</small>}{!row.isLive && row.researchPrice !== null && row.researchPrice !== undefined && <small className="mm-muted"> RESEARCH</small>}<small className="mm-muted">{row.underlyingSymbol ? `Underlying: ${row.underlyingSymbol}` : row.instrumentKey}</small></td><td>{row.name}</td><td>{row.exchange}</td><td>{row.segment ?? '—'}</td><td><span className="mm-instrument-class">{formatInstrumentClass(row.instrumentClass)}</span></td><td>{row.instrumentType ?? '—'}</td><td>{formatExpiry(row.expiryDate ?? row.expiry)}</td><td>{formatNumber(row.strikePrice)}</td><td>{formatNumber(row.lotSize, 0)}</td><td>{formatRupee(displayPrice)}</td><td className={toneFor(row.change ?? 0)}>{formatPercent(row.change)}</td><td>{formatRupee(row.high52)}</td><td>{formatRupee(row.low52)}</td><td className="mm-range-cell"><div><span>ATH {formatRupee(row.allTimeHigh)}</span><small>{formatDistanceBelowHigh(displayPrice, row.allTimeHigh)}</small></div><div><span>ATL {formatRupee(row.allTimeLow)}</span><small>{formatDistanceAboveLow(displayPrice, row.allTimeLow)}</small></div></td><td><span className={valuationClass(valuation)}>{prettyValuationStatus(valuation)}</span></td><td className="mm-muted">{row.isin ?? '—'}</td></tr>; })}</tbody></table>{rows.length === 0 && <div className="mm-empty-state">No public instruments match these filters.</div>}</div>;
}

function AllInstrumentsView() {
  const [query, setQuery] = useState('');
  const [exchanges, setExchanges] = useState<string[]>([]);
  const [liveOnly, setLiveOnly] = useState(false);
  const [filterOpen, setFilterOpen] = useState(false);
  const [valuationStatuses, setValuationStatuses] = useState<string[]>([]);
  const [rangeFilters, setRangeFilters] = useState<RangeFilterState>(EMPTY_RANGE_FILTERS);
  const [segment, setSegment] = useState('all');
  const [category, setCategory] = useState('all');
  const [instrumentType, setInstrumentType] = useState('');
  const [page, setPage] = useState(1);
  const [payload, setPayload] = useState<InstrumentPayload | null>(null);
  const [status, setStatus] = useState<FeedStatus>('loading');
  const [error, setError] = useState('');
  const pageSize = 50;
  const exchange = exchanges.length === 1 ? exchanges[0] : 'all';

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setStatus('loading');
      setError('');
      const params = new URLSearchParams({ page: String(page), page_size: String(pageSize), exchange, segment, category });
      if (query.trim()) params.set('q', query.trim());
      if (instrumentType.trim()) params.set('instrument_type', instrumentType.trim());
      void requestMoneyMind<InstrumentPayload>(`/api/moneymind/instruments?${params}`, controller.signal)
        .then(next => { if (!controller.signal.aborted) { setPayload(next); setStatus('ready'); } })
        .catch(cause => { if (!controller.signal.aborted) { setStatus('error'); setError(cause instanceof Error ? cause.message : 'Instrument catalog unavailable.'); } });
    }, 180);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [category, exchange, instrumentType, page, query, segment]);

  const totalPages = Math.max(1, Math.ceil((payload?.total ?? 0) / pageSize));
  const changePage = (next: number) => setPage(Math.min(totalPages, Math.max(1, next)));
  const reset = () => { setQuery(''); setExchanges([]); setLiveOnly(false); setValuationStatuses([]); setRangeFilters(EMPTY_RANGE_FILTERS); setFilterOpen(false); setSegment('all'); setCategory('all'); setInstrumentType(''); setPage(1); };
  const updateFilter = (setter: (value: string) => void, value: string) => { setter(value); setPage(1); };
  const segments = payload?.availableSegments ?? ['BCD_FO', 'BSE_EQ', 'BSE_FO', 'BSE_INDEX', 'NCD_FO', 'NSE_COM', 'NSE_EQ', 'NSE_FO', 'NSE_INDEX'];
  const categories = payload?.availableCategories ?? ['bond', 'commodity', 'currency', 'derivative', 'equity', 'etf', 'index', 'mutual_fund', 'other'];
  const visibleRows = payload?.rows.filter(row => !liveOnly || row.isLive) ?? [];
  const filteredRows = visibleRows.filter(row => matchesRangeFilters(row, rangeFilters) && matchesValuationFilter(row, valuationStatuses));
  const toggleExchange = (value: string, checked: boolean) => { setExchanges(current => checked ? [...new Set([...current, value])] : current.filter(item => item !== value)); setPage(1); };

  return <>
     <SectionHeader title="All Instruments" icon="🗂️" description="Literal NSE/BSE instrument master · valuation, 52W and all-time context appears for matched equity research rows" action={<DirectoryFilterMenu options={[{ label: 'NSE instruments', checked: exchanges.includes('NSE'), onChange: checked => toggleExchange('NSE', checked) }, { label: 'BSE instruments', checked: exchanges.includes('BSE'), onChange: checked => toggleExchange('BSE', checked) }, { label: 'Live quotes only on this page', checked: liveOnly, onChange: checked => setLiveOnly(checked) }]} valuationStatuses={valuationStatuses} onValuationStatusesChange={setValuationStatuses} rangeFilters={rangeFilters} onRangeFiltersChange={setRangeFilters} activeCount={valuationStatuses.length + exchanges.length + (liveOnly ? 1 : 0) + rangeFilterCount(rangeFilters)} open={filterOpen} onToggle={() => setFilterOpen(value => !value)} onReset={reset} />} />
    <div className="mm-control-card">
      <div className="mm-control-row"><label>Search symbol, name or ISIN<input value={query} onChange={event => updateFilter(setQuery, event.target.value)} placeholder="RELIANCE, NIFTY, ETF, ISIN…" /></label><label>Segment<select value={segment} onChange={event => updateFilter(setSegment, event.target.value)}><option value="all">All segments</option>{segments.map(value => <option key={value} value={value}>{value}</option>)}</select></label></div>
      <div className="mm-control-row"><label>Instrument class<select value={category} onChange={event => updateFilter(setCategory, event.target.value)}><option value="all">All classes</option>{categories.map(value => <option key={value} value={value}>{formatInstrumentClass(value)}</option>)}</select></label><label>Instrument type<input value={instrumentType} onChange={event => updateFilter(setInstrumentType, event.target.value)} placeholder="EQ, FUT, CE, PE…" /></label></div>
       <div className="mm-control-actions"><button type="button" className="mm-secondary-button" onClick={reset}>Reset filters</button><span className="mm-filter-count">{filteredRows.length} rows on this page · {payload?.total ?? '—'} matching instruments · catalog {payload?.catalogCount ?? '—'}</span></div>
    </div>
    {status === 'loading' && <div className="mm-screener-status loading">◌ Loading the literal NSE/BSE instrument master…</div>}
    {status === 'error' && <div className="mm-screener-status error">⚠ {error}</div>}
    {status === 'ready' && payload && <>
      <div className="mm-stat-row"><StatCard label="Catalog" value={payload.catalogCount.toLocaleString('en-IN')} subtitle="Every public master row" tone="accent" /><StatCard label="Matching" value={payload.total.toLocaleString('en-IN')} subtitle={`${payload.exchange === 'ALL' ? 'NSE + BSE' : payload.exchange} · ${payload.category === 'all' ? 'all classes' : formatInstrumentClass(payload.category)}`} tone="blue" /><StatCard label="Page" value={`${payload.page}/${totalPages}`} subtitle={`${payload.count} rows shown`} tone="teal" /><StatCard label="Quote mode" value={payload.isLive ? 'LIVE' : 'LIST'} subtitle={payload.isLive ? 'Visible page quoted' : 'Connect Upstox for LTP'} tone="green" /></div>
      <div className="mm-inline-disclaimer">ℹ️ This view does not merge cross-listed or derivative contracts. Each exchange instrument key remains a separate row, with expiry, strike and lot size shown when the public master provides them.</div>
       <AllInstrumentsTable rows={filteredRows} />
      <div className="mm-pagination"><button type="button" className="mm-secondary-button" disabled={payload.page <= 1} onClick={() => changePage(payload.page - 1)}>‹ Previous</button><span>Page {payload.page} of {totalPages}</span><button type="button" className="mm-secondary-button" disabled={payload.page >= totalPages} onClick={() => changePage(payload.page + 1)}>Next ›</button></div>
    </>}
  </>;
}

function SectorScreener({ stocks, onSelect, onRefresh, refreshing }: { stocks: Stock[]; onSelect: (stock: Stock) => void; onRefresh: () => Promise<void>; refreshing: boolean }) {
  const [sector, setSector] = useState('banking_all');
  const [strategy, setStrategy] = useState('all');
  const [cap, setCap] = useState('all');
  const [applied, setApplied] = useState({ sector: 'banking_all', strategy: 'all', cap: 'all' });
  const [query, setQuery] = useState('');
  const screener = useMoneyMindScreener('sector_screener', { ...applied, query }, stocks);
  const stockFilters = useStockFilters(screener.rows, query);
  const rows = stockFilters.filteredRows;
  const avgScore = rows.length ? Math.round(rows.reduce((total, row) => total + row.score, 0) / rows.length) : 0;
  const avgPe = rows.length ? rows.reduce((total, row) => total + (row.pe ?? 0), 0) / rows.filter(row => row.pe !== null).length : 0;
  const sectorName = SECTOR_OPTIONS.find(([value]) => value === applied.sector)?.[1].replace(/^[^ ]+ /, '') ?? 'All sectors';
  const refresh = async () => { screener.refresh(); await onRefresh(); };

  return <>
    <SectionHeader title="Sector Screener" icon="🏭" description="Research-ranked stocks by sector · sorted by score · strategy filter · market-cap tier · real-time quote context" action={<div className="mm-section-actions"><StockFilterMenu sourceRows={screener.rows} query={query} onQueryChange={setQuery} filters={stockFilters.filters} onFiltersChange={stockFilters.setFilters} activeCount={stockFilters.activeCount} open={stockFilters.open} onToggle={() => stockFilters.setOpen(value => !value)} onReset={() => { setQuery(''); stockFilters.reset(); }} /><button type="button" className="mm-secondary-button" onClick={() => { void refresh(); }} disabled={refreshing}>↻ {refreshing ? 'Refreshing…' : 'Refresh'}</button></div>} />
    <div className="mm-control-card">
      <div className="mm-control-row"><label>Sector<select value={sector} onChange={event => setSector(event.target.value)}>{SECTOR_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label></div>
      <div className="mm-control-row"><span className="mm-control-label">Strategy</span><div className="mm-pill-group">{[['all', '🎯 All Strategies'], ['swing', '🔀 Swing Trading'], ['long_term', '📈 Long Term'], ['bullish_trend', '🟢 Bullish Trend'], ['growth', '🚀 Growth'], ['value', '💰 Value'], ['momentum', '⚡ Momentum'], ['quality', '🏆 Quality']].map(([value, label]) => <button type="button" key={value} className={strategy === value ? 'active' : ''} onClick={() => setStrategy(value)}>{label}</button>)}</div></div>
      <div className="mm-control-row"><span className="mm-control-label">Market Cap</span><div className="mm-pill-group">{[['all', 'All Caps'], ['large', 'Large Cap'], ['mid', 'Mid Cap'], ['small', 'Small Cap'], ['micro', 'Micro Cap']].map(([value, label]) => <button type="button" key={value} className={cap === value ? 'active' : ''} onClick={() => setCap(value)}>{label}</button>)}</div></div>
      <div className="mm-control-actions"><button type="button" className="mm-primary-button" onClick={() => setApplied({ sector, strategy, cap })}>▶ Screen Sector</button><button type="button" className="mm-secondary-button" onClick={() => { setApplied({ sector, strategy, cap }); void onRefresh(); }} disabled={refreshing}>↻ {refreshing ? 'Refreshing…' : 'Force Refresh'}</button></div>
    </div>
      <ScreenerStatus status={screener.status} error={screener.error} lastUpdated={screener.lastUpdated} dataSource={screener.dataSource} message={screener.message} onRetry={() => screener.refresh()} />
      <div className="mm-section-heading-line"><div><h2>{sectorName}</h2><p>{strategy === 'all' ? '🎯 All Strategies' : strategy} · {cap === 'all' ? 'All Caps' : cap}</p></div></div>
      <div className="mm-mini-notice">{rows.length} stocks shown · {screener.rows.length} API rows · high to low · refreshed on demand</div>
    <div className="mm-inline-disclaimer">⚠️ This is auto-generated technical analysis for educational purposes only. NOT investment advice. NOT SEBI registered. Consult a SEBI-registered advisor before trading. Past performance ≠ future results. <button type="button">Full disclaimer</button></div>
     <div className="mm-stat-row"><StatCard label="Stocks Found" value={rows.length} subtitle="Sorted by score" tone="accent" /><StatCard label="Avg Score" value={`${avgScore}/100`} subtitle="Strategy strength" tone="blue" /><StatCard label="Avg P/E" value={avgPe ? `${avgPe.toFixed(1)}x` : '—'} subtitle="Trailing P/E" tone="purple" /><StatCard label="Bullish Signals" value={rows.filter(row => row.signal.includes('BULL')).length} subtitle="Active" tone="green" /><StatCard label="Strong Uptrend" value={rows.filter(row => row.trend.includes('Strong')).length} subtitle="Bullish structure" tone="amber" /></div>
    <StockTable rows={rows} onSelect={onSelect} />
     <div className="mm-insight">💡 <strong>Sector Insight — {sectorName}:</strong> Showing {rows.length} rows from the scored research dataset · sorted by score high to low. Use <strong>All NSE/BSE Stocks</strong> for the complete public instrument directory.</div>
  </>;
}

function GenericScreener({ view, stocks, onSelect, onRefresh, refreshing }: { view: ViewId; stocks: Stock[]; onSelect: (stock: Stock) => void; onRefresh: () => Promise<void>; refreshing: boolean }) {
  const copy = copyFor(view);
  const [query, setQuery] = useState('');
  const screener = useMoneyMindScreener(view, { query }, stocks);
  const stockFilters = useStockFilters(screener.rows, query);
  const rows = stockFilters.filteredRows;
  const activeCount = rows.length;
  const refresh = async () => { screener.refresh(); await onRefresh(); };

  return <>
    <SectionHeader title={copy.title} icon={copy.icon} description={copy.description} action={<div className="mm-section-actions"><StockFilterMenu sourceRows={screener.rows} query={query} onQueryChange={setQuery} filters={stockFilters.filters} onFiltersChange={stockFilters.setFilters} activeCount={stockFilters.activeCount} open={stockFilters.open} onToggle={() => stockFilters.setOpen(value => !value)} onReset={() => { setQuery(''); stockFilters.reset(); }} /><button type="button" className="mm-secondary-button" onClick={() => { void refresh(); }} disabled={refreshing || screener.status === 'loading'}>↻ {refreshing || screener.status === 'loading' ? 'Refreshing…' : 'Refresh'}</button></div>} />
    <ScreenerStatus status={screener.status} error={screener.error} lastUpdated={screener.lastUpdated} dataSource={screener.dataSource} message={screener.message} onRetry={() => screener.refresh()} />
    <div className="mm-filter-summary"><span>{activeCount} stocks shown · {screener.rows.length} API rows · {copy.title} rules</span>{stockFilters.activeCount > 0 && <button type="button" className="mm-secondary-button" onClick={() => { setQuery(''); stockFilters.reset(); }}>Clear filters</button>}</div>
    <div className="mm-stat-row"><StatCard label="Stocks Found" value={activeCount} subtitle="Sorted by score" tone="accent" /><StatCard label="Avg Score" value={`${rows.length ? Math.round(rows.reduce((sum, stock) => sum + stock.score, 0) / rows.length) : 0}/100`} subtitle="Signal strength" tone="blue" /><StatCard label="Bullish" value={rows.filter(row => row.signal.includes('BULL')).length} subtitle="Active signals" tone="green" /><StatCard label="Risk" value="Review" subtitle="Validate independently" tone="amber" /></div>
    <div className="mm-inline-disclaimer">⚠️ Signals are technical readings for research only. They are not recommendations to buy, sell or hold securities.</div>
    <StockTable rows={rows} onSelect={onSelect} />
  </>;
}

function StockAnalyzer({ stocks, onSelect }: { stocks: Stock[]; onSelect: (stock: Stock) => void }) {
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<Stock | UniverseRow | null>(null);
  const [suggestions, setSuggestions] = useState<Array<Stock | UniverseRow>>([]);
  const [analysis, setAnalysis] = useState<StockAnalysis | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState('');
  const [agentStatus, setAgentStatus] = useState<ResearchAgentStatus | null>(null);
  const loadAgentStatus = useCallback(async (signal?: AbortSignal) => {
    try {
      const next = await requestMoneyMind<ResearchAgentStatus>('/api/moneymind/agents/status', signal);
      if (!signal?.aborted) setAgentStatus(next);
    } catch { /* the analyzer remains usable if the optional scan receipt is unavailable */ }
  }, []);
  const startAgentScan = useCallback(async (force = false) => {
    try {
      const next = await requestMoneyMind<ResearchAgentStatus>(`/api/moneymind/agents/scan${force ? '?force=true' : ''}`, undefined, { method: 'POST' });
      setAgentStatus(next);
    } catch { /* current stock analysis has its own provider fallbacks */ }
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    void loadAgentStatus(controller.signal);
    void startAgentScan(false);
    const timer = window.setInterval(() => { void loadAgentStatus(controller.signal); }, 5000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [loadAgentStatus, startAgentScan]);
  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) { setSuggestions([]); return; }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
       void requestMoneyMind<{ rows: Array<Stock | UniverseRow> }>(`/api/moneymind/research/search?q=${encodeURIComponent(trimmed)}`, controller.signal)
        .then(payload => setSuggestions(payload.rows.slice(0, 5)))
        .catch(cause => {
          if (!(cause instanceof DOMException && cause.name === 'AbortError')) {
            setSuggestions(stocks.filter(stock => `${stock.symbol} ${stock.name}`.toLowerCase().includes(trimmed.toLowerCase())).slice(0, 5));
          }
        });
    }, 180);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [query, stocks]);
  const analyze = (stock = suggestions[0]) => {
    if (stock) { setSelected(stock); setAnalysis(null); setAnalysisError(''); setQuery(stock.symbol); }
  };
  const selectedSymbol = selected && 'score' in selected ? selected.symbol : '';
  useEffect(() => {
    if (!selectedSymbol) { setAnalysis(null); setAnalysisLoading(false); return; }
    const controller = new AbortController();
    setAnalysisLoading(true);
    setAnalysisError('');
    void requestMoneyMind<{ stock: Stock; analysis: StockAnalysis }>(`/api/moneymind/research/stocks/${encodeURIComponent(selectedSymbol)}?fresh=1`, controller.signal)
      .then(payload => { if (!controller.signal.aborted) { setSelected(payload.stock); setAnalysis(payload.analysis); } })
      .catch(cause => { if (!controller.signal.aborted) setAnalysisError(cause instanceof Error ? cause.message : 'Detailed analysis unavailable.'); })
      .finally(() => { if (!controller.signal.aborted) setAnalysisLoading(false); });
    return () => controller.abort();
  }, [selectedSymbol]);
  return <>
    <SectionHeader title="Stock Analyzer" icon="🔬" description="Current-data analysis · coordinated research agents · verified public technical indicators + fundamental fields · search by company name or symbol" />
    <ResearchAgentsBar status={agentStatus} onForceRefresh={() => { void startAgentScan(true); }} />
    <div className="mm-analyzer-search"><div className="mm-autocomplete"><input value={query} onChange={event => setQuery(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') analyze(); }} placeholder="Type 3+ chars: name or symbol…" /><div className="mm-suggestions">{suggestions.map(stock => <button type="button" key={stock.symbol} onClick={() => analyze(stock)}><strong>{stock.symbol}</strong><span>{stock.name}</span></button>)}</div></div><button type="button" className="mm-primary-button" onClick={() => analyze()}>▶ Analyze</button><span>🔍 Search by name or symbol · e.g. “Reli” or “Tata Motors”</span></div>
       {!selected ? <div className="mm-empty-state large">Enter a stock symbol or company name above and click Analyze</div> : 'score' in selected ? <><AnalyzerResult stock={selected} onSelect={onSelect} /><RangeContextCard stock={selected} /><ResearchEvidenceCard stock={selected} /><FundamentalsCard fundamentals={selected.fundamentals} /><StockAnalysisDetail analysis={analysis} loading={analysisLoading} error={analysisError} /></> : <UniverseAnalyzerResult row={selected} />}
   </>;
}

function UniverseAnalyzerResult({ row }: { row: UniverseRow }) {
  return <div className="mm-analyzer-result"><div className="mm-action-banner neutral"><div><div className="mm-eyebrow">INSTRUMENT DIRECTORY RESULT</div><div className="mm-action">QUOTE READY</div><div>{row.symbol} · {row.name} · {row.exchanges.join(' / ')}</div></div><div className="mm-confidence"><strong>{row.isLive ? 'LIVE' : 'LIST'}</strong><span>Data mode</span></div></div><div className="mm-price-row"><div><span>PRICE</span><strong>₹{formatNumber(row.price)}</strong></div><div><span>1D CHANGE</span><strong className={toneFor(row.change ?? 0)}>{formatPercent(row.change)}</strong></div><div><span>EXCHANGE</span><strong>{row.exchanges.join(' / ')}</strong></div><div><span>INSTRUMENT</span><strong>{row.instrumentType ?? 'EQ'}</strong></div><div><span>ISIN</span><strong>{row.isin ?? '—'}</strong></div></div><FundamentalsCard /><div className="mm-inline-disclaimer">This instrument is present in the public NSE/BSE master. Technical indicators, fundamentals and strategy signals are shown only when a verified research dataset is available; they are not fabricated from a symbol list.</div></div>;
}

function FundamentalsCard({ fundamentals }: { fundamentals?: Fundamentals }) {
  const status = fundamentals?.status ?? 'UNAVAILABLE';
  const metrics = fundamentals?.metrics ?? {};
  const entries = Object.entries(metrics);
  return <div className={`mm-card mm-fundamentals-card ${status.toLowerCase()}`}><div className="mm-card-heading"><h2>Fundamentals</h2><span className="mm-fundamentals-status">{status}</span></div>{entries.length ? <div className="mm-fundamentals-grid">{entries.map(([name, value]) => <div key={name}><span>{name.replaceAll('_', ' ').toUpperCase()}</span><strong>{formatNumber(value)} Cr</strong></div>)}</div> : <p>{fundamentals?.message ?? 'No authorised fundamentals source is connected; financial statement values are withheld rather than inferred from quotes.'}</p>}{fundamentals?.unit && <small>Unit contract: {fundamentals.unit}{fundamentals.source ? ` · Source: ${fundamentals.source}` : ''}</small>}</div>;
}

function ResearchAgentsBar({ status, onForceRefresh }: { status: ResearchAgentStatus | null; onForceRefresh: () => void }) {
  if (!status) return <div className="mm-agent-bar loading">◌ Connecting to the research agents…</div>;
  const running = status.status === 'RUNNING';
  const completedAt = status.lastUpdated ?? status.completedAt;
  return <div className={`mm-agent-bar ${status.status.toLowerCase()}`}><div><strong>{running ? '◌ RESEARCH AGENTS SCANNING' : status.status === 'FAILED' ? '⚠ RESEARCH SCAN FAILED' : '● RESEARCH AGENTS READY'}</strong><span>{status.message}</span>{status.universeCount > 0 && <small>{status.universeCount.toLocaleString('en-IN')} stocks · {status.agents.filter(agent => agent.status === 'COMPLETED').length}/{status.agents.length} agents complete{completedAt ? ` · ${new Date(completedAt).toLocaleTimeString('en-IN')}` : ''}</small>}</div><button type="button" className="mm-secondary-button" onClick={onForceRefresh} disabled={running}>↻ {running ? 'Scanning…' : 'Scan all stocks'}</button></div>;
}

function ResearchEvidenceCard({ stock }: { stock: Stock }) {
  const metrics: Array<[string, string]> = [
    ['Technical score', stock.technicalScore == null ? '—' : `${stock.technicalScore}/100`],
    ['Fundamental score', stock.fundamentalScore == null ? '—' : `${stock.fundamentalScore}/100`],
    ['TradingView rating', stock.technicalRatingLabel ?? '—'],
    ['P/E', stock.pe == null ? '—' : `${formatNumber(stock.pe, 1)}x`],
    ['P/B', stock.pb == null ? '—' : `${formatNumber(stock.pb, 2)}x`],
    ['ROE', stock.roe == null ? '—' : `${formatNumber(stock.roe, 1)}%`],
    ['Net margin', stock.netMargin == null ? '—' : `${formatNumber(stock.netMargin, 1)}%`],
    ['Revenue growth', stock.revenueGrowth == null ? '—' : formatPercent(stock.revenueGrowth)],
    ['Earnings growth', stock.earningsGrowth == null ? '—' : formatPercent(stock.earningsGrowth)],
    ['Debt / equity', stock.debtToEquity == null ? '—' : formatNumber(stock.debtToEquity, 2)],
    ['52W high', formatRupee(stock.high52)],
    ['52W low', formatRupee(stock.low52)],
    ['All-time high', formatRupee(stock.allTimeHigh)],
    ['All-time low', formatRupee(stock.allTimeLow)],
    ['Below ATH', formatDistanceBelowHigh(stock.price, stock.allTimeHigh)],
    ['Above ATL', formatDistanceAboveLow(stock.price, stock.allTimeLow)],
  ];
  return <div className="mm-card mm-research-card"><div className="mm-card-heading"><h2>Research Evidence</h2><span className="mm-muted">{stock.dataSource ?? 'Public research feed'}</span></div><div className="mm-research-grid">{metrics.map(([label, value]) => <div key={label}><span>{label}</span><strong>{value}</strong></div>)}</div><small>Technical indicators and public fundamental fields are shown separately so a strong quote does not masquerade as a strong business.</small></div>;
}

function RangeContextCard({ stock }: { stock: Stock }) {
  const metrics: Array<[string, string]> = [
    ['52W high', formatRupee(stock.high52)],
    ['52W low', formatRupee(stock.low52)],
    ['All-time high', formatRupee(stock.allTimeHigh)],
    ['All-time low', formatRupee(stock.allTimeLow)],
    ['Below ATH', formatDistanceBelowHigh(stock.price, stock.allTimeHigh)],
    ['Above ATL', formatDistanceAboveLow(stock.price, stock.allTimeLow)],
  ];
  return <div className="mm-card mm-research-card"><div className="mm-card-heading"><h2>52W + All-Time Range</h2><span className="mm-muted">Current price context</span></div><div className="mm-research-grid">{metrics.map(([label, value]) => <div key={label}><span>{label}</span><strong>{value}</strong></div>)}</div><small>“Below ATH” shows the percentage the current price is below the recorded all-time high; “Above ATL” shows the percentage above the recorded all-time low.</small></div>;
}

function formatAnalyzerMetric(key: string, value: number | string | null | undefined) {
  if (value === null || value === undefined || value === '') return 'N/A';
  if (typeof value === 'string') return value;
  if (['pe', 'pb', 'debtToEquity', 'currentRatio'].includes(key)) return `${formatNumber(value, 2)}x`;
  if (['roe', 'roa', 'revenueGrowth', 'earningsGrowth', 'grossMargin', 'netMargin', 'promoterHolding', 'fiiHolding', 'dividendYield'].includes(key)) return `${formatNumber(value, 2)}%`;
  if (['eps', 'bookValue'].includes(key)) return `₹${formatNumber(value, 2)}`;
  return formatNumber(value, 2);
}

function formatStatementValue(key: keyof AnalyzerStatement, value: number | null) {
  if (value === null || value === undefined) return '—';
  if (key === 'eps') return `₹${formatNumber(value, 2)}`;
  return `₹${formatNumber(value, 1)} Cr`;
}

function statementLabel(key: keyof AnalyzerStatement) {
  return ({ revenue: 'Revenue', grossProfit: 'Gross Profit', ebitda: 'EBITDA', ebit: 'EBIT', netProfit: 'Net Profit', eps: 'EPS (Basic)' } as Record<string, string>)[key] ?? key;
}

function StatementTable({ title, rows }: { title: string; rows: AnalyzerStatement[] }) {
  const metrics: Array<keyof AnalyzerStatement> = ['revenue', 'grossProfit', 'ebitda', 'ebit', 'netProfit', 'eps'];
  return <div className="mm-card mm-analysis-statement-card"><div className="mm-card-heading"><h2>{title}</h2><span className="mm-muted">INR crore · public statements</span></div>{rows.length ? <div className="mm-table-wrap"><table className="mm-analysis-table"><thead><tr><th>Metric</th>{rows.map(row => <th key={row.period}>{row.period}</th>)}</tr></thead><tbody>{metrics.map(metric => <tr key={metric}><th>{statementLabel(metric)}</th>{rows.map(row => <td key={`${metric}-${row.period}`} className={metric === 'eps' || metric === 'netProfit' ? (row[metric] !== null && row[metric] >= 0 ? 'positive' : 'negative') : ''}>{formatStatementValue(metric, row[metric] as number | null)}</td>)}</tr>)}</tbody></table></div> : <div className="mm-empty-state">No statement rows were published by the selected public source.</div>}<small className="mm-analysis-footnote">EBITDA uses the provider's operating-profit row; EBIT is explicitly derived as operating profit minus depreciation. Missing gross profit remains unavailable.</small></div>;
}

function StockAnalysisDetail({ analysis, loading, error }: { analysis: StockAnalysis | null; loading: boolean; error: string }) {
  if (loading && !analysis) return <div className="mm-card mm-analysis-loading">◌ Loading indicator breakdown, statements and news from public sources…</div>;
  if (error && !analysis) return <div className="mm-card mm-analysis-error">⚠ {error}</div>;
  if (!analysis) return null;
  const technical = analysis.technical;
  const financials = analysis.financials;
  const news = analysis.news;
  const metricOrder = ['pe', 'pb', 'eps', 'bookValue', 'roe', 'roa', 'debtToEquity', 'currentRatio', 'revenueGrowth', 'earningsGrowth', 'grossMargin', 'netMargin', 'promoterHolding', 'fiiHolding', 'dividendYield', 'sector'];
  const metricLabels: Record<string, string> = { pe: 'P/E Ratio', pb: 'P/B Ratio', eps: 'EPS (TTM)', bookValue: 'Book Value', roe: 'ROE', roa: 'ROA', debtToEquity: 'Debt / Equity', currentRatio: 'Current Ratio', revenueGrowth: 'Rev. Growth', earningsGrowth: 'Earn. Growth', grossMargin: 'Gross Margin', netMargin: 'Net Margin', promoterHolding: 'Promoter Hold.', fiiHolding: 'FII Hold.', dividendYield: 'Div. Yield', sector: 'Sector' };
  return <div className="mm-analysis-detail">
    <div className="mm-analysis-source-line"><span>● Detailed analysis · fetched {analysis.fetchedAt ? new Date(analysis.fetchedAt).toLocaleString('en-IN') : 'just now'}</span><span>{technical.source ?? 'Public sources'} · {financials.source ?? 'financial source unavailable'} · {news.source ?? 'news unavailable'}</span></div>
    <div className="mm-analysis-summary"><div><span>ANALYZER SIGNAL</span><strong>{technical.overallSignal ?? 'N/A'}</strong></div><div><span>TECHNICAL SCORE</span><strong>{technical.overallScore == null ? 'N/A' : `${technical.overallScore}/100`}</strong></div><div><span>TREND</span><strong>{technical.trend ?? 'N/A'}</strong></div><div><span>ATR (14)</span><strong>{technical.levels?.atr14 == null ? 'N/A' : `₹${formatNumber(technical.levels.atr14)}`}</strong></div><div><span>20D SUPPORT</span><strong>{technical.levels?.support20 == null ? 'N/A' : `₹${formatNumber(technical.levels.support20)}`}</strong></div><div><span>20D RESISTANCE</span><strong>{technical.levels?.resistance20 == null ? 'N/A' : `₹${formatNumber(technical.levels.resistance20)}`}</strong></div></div>
    <div className="mm-analysis-metrics-grid">{metricOrder.map(key => <div key={key} className="mm-analysis-metric"><span>{metricLabels[key]}</span><strong>{formatAnalyzerMetric(key, financials.metrics[key])}</strong><small>{key === 'sector' ? 'Classification' : key === 'pe' ? 'Trailing' : key.includes('Growth') || key.includes('growth') ? 'Year-on-year' : 'Public source'}</small></div>)}</div>
    <div className="mm-card mm-analysis-indicator-card"><div className="mm-card-heading"><div><h2>Indicator Breakdown</h2><small className="mm-analysis-subheading">Live data · fetched fresh on each analysis · {technical.historyPoints ?? 0} daily bars</small></div><span className={`mm-analysis-status ${technical.status.toLowerCase()}`}>{technical.status}</span></div>{technical.indicators.length ? <div className="mm-table-wrap"><table className="mm-analysis-table mm-indicator-breakdown"><thead><tr><th>Indicator</th><th>Value</th><th>Signal</th><th>Score</th><th>Analysis</th></tr></thead><tbody>{technical.indicators.map(indicator => <tr key={indicator.key}><th>{indicator.label}</th><td>{indicator.display}</td><td><span className={`mm-signal ${indicator.signal.toLowerCase()}`}>{indicator.signal}</span></td><td className={indicator.points > 0 ? 'positive' : indicator.points < 0 ? 'negative' : 'muted'}>{indicator.points > 0 ? `+${indicator.points}` : indicator.points}</td><td className="mm-analysis-explanation">{indicator.analysis}</td></tr>)}</tbody></table></div> : <div className="mm-empty-state">Technical history is unavailable for this symbol.</div>}</div>
    <div className="mm-card"><div className="mm-card-heading"><h2>Moving Average Reference</h2><span className="mm-muted">Price vs daily averages</span></div><div className="mm-ma-grid">{technical.movingAverages.map(average => <div className="mm-ma-card" key={average.key}><span>{average.label}</span><strong>{average.display}</strong><small className={average.signal === 'BULLISH' ? 'positive' : average.signal === 'BEARISH' ? 'negative' : 'muted'}>{average.deltaPercent == null ? 'N/A' : `${average.deltaPercent >= 0 ? '▲ Above ' : '▼ Below '}${Math.abs(average.deltaPercent).toFixed(1)}%`}</small></div>)}</div></div>
    <div className="mm-card"><div className="mm-card-heading"><h2>Famous Strategy Signals</h2><span className="mm-muted">Rule-based evidence · not recommendations</span></div><div className="mm-strategy-grid">{technical.strategies.map(strategy => <div className={`mm-strategy-card ${strategy.status.toLowerCase()}`} key={strategy.id}><div className="mm-strategy-framework">{strategy.framework}</div><h3>{strategy.name}</h3><span className="mm-strategy-status">{strategy.status === 'PASS' ? '✓ PASS' : strategy.status === 'BEARISH' ? '● BEARISH' : strategy.status === 'WAIT' ? '⌛ WAIT' : '— N/A'}</span><p>{strategy.summary}</p><ul>{strategy.criteria.map(criterion => <li className={criterion.passed === true ? 'pass' : criterion.passed === false ? 'fail' : 'unknown'} key={criterion.label}><span>{criterion.passed === true ? '✓' : criterion.passed === false ? '✕' : '—'}</span><div><strong>{criterion.label}</strong><small>{criterion.actual} · {criterion.required}</small></div></li>)}</ul></div>)}</div></div>
    <StatementTable title="3-Year Annual Results" rows={financials.annual} />
    <StatementTable title="Quarterly Results" rows={financials.quarterly} />
    <div className="mm-card mm-news-card"><div className="mm-card-heading"><h2>Latest News</h2><span className="mm-muted">{news.source ?? 'Unavailable'}</span></div>{news.items.length ? <div className="mm-news-list">{news.items.map(item => <a className="mm-news-item" href={item.url} target="_blank" rel="noreferrer" key={`${item.url}-${item.publishedAt}`}><div><strong>{item.title}</strong><small>{item.source ?? 'Google News'} · {item.publishedAt ? new Date(item.publishedAt).toLocaleString('en-IN') : 'Date unavailable'}</small></div><span>↗</span></a>)}</div> : <div className="mm-empty-state">No recent headlines were returned for this symbol.</div>}</div>
    <div className="mm-inline-disclaimer">Source-first analysis: Yahoo public chart for technicals, Screener public company page for statements/ownership, and Google News RSS for headlines. Missing fields remain N/A; this screen is educational research, not investment advice.</div>
  </div>;
}

function AnalyzerResult({ stock, onSelect }: { stock: Stock; onSelect: (stock: Stock) => void }) {
  const confidence = Math.min(98, Math.max(54, stock.score - 4));
  const indicators = [
    ['RSI (14)', formatNumber(stock.rsi, 1), stock.rsi >= 50 ? 'BULLISH' : 'NEUTRAL', stock.rsi >= 50 ? 2 : 0],
    ['ADX', formatNumber(stock.adx, 1), stock.adx >= 25 ? 'BULLISH' : 'NEUTRAL', stock.adx >= 25 ? 2 : 0],
    ['EMA Alignment', '20 / 50 / 200', 'BULLISH', 3],
    ['Volume', `${formatNumber(stock.volume, 1)}x average`, stock.volume > 2 ? 'BULLISH' : 'NEUTRAL', stock.volume > 2 ? 2 : 1],
    ['P/E', stock.pe === null ? '—' : `${formatNumber(stock.pe, 1)}x`, stock.pe !== null && stock.pe < 30 ? 'BULLISH' : 'NEUTRAL', stock.pe !== null && stock.pe < 30 ? 1 : 0],
  ];
  return <div className="mm-analyzer-result"><div className={`mm-action-banner ${stock.signal.toLowerCase().replace(' ', '-')}`}><div><div className="mm-eyebrow">AUTOMATED TECHNICAL READING</div><div className="mm-action">{stock.signal}</div><div>{stock.symbol} · {stock.name} · {stock.industry}</div></div><div className="mm-confidence"><strong>{confidence}%</strong><span>Confidence</span></div></div><div className="mm-price-row"><div><span>PRICE</span><strong>₹{formatNumber(stock.price)}</strong></div><div><span>1D CHANGE</span><strong className={toneFor(stock.change)}>{formatPercent(stock.change)}</strong></div><div><span>52W POSITION</span><strong>{formatNumber(((stock.price - stock.low52) / (stock.high52 - stock.low52)) * 100, 0)}%</strong></div><div><span>RSI</span><strong>{formatNumber(stock.rsi, 1)}</strong></div><div><span>VOLUME</span><strong>{formatNumber(stock.volume, 1)}x</strong></div></div><div className="mm-levels-grid"><div className="entry"><span>ENTRY</span><strong>₹{formatNumber(stock.price * 1.01)}</strong><small>Above current structure</small></div><div className="stop"><span>STOP LOSS</span><strong>₹{formatNumber(stock.stopLoss)}</strong><small>Risk control level</small></div><div className="target"><span>TARGET</span><strong>₹{formatNumber(stock.target)}</strong><small>Illustrative level</small></div></div><div className="mm-card"><div className="mm-card-heading"><h2>Technical Indicators</h2><button type="button" className="mm-secondary-button" onClick={() => onSelect(stock)}>View stock details</button></div><table className="mm-indicator-table"><thead><tr><th>Indicator</th><th>Reading</th><th>Signal</th><th>Points</th></tr></thead><tbody>{indicators.map(([name, reading, signal, points]) => <tr key={String(name)}><td>{name}</td><td>{reading}</td><td><span className={`mm-signal ${String(signal).toLowerCase()}`}>{signal}</span></td><td className={Number(points) > 0 ? 'positive' : 'muted'}>{Number(points) > 0 ? `+${points}` : '0'}</td></tr>)}</tbody></table></div><div className="mm-card"><div className="mm-card-heading"><h2>Why this reading?</h2><span className="mm-muted">Educational context</span></div><ul className="mm-reasons"><li>Price is {stock.trend.toLowerCase()} and the trend filter is currently aligned.</li><li>Momentum readings are {stock.rsi >= 50 ? 'in a constructive zone' : 'neutral'} with an ADX of {formatNumber(stock.adx, 1)}.</li><li>Valuation, liquidity and company-specific risks still require independent research.</li></ul></div></div>;
}

function PortfolioView() {
  const [fileName, setFileName] = useState('');
  const onFile = (event: ChangeEvent<HTMLInputElement>) => setFileName(event.target.files?.[0]?.name ?? '');
  return <><SectionHeader title="Portfolio Analyzer" icon="📊" description="Upload your portfolio Excel / CSV and get Growth, Value & Momentum analysis" /><div className="mm-upload-zone"><div className="mm-upload-icon">📂</div><h2>Upload Your Portfolio</h2><p>Excel (.xlsx/.xls) or CSV with your holdings</p><label className="mm-file-button">Choose File<input type="file" accept=".xlsx,.xls,.csv" onChange={onFile} /></label><small>Required column: <strong>Symbol</strong> · Optional: Quantity, Buy Price, Sector</small>{fileName && <div className="mm-file-selected">✓ {fileName} ready for local preview</div>}</div>{fileName && <div className="mm-stat-row"><StatCard label="Holdings" value="—" subtitle="Parsed on submit" tone="accent" /><StatCard label="Growth" value="—" subtitle="Awaiting holdings" tone="purple" /><StatCard label="Value" value="—" subtitle="Awaiting holdings" tone="teal" /><StatCard label="Momentum" value="—" subtitle="Awaiting holdings" tone="pink" /></div>}</>;
}

function WatchlistView({ stocks, watchlist, onChange, onSelect }: { stocks: Stock[]; watchlist: string[]; onChange: (symbols: string[]) => void; onSelect: (stock: Stock) => void }) {
  const [symbol, setSymbol] = useState('');
  const [query, setQuery] = useState('');
  const watchlistRows = watchlist.map(item => stocks.find(stock => stock.symbol === item)).filter((stock): stock is Stock => Boolean(stock));
  const stockFilters = useStockFilters(watchlistRows, query);
  const rows = stockFilters.filteredRows;
  const add = () => { const value = symbol.trim().toUpperCase(); if (value && stocks.some(stock => stock.symbol === value) && !watchlist.includes(value)) onChange([...watchlist, value]); setSymbol(''); };
  return <><SectionHeader title="My Watchlist" icon="⭐" description="Live analysis · 52W range · Promoter holding · Intrinsic value · screener signals" action={<div className="mm-section-actions"><StockFilterMenu sourceRows={watchlistRows} query={query} onQueryChange={setQuery} filters={stockFilters.filters} onFiltersChange={stockFilters.setFilters} activeCount={stockFilters.activeCount} open={stockFilters.open} onToggle={() => stockFilters.setOpen(value => !value)} onReset={() => { setQuery(''); stockFilters.reset(); }} /><div className="mm-add-inline"><input value={symbol} onChange={event => setSymbol(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') add(); }} placeholder="Add symbol…" /><button type="button" className="mm-primary-button" onClick={add}>+ Add</button></div></div>} /><div className="mm-inline-feedback">{rows.length ? `${rows.length} symbols shown · ${watchlistRows.length} in your local watchlist.` : 'No stocks match your watchlist filters. Add symbols above or clear the filters.'}</div><div className="mm-watchlist-grid">{rows.map(stock => <div className="mm-watch-card" key={stock.symbol}><div className="mm-watch-header"><button type="button" onClick={() => onSelect(stock)}>{stock.symbol}</button><span className={toneFor(stock.change)}>{formatPercent(stock.change)}</span><button type="button" className="mm-remove" onClick={() => onChange(watchlist.filter(item => item !== stock.symbol))}>✕</button></div><div className="mm-watch-name">{stock.name}</div><div className="mm-watch-metrics"><div><span>PRICE</span><strong>₹{formatNumber(stock.price)}</strong></div><div><span>SCORE</span><strong>{stock.score}</strong></div><div><span>RSI</span><strong>{formatNumber(stock.rsi, 1)}</strong></div><div><span>52W POS</span><strong>{formatNumber(((stock.price - stock.low52) / (stock.high52 - stock.low52)) * 100, 0)}%</strong></div></div><div className="mm-tag-list">{stock.strategies.map(strategy => <span key={strategy}>{strategy}</span>)}</div></div>)}</div></>;
}

function MarketAnalysis({ market: _market }: { market: MarketSnapshot | null }) {
  return <><SectionHeader title="Market Analysis" icon="📊" description="Nifty / Sensex deep analysis · levels, breadth and educational directional context" action={<span className="mm-market-status open">● OPEN</span>} /><div className="mm-market-grid"><div className="mm-market-card"><div className="mm-card-heading"><h2>NIFTY 50</h2><span className="positive">▲ BULLISH</span></div><strong className="mm-market-price">22,851.25</strong><span className="positive">+1.29%</span><div className="mm-mini-chart"><span style={{ height: '38%' }} /><span style={{ height: '46%' }} /><span style={{ height: '43%' }} /><span style={{ height: '59%' }} /><span style={{ height: '51%' }} /><span style={{ height: '72%' }} /><span style={{ height: '68%' }} /><span style={{ height: '84%' }} /></div><div className="mm-level-list"><div><span>R2</span><strong>23,110</strong></div><div><span>Pivot</span><strong>22,760</strong></div><div><span>S1</span><strong>22,410</strong></div></div></div><div className="mm-market-card"><div className="mm-card-heading"><h2>SENSEX</h2><span className="negative">▼ BEARISH</span></div><strong className="mm-market-price">73,733.75</strong><span className="negative">-1.49%</span><div className="mm-mini-chart negative-bars"><span style={{ height: '68%' }} /><span style={{ height: '78%' }} /><span style={{ height: '64%' }} /><span style={{ height: '55%' }} /><span style={{ height: '59%' }} /><span style={{ height: '49%' }} /><span style={{ height: '42%' }} /><span style={{ height: '34%' }} /></div><div className="mm-level-list"><div><span>R2</span><strong>74,220</strong></div><div><span>Pivot</span><strong>73,860</strong></div><div><span>S1</span><strong>73,120</strong></div></div></div></div><div className="mm-card"><div className="mm-card-heading"><h2>Market Breadth</h2><span className="mm-muted">Local snapshot</span></div><div className="mm-breadth"><div><span>ADVANCES</span><strong className="positive">1,248</strong></div><div><span>DECLINES</span><strong className="negative">1,031</strong></div><div><span>UNCHANGED</span><strong>286</strong></div><div><span>VOLATILITY</span><strong>14.8</strong></div></div></div></>;
}

function MostTraded({ stocks, onSelect, onRefresh, refreshing }: { stocks: Stock[]; onSelect: (stock: Stock) => void; onRefresh: () => Promise<void>; refreshing: boolean }) {
  const [query, setQuery] = useState('');
  const screener = useMoneyMindScreener('most_traded', { query }, stocks);
  const stockFilters = useStockFilters(screener.rows, query);
  const rows = stockFilters.filteredRows;
  const refresh = async () => { screener.refresh(); await onRefresh(); };
  return <><SectionHeader title="Most Traded Stocks" icon="🔥" description="By turnover today · NSE equity · API-backed local snapshot" action={<div className="mm-section-actions"><StockFilterMenu sourceRows={screener.rows} query={query} onQueryChange={setQuery} filters={stockFilters.filters} onFiltersChange={stockFilters.setFilters} activeCount={stockFilters.activeCount} open={stockFilters.open} onToggle={() => stockFilters.setOpen(value => !value)} onReset={() => { setQuery(''); stockFilters.reset(); }} /><button type="button" className="mm-secondary-button" onClick={() => { void refresh(); }} disabled={refreshing || screener.status === 'loading'}>↻ {refreshing || screener.status === 'loading' ? 'Refreshing…' : 'Refresh'}</button></div>} /><ScreenerStatus status={screener.status} error={screener.error} lastUpdated={screener.lastUpdated} dataSource={screener.dataSource} onRetry={() => screener.refresh()} /><div className="mm-filter-summary"><span>{rows.length} stocks shown · {screener.rows.length} API rows</span>{stockFilters.activeCount > 0 && <button type="button" className="mm-secondary-button" onClick={() => { setQuery(''); stockFilters.reset(); }}>Clear filters</button>}</div><div className="mm-stat-row"><StatCard label="Top Volume" value={rows[0]?.symbol ?? '—'} subtitle={rows[0] ? `${formatNumber(rows[0].volume, 1)}x average` : 'No data'} tone="amber" /><StatCard label="Gainers" value={rows.filter(row => row.change > 0).length} subtitle="Loaded snapshot" tone="green" /><StatCard label="Losers" value={rows.filter(row => row.change < 0).length} subtitle="Loaded snapshot" tone="red" /><StatCard label="Total Turnover" value="—" subtitle="Source does not publish turnover" tone="blue" /></div><StockTable rows={rows} onSelect={onSelect} /></>;
}

function DynamicMarketAnalysis({ market }: { market: MarketSnapshot | null }) {
  const cards = market?.tickers ?? [];
  return <><SectionHeader title="Market Analysis" icon="📊" description="Market index snapshot loaded from the Sab Ka Saath Sab Ka Vikas API" action={<span className={`mm-market-status ${market?.marketStatus === 'OPEN' ? 'open' : 'closed'}`}>● {market?.marketStatus ?? 'CLOSED'}</span>} /><div className="mm-market-grid">{cards.slice(0, 2).map(ticker => <div className="mm-market-card" key={ticker.symbol}><div className="mm-card-heading"><h2>{ticker.symbol}</h2><span className={toneFor(ticker.changePercent)}>{ticker.changePercent >= 0 ? '▲ BULLISH' : '▼ BEARISH'}</span></div><strong className="mm-market-price">{formatNumber(ticker.value)}</strong> <span className={toneFor(ticker.changePercent)}>{formatPercent(ticker.changePercent)}</span><div className="mm-mini-chart"><span style={{ height: '38%' }} /><span style={{ height: '46%' }} /><span style={{ height: '43%' }} /><span style={{ height: '59%' }} /><span style={{ height: '51%' }} /><span style={{ height: '72%' }} /><span style={{ height: '68%' }} /><span style={{ height: '84%' }} /></div><div className="mm-level-list"><div><span>R2</span><strong>—</strong></div><div><span>Pivot</span><strong>{formatNumber(ticker.value, 0)}</strong></div><div><span>S1</span><strong>—</strong></div></div></div>)}</div><div className="mm-card"><div className="mm-card-heading"><h2>Market Breadth</h2><span className="mm-muted">{market?.dataSource ?? 'Waiting for API source'}</span></div><div className="mm-breadth"><div><span>ADVANCES</span><strong>—</strong></div><div><span>DECLINES</span><strong>—</strong></div><div><span>UNCHANGED</span><strong>—</strong></div><div><span>ADV/DEC</span><strong>—</strong></div></div></div></>;
}

function ProfileView({ username, onStateChange }: { username: string; onStateChange: () => void }) {
  const [message, setMessage] = useState('');
  return <><SectionHeader title="My Profile" icon="⚙️" description="Account preferences, free access and read-only market data" /><div className="mm-profile-card"><div className="mm-profile-heading"><div className="mm-profile-avatar">{username.slice(0, 1).toUpperCase()}</div><div><h2>{username}</h2><span className="mm-role-badge">user</span></div></div><div className="mm-card-heading"><h2>Account Info</h2></div><div className="mm-detail-grid"><div><span>USERNAME</span><strong>{username}</strong></div><div><span>ROLE</span><strong>user</strong></div><div><span>ACCESS</span><strong>Free for everyone</strong></div><div><span>STATUS</span><strong className="positive">Active</strong></div></div><div className="mm-card-heading"><h2>Change Password</h2></div><div className="mm-password-form"><input type="password" placeholder="Current password" /><input type="password" placeholder="New password (min 6)" /><button type="button" className="mm-primary-button" onClick={() => setMessage('Password update is available in the connected deployment.')}>Update Password</button></div>{message && <div className="mm-inline-feedback">{message}</div>}</div><MoneyMindUpstoxPanel /></>;
}

function UtilityView({ view, stocks, onSelect, onRefresh, refreshing }: { view: ViewId; stocks: Stock[]; onSelect: (stock: Stock) => void; onRefresh: () => Promise<void>; refreshing: boolean }) {
  const copy = copyFor(view);
  const [query, setQuery] = useState('');
  const screener = useMoneyMindScreener(view, { query }, stocks);
  const stockFilters = useStockFilters(screener.rows, query);
  const cards = view === 'famous_strategies' ? ['Trend Following', 'Value Investing', 'Growth at a Reasonable Price', 'Quality Compounders'] : view === 'budget_allocation' ? ['Conservative', 'Balanced', 'Growth', 'Aggressive'] : view === 'short_term_trading' ? ['Volume Breakout', 'Squeeze Breakout', 'Pullback', 'Momentum'] : ['Technical Confluence', 'Fundamental Strength', 'Valuation Context', 'Risk Review'];
  const refresh = async () => { screener.refresh(); await onRefresh(); };
  return <><SectionHeader title={copy.title} icon={copy.icon} description={copy.description} action={<div className="mm-section-actions"><StockFilterMenu sourceRows={screener.rows} query={query} onQueryChange={setQuery} filters={stockFilters.filters} onFiltersChange={stockFilters.setFilters} activeCount={stockFilters.activeCount} open={stockFilters.open} onToggle={() => stockFilters.setOpen(value => !value)} onReset={() => { setQuery(''); stockFilters.reset(); }} /><button type="button" className="mm-secondary-button" onClick={() => { void refresh(); }} disabled={refreshing || screener.status === 'loading'}>↻ {refreshing || screener.status === 'loading' ? 'Refreshing…' : 'Refresh'}</button></div>} /><ScreenerStatus status={screener.status} error={screener.error} lastUpdated={screener.lastUpdated} dataSource={screener.dataSource} onRetry={() => screener.refresh()} /><div className="mm-card-grid">{cards.map((card, index) => <div className="mm-card" key={card}><div className="mm-card-kicker">{String(index + 1).padStart(2, '0')} · RESEARCH MODULE</div><h2>{card}</h2><p>Module context is paired with the current API-backed research universe.</p><button type="button" className="mm-secondary-button" onClick={() => { document.getElementById('utility-results')?.scrollIntoView({ behavior: 'smooth' }); }}>Explore →</button></div>)}</div><div className="mm-inline-disclaimer">⚠️ This screen is a clean-room recreation of the observable interface. It intentionally does not proxy private account data or execute trades.</div><div id="utility-results"><div className="mm-section-heading-line"><div><h2>Current API results</h2><p>{stockFilters.filteredRows.length} shown · {screener.rows.length} instruments returned for this module</p></div></div><StockTable rows={stockFilters.filteredRows.slice(0, 12)} onSelect={onSelect} /></div></>;
}

function DisclaimerModal({ onClose }: { onClose: () => void }) {
  const [checked, setChecked] = useState([false, false, false]);
  const accepted = checked.every(Boolean);
  return <div className="mm-modal-backdrop" role="presentation"><div className="mm-modal mm-disclaimer-modal" role="dialog" aria-modal="true" aria-labelledby="mm-disclaimer-title"><button type="button" className="mm-modal-close" onClick={onClose}>✕</button><h2 id="mm-disclaimer-title">Important Disclaimer</h2><p className="mm-modal-subtitle">Please read carefully before proceeding</p><div className="mm-disclaimer-section"><h3>Not Investment Advice</h3><p>Sab Ka Saath Sab Ka Vikas is a technical analysis educational tool only. It is not registered with SEBI as a Research Analyst, Investment Adviser, or Portfolio Manager. Information and signals do not constitute advice or a solicitation to trade.</p></div><div className="mm-disclaimer-section"><h3>Risk Disclosure</h3><ul><li>Investments can go down as well as up, and you may lose some or all invested capital.</li><li>Past performance and technical patterns do not guarantee future results.</li><li>Volatility, liquidity and leverage can amplify risk.</li></ul></div>{['I understand this is an educational tool only and not a SEBI-registered advisory service.', 'I understand the risks of investing, including the possibility of losing my entire investment.', 'I will consult a SEBI-registered advisor before making investment decisions.'].map((label, index) => <label className="mm-check-row" key={label}><input type="checkbox" checked={checked[index]} onChange={event => setChecked(values => values.map((value, item) => item === index ? event.target.checked : value))} /><span>{label}</span></label>)}<button type="button" className="mm-primary-button full" disabled={!accepted} onClick={onClose}>I Understand &amp; Accept — Proceed →</button></div></div>;
}

function NotificationPanel({ onClose }: { onClose: () => void }) {
  return <div className="mm-notification-panel"><div className="mm-panel-heading"><h2>Notifications</h2><button type="button" onClick={onClose}>✕</button></div><div className="mm-notification-item unread"><span>📣</span><div><strong>Market snapshot refreshed</strong><p>Latest local preview data is ready.</p><small>2 minutes ago</small></div></div><div className="mm-notification-item"><span>💡</span><div><strong>Remember the disclaimer</strong><p>Signals are for research and education only.</p><small>1 hour ago</small></div></div><button type="button" className="mm-secondary-button full" onClick={onClose}>Mark all read</button></div>;
}

function ChatPanel({ onClose }: { onClose: () => void }) {
  const [messages, setMessages] = useState(['Welcome to the local preview chat room.']);
  const [input, setInput] = useState('');
  const send = () => { if (input.trim()) { setMessages(values => [...values, input.trim()]); setInput(''); } };
  return <div className="mm-chat-panel"><div className="mm-panel-heading"><h2>💬 Chat Room</h2><button type="button" onClick={onClose}>✕</button></div><div className="mm-chat-online">● 0 online</div><div className="mm-chat-messages">{messages.map((message, index) => <div key={`${message}-${index}`} className="mm-chat-message"><span className="mm-avatar">{index === 0 ? 'TM' : 'U'}</span><p>{message}</p></div>)}</div><div className="mm-chat-footer"><input value={input} onChange={event => setInput(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') send(); }} placeholder="Type a message…" /><button type="button" onClick={send}>➤</button></div></div>;
}

function StockModal({ stock, onClose }: { stock: Stock; onClose: () => void }) {
  return <div className="mm-modal-backdrop"><div className="mm-modal mm-stock-modal" role="dialog" aria-modal="true"><button type="button" className="mm-modal-close" onClick={onClose}>✕</button><div className="mm-stock-modal-title">{stock.symbol}</div><p className="mm-modal-subtitle">{stock.name} · {stock.industry}</p><div className="mm-detail-grid"><div><span>PRICE</span><strong>₹{formatNumber(stock.price)}</strong></div><div><span>SIGNAL</span><strong>{stock.signal}</strong></div><div><span>SCORE</span><strong>{stock.score}/100</strong></div><div><span>1D CHANGE</span><strong className={toneFor(stock.change)}>{formatPercent(stock.change)}</strong></div><div><span>RSI</span><strong>{formatNumber(stock.rsi, 1)}</strong></div><div><span>ADX</span><strong>{formatNumber(stock.adx, 1)}</strong></div><div><span>ROE</span><strong>{formatNumber(stock.roe, 1)}%</strong></div><div><span>REVENUE GROWTH</span><strong>{formatPercent(stock.revenueGrowth)}</strong></div></div><div className="mm-modal-levels"><div><span>STOP LOSS</span><strong>₹{formatNumber(stock.stopLoss)}</strong></div><div><span>TARGET</span><strong>₹{formatNumber(stock.target)}</strong></div></div><div className="mm-inline-disclaimer">This is an educational local preview. Verify prices, fundamentals and suitability independently.</div></div></div>;
}

function DynamicStockModal({ stock, onClose }: { stock: Stock; onClose: () => void }) {
  const [current, setCurrent] = useState(stock);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    setCurrent(stock);
    setLoading(true);
    void requestMoneyMind<{ stock: Stock }>(`/api/moneymind/research/stocks/${encodeURIComponent(stock.symbol)}?fresh=1`, controller.signal)
      .then(payload => setCurrent(payload.stock))
      .catch(() => undefined)
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [stock]);
  return <div className="mm-modal-backdrop"><div className="mm-modal mm-stock-modal" role="dialog" aria-modal="true"><button type="button" className="mm-modal-close" onClick={onClose}>✕</button><div className="mm-stock-modal-title">{current.symbol}</div><p className="mm-modal-subtitle">{current.name} · {current.industry}</p>{loading && <div className="mm-modal-loading">Refreshing stock details from API…</div>}<div className="mm-detail-grid"><div><span>PRICE</span><strong>₹{formatNumber(current.price)}</strong></div><div><span>SIGNAL</span><strong>{current.signal}</strong></div><div><span>SCORE</span><strong>{current.score}/100</strong></div><div><span>1D CHANGE</span><strong className={toneFor(current.change)}>{formatPercent(current.change)}</strong></div><div><span>RSI</span><strong>{formatNumber(current.rsi, 1)}</strong></div><div><span>ADX</span><strong>{formatNumber(current.adx, 1)}</strong></div><div><span>ROE</span><strong>{formatNumber(current.roe, 1)}%</strong></div><div><span>REVENUE GROWTH</span><strong>{formatPercent(current.revenueGrowth)}</strong></div></div><div className="mm-modal-levels"><div><span>STOP LOSS</span><strong>₹{formatNumber(current.stopLoss)}</strong></div><div><span>TARGET</span><strong>₹{formatNumber(current.target)}</strong></div></div><FundamentalsCard fundamentals={current.fundamentals} /><div className="mm-inline-disclaimer">API-backed local research snapshot. Verify prices, fundamentals and suitability independently.</div></div></div>;
}

function DataFeedBanner({ status, error, market, onRetry, onConnect }: { status: FeedStatus; error: string; market: MarketSnapshot | null; onRetry: () => void; onConnect: () => void }) {
  if (status === 'ready' && market) return <div className={`mm-data-feed-banner ${market.isLive ? 'ready live' : market.liveError ? 'error' : 'ready'}`}><span>● {market.isLive ? 'UPSTOX LIVE QUOTES' : market.liveError ? 'UPSTOX CONNECTION ERROR' : 'LOCAL API SOURCE'}</span><span>{market.liveError ?? market.dataSource}</span><span>Updated {new Date(market.lastUpdated).toLocaleTimeString('en-IN')}</span>{!market.isLive && <button type="button" onClick={onConnect}>Connect Upstox</button>}</div>;
  if (status === 'loading') return <div className="mm-data-feed-banner loading"><span>◌ Loading dashboard data…</span><span>Connecting to Sab Ka Saath Sab Ka Vikas API</span></div>;
  return <div className="mm-data-feed-banner error"><span>⚠ Data feed unavailable</span><span>{error || 'Start the backend and retry.'}</span><button type="button" onClick={onRetry}>Retry</button></div>;
}

function ViewRenderer({ view, stocks, market, onSelect, watchlist, onWatchlistChange, username, onRefresh, refreshing, onStateChange }: { view: ViewId; stocks: Stock[]; market: MarketSnapshot | null; onSelect: (stock: Stock) => void; watchlist: string[]; onWatchlistChange: (symbols: string[]) => void; username: string; onRefresh: () => Promise<void>; refreshing: boolean; onStateChange: () => void }) {
  if (view === 'sector_screener') return <SectorScreener stocks={stocks} onSelect={onSelect} onRefresh={onRefresh} refreshing={refreshing} />;
  if (view === 'universe') return <UniverseView />;
  if (view === 'all_instruments') return <AllInstrumentsView />;
  if (view === 'analyzer') return <StockAnalyzer stocks={stocks} onSelect={onSelect} />;
  if (view === 'options') return <OptionChainPanel />;
  if (view === 'portfolio') return <PortfolioView />;
  if (view === 'my_watchlist') return <WatchlistView stocks={stocks} watchlist={watchlist} onChange={onWatchlistChange} onSelect={onSelect} />;
  if (view === 'market_analysis') return <DynamicMarketAnalysis market={market} />;
  if (view === 'most_traded') return <MostTraded stocks={stocks} onSelect={onSelect} onRefresh={onRefresh} refreshing={refreshing} />;
  if (view === 'profile') return <ProfileView username={username} onStateChange={onStateChange} />;
  if (UTILITY_VIEWS.includes(view)) return <UtilityView view={view} stocks={stocks} onSelect={onSelect} onRefresh={onRefresh} refreshing={refreshing} />;
  return <GenericScreener view={view} stocks={stocks} onSelect={onSelect} onRefresh={onRefresh} refreshing={refreshing} />;
}

const resizedColumnWidths = new Map<string, number>();

function tableResizeGroup(table: HTMLTableElement) {
  if (table.classList.contains('mm-instrument-table')) return 'instruments';
  if (table.classList.contains('mm-universe-table')) return 'universe';
  return 'stocks';
}

function useResizableTables() {
  useEffect(() => {
    const applyWidth = (table: HTMLTableElement, colgroup: HTMLTableColElement, headers: HTMLTableCellElement[], index: number, width: number) => {
      const safeWidth = Math.max(56, Math.round(width));
      resizedColumnWidths.set(`${tableResizeGroup(table)}:${index}`, safeWidth);
      const column = colgroup.children[index] as HTMLTableColElement | undefined;
      if (column) column.style.width = `${safeWidth}px`;
      const header = headers[index];
      if (header) header.style.width = `${safeWidth}px`;
      table.querySelectorAll('tr').forEach(row => {
        const cell = row.children[index] as HTMLElement | undefined;
        if (cell) {
          cell.style.width = `${safeWidth}px`;
          cell.style.minWidth = `${safeWidth}px`;
        }
      });
    };

    const setup = () => {
      document.querySelectorAll<HTMLTableElement>('table.mm-stock-table').forEach(table => {
        const headers = Array.from(table.querySelectorAll<HTMLTableCellElement>('thead th'));
        if (!headers.length) return;
        let colgroup = table.querySelector<HTMLTableColElement>('colgroup.mm-resizable-colgroup');
        if (!colgroup) {
          colgroup = document.createElement('colgroup');
          colgroup.className = 'mm-resizable-colgroup';
          table.insertBefore(colgroup, table.firstElementChild);
        }
        while (colgroup.children.length < headers.length) colgroup.appendChild(document.createElement('col'));
        while (colgroup.children.length > headers.length) colgroup.lastElementChild?.remove();
        const group = tableResizeGroup(table);

        headers.forEach((header, index) => {
          const key = `${group}:${index}`;
          const currentWidth = resizedColumnWidths.get(key) ?? Math.max(56, header.getBoundingClientRect().width || 100);
          applyWidth(table, colgroup, headers, index, currentWidth);
          let handle = Array.from(header.children).find(child => child.classList.contains('mm-column-resizer')) as HTMLSpanElement | undefined;
          if (!handle) {
            handle = document.createElement('span');
            handle.className = 'mm-column-resizer';
            handle.setAttribute('role', 'separator');
            handle.setAttribute('aria-orientation', 'vertical');
            handle.setAttribute('aria-label', `Resize ${header.textContent?.trim() || 'column'} column`);
            handle.title = 'Drag to resize this column';
            header.appendChild(handle);
          }
          if (handle.dataset.mmResizeBound === 'true') return;
          handle.dataset.mmResizeBound = 'true';
          handle.addEventListener('pointerdown', event => {
            event.preventDefault();
            event.stopPropagation();
            const startX = event.clientX;
            const startWidth = resizedColumnWidths.get(key) ?? Math.max(56, header.getBoundingClientRect().width || 100);
            const previousCursor = document.body.style.cursor;
            const previousSelect = document.body.style.userSelect;
            document.body.style.cursor = 'col-resize';
            document.body.style.userSelect = 'none';
            handle?.classList.add('active');
            const move = (moveEvent: PointerEvent) => applyWidth(table, colgroup!, headers, index, startWidth + moveEvent.clientX - startX);
            const finish = () => {
              window.removeEventListener('pointermove', move);
              window.removeEventListener('pointerup', finish);
              window.removeEventListener('pointercancel', finish);
              document.body.style.cursor = previousCursor;
              document.body.style.userSelect = previousSelect;
              handle?.classList.remove('active');
            };
            window.addEventListener('pointermove', move);
            window.addEventListener('pointerup', finish);
            window.addEventListener('pointercancel', finish);
          });
        });
      });
    };

    setup();
    const observer = new MutationObserver(setup);
    observer.observe(document.body, { childList: true, subtree: true });
    return () => observer.disconnect();
  }, []);
}

function Dashboard({ username, onLogout }: { username: string; onLogout: () => void }) {
  const [view, setView] = useState<ViewId>('sector_screener');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [now, setNow] = useState(() => new Date());
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [disclaimerOpen, setDisclaimerOpen] = useState(false);
  const [selectedStock, setSelectedStock] = useState<Stock | null>(null);
  const [watchlist, setWatchlist] = useState<string[]>(() => {
    try {
      const stored = JSON.parse(window.localStorage.getItem('moneymind.clone.watchlist') ?? 'null');
      return Array.isArray(stored) ? stored.filter((value): value is string => typeof value === 'string') : ['SMCGLOBAL', 'ASHOKAMET'];
    } catch { return ['SMCGLOBAL', 'ASHOKAMET']; }
  });
  const [stocks, setStocks] = useState<Stock[]>(FALLBACK_STOCKS);
  const [market, setMarket] = useState<MarketSnapshot | null>(null);
  const [feedStatus, setFeedStatus] = useState<FeedStatus>('loading');
  const [feedError, setFeedError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  useResizableTables();

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 30_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    try { window.localStorage.setItem('moneymind.clone.watchlist', JSON.stringify(watchlist)); } catch { /* local session remains usable */ }
  }, [watchlist]);

  const loadFeed = useCallback(async () => {
    setFeedStatus(current => current === 'ready' ? current : 'loading');
    setFeedError('');
    try {
      const [snapshot, research] = await Promise.all([
        requestMoneyMind<DashboardSnapshot>('/api/moneymind/dashboard'),
        requestMoneyMind<ScreenerPayload>('/api/moneymind/research/screener?view=universe'),
      ]);
      setStocks(research.rows.length ? research.rows : snapshot.stocks);
      setMarket(snapshot.market);
      setFeedStatus('ready');
    } catch (cause) {
      setStocks(FALLBACK_STOCKS);
      setFeedStatus('error');
      setFeedError(cause instanceof Error ? cause.message : 'Could not load the Sab Ka Saath Sab Ka Vikas data feed.');
    }
  }, []);

  useEffect(() => {
    void loadFeed();
    const timer = window.setInterval(() => { void loadFeed(); }, 5 * 60_000);
    return () => window.clearInterval(timer);
  }, [loadFeed]);

  const refreshFeed = useCallback(async () => {
    setRefreshing(true);
    try { await loadFeed(); } finally { setRefreshing(false); }
  }, [loadFeed]);

  const navigate = (next: ViewId) => { setView(next); setMobileOpen(false); };
  const openUpstox = () => navigate('profile');

  return <div className="mm-app"><Header username={username} now={now} mobileOpen={mobileOpen} market={market} feedStatus={feedStatus} onToggleMenu={() => setMobileOpen(value => !value)} onRefresh={refreshFeed} onNotifications={() => setNotificationsOpen(value => !value)} onLogout={onLogout} /><div className="mm-layout"><Sidebar view={view} open={mobileOpen} onNavigate={navigate} market={market} onConnect={openUpstox} /><main className="mm-main" id="main-content"><DataFeedBanner status={feedStatus} error={feedError} market={market} onRetry={() => { void refreshFeed(); }} onConnect={openUpstox} />{feedStatus === 'loading' && stocks.length === 0 ? <div className="mm-empty-state large">Loading the Sab Ka Saath Sab Ka Vikas data feed…</div> : <ViewRenderer view={view} stocks={stocks} market={market} onSelect={setSelectedStock} watchlist={watchlist} onWatchlistChange={setWatchlist} username={username} onRefresh={refreshFeed} refreshing={refreshing} onStateChange={() => { void refreshFeed(); }} />}</main></div><DisclaimerBar onOpen={() => setDisclaimerOpen(true)} /><button type="button" className="mm-chat-fab" onClick={() => setChatOpen(value => !value)} aria-label="Open chat">💬</button>{notificationsOpen && <NotificationPanel onClose={() => setNotificationsOpen(false)} />}{chatOpen && <ChatPanel onClose={() => setChatOpen(false)} />}{selectedStock && <DynamicStockModal stock={selectedStock} onClose={() => setSelectedStock(null)} />}{disclaimerOpen && <DisclaimerModal onClose={() => setDisclaimerOpen(false)} />}</div>;
}

export default function MoneyMindCloneApp() {
  const [username, setUsername] = useState(() => {
    try { return window.localStorage.getItem('moneymind.clone.username') ?? ''; } catch { return ''; }
  });
  const authenticated = Boolean(username);
  const login = (name: string) => {
    const normalized = name.trim();
    setUsername(normalized);
    try { window.localStorage.setItem('moneymind.clone.username', normalized); } catch { /* session still works in memory */ }
  };
  const logout = () => {
    setUsername('');
    try { window.localStorage.removeItem('moneymind.clone.username'); } catch { /* ignore storage failures */ }
  };
  return authenticated ? <Dashboard username={username} onLogout={logout} /> : <LoginScreen onLogin={login} />;
}
