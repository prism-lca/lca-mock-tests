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
- Five differ: freshwater ecotoxicity +1.7%, non-cancer human toxicity -2.1%,
  land use +3.6%, particulate matter +7.2%, water use +2.5%. The likely cause is
  revised EF 3.0 factors: the database holds the December 2025 method package.
  This has not been confirmed against the 2022 factors.
- Scenario changes match within 1.4 percentage points. The largest gaps are in
  climate change (for example -28.2% against -29.4% for fewer washes) and are
  unexplained.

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
