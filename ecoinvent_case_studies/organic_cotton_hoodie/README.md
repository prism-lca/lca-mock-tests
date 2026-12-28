# Organic cotton hoodie with ecoinvent background

Rebuild of GreenDelta's *LCA Case Study: Organic cotton sweater* (Marie
Loubert, 20 September 2022) as a foreground-only JSON-LD package.

**Functional unit:** one 750 g organic cotton 2XL hoodie, made in India, used
in Berlin for one year and washed 52 times.

```text
Yarn -> Knitting and dyeing -> Manufacturing --+
                               Distribution ---+--> Hoodie life cycle
                               Clothes washing-+
                               End of life ----+
```

The package has seven processes and no ecoinvent datasets: background inputs
are references to **ecoinvent 3.8 cutoff unit**, pinned with the database
checksum in `providers.json`. ecoinvent is licensed, so never commit the
`.zolca` file.

## Scenarios

Each is a parameter set on the product system.

| Scenario | Change from the base case |
|---|---|
| Base case | Maharashtra, 3.8 kg loads, 52 washes at 60 C, air-dried |
| Made in Odisha | `western_grid` = 0, `eastern_grid` = 1 |
| Full load | `filling` = 6 |
| Less cycles | `washes` = 26 |
| Tumble-dryer | `tumble_dryer` = 1 |

For other wash temperatures set `wash_electricity` to 0.19 (40 C) or 0.41 (90 C).

## Use it in openLCA

1. Import `ecoinvent 3.8 cutoff unit.zolca` as a database and open it.
2. Run `make ecoinvent-release CASE=organic_cotton_hoodie`, then import
   `organic_cotton_hoodie_ecoinvent.zip` as a JSON-LD package.
3. Open the process **Hoodie life cycle** and create a product system with
   automatic linking and default providers preferred.
4. Calculate with **EF 3.0 Method (adapted)**. Climate change should be about
   26.0 kg CO2 eq.

The included product system is only a seed with the direct links. **Calculating
it before completing its supply chain gives results that are far too low.**

## Check it

```bash
make ecoinvent-build CASE=organic_cotton_hoodie
make ecoinvent-check CASE=organic_cotton_hoodie DB="/path/to/ecoinvent 3.8 cutoff unit.zolca"
```

`DB` defaults to `source_data/ecoinvent/`. The check uses the libraries of an
installed openLCA desktop app (tested with 2.6.1 on macOS; set `OPENLCA_APP`
for other locations) and a disposable database copy. It takes about a minute.

## How it compares with the report

- 11 of 16 base-case categories match within 0.5%, including climate change
  (26.04 against 26.0 kg CO2 eq).
- Five differ because the EF 3.0 factors were revised after the report. The
  database holds method package 2.8.0 (December 2025). With package 2.1.3
  (April 2022), all 16 match within 0.5%.
- Scenario changes match within 1.4 percentage points. The largest gaps are in
  climate change (for example -28.2% against -29.4% for fewer washes). They are
  the same with both method packages and are unexplained.

| Category | 2.8.0 vs report | 2.1.3 vs report | Main change between the packages |
|---|---|---|---|
| Particulate matter | +7.2% | -0.05% | PM 2.5-10 um had no factors in 2.1.3 |
| Land use | +3.6% | +0.04% | Dump-site factors had the wrong sign; a lake flow was added |
| Water use | +2.5% | +0.13% | Factor rounded from 42.955 to 42.95, amplified by hydropower flows |
| Human toxicity, non-cancer | -2.1% | -0.10% | 2.1.3 lists fossil carbon monoxide twice; 2.8.0 keeps the lower value |
| Ecotoxicity, freshwater | +1.7% | -0.01% | Calcium and sulfur factors were added |

The 2.1.3 scores were calculated from openLCA's matrices with SciPy, not in the
app. Package 2.1.2 gives practically the same scores, so the exact version used
for the report is not known. Use 2.8.0 for normal work, and 2.1.3 only to
reproduce the report. Do not import 2.1.3 over 2.8.0 in the same database: both
use the same ID for `EF 3.0 Method (adapted)`.

In `expected.json`, `published_*` values come from the report and are the
independent reference. `scores` are saved results of this model and only guard
against regressions.

## Corrections to the report

- Zipper and resin weights are swapped in the report's text. The annex values
  are used: brass 20.52 g, resin 23.24 g.
- Table 7 gives packaging film in t.km and sea transport in kg. They are
  modelled in kg and t.km.
- Captions of Tables 11 and 12 are swapped.
- The text says lorries over 32 t; the annex's 16-32 t dataset is used.

## Not testable with Brightway yet

The database is only available here in openLCA format, so unlike the other
suites this case has no Brightway check.
