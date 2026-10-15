package in.omnirush.mojochain;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TableLayout;
import android.widget.TableRow;
import android.widget.TextView;
import android.widget.HorizontalScrollView;
import android.widget.AdapterView;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.text.NumberFormat;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Offline Android viewer for user-provided option-chain snapshots. */
public final class MainActivity extends Activity {
    private static final int OPEN_SNAPSHOT = 7001;
    private static final int BACKGROUND = Color.rgb(9, 13, 19);
    private static final int SURFACE = Color.rgb(17, 26, 36);
    private static final int SURFACE_ALT = Color.rgb(23, 37, 50);
    private static final int LINE = Color.rgb(48, 67, 83);
    private static final int TEXT = Color.rgb(232, 238, 242);
    private static final int MUTED = Color.rgb(161, 177, 191);
    private static final int CYAN = Color.rgb(88, 214, 232);
    private static final int GREEN = Color.rgb(133, 237, 186);
    private static final int RED = Color.rgb(255, 172, 186);
    private static final int AMBER = Color.rgb(241, 201, 118);

    private final ExecutorService parserExecutor = Executors.newSingleThreadExecutor();
    private LinearLayout content;
    private OptionChainParser.Snapshot snapshot;
    private String selectedExpiry;
    private boolean differenceTab;
    private String statusMessage = "No file loaded. Local snapshots only; not live.";
    private String sourceName = "";

    private final NumberFormat numberFormat = NumberFormat.getNumberInstance(new Locale("en", "IN"));
    private final NumberFormat integerFormat = NumberFormat.getIntegerInstance(new Locale("en", "IN"));

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(BACKGROUND);
        getWindow().setNavigationBarColor(BACKGROUND);
        numberFormat.setMaximumFractionDigits(4);
        integerFormat.setGroupingUsed(true);

