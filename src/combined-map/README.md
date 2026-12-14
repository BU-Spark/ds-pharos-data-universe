# Combined interactive map (Milestone 4, card 6)

One HTML page that puts the three descriptive views on one map of Massachusetts, at both the census tract and the town level. It is built by `combined_map.py` from the output tables of each view.

| File | What it is |
|---|---|
| `combined_map.py` | Builds `combined_map.html` from the view tables. Takes file paths as arguments, so it can run as a pipeline step. With `--mobile`, builds the phone version (`combined_map_mobile.html`). |

## What the map shows

The menu on the left picks the **level** (census tracts or towns), the **view**, and that view's options. The legend and hover box change with the layer.

| View | Options | Source tables |
|---|---|---|
| 1. Nonprofit density vs. need | Nonprofit type (All, People-serving, and 8 NTEE groups); show desert groups, gap score, or nonprofits per 1,000 residents | `tracts_by_type.csv`, `towns_by_type.csv` (View 1, Yeongchan Jang) |
| 2. Where foundation money lands | Grant dollars per resident, or funding vs. need; include or exclude pass-through recipients (DAFs, regranters) | `view2_tracts.csv`, `view2_towns.csv` (View 2, Menahil Bakhat) |
| 3. Nonprofit mix: high- vs. low-need areas | Need group; share of nonprofits by type | `view3_tracts.csv`, `view3_towns.csv` (View 3, Yunho Choi) |

On tract maps, View 1 labels deserts only for All nonprofits and People-serving. Single types show density only, because tract counts of one type are mostly zero.

**Funding vs. need (View 2):** uses View 2's `need_group` (poverty in the top or bottom quarter) and quarters of grant dollars per resident among areas with 500+ residents:
- Possible funding gap: high need and funding in the bottom quarter
- Possible funding concentration: low need and funding in the top quarter
- High need, much funding: high need and funding in the top quarter

With "Exclude pass-through" selected, the groups use grant dollars without pass-through recipients. Money is placed at each recipient's registered address, so a low-funded area may just have no headquarters even if nearby organizations serve it. This layer was suggested for the combined map and agreed with Menahil Bakhat (View 2).

**View 3 layers:**
- Need group: View 3's poverty quarters (high need, middle, low need), shown in oranges because orange means need on every layer.
- Share of nonprofits: the type's share of the area's organizations with an NTEE code, in the same bins as View 3's own map (under 10%, 10-20%, 20-30%, 30-40%, 40%+).

### Colors

Colors mean the same thing on every layer:

| Color | Meaning |
|---|---|
| Orange | Gap: high need, little support (possible desert, possible funding gap, positive gap score) |
| Blue, light to dark | More support: more nonprofits or more grant dollars per resident |
| Teal | High need and much support |
| Gray | Other; light gray = under 500 residents (not classified) |

A black outline marks college areas (students are 30% or more of the people in poverty).

## How to run

```bash
python combined_map.py \
    --view1-tracts tracts_by_type.csv --view1-towns towns_by_type.csv \
    --view2-tracts view2_tracts.csv --view2-towns view2_towns.csv \
    --view3-tracts view3_tracts.csv --view3-towns view3_towns.csv \
    --out combined_map.html
```

| Argument | Meaning |
|---|---|
| `--view1-tracts`, `--view1-towns` | View 1 tables (required) |
| `--view2-tracts`, `--view2-towns` | View 2 tables (optional; without them View 2 shows as "coming soon") |
| `--view3-tracts`, `--view3-towns` | View 3 tables (optional; without them View 3 shows as "coming soon") |
| `--out` | Output HTML file (default `combined_map.html`) |
| `--geo-cache` | Folder for downloaded Census boundary files (default `geo_cache`) |
| `--geojson-dir` | Folder with `tracts.geojson` and `towns.geojson` (each feature has a `geoid` property), to skip the download |
| `--simplify` | Boundary simplification in degrees (default 0.0005, about 50 m) |
| `--mobile` | Phone layout (see below). Use a different `--out`, e.g. `combined_map_mobile.html` |

Boundaries come from the Census Bureau's 2024 cartographic boundary files (tracts and county subdivisions), downloaded on the first run and cached. Packages: pandas, numpy, requests, geopandas. In Colab, upload the script and the tables, then run the command above with `!python`.

When a view's tables are updated (for example, View 2 after recipient geocoding), re-run the script with the new files. Nothing else changes.

### Phone version (for the Demo Day QR code)

`--mobile` builds the same map, with the same data, layers and colors, laid out for a phone:
- A top bar shows what is on the map (level, view, layer). The **Layers** button opens the menu as a bottom sheet.
- Tap an area to see its details in a card (phones have no hover). Tap × to close it.
- The legend is a small tab in the bottom corner. Tap it to open.
- The map opens fitted to Massachusetts.

The computer version is unchanged. To share a page by QR code, it has to be hosted at a public web address; viewers do not need an account.

**Live phone version (Demo Day QR code):** https://pharos-nonprofit-map.netlify.app/ — hosted on Netlify as a single `index.html` (a copy of `combined_map_mobile.html`). To update it after the data changes, rebuild with `--mobile` and use "Drop new files" on the Netlify site. Keep the site name and keep it public, or the QR code on the poster stops working.

## Design notes

- **Boundaries are stored once.** Each area's outline is in the page once, and every layer is just a list of color classes. This keeps the page at about 2 MB with all three views, compared with 25 MB for the two separate View 1 maps.
- The page loads Leaflet and the Esri light gray basemap from the web, so it needs an internet connection to display.
- Water-only tracts (7) have no boundary in the cartographic files and are not drawn.

## Limitations

- The map is built from CSV tables. The Postgres version of the tables can feed the same script once they are exported.
- Same limitations as each view: recipient location as a proxy for where money is used, NTEE codes missing for about 26% of organizations, and quarter cut-offs that put areas near a cut-off on either side (the gap score shows those).

### AI Usage
- AI-C: Used Claude to help design the map layout and color rule, and to write and test `combined_map.py`, including the phone layout (`--mobile`), and to draft this README. I checked the map against the View 1–3 tables, chose the layers with the View 2 and View 3 owners (Menahil Bakhat and Yunho Choi), published the phone version on Netlify, and checked the QR code on a phone.
