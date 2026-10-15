package in.omnirush.mojochain;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.json.JSONTokener;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Parses a user-provided option snapshot without making network requests.
 * Required fields are strike, ce_oi and pe_oi. PE-CE is always PE OI minus CE OI.
 */
public final class OptionChainParser {
    public static final int MAX_ROWS = 10_000;
    private static final long MAX_FILE_CHARS = 5L * 1024L * 1024L;

    private static final Map<String, String> ALIASES = new HashMap<>();

    static {
        aliases("expiry", "expiry_date", "expiration", "expiration_date");
        aliases("strike", "strike_price", "exercise_price");
        aliases("ceLtp", "ce_ltp", "call_ltp", "calls_ltp", "ltp_ce", "ce_last_price", "call_last_price");
        aliases("ceOi", "ce_oi", "call_oi", "calls_oi", "oi_ce", "ce_open_interest", "call_open_interest");
        aliases("ceOiChange", "ce_oi_change", "ce_change_in_oi", "ce_change_in_open_interest", "ce_chng_in_oi", "ce_oi_chg", "call_oi_change");
        aliases("ceVolume", "ce_volume", "call_volume", "calls_volume", "ce_vol", "call_total_traded_volume");
        aliases("ceIv", "ce_iv", "call_iv", "calls_iv", "ce_implied_volatility", "call_implied_volatility");
        aliases("peLtp", "pe_ltp", "put_ltp", "puts_ltp", "ltp_pe", "pe_last_price", "put_last_price");
        aliases("peOi", "pe_oi", "put_oi", "puts_oi", "oi_pe", "pe_open_interest", "put_open_interest");
        aliases("peOiChange", "pe_oi_change", "pe_change_in_oi", "pe_change_in_open_interest", "pe_chng_in_oi", "pe_oi_chg", "put_oi_change");
        aliases("peVolume", "pe_volume", "put_volume", "puts_volume", "pe_vol", "put_total_traded_volume");
        aliases("peIv", "pe_iv", "put_iv", "puts_iv", "pe_implied_volatility", "put_implied_volatility");
        aliases("symbol", "underlying", "underlying_symbol");
        aliases("spot", "spot_price", "underlying_value", "underlying_price");
        aliases("asOf", "as_of", "timestamp", "snapshot_time");
    }

    private OptionChainParser() {
    }

    private static void aliases(String canonical, String... names) {
        ALIASES.put(normalize(canonical), canonical);
        for (String name : names) ALIASES.put(normalize(name), canonical);
    }

    public static final class Row {
        public final String expiry;
        public final double strike;
        public final Double ceLtp;
        public final long ceOi;
        public final Long ceOiChange;
        public final Long ceVolume;
        public final Double ceIv;
        public final Double peLtp;
        public final long peOi;
        public final Long peOiChange;
        public final Long peVolume;
        public final Double peIv;
        public final long peCeOiDiff;
        public final Long peCeOiChange;

        Row(String expiry, double strike, Double ceLtp, long ceOi, Long ceOiChange,
            Long ceVolume, Double ceIv, Double peLtp, long peOi, Long peOiChange,
            Long peVolume, Double peIv) throws ParseException {
            this.expiry = expiry;
            this.strike = strike;
            this.ceLtp = ceLtp;
            this.ceOi = ceOi;
            this.ceOiChange = ceOiChange;
            this.ceVolume = ceVolume;
            this.ceIv = ceIv;
            this.peLtp = peLtp;
            this.peOi = peOi;
            this.peOiChange = peOiChange;
            this.peVolume = peVolume;
            this.peIv = peIv;
            try {
                this.peCeOiDiff = Math.subtractExact(peOi, ceOi);
                this.peCeOiChange = peOiChange == null || ceOiChange == null
                        ? null : Math.subtractExact(peOiChange, ceOiChange);
            } catch (ArithmeticException error) {
                throw new ParseException("PE − CE exceeds the supported integer range.", error);
            }
        }
    }

