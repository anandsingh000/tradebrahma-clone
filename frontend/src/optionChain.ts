/** Local, user-provided option snapshots only. No network or market-data fallback. */
export interface OptionChainRow {
  expiry: string | null;
  strike: number;
  ceLtp: number | null;
  ceOi: number;
  ceOiChange: number | null;
  ceVolume: number | null;
  ceIv: number | null;
  peLtp: number | null;
  peOi: number;
  peOiChange: number | null;
  peVolume: number | null;
  peIv: number | null;
  peCeOiDiff: number;
  peCeOiChange: number | null;
}

export interface OptionChainSnapshot {
  format: 'csv' | 'json';
  symbol: string | null;
  spot: number | null;
  asOf: string | null;
  rows: OptionChainRow[];
  snapshotId?: string;
  sourceName?: string;
  contentHash?: string;
  importedAt?: string;
  provenance?: Record<string, unknown>;
}

// Short aliases keep the public parser types convenient for consumers that call
// the model an "option row" or "option snapshot" rather than an option chain.
export type OptionRow = OptionChainRow;
export type OptionSnapshot = OptionChainSnapshot;

export interface OptionChainSummary {
  strikes: number;
  ceOi: number;
  peOi: number;
  peCeOiDiff: number;
  ceOiChange: number | null;
  peOiChange: number | null;
  peCeOiChange: number | null;
  oiPcr: number | null;
}

export const MAX_OPTION_CHAIN_FILE_BYTES = 5 * 1024 * 1024;
export const MAX_OPTION_CHAIN_ROWS = 10_000;

// Only explicit side-qualified aliases are accepted. "OI", "change", "price",
// percent OI changes, and option-contract trading symbols are intentionally not aliases.
const aliases = {
  expiry: ['expiry', 'expiry_date', 'expiration', 'expiration_date'],
  strike: ['strike', 'strike_price', 'exercise_price'],
  ceLtp: ['ce_ltp', 'call_ltp', 'calls_ltp', 'ltp_ce', 'ce_last_price', 'ce_last_traded_price', 'call_last_price'],
  ceOi: ['ce_oi', 'call_oi', 'calls_oi', 'oi_ce', 'ce_open_interest', 'call_open_interest', 'calls_open_interest'],
  ceOiChange: ['ce_oi_change', 'ce_change_in_oi', 'ce_change_in_open_interest', 'ce_chng_in_oi', 'ce_oi_chg', 'ce_oi_chng', 'call_oi_change', 'call_change_in_oi', 'call_change_in_open_interest', 'calls_oi_change'],
  ceVolume: ['ce_volume', 'call_volume', 'calls_volume', 'ce_vol', 'ce_total_traded_volume', 'call_total_traded_volume'],
  ceIv: ['ce_iv', 'call_iv', 'calls_iv', 'ce_implied_volatility', 'call_implied_volatility'],
  peLtp: ['pe_ltp', 'put_ltp', 'puts_ltp', 'ltp_pe', 'pe_last_price', 'pe_last_traded_price', 'put_last_price'],
  peOi: ['pe_oi', 'put_oi', 'puts_oi', 'oi_pe', 'pe_open_interest', 'put_open_interest', 'puts_open_interest'],
  peOiChange: ['pe_oi_change', 'pe_change_in_oi', 'pe_change_in_open_interest', 'pe_chng_in_oi', 'pe_oi_chg', 'pe_oi_chng', 'put_oi_change', 'put_change_in_oi', 'put_change_in_open_interest', 'puts_oi_change'],
  peVolume: ['pe_volume', 'put_volume', 'puts_volume', 'pe_vol', 'pe_total_traded_volume', 'put_total_traded_volume'],
  peIv: ['pe_iv', 'put_iv', 'puts_iv', 'pe_implied_volatility', 'put_implied_volatility'],
  symbol: ['symbol', 'underlying', 'underlying_symbol'],
  spot: ['spot', 'spot_price', 'underlying_value', 'underlying_price'],
  asOf: ['as_of', 'timestamp', 'snapshot_time'],
} as const;