        ScrollView scrollView = new ScrollView(this);
        scrollView.setFillViewport(true);
        scrollView.setBackgroundColor(BACKGROUND);
        content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(16), dp(18), dp(16), dp(28));
        scrollView.addView(content, new ScrollView.LayoutParams(ScrollView.LayoutParams.MATCH_PARENT, ScrollView.LayoutParams.WRAP_CONTENT));
        setContentView(scrollView);
        render();
    }

    @Override
    protected void onDestroy() {
        parserExecutor.shutdownNow();
        super.onDestroy();
    }

    private void render() {
        content.removeAllViews();
        addHeader();
        addActions();
        addText(statusMessage, 13, MUTED, false, 0, 8);
        if (snapshot == null) {
            addEmptyState();
            return;
        }

        List<String> expiries = snapshot.expiries();
        if (selectedExpiry == null || !expiries.contains(selectedExpiry)) {
            selectedExpiry = expiries.isEmpty() ? null : expiries.get(0);
        }
        addContext(expiries);
        addTabs();

        List<OptionChainParser.Row> rows = snapshot.rowsFor(selectedExpiry);
        try {
            OptionChainParser.Summary summary = OptionChainParser.summarize(rows);
            addSummary(summary);
            addText((differenceTab ? "PE − CE difference" : "Monthly option chain")
                    + " · " + summary.strikes + " strikes · values from the selected expiry", 12, MUTED, false, 0, 8);
            addTable(rows);
            addText(snapshot.spot == null
                    ? "ATM unavailable: spot was not supplied. Missing OI changes remain unavailable."
                    : "ATM marks the nearest imported strike to spot. This is not a verified exchange ATM contract.", 12, MUTED, false, 0, 8);
        } catch (OptionChainParser.ParseException error) {
            addError(error.getMessage());
        }
        addSourceNote();
    }

    private void addHeader() {
        TextView title = addText("MOJOCHAIN", 24, TEXT, true, 0, 0);
        title.setLetterSpacing(0.12f);
        addText("MONTHLY OPTION CHAIN / PE−CE DIFFERENCE", 11, MUTED, false, 0, 16);
    }

    private void addActions() {
        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        actions.setGravity(Gravity.CENTER_VERTICAL);
        Button importButton = button("Import CSV / JSON", CYAN, true);
        importButton.setOnClickListener(view -> openSnapshotPicker());
        actions.addView(importButton, weight(1, 0));
        Button clearButton = button("Clear", MUTED, false);
        clearButton.setEnabled(snapshot != null || !sourceName.isEmpty());
        clearButton.setOnClickListener(view -> {
            snapshot = null;
            selectedExpiry = null;
            sourceName = "";
            statusMessage = "Local snapshot cleared. No file loaded.";
            render();
        });
        actions.addView(clearButton, width(88, 0, 8));
        content.addView(actions, width(-1, 0, 0));
        addText("Up to 5 MB · read on this device · not uploaded or saved", 11, MUTED, false, 0, 10);
    }

    private void addContext(List<String> expiries) {
        LinearLayout card = surfaceColumn(10);
        addTextTo(card, "SNAPSHOT", 11, CYAN, true, 0, 4);
        addTextTo(card, "Symbol: " + display(snapshot.symbol, "not supplied"), 15, TEXT, true, 0, 3);
        addTextTo(card, "Spot: " + (snapshot.spot == null ? "not supplied" : formatDecimal(snapshot.spot))
                + "   ·   Source: " + (sourceName.isEmpty() ? snapshot.format.toUpperCase(Locale.ROOT) : sourceName), 12, MUTED, false, 0, 8);
        if (snapshot.asOf != null) addTextTo(card, "Source time: " + snapshot.asOf, 12, MUTED, false, 0, 6);

        TextView expiryLabel = addTextTo(card, "Expiry · verify monthly", 11, MUTED, false, 0, 3);
        Spinner spinner = new Spinner(this);
        List<String> labels = new ArrayList<>();
        for (String expiry : expiries) labels.add(expiry == null ? "Not supplied" : expiry);
        if (labels.isEmpty()) labels.add("Not supplied");
        ArrayAdapter<String> adapter = new ArrayAdapter<String>(this, android.R.layout.simple_spinner_item, labels) {
            @Override public View getView(int position, View convertView, android.view.ViewGroup parent) {
                TextView view = (TextView) super.getView(position, convertView, parent);
                view.setTextColor(TEXT);
                view.setTextSize(15);
                view.setPadding(dp(10), dp(4), dp(10), dp(4));
                return view;
            }

            @Override public View getDropDownView(int position, View convertView, android.view.ViewGroup parent) {
                TextView view = (TextView) super.getDropDownView(position, convertView, parent);
                view.setTextColor(TEXT);
                view.setTextSize(15);
                view.setBackgroundColor(SURFACE_ALT);
                view.setPadding(dp(10), dp(10), dp(10), dp(10));
                return view;
            }
        };
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        spinner.setAdapter(adapter);
        spinner.setBackgroundColor(SURFACE_ALT);
        int current = selectedExpiry == null ? 0 : labels.indexOf(selectedExpiry);
        if (current >= 0) spinner.setSelection(current);
        spinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                String next = expiries.isEmpty() ? null : expiries.get(position);
                if (!same(selectedExpiry, next)) {
                    selectedExpiry = next;
                    render();
                }
            }

            @Override public void onNothingSelected(AdapterView<?> parent) {
            }
        });
        card.addView(spinner, width(-1, 0, 0));
        content.addView(card, width(-1, 0, 0));
    }

    private void addTabs() {
        LinearLayout tabs = new LinearLayout(this);
        tabs.setOrientation(LinearLayout.HORIZONTAL);
        tabs.setPadding(0, dp(12), 0, dp(4));
        Button chain = button("Monthly Option Chain", differenceTab ? MUTED : CYAN, !differenceTab);
        chain.setOnClickListener(view -> {
            differenceTab = false;
            render();
        });
        Button diff = button("PE−CE Difference", differenceTab ? CYAN : MUTED, differenceTab);
        diff.setOnClickListener(view -> {
            differenceTab = true;
            render();
        });
        tabs.addView(chain, weight(1, 0));
        tabs.addView(diff, weight(1, 6));
        content.addView(tabs, width(-1, 0, 0));
    }

    private void addSummary(OptionChainParser.Summary summary) {
        HorizontalScrollView scroll = new HorizontalScrollView(this);
        scroll.setHorizontalScrollBarEnabled(false);
        LinearLayout cards = new LinearLayout(this);
        cards.setOrientation(LinearLayout.HORIZONTAL);
        cards.addView(summaryCard("CE OI", formatInteger(summary.ceOi), TEXT), width(150, 0, 0));
        cards.addView(summaryCard("PE OI", formatInteger(summary.peOi), TEXT), width(150, 0, 8));
        cards.addView(summaryCard("PE − CE OI", signed(summary.peCeOiDiff), signedColor(summary.peCeOiDiff)), width(150, 0, 8));
        cards.addView(summaryCard("PE − CE ΔOI", signed(summary.peCeOiChange), signedColor(summary.peCeOiChange)), width(150, 0, 8));
        cards.addView(summaryCard("OI PCR", summary.pcr == null ? "—" : formatDecimal(summary.pcr), TEXT), width(120, 0, 8));
        scroll.addView(cards, new HorizontalScrollView.LayoutParams(HorizontalScrollView.LayoutParams.WRAP_CONTENT, HorizontalScrollView.LayoutParams.WRAP_CONTENT));
        content.addView(scroll, width(-1, 0, 0));
    }

    private LinearLayout summaryCard(String label, String value, int valueColor) {
        LinearLayout card = surfaceColumn(10);
        TextView heading = addTextTo(card, label, 11, MUTED, false, 0, 4);
        heading.setAllCaps(false);
        addTextTo(card, value, 18, valueColor, true, 0, 0);
        return card;
    }

    private void addTable(List<OptionChainParser.Row> rows) {
        if (rows.isEmpty()) {
            addEmptyState();
            return;
        }
        double atm = OptionChainParser.nearestStrike(rows, snapshot.spot);
        HorizontalScrollView horizontal = new HorizontalScrollView(this);
        horizontal.setHorizontalScrollBarEnabled(true);
        TableLayout table = new TableLayout(this);
        table.setBackgroundColor(SURFACE);
        table.setStretchAllColumns(false);
        if (differenceTab) {
            addTableRow(table, new String[]{"Strike", "CE OI", "PE OI", "PE−CE OI", "CE ΔOI", "PE ΔOI", "PE−CE ΔOI"}, true, false);
        } else {
            addTableRow(table, new String[]{"Strike", "CE LTP", "CE OI", "CE ΔOI", "PE LTP", "PE OI", "PE ΔOI", "PE−CE OI"}, true, false);
        }
        for (OptionChainParser.Row row : rows) {
            boolean isAtm = !Double.isNaN(atm) && Double.compare(row.strike, atm) == 0;
            if (differenceTab) {
                addTableRow(table, new String[]{
                        strike(row.strike, isAtm), formatInteger(row.ceOi), formatInteger(row.peOi), signed(row.peCeOiDiff),
                        signed(row.ceOiChange), signed(row.peOiChange), signed(row.peCeOiChange)
                }, false, isAtm);
            } else {
                addTableRow(table, new String[]{
                        strike(row.strike, isAtm), optionalDecimal(row.ceLtp), formatInteger(row.ceOi), signed(row.ceOiChange),
                        optionalDecimal(row.peLtp), formatInteger(row.peOi), signed(row.peOiChange), signed(row.peCeOiDiff)
                }, false, isAtm);
            }
        }
        horizontal.addView(table, new HorizontalScrollView.LayoutParams(HorizontalScrollView.LayoutParams.WRAP_CONTENT, HorizontalScrollView.LayoutParams.WRAP_CONTENT));
        content.addView(horizontal, width(-1, 0, 0));
    }

    private void addTableRow(TableLayout table, String[] values, boolean header, boolean atm) {
        TableRow row = new TableRow(this);
        row.setBackgroundColor(atm ? Color.rgb(59, 53, 34) : (header ? Color.rgb(26, 44, 60) : SURFACE));
        for (int index = 0; index < values.length; index++) {
            TextView cell = new TextView(this);
            cell.setText(values[index]);
            cell.setTextSize(header ? 12 : 13);
            cell.setTextColor(header ? MUTED : (index == 0 && atm ? AMBER : TEXT));
            cell.setTypeface(header || (index == 0 && atm) ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
            cell.setGravity(index == 0 ? Gravity.START : Gravity.END | Gravity.CENTER_VERTICAL);
            cell.setPadding(dp(12), dp(10), dp(12), dp(10));
            cell.setMinWidth(dp(index == 0 ? 100 : 92));
            cell.setSingleLine(true);
            if (!header && index > 0) {
                String value = values[index];
                if (value.startsWith("+") || value.startsWith("−")) cell.setTextColor(value.startsWith("+") ? GREEN : RED);
            }
            row.addView(cell, new TableRow.LayoutParams(TableRow.LayoutParams.WRAP_CONTENT, TableRow.LayoutParams.WRAP_CONTENT));
        }
        table.addView(row, new TableLayout.LayoutParams(TableLayout.LayoutParams.WRAP_CONTENT, TableLayout.LayoutParams.WRAP_CONTENT));
        if (!header) {
            View divider = new View(this);
            divider.setBackgroundColor(LINE);
            table.addView(divider, new TableLayout.LayoutParams(TableLayout.LayoutParams.MATCH_PARENT, 1));
        }
    }

    private void addEmptyState() {
        LinearLayout empty = surfaceColumn(22);
        addTextTo(empty, "Import an option snapshot", 18, TEXT, true, 0, 8);
        addTextTo(empty, "Choose a CSV or JSON file with strike, CE OI and PE OI. The app keeps the file on this device and shows the monthly chain and PE−CE difference in separate views.", 13, MUTED, false, 0, 12);
        addTextTo(empty, "No market values are preloaded. Monthly status is not inferred from an expiry label.", 12, AMBER, false, 0, 0);
        content.addView(empty, width(-1, 0, 0));
        addSourceNote();
    }

    private void addSourceNote() {
        addText("StockMojo live scraping is not built in. Only user-provided or licensed data is accepted; imported values are not independently verified.", 12, MUTED, false, 0, 18);
    }

    private void addError(String message) {
        LinearLayout error = surfaceColumn(12);
        addTextTo(error, "Unable to display snapshot", 15, RED, true, 0, 4);
        addTextTo(error, display(message, "Check the file format and try again."), 13, TEXT, false, 0, 0);
        content.addView(error, width(-1, 0, 0));
    }

    private void openSnapshotPicker() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"text/csv", "application/json", "text/plain"});
        startActivityForResult(intent, OPEN_SNAPSHOT);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != OPEN_SNAPSHOT || resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        sourceName = uri.getLastPathSegment() == null ? "selected file" : uri.getLastPathSegment();
        statusMessage = "Reading local snapshot…";
        render();
        parserExecutor.execute(() -> {
            try {
                String text = readText(uri);
                OptionChainParser.Snapshot parsed = OptionChainParser.parse(text);
                runOnUiThread(() -> {
                    snapshot = parsed;
                    selectedExpiry = parsed.expiries().isEmpty() ? null : parsed.expiries().get(0);
                    differenceTab = false;
                    statusMessage = "Imported " + parsed.rows.size() + " rows. Local snapshot only; not live.";
                    render();
                });
            } catch (Exception error) {
                runOnUiThread(() -> {
                    statusMessage = "Import not applied.";
                    addImportError(error.getMessage());
                });
            }
        });
    }

    private void addImportError(String message) {
        render();
        LinearLayout error = surfaceColumn(12);
        addTextTo(error, "Unable to import", 15, RED, true, 0, 4);
        addTextTo(error, display(message, "Check the file format and try again."), 13, TEXT, false, 0, 0);
        content.addView(error, 0, width(-1, 0, 10));
    }

    private String readText(Uri uri) throws IOException {
        try (InputStream stream = getContentResolver().openInputStream(uri)) {
            if (stream == null) throw new IOException("The selected file could not be opened.");
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int total = 0;
            int read;
            while ((read = stream.read(buffer)) != -1) {
                total += read;
                if (total > 5 * 1024 * 1024) throw new IOException("File is larger than 5 MB.");
                output.write(buffer, 0, read);
            }
            return output.toString("UTF-8");
        }
    }

    private Button button(String label, int accent, boolean selected) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextColor(selected ? BACKGROUND : TEXT);
        button.setTextSize(13);
        button.setAllCaps(false);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setPadding(dp(10), dp(6), dp(10), dp(6));
        button.setBackgroundColor(selected ? accent : SURFACE_ALT);
        return button;
    }

    private LinearLayout surfaceColumn(int padding) {
        LinearLayout column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        column.setPadding(dp(padding), dp(padding), dp(padding), dp(padding));
        column.setBackgroundColor(SURFACE);
        return column;
    }

    private TextView addText(String text, float size, int color, boolean bold, int top, int bottom) {
        return addTextTo(content, text, size, color, bold, top, bottom);
    }

    private TextView addTextTo(LinearLayout parent, String text, float size, int color, boolean bold, int top, int bottom) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setTypeface(bold ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
        view.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        view.setPadding(0, dp(top), 0, dp(bottom));
        parent.addView(view, width(-1, 0, 0));
        return view;
    }

    private LinearLayout.LayoutParams width(int width, int top, int end) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(width < 0 ? LinearLayout.LayoutParams.MATCH_PARENT : dp(width), LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(top);
        params.leftMargin = dp(end);
        return params;
    }

    private LinearLayout.LayoutParams weight(float weight, int left) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, weight);
        params.leftMargin = dp(left);
        return params;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private String strike(double value, boolean atm) {
        return formatDecimal(value) + (atm ? "  · ATM" : "");
    }

    private String formatInteger(long value) {
        return integerFormat.format(value);
    }

    private String formatDecimal(double value) {
        return numberFormat.format(value);
    }

    private String optionalDecimal(Double value) {
        return value == null ? "—" : formatDecimal(value);
    }

    private String signed(Long value) {
        if (value == null) return "—";
        return signed(value.longValue());
    }

    private String signed(long value) {
        if (value > 0) return "+" + formatInteger(value);
        if (value < 0) return "−" + formatInteger(Math.abs(value));
        return "0";
    }

    private int signedColor(Long value) {
        return value == null ? TEXT : signedColor(value.longValue());
    }

    private int signedColor(long value) {
        return value > 0 ? GREEN : value < 0 ? RED : TEXT;
    }

    private String display(String value, String fallback) {
        return value == null || value.trim().isEmpty() ? fallback : value;
    }

    private boolean same(String left, String right) {
        return left == null ? right == null : left.equals(right);
    }
}