    public static final class Snapshot {
        public final String format;
        public final String symbol;
        public final Double spot;
        public final String asOf;
        public final List<Row> rows;

        Snapshot(String format, String symbol, Double spot, String asOf, List<Row> rows) {
            this.format = format;
            this.symbol = symbol;
            this.spot = spot;
            this.asOf = asOf;
            this.rows = Collections.unmodifiableList(rows);
        }

        public List<String> expiries() {
            Set<String> seen = new HashSet<>();
            List<String> result = new ArrayList<>();
            for (Row row : rows) {
                if (seen.add(row.expiry)) result.add(row.expiry);
            }
            Collections.sort(result, new Comparator<String>() {
                @Override public int compare(String left, String right) {
                    if (left == null) return 1;
                    if (right == null) return -1;
                    return left.compareToIgnoreCase(right);
                }
            });
            return result;
        }

        public List<Row> rowsFor(String expiry) {
            List<Row> result = new ArrayList<>();
            for (Row row : rows) if (same(row.expiry, expiry)) result.add(row);
            Collections.sort(result, new Comparator<Row>() {
                @Override public int compare(Row left, Row right) {
                    return Double.compare(left.strike, right.strike);
                }
            });
            return result;
        }
    }

    public static final class Summary {
        public final int strikes;
        public final long ceOi;
        public final long peOi;
        public final long peCeOiDiff;
        public final Long ceOiChange;
        public final Long peOiChange;
        public final Long peCeOiChange;
        public final Double pcr;

        Summary(int strikes, long ceOi, long peOi, long peCeOiDiff,
                Long ceOiChange, Long peOiChange, Long peCeOiChange, Double pcr) {
            this.strikes = strikes;
            this.ceOi = ceOi;
            this.peOi = peOi;
            this.peCeOiDiff = peCeOiDiff;
            this.ceOiChange = ceOiChange;
            this.peOiChange = peOiChange;
            this.peCeOiChange = peCeOiChange;
            this.pcr = pcr;
        }
    }

    public static final class ParseException extends Exception {
        public ParseException(String message) { super(message); }
        public ParseException(String message, Throwable cause) { super(message, cause); }
    }