type Field = keyof typeof aliases;
type Fields = Map<Field, unknown>;

const normalizeHeader = (header: string) => header.trim().toLowerCase().replace(/[\s_-]/g, '');
const aliasLookup = new Map<string, Field>();
for (const field of Object.keys(aliases) as Field[]) {
  aliasLookup.set(normalizeHeader(field), field);
  for (const alias of aliases[field]) aliasLookup.set(normalizeHeader(alias), field);
}

const fieldLabels: Record<Field, string> = {
  expiry: 'expiry', strike: 'strike',
  ceLtp: 'CE LTP (ce_ltp)', ceOi: 'CE OI (ce_oi)', ceOiChange: 'CE OI change (ce_oi_change)',
  ceVolume: 'CE volume (ce_volume)', ceIv: 'CE IV (ce_iv)',
  peLtp: 'PE LTP (pe_ltp)', peOi: 'PE OI (pe_oi)', peOiChange: 'PE OI change (pe_oi_change)',
  peVolume: 'PE volume (pe_volume)', peIv: 'PE IV (pe_iv)',
  symbol: 'symbol', spot: 'spot', asOf: 'source time (as_of)',
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function toFields(record: Record<string, unknown>, context: string): Fields {
  const fields: Fields = new Map();
  for (const [key, value] of Object.entries(record)) {
    const field = aliasLookup.get(normalizeHeader(key));
    if (!field) continue;
    if (fields.has(field)) throw new Error(`${context}: more than one field maps to ${fieldLabels[field]}. Keep one explicit field.`);
    fields.set(field, value);
  }
  return fields;
}

function isMissing(value: unknown): boolean {
  return value === undefined || value === null ||
    (typeof value === 'string' && /^(?:\s*|\s*(?:-|—|–|n\/?a|null)\s*)$/i.test(value));
}

function readLabel(fields: Fields, field: 'expiry' | 'symbol' | 'asOf', context: string): string | null {
  const value = fields.get(field);
  if (isMissing(value)) return null;
  if (typeof value !== 'string' || value.trim().length > 100 || /[\x00-\x1f\x7f]/.test(value)) {
    throw new Error(`${context}: ${fieldLabels[field]} must be a text label of at most 100 characters.`);
  }
  // Preserve expiry labels, rather than guessing date formats or monthly schedules.
  return field === 'symbol' ? value.trim().toUpperCase() : value.trim();
}

function readNumber(fields: Fields, field: Field, context: string, required = false): number | null {
  const value = fields.get(field);
  const name = fieldLabels[field];
  if (isMissing(value)) {
    if (required) throw new Error(`${context}: missing ${name}. Supply a numeric value; zero OI is allowed.`);
    return null;
  }
  let numeric: number;
  if (typeof value === 'number') {
    numeric = value;
  } else if (typeof value === 'string') {
    const text = value.trim();
    // Accept ordinary decimals and properly grouped Western/Indian thousands only.
    // Never turn malformed "1,2" into 12, parse a suffix, or infer a percentage.
    const plain = /^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$/;
    const western = /^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$/;
    const indian = /^[+-]?\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?$/;
    if (!plain.test(text) && !western.test(text) && !indian.test(text)) {
      throw new Error(`${context}: invalid ${name}. Use a number without units or percent signs.`);
    }
    numeric = Number(text.replace(/,/g, ''));
  } else {
    throw new Error(`${context}: invalid ${name}. Expected a number, not an object or boolean.`);
  }
  if (!Number.isFinite(numeric) || Math.abs(numeric) > Number.MAX_SAFE_INTEGER) {
    throw new Error(`${context}: ${name} is outside the supported numeric range.`);
  }
  const count = ['ceOi', 'peOi', 'ceOiChange', 'peOiChange', 'ceVolume', 'peVolume'].includes(field);
  const signed = field === 'ceOiChange' || field === 'peOiChange';
  if (count && !Number.isSafeInteger(numeric)) {
    throw new Error(`${context}: ${name} must be an integer count.`);
  }
  if ((field === 'strike' || field === 'spot') ? numeric <= 0 : (!signed && numeric < 0)) {
    throw new Error(`${context}: ${name} must be ${field === 'strike' || field === 'spot' ? 'greater than zero' : 'non-negative'}.`);
  }
  return Object.is(numeric, -0) ? 0 : numeric;
}

/** Small RFC-4180-style reader: quoted commas, escaped quotes, CRLF and newlines. */
function readCsv(text: string): string[][] {
  const records: string[][] = [];
  let row: string[] = [];
  let cell = '';
  let quoted = false;
  let afterQuote = false;
  const finishRow = () => {
    row.push(cell);
    // Ignore blank lines, not rows such as ",," with missing required values.
    if (row.length !== 1 || row[0].trim() !== '') records.push(row);
    if (records.length > MAX_OPTION_CHAIN_ROWS + 1) throw new Error(`Too many rows. Import at most ${MAX_OPTION_CHAIN_ROWS.toLocaleString('en-IN')} option rows.`);
    row = [];
    cell = '';
    afterQuote = false;
  };
  for (let index = 0; index < text.length; index++) {
    const char = text[index];
    if (quoted) {
      if (char === '"') {
        if (text[index + 1] === '"') { cell += '"'; index++; }
        else { quoted = false; afterQuote = true; }
      } else cell += char;
      continue;
    }
    if (char === ',') { row.push(cell); cell = ''; afterQuote = false; }
    else if (char === '\n' || char === '\r') {
      finishRow();
      if (char === '\r' && text[index + 1] === '\n') index++;
    } else if (afterQuote) {
      if (char !== ' ' && char !== '\t') throw new Error(`CSV row ${records.length + 1}: unexpected text after a closing quote.`);
    } else if (char === '"') {
      if (cell !== '') throw new Error(`CSV row ${records.length + 1}: a quote must start a field. Quote the entire value.`);
      quoted = true;
    } else cell += char;
  }
  if (quoted) throw new Error('CSV contains an unclosed quoted field. Check the final quote.');
  finishRow();
  return records;
}

function safeDifference(pe: number, ce: number, context: string): number {
  const difference = pe - ce;
  if (!Number.isSafeInteger(difference)) throw new Error(`${context}: PE − CE exceeds the supported integer range.`);
  return difference;
}

function sumCounts(values: Array<number | null>, name: string): number | null {
  if (values.some(value => value === null)) return null;
  // Integer addition via BigInt avoids inaccurate intermediate totals on large files.
  const sum = values.reduce<bigint>((total, value) => total + BigInt(value!), 0n);
  const result = Number(sum);
  if (!Number.isSafeInteger(result)) throw new Error(`${name} total exceeds the supported integer range. Import a smaller snapshot.`);
  return result;
}

/** Summarize one expiry. A partial OI-change total is unavailable, never zero-filled. */
export function summarizeOptionRows(rows: readonly OptionChainRow[]): OptionChainSummary {
  const ceOi = sumCounts(rows.map(row => row.ceOi), 'CE OI')!;
  const peOi = sumCounts(rows.map(row => row.peOi), 'PE OI')!;
  const ceOiChange = sumCounts(rows.map(row => row.ceOiChange), 'CE OI change');
  const peOiChange = sumCounts(rows.map(row => row.peOiChange), 'PE OI change');
  return {
    strikes: rows.length, ceOi, peOi,
    peCeOiDiff: safeDifference(peOi, ceOi, 'OI total'),
    ceOiChange, peOiChange,
    peCeOiChange: peOiChange === null || ceOiChange === null ? null : safeDifference(peOiChange, ceOiChange, 'OI change total'),
    oiPcr: ceOi === 0 ? null : peOi / ceOi,
  };
}

/** Nearest imported strike, not a verified exchange ATM contract. Ties use the lower strike. */
export function findAtmStrike(rows: readonly OptionChainRow[], spot: number | null): number | null {
  if (spot === null || !Number.isFinite(spot) || spot <= 0) return null;
  let nearest: number | null = null;
  for (const { strike } of rows) {
    if (nearest === null || Math.abs(strike - spot) < Math.abs(nearest - spot) ||
      (Math.abs(strike - spot) === Math.abs(nearest - spot) && strike < nearest)) nearest = strike;
  }
  return nearest;
}

/**
 * Accepts CSV, a JSON row array, or { rows: [...] } / { data: [...] }.
 * JSON envelopes may supply symbol, expiry, spot and as_of metadata.
 * Optional values stay null. Invalid rows reject the entire import atomically.
 * Expiry labels are preserved; monthly-versus-weekly status is never inferred.
 */
export function parseOptionChain(text: string): OptionChainSnapshot {
  if (text.length > MAX_OPTION_CHAIN_FILE_BYTES) throw new Error('File is too large. Choose a CSV or JSON file up to 5 MB.');
  const content = text.replace(/^\uFEFF/, '').trim();
  if (!content) throw new Error('The file is empty. Choose a CSV or JSON option snapshot.');
  if (content.includes('\0')) throw new Error('The file is not readable text. Save it as UTF-8 CSV or JSON.');
  const format = content.startsWith('[') || content.startsWith('{') ? 'json' : 'csv';
  let records: unknown[];
  let metadata: Fields = new Map();
  if (format === 'json') {
    let parsed: unknown;
    try { parsed = JSON.parse(content); }
    catch { throw new Error('Invalid JSON. Check commas, double quotes and closing brackets.'); }
    if (Array.isArray(parsed)) records = parsed;
    else if (isRecord(parsed)) {
      if ('rows' in parsed && 'data' in parsed) throw new Error('JSON contains both rows and data. Keep one row array.');
      const candidate = parsed.rows ?? parsed.data;
      if (Array.isArray(candidate)) {
        records = candidate;
        metadata = toFields(parsed, 'JSON metadata');
      } else {
        // A single JSON row is useful for small exports and is unambiguous when
        // at least one required field is present. A metadata-only object still
        // receives the more actionable array/row-shape error below.
        const candidateFields = toFields(parsed, 'JSON row');
        if (!candidateFields.has('strike') && !candidateFields.has('ceOi') && !candidateFields.has('peOi')) {
          throw new Error('JSON must be an array of rows, an object with a rows (or data) array, or one row with strike, ce_oi and pe_oi fields.');
        }
        records = [parsed];
      }
    } else throw new Error('JSON must contain an array of option rows.');
  } else {
    const [headers, ...csvRows] = readCsv(content);
    if (!headers) throw new Error('CSV is empty. Include a header and at least one option row.');
    const seenHeaders = new Set<string>();
    for (const header of headers) {
      const normalized = normalizeHeader(header);
      if (!normalized) throw new Error('CSV contains a blank header. Name every column.');
      if (seenHeaders.has(normalized)) throw new Error(`CSV repeats the header “${header.slice(0, 60)}”. Use unique, side-qualified headers.`);
      seenHeaders.add(normalized);
    }
    const headerFields = toFields(Object.fromEntries(headers.map(header => [header, null])), 'CSV header');
    for (const field of ['strike', 'ceOi', 'peOi'] as const) {
      if (!headerFields.has(field)) throw new Error(`CSV is missing the ${fieldLabels[field]} column. Use explicit strike, ce_oi and pe_oi headers.`);
    }
    records = csvRows.map((cells, index) => {
      if (cells.length !== headers.length) throw new Error(`CSV row ${index + 2}: expected ${headers.length} columns, found ${cells.length}. Quote values that contain commas.`);
      return Object.fromEntries(headers.map((header, column) => [header, cells[column]]));
    });
  }
  if (!records.length) throw new Error('No option rows found. Include at least one strike with CE OI and PE OI.');
  if (records.length > MAX_OPTION_CHAIN_ROWS) throw new Error(`Too many rows. Import at most ${MAX_OPTION_CHAIN_ROWS.toLocaleString('en-IN')} option rows.`);

  let symbol = readLabel(metadata, 'symbol', 'JSON metadata');
  let spot = readNumber(metadata, 'spot', 'JSON metadata');
  let asOf = readLabel(metadata, 'asOf', 'JSON metadata');
  const defaultExpiry = readLabel(metadata, 'expiry', 'JSON metadata');
  const seenStrikes = new Map<string | null, Set<number>>();
  const groups = new Map<string | null, OptionChainRow[]>();
  const rows = records.map((record, index): OptionChainRow => {
    const context = format === 'csv' ? `CSV row ${index + 2}` : `JSON row ${index + 1}`;
    if (!isRecord(record)) throw new Error(`${context}: expected an object with strike, ce_oi and pe_oi fields.`);
    const fields = toFields(record, context);
    const rowSymbol = readLabel(fields, 'symbol', context);
    const rowSpot = readNumber(fields, 'spot', context);
    const rowAsOf = readLabel(fields, 'asOf', context);
    if (rowSymbol !== null && symbol !== null && rowSymbol !== symbol) throw new Error(`${context}: mixed symbols. Import one underlying symbol per file.`);
    if (rowSpot !== null && spot !== null && rowSpot !== spot) throw new Error(`${context}: conflicting spot prices. Import one snapshot with a single spot value.`);
    if (rowAsOf !== null && asOf !== null && rowAsOf !== asOf) throw new Error(`${context}: conflicting source times. Import one snapshot at a time.`);
    symbol ??= rowSymbol;
    spot ??= rowSpot;
    asOf ??= rowAsOf;
    const expiry = readLabel(fields, 'expiry', context) ?? defaultExpiry;
    const strike = readNumber(fields, 'strike', context, true)!;
    const ceOi = readNumber(fields, 'ceOi', context, true)!;
    const peOi = readNumber(fields, 'peOi', context, true)!;
    const ceOiChange = readNumber(fields, 'ceOiChange', context);
    const peOiChange = readNumber(fields, 'peOiChange', context);
    const strikes = seenStrikes.get(expiry) ?? new Set<number>();
    if (strikes.has(strike)) throw new Error(`${context}: duplicate strike ${strike} for expiry ${expiry ?? '(not supplied)'}. Keep one CE/PE row per strike and expiry.`);
    strikes.add(strike);
    seenStrikes.set(expiry, strikes);
    const row: OptionChainRow = {
      expiry, strike, ceOi, peOi, ceOiChange, peOiChange,
      ceLtp: readNumber(fields, 'ceLtp', context),
      ceVolume: readNumber(fields, 'ceVolume', context),
      ceIv: readNumber(fields, 'ceIv', context),
      peLtp: readNumber(fields, 'peLtp', context),
      peVolume: readNumber(fields, 'peVolume', context),
      peIv: readNumber(fields, 'peIv', context),
      peCeOiDiff: safeDifference(peOi, ceOi, context),
      peCeOiChange: peOiChange === null || ceOiChange === null ? null : safeDifference(peOiChange, ceOiChange, context),
    };
    const group = groups.get(expiry) ?? [];
    group.push(row);
    groups.set(expiry, group);
    return row;
  });
  // Validate every expiry before returning so selecting an expiry cannot fail later.
  for (const group of groups.values()) summarizeOptionRows(group);
  rows.sort((a, b) => {
    if (a.expiry === b.expiry) return a.strike - b.strike;
    if (a.expiry === null) return 1;
    if (b.expiry === null) return -1;
    return a.expiry.localeCompare(b.expiry, 'en', { numeric: true });
  });
  return { format, symbol, spot, asOf, rows };
}
