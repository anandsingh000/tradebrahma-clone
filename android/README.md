# MojoChain Android app

This is a small, offline-first Android viewer for a user-provided option-chain
snapshot. It has two separate views:

- **Monthly Option Chain** — CE/PE LTP, OI and OI change by strike.
- **PE-CE Difference** — `PE OI - CE OI` and `PE OI change - CE OI change` by strike,
  plus totals and OI PCR.

The app deliberately does **not** scrape StockMojo. StockMojo's published terms
restrict automated extraction and programmatic API access. Use a licensed broker
or market-data export, or a file you are authorised to use. Imported files stay
on the device and are not uploaded by this app.

## Import format

CSV or JSON is accepted. Required fields are `strike`, `ce_oi`, and `pe_oi`.
Optional fields are `expiry`, `symbol`, `spot`, `as_of`, `ce_ltp`, `ce_oi_change`,
`ce_volume`, `ce_iv`, `pe_ltp`, `pe_oi_change`, `pe_volume`, and `pe_iv`.

Example shape (values are placeholders, not market data):

```csv
expiry,symbol,spot,strike,ce_ltp,ce_oi,ce_oi_change,pe_ltp,pe_oi,pe_oi_change
MONTHLY-EXPIRY,SYMBOL,0,0,0,0,0,0,0,0
```

Replace the placeholder row with authorised values. The app does not infer which
expiry is monthly; select and verify the expiry label supplied by your source.

## Build

Open the `android` folder in Android Studio and run the `app` configuration. The
project uses Java and has no third-party runtime dependency. A debug APK is
written to `android/app/build/outputs/apk/debug/app-debug.apk` after `assembleDebug`.

The current workspace also contains a browser preview of the same import and
calculation flow under `frontend/`.