    public static Snapshot parse(String input) throws ParseException {
        if (input == null || input.trim().isEmpty()) {
            throw new ParseException("The file is empty. Choose a CSV or JSON snapshot.");
        }
        if (input.length() > MAX_FILE_CHARS) {
            throw new ParseException("File is larger than 5 MB. Choose a smaller CSV or JSON snapshot.");
        }
        String content = input.replaceFirst("^\\uFEFF", "").trim();
        if (content.indexOf('\0') >= 0) throw new ParseException("The file is not readable text. Save it as UTF-8 CSV or JSON.");

        String format = content.startsWith("[") || content.startsWith("{") ? "json" : "csv";
        List<Map<String, Object>> records;
        Map<String, Object> metadata = new LinkedHashMap<>();
        if ("json".equals(format)) {
            JsonRows json = readJson(content);
            records = json.records;
            metadata = json.metadata;
        } else {
            records = readCsv(content);
        }
        if (records.isEmpty()) throw new ParseException("No option rows found. Include at least one strike.");
        if (records.size() > MAX_ROWS) throw new ParseException("Import at most 10,000 option rows.");

        String symbol = readString(metadata, "symbol", "JSON metadata");
        Double spot = readNumber(metadata, "spot", "JSON metadata", false, false);
        String asOf = readString(metadata, "asOf", "JSON metadata");
        String defaultExpiry = readString(metadata, "expiry", "JSON metadata");
        List<Row> rows = new ArrayList<>();
        Set<String> seenKeys = new HashSet<>();
        for (int index = 0; index < records.size(); index++) {
            Map<String, Object> record = records.get(index);
            String context = "json".equals(format) ? "JSON row " + (index + 1) : "CSV row " + (index + 2);
            String rowSymbol = readString(record, "symbol", context);
            Double rowSpot = readNumber(record, "spot", context, false, false);
            String rowAsOf = readString(record, "asOf", context);
            if (rowSymbol != null && symbol != null && !rowSymbol.equalsIgnoreCase(symbol)) throw new ParseException(context + ": mixed symbols.");
            if (rowSpot != null && spot != null && Double.compare(rowSpot, spot) != 0) throw new ParseException(context + ": conflicting spot prices.");
            if (rowAsOf != null && asOf != null && !rowAsOf.equals(asOf)) throw new ParseException(context + ": conflicting source times.");
            if (symbol == null) symbol = rowSymbol;
            if (spot == null) spot = rowSpot;
            if (asOf == null) asOf = rowAsOf;

            String expiry = readString(record, "expiry", context);
            if (expiry == null) expiry = defaultExpiry;
            double strike = requireNumber(record, "strike", context, true);
            long ceOi = requireCount(record, "ceOi", context, false);
            long peOi = requireCount(record, "peOi", context, false);
            Long ceOiChange = optionalCount(record, "ceOiChange", context, true);
            Long peOiChange = optionalCount(record, "peOiChange", context, true);
            String key = (expiry == null ? "<none>" : expiry) + "|" + Double.toString(strike);
            if (!seenKeys.add(key)) throw new ParseException(context + ": duplicate strike for expiry.");
            rows.add(new Row(expiry, strike,
                    optionalNumber(record, "ceLtp", context), ceOi, ceOiChange,
                    optionalCount(record, "ceVolume", context, false), optionalNumber(record, "ceIv", context),
                    optionalNumber(record, "peLtp", context), peOi, peOiChange,
                    optionalCount(record, "peVolume", context, false), optionalNumber(record, "peIv", context)));
        }
        Collections.sort(rows, new Comparator<Row>() {
            @Override public int compare(Row left, Row right) {
                if (same(left.expiry, right.expiry)) return Double.compare(left.strike, right.strike);
                if (left.expiry == null) return 1;
                if (right.expiry == null) return -1;
                return left.expiry.compareToIgnoreCase(right.expiry);
            }
        });
        return new Snapshot(format, symbol, spot, asOf, rows);
    }

    public static Summary summarize(List<Row> rows) throws ParseException {
        if (rows == null || rows.isEmpty()) throw new ParseException("No rows are available for this expiry.");
        long ceOi = 0L;
        long peOi = 0L;
        long ceChange = 0L;
        long peChange = 0L;
        boolean hasChanges = true;
        for (Row row : rows) {
            try {
                ceOi = Math.addExact(ceOi, row.ceOi);
                peOi = Math.addExact(peOi, row.peOi);
                if (row.ceOiChange == null || row.peOiChange == null) {
                    hasChanges = false;
                } else if (hasChanges) {
                    ceChange = Math.addExact(ceChange, row.ceOiChange);
                    peChange = Math.addExact(peChange, row.peOiChange);
                }
            } catch (ArithmeticException error) {
                throw new ParseException("Option totals exceed the supported integer range.", error);
            }
        }
        Long ceChangeResult = hasChanges ? ceChange : null;
        Long peChangeResult = hasChanges ? peChange : null;
        Long diffChange = null;
        if (hasChanges) {
            try {
                diffChange = Math.subtractExact(peChange, ceChange);
            } catch (ArithmeticException error) {
                throw new ParseException("PE − CE change exceeds the supported integer range.", error);
            }
        }
        long diff;
        try {
            diff = Math.subtractExact(peOi, ceOi);
        } catch (ArithmeticException error) {
            throw new ParseException("PE − CE total exceeds the supported integer range.", error);
        }
        return new Summary(rows.size(), ceOi, peOi, diff, ceChangeResult, peChangeResult,
                diffChange, ceOi == 0L ? null : ((double) peOi / (double) ceOi));
    }

    public static double nearestStrike(List<Row> rows, Double spot) {
        if (spot == null || !Double.isFinite(spot) || spot <= 0 || rows == null || rows.isEmpty()) return Double.NaN;
        double nearest = Double.NaN;
        for (Row row : rows) {
            if (Double.isNaN(nearest)
                    || Math.abs(row.strike - spot) < Math.abs(nearest - spot)
                    || (Math.abs(row.strike - spot) == Math.abs(nearest - spot) && row.strike < nearest)) {
                nearest = row.strike;
            }
        }
        return nearest;
    }

    private static final class JsonRows {
        final List<Map<String, Object>> records;
        final Map<String, Object> metadata;

        JsonRows(List<Map<String, Object>> records, Map<String, Object> metadata) {
            this.records = records;
            this.metadata = metadata;
        }
    }

    private static JsonRows readJson(String content) throws ParseException {
        try {
            Object parsed = new JSONTokener(content).nextValue();
            if (parsed instanceof JSONArray) {
                return new JsonRows(arrayRecords((JSONArray) parsed), new LinkedHashMap<String, Object>());
            }
            if (!(parsed instanceof JSONObject)) throw new ParseException("JSON must contain an array of option rows.");
            JSONObject object = (JSONObject) parsed;
            boolean hasRows = object.has("rows");
            boolean hasData = object.has("data");
            if (hasRows && hasData) throw new ParseException("JSON contains both rows and data. Keep one row array.");
            String key = hasRows ? "rows" : hasData ? "data" : null;
            if (key != null) {
                Object candidate = object.opt(key);
                if (!(candidate instanceof JSONArray)) throw new ParseException("JSON rows/data must be an array.");
                return new JsonRows(arrayRecords((JSONArray) candidate), objectMap(object));
            }
            Map<String, Object> single = objectMap(object);
            if (!hasCanonical(single, "strike") && !hasCanonical(single, "ceOi") && !hasCanonical(single, "peOi")) {
                throw new ParseException("JSON must contain an array, rows/data array, or one row with strike, ce_oi and pe_oi.");
            }
            List<Map<String, Object>> records = new ArrayList<>();
            records.add(single);
            return new JsonRows(records, new LinkedHashMap<String, Object>());
        } catch (JSONException error) {
            throw new ParseException("Invalid JSON. Check commas, quotes and closing brackets.", error);
        }
    }

    private static List<Map<String, Object>> arrayRecords(JSONArray array) throws ParseException, JSONException {
        List<Map<String, Object>> result = new ArrayList<>();
        for (int index = 0; index < array.length(); index++) {
            Object value = array.get(index);
            if (!(value instanceof JSONObject)) throw new ParseException("JSON row " + (index + 1) + ": expected an object.");
            result.add(objectMap((JSONObject) value));
        }
        return result;
    }

    private static Map<String, Object> objectMap(JSONObject object) {
        Map<String, Object> result = new LinkedHashMap<>();
        JSONArray names = object.names();
        if (names == null) return result;
        for (int index = 0; index < names.length(); index++) {
            String key = names.optString(index, "");
            if (key.isEmpty()) continue;
            Object value = object.opt(key);
            result.put(key, value == JSONObject.NULL ? null : value);
        }
        return result;
    }

    private static List<Map<String, Object>> readCsv(String content) throws ParseException {
        List<List<String>> records = readCsvRows(content);
        if (records.size() < 2) throw new ParseException("CSV needs a header and at least one option row.");
        List<String> headers = records.get(0);
        Map<String, String> canonicalHeaders = new LinkedHashMap<>();
        for (String header : headers) {
            if (header.trim().isEmpty()) throw new ParseException("CSV contains a blank header.");
            String canonical = ALIASES.get(normalize(header));
            String key = canonical == null ? header.trim() : canonical;
            if (canonicalHeaders.containsKey(normalize(header))) throw new ParseException("CSV repeats a header. Use unique side-qualified fields.");
            canonicalHeaders.put(normalize(header), key);
        }
        if (!containsCanonical(canonicalHeaders.values(), "strike")
                || !containsCanonical(canonicalHeaders.values(), "ceOi")
                || !containsCanonical(canonicalHeaders.values(), "peOi")) {
            throw new ParseException("CSV must include explicit strike, ce_oi and pe_oi columns.");
        }
        List<Map<String, Object>> result = new ArrayList<>();
        for (int index = 1; index < records.size(); index++) {
            List<String> cells = records.get(index);
            if (cells.size() != headers.size()) throw new ParseException("CSV row " + (index + 1) + ": column count does not match the header.");
            Map<String, Object> row = new LinkedHashMap<>();
            for (int column = 0; column < headers.size(); column++) row.put(headers.get(column), cells.get(column));
            result.add(row);
        }
        return result;
    }

    private static List<List<String>> readCsvRows(String content) throws ParseException {
        List<List<String>> rows = new ArrayList<>();
        List<String> row = new ArrayList<>();
        StringBuilder cell = new StringBuilder();
        boolean quoted = false;
        boolean afterQuote = false;
        for (int index = 0; index < content.length(); index++) {
            char character = content.charAt(index);
            if (quoted) {
                if (character == '"') {
                    if (index + 1 < content.length() && content.charAt(index + 1) == '"') {
                        cell.append('"');
                        index++;
                    } else {
                        quoted = false;
                        afterQuote = true;
                    }
                } else {
                    cell.append(character);
                }
                continue;
            }
            if (character == ',') {
                row.add(cell.toString());
                cell.setLength(0);
                afterQuote = false;
            } else if (character == '\n' || character == '\r') {
                row.add(cell.toString());
                cell.setLength(0);
                if (!(row.size() == 1 && row.get(0).trim().isEmpty())) rows.add(row);
                row = new ArrayList<>();
                afterQuote = false;
                if (character == '\r' && index + 1 < content.length() && content.charAt(index + 1) == '\n') index++;
            } else if (afterQuote) {
                if (character != ' ' && character != '\t') throw new ParseException("CSV has unexpected text after a closing quote.");
            } else if (character == '"') {
                if (cell.length() != 0) throw new ParseException("CSV quotes must start a field.");
                quoted = true;
            } else {
                cell.append(character);
            }
        }
        if (quoted) throw new ParseException("CSV contains an unclosed quoted field.");
        if (row.size() > 0 || cell.length() > 0) {
            row.add(cell.toString());
            if (!(row.size() == 1 && row.get(0).trim().isEmpty())) rows.add(row);
        }
        return rows;
    }

    private static String normalize(String value) {
        StringBuilder result = new StringBuilder();
        String lower = value == null ? "" : value.trim().toLowerCase();
        for (int index = 0; index < lower.length(); index++) {
            char character = lower.charAt(index);
            if (character >= 'a' && character <= 'z' || character >= '0' && character <= '9') result.append(character);
        }
        return result.toString();
    }

    private static boolean same(String left, String right) {
        return left == null ? right == null : left.equals(right);
    }

    private static boolean hasCanonical(Map<String, Object> record, String canonical) {
        for (String key : record.keySet()) if (canonical.equals(ALIASES.get(normalize(key)))) return true;
        return false;
    }

    private static boolean containsCanonical(Iterable<String> values, String wanted) {
        for (String value : values) if (wanted.equals(value)) return true;
        return false;
    }

    private static Object value(Map<String, Object> record, String canonical) throws ParseException {
        Object found = null;
        boolean present = false;
        for (Map.Entry<String, Object> entry : record.entrySet()) {
            if (!canonical.equals(ALIASES.get(normalize(entry.getKey())))) continue;
            if (present) throw new ParseException("More than one field maps to " + canonical + ". Keep one explicit field.");
            present = true;
            found = entry.getValue();
        }
        return found;
    }

    private static String readString(Map<String, Object> record, String canonical, String context) throws ParseException {
        Object raw = value(record, canonical);
        if (isMissing(raw)) return null;
        if (!(raw instanceof String)) throw new ParseException(context + ": " + canonical + " must be text.");
        String result = ((String) raw).trim();
        if (result.length() > 100 || result.indexOf('\0') >= 0) throw new ParseException(context + ": " + canonical + " is too long or contains invalid text.");
        return "symbol".equals(canonical) ? result.toUpperCase() : result;
    }

    private static boolean isMissing(Object raw) {
        if (raw == null || raw == JSONObject.NULL) return true;
        if (!(raw instanceof String)) return false;
        String text = ((String) raw).trim();
        return text.isEmpty() || "-".equals(text) || "—".equals(text) || "–".equals(text)
                || "null".equalsIgnoreCase(text) || "n/a".equalsIgnoreCase(text);
    }

    private static Double readNumber(Map<String, Object> record, String canonical, String context,
                                     boolean required, boolean signed) throws ParseException {
        Object raw = value(record, canonical);
        if (isMissing(raw)) {
            if (required) throw new ParseException(context + ": missing " + canonical + ".");
            return null;
        }
        double number;
        if (raw instanceof Number) {
            number = ((Number) raw).doubleValue();
        } else if (raw instanceof String) {
            String text = ((String) raw).trim().replace(",", "");
            if (!text.matches("[+-]?(?:\\d+(?:\\.\\d+)?|\\.\\d+)")) {
                throw new ParseException(context + ": invalid " + canonical + ". Use a number without units or percent signs.");
            }
            try {
                number = Double.parseDouble(text);
            } catch (NumberFormatException error) {
                throw new ParseException(context + ": invalid " + canonical + ".", error);
            }
        } else {
            throw new ParseException(context + ": invalid " + canonical + ".");
        }
        if (!Double.isFinite(number) || Math.abs(number) > Double.MAX_VALUE) throw new ParseException(context + ": invalid " + canonical + ".");
        if (!signed && number < 0) throw new ParseException(context + ": " + canonical + " must be non-negative.");
        if (("strike".equals(canonical) || "spot".equals(canonical)) && number <= 0) throw new ParseException(context + ": " + canonical + " must be greater than zero.");
        return number;
    }

    private static double requireNumber(Map<String, Object> record, String canonical, String context, boolean positive) throws ParseException {
        Double value = readNumber(record, canonical, context, true, false);
        if (positive && value <= 0) throw new ParseException(context + ": " + canonical + " must be greater than zero.");
        return value;
    }

    private static Double optionalNumber(Map<String, Object> record, String canonical, String context) throws ParseException {
        return readNumber(record, canonical, context, false, false);
    }

    private static long requireCount(Map<String, Object> record, String canonical, String context, boolean signed) throws ParseException {
        Long result = optionalCount(record, canonical, context, signed);
        if (result == null) throw new ParseException(context + ": missing " + canonical + ". Supply a numeric value; zero is allowed.");
        return result;
    }

    private static Long optionalCount(Map<String, Object> record, String canonical, String context, boolean signed) throws ParseException {
        Object raw = value(record, canonical);
        if (isMissing(raw)) return null;
        String text;
        if (raw instanceof Number) {
            double number = ((Number) raw).doubleValue();
            if (!Double.isFinite(number) || number != Math.rint(number)) throw new ParseException(context + ": " + canonical + " must be an integer count.");
            text = Long.toString(((Number) raw).longValue());
        } else if (raw instanceof String) {
            text = ((String) raw).trim().replace(",", "");
            if (!text.matches("[+-]?\\d+")) throw new ParseException(context + ": invalid " + canonical + ". Use an integer count.");
        } else {
            throw new ParseException(context + ": invalid " + canonical + ".");
        }
        try {
            long result = Long.parseLong(text);
            if (!signed && result < 0) throw new ParseException(context + ": " + canonical + " must be non-negative.");
            return result;
        } catch (NumberFormatException error) {
            throw new ParseException(context + ": " + canonical + " is outside the supported range.", error);
        }
    }
}
