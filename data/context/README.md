# Context data — Bangkok, 25–31 Aug 2026

Extra data gathered to explain the CCTV traffic counts: weather, air quality, special events, and places (schools, offices, malls).

- **Time window:** 25 Aug 2026 (Tue) → 31 Aug 2026 (Mon)
- **CCTV hours:** 06:00–21:00. Every time-based file has an `in_cctv_hours` column (1 = inside those hours).
- **Time zone:** all times are Bangkok local time (UTC+7).

## Which weather file to use?

| Question | Use this | Why |
|---|---|---|
| "Was it raining at this hour?" | `rain_observed_hourly.csv` | Real observations from 8 stations + 2 airports, one row per hour |
| Temperature, wind, rain amount at a place | `weather_stations_observed.csv` | Real measurements by the Thai Meteorological Department |
| PM2.5 / smooth values at any location | `weather_grid_hourly.csv` | Model data. **Do not trust its rain** (see warning in section 1) |

Most accurate → least accurate for rain: **station gauges / airport METAR → grid model.**

## Files at a glance

| File | Rows | What it is | Source |
|---|---|---|---|
| `rain_observed_hourly.csv` | 168 | Was rain observed anywhere in Bangkok, per hour | Built from the 2 files below |
| `weather_stations_observed.csv` | 851 | Real observations from 8 TMD weather stations | Thai Meteorological Department SYNOP, via Ogimet |
| `weather_airports_observed.csv` | 672 | Real observed weather at 2 airports, every 30 min | Iowa Environmental Mesonet (METAR) |
| `weather_grid_hourly.csv` | 9,408 | Hourly weather + PM2.5/PM10 on a grid over Bangkok and nearby (model) | Open-Meteo |
| `events_2026-08-25_31.csv` | 17 | Holidays, events, roadworks, protests, etc. that week | Web research (news, official calendars) |
| `places_bangkok.csv` | 2,878 | Schools, offices, malls with lat/long | OpenStreetMap (Overpass API) |
| `places_dropped.csv` | 369 | Places removed during cleaning, with reason | OpenStreetMap (Overpass API) |
| `reference_counts.md` | — | Official counts, used to check how complete the OSM list is | Government + news sources |

---

## 0a. `rain_observed_hourly.csv` — was it raining? (best for joining with CCTV)

**How:** For each hour (168 hours = 7 days × 24 hours):
- Count TMD stations that reported rain that hour (from `weather_stations_observed.csv`, column `raining_now`).
- Add the two airports (METAR). An airport counts if either its :00 or its :30 report shows rain.

**Columns:**

| Column | Meaning |
|---|---|
| `datetime`, `in_cctv_hours` | Local hour |
| `stations_reporting` | How many TMD stations said yes or no about rain that hour |
| `stations_raining` | How many of them saw rain |
| `raining_station_ids` | Which stations (match `station` in the stations file) |
| `max_rain_1h_mm` | Biggest 1-hour rain amount from any station (empty = no hourly amount sent) |
| `metar_VTBD_raining`, `metar_VTBS_raining` | Rain at Don Mueang / Suvarnabhumi airport (0/1) |
| `rain_sources` | Total number of sources that saw rain |
| `any_rain_observed` | 1 if any source saw rain |

**Result:** 36 of the 112 CCTV hours (06:00–21:00) had rain somewhere. Most of it fell on 28–31 Aug, in the afternoon and evening. 31 Aug was the wettest day (12 CCTV hours).

**⚠️ Note:** "Somewhere in Bangkok" is not "at this camera". Thai storms are local. For one camera, look at `raining_station_ids` and pick the closest station.

---

## 0b. `weather_stations_observed.csv` — real TMD weather stations

**Where from:** The Thai Meteorological Department (TMD) sends **SYNOP** reports to the World Meteorological Organization (WMO). SYNOP is the standard coded weather message. We downloaded the raw messages from the [Ogimet](https://www.ogimet.com/) archive (`/cgi-bin/getsynop`), then decoded them with the [`pymetdecoder`](https://pypi.org/project/pymetdecoder/) Python library.

**Stations (WMO number):**

| ID | Place | Reports |
|---|---|---|
| 48455 | Bangkok (central) | Every hour |
| 48453 | Bang Na | Every hour |
| 48419 | Pathum Thani | Every hour |
| 48420 | Samut Prakan | Every hour |
| 48456 | Don Mueang airport | Every 3 hours |
| 48429 | Suvarnabhumi airport | Every 3 hours |
| 48454 | Bangkok | Every 3 hours, daytime only |
| 48457 | Bangkok Pilot (Gulf, near the river mouth) | Every 3 hours, daytime only |

Station names and positions come from the Meteostat station list.

**How:**
1. Downloaded 25–31 Aug for each station (times in UTC, converted to Bangkok time).
2. Skipped 42 empty reports (`NIL` = the station sent nothing).
3. Decoded each report and kept the raw message in `raw_synop`, so you can check any row by hand.
4. Humidity is computed from temperature and dew point (Magnus formula).

**Columns:**

| Column | Meaning |
|---|---|
| `station`, `name`, `lat`, `lon` | Station |
| `datetime` (local), `utc`, `in_cctv_hours` | Time |
| `temp_c`, `dewpoint_c`, `humidity_pct` | Temperature, dew point, humidity |
| `wind_dir_deg`, `wind_ms` | Wind direction (degrees) and speed (m/s) |
| `pressure_msl_hpa` | Pressure at sea level |
| `visibility_km`, `cloud_okta` | Visibility, cloud cover (0–8) |
| `weather_code`, `weather_table`, `weather_text` | What the observer saw (WMO code table 4677, e.g. 95 = thunderstorm with rain) |
| `raining_now` | 1 = raining, 0 = not, empty = unknown |
| `rain_mm`, `rain_period_h` | Rain amount and how many hours it covers (1, 3, 6, 12 or 24) |
| `rain_1h_mm` | Same amount, only when the period is 1 hour |
| `rain_24h_mm` | Rain in the last 24 hours, when the station sends it |
| `raw_synop` | The original coded message |

**⚠️ Notes:**
- Hourly rain amounts are **not sent every hour**. Only about 70 of 168 hours have a 1-hour amount. Empty means "not reported", not "0 mm".
- `weather_code` (what the observer saw) only comes every 3 hours from staffed stations.

**Why not Meteostat?** We checked it. Its rain column comes from a **forecast model** (`dwd_mosmix`), not from a gauge. So we did not use it.

---

## 1. `weather_grid_hourly.csv` — weather grid

**Where from:** [Open-Meteo](https://open-meteo.com/)
- Weather: Historical Forecast API (`historical-forecast-api.open-meteo.com`)
- Air quality: Air Quality API (`air-quality-api.open-meteo.com`), based on CAMS (Copernicus) models

**How:**
- A 7 × 8 grid of points, 0.1° apart (about 11 km): lat 13.5–14.1, lon 100.2–100.9. This covers Bangkok plus Nonthaburi, Pathum Thani, Samut Prakan and Samut Sakhon.
- 56 points × 24 hours × 7 days = 9,408 rows.
- One API call per point, then weather and air quality are joined on (point, hour).
- `weather_code` is turned into plain text in `weather_text` (WMO codes, e.g. 61 = "light rain").

**Columns:**

| Column | Meaning | Unit |
|---|---|---|
| `grid_lat`, `grid_lon` | Grid point | degrees |
| `datetime` | Hour start, local time | `YYYY-MM-DD HH:MM` |
| `in_cctv_hours` | 1 if 06:00–21:00 | 0/1 |
| `temperature_2m` | Air temperature | °C |
| `relative_humidity_2m` | Humidity | % |
| `precipitation`, `rain` | Rain in that hour | mm |
| `weather_code`, `weather_text` | Weather type (WMO code) | — |
| `cloud_cover` | Cloud cover | % |
| `wind_speed_10m`, `wind_gusts_10m` | Wind | km/h |
| `visibility` | Visibility | m |
| `pm2_5`, `pm10` | Fine dust | µg/m³ |

**⚠️ Warning: the rain in this file is not reliable.** This is **model data**, not a sensor reading. We checked it against real rain gauges (section 0b above):
- The model says it rained in about **20–22 hours** at each station location. The gauges saw only **0–8 wet hours**.
- It shows light rain almost every day. The real rain came as a few short, strong storms (mainly 28–31 Aug, in the afternoon or evening).
- It also misses peaks. The gauge at Pathum Thani recorded **41 mm in 1 hour** (28 Aug 18:00). The model gave about 20 mm for that whole day.

Temperature, humidity and PM2.5 from the model are fine to use. The hottest hour matches the stations (13:00 vs 14:00).

---

## 2. `weather_airports_observed.csv` — real airport observations

**Where from:** [Iowa Environmental Mesonet (IEM) ASOS/METAR archive](https://mesonet.agron.iastate.edu/request/download.phtml)

**How:**
- Downloaded METAR reports (the standard airport weather reports) for 2 stations in one request:
  - **VTBD** — Don Mueang Airport (north Bangkok)
  - **VTBS** — Suvarnabhumi Airport (east Bangkok)
- Both airports report every 30 minutes → 2 × 48 × 7 = 672 rows.
- Converted UTC → Bangkok time.
- Decoded weather codes into simple flags: `raining`, `thunder`.

**Columns:**

| Column | Meaning |
|---|---|
| `station`, `name`, `lat`, `lon` | Airport |
| `datetime`, `in_cctv_hours` | Local hour |
| `temp_c`, `humidity_pct` | Temperature (°C), humidity (%) |
| `wind_knots` | Wind speed (knots) |
| `visibility_km` | Visibility (km) |
| `weather_codes` | Raw METAR codes (e.g. `RA` = rain, `TS` = thunderstorm, `-`/`+` = light/heavy) |
| `raining`, `thunder` | 0/1 flags from the codes |
| `cloud_low`, `cloud_base_ft` | Lowest cloud layer (FEW/SCT/BKN/OVC) and its height (ft) |

**Why it matters:** This is what was really measured. It is the best answer to "was it raining at that time?"

**⚠️ Note:** Only 2 points, both at the edge of the city. Rain in the center can differ.

---

## 3. `events_2026-08-25_31.csv` — special things that week

**Where from:** Web research. Each row has its own `source_url`.
- Thai public holiday calendars
- News sites
- Official pages (BMA, police, event organizers)

**How:**
- Searched for holidays, big events, concerts, sports, protests, roadworks, school terms and storms for 25–31 Aug 2026.
- Each item got a `traffic_impact` guess and a `confidence` level.

**Columns:** `date_start`, `date_end`, `time_if_known`, `category`, `title`, `area_or_venue`, `lat`, `lon`, `traffic_impact`, `confidence`, `source_url`, `notes`

**Key fact:** There is **no public holiday** that week. All 7 days are normal days (5 workdays + the weekend of 29–30 Aug).

**⚠️ Note:** Hand-collected. Some items are low confidence. Check `confidence` and `source_url` before you use a row.

---

## 4. `places_bangkok.csv` — schools, offices, malls

**Where from:** [OpenStreetMap](https://www.openstreetmap.org/) via the [Overpass API](https://overpass-api.de/) (main server).

**How:**
1. Ran one Overpass query inside the Bangkok boundary for:
   - **School:** `amenity=school|kindergarten|college|university`
   - **Office:** `office=*` (company, government, etc.) and `building=office`
   - **Mall:** `shop=mall|department_store`
2. For areas (buildings drawn as shapes), used the center point as lat/long.
3. Cleaning:
   - Removed places with **no name** (318).
   - Removed **duplicates**: the same name within 300 m (40). Example: a school drawn as both a point and a shape.
   - Removed "schools" that are really tutoring centers (8).
   - All removed rows go to `places_dropped.csv` with a `reason`.
4. Checked by eye on a map (the Streamlit app in `places_app/`).

**Counts:**

| Group | Rows |
|---|---|
| School | 904 |
| Office | 1,744 |
| Mall | 260 |
| **Total** | **2,878** |

**Columns:** `group`, `type` (the OSM tag value), `name`, `name_th`, `name_en`, `lat`, `lon`, `osm_id`, `osm_url` (click to check on OSM), `operator`, `levels`, `street`, `website`

**⚠️ Warnings (important):**
- **OSM is not complete.** Bangkok has about **1,477 schools** officially (see `reference_counts.md`), but OSM has about **670 schools** (plus kindergartens, colleges and universities, which brings the school group to 904). So **about half of the schools are missing.**
- Places are dense in the city center and sparse outside. Part of this is real, and part is because OSM volunteers map the center more.
- Some "malls" are really small shops tagged `department_store` (for example, a 7-Eleven). Filter by `type` if needed.
- Offices are the least complete group. Many small company offices are not mapped.

---

## 5. `places_dropped.csv`

Same columns as `places_bangkok.csv`, plus `reason` (`no name`, `duplicate within 300 m`, or `not a formal school ...`). Kept so you can check that nothing important was thrown away.

---

## 6. `reference_counts.md`

Official numbers (BMA, Ministry of Education, news) for how many schools and malls Bangkok really has. Use these to judge how complete the OSM data is. Each number has a year, a confidence level and a source link.

---

## Sources we tried that did not work

| Source | Problem |
|---|---|
| Air4Thai (Thai Pollution Control Dept.) | Has no hourly history for Aug 2026. Its HTTPS was also broken (missing certificate), which we fixed locally. |
| Overpass mirror servers | Errors / timeouts. Used the main server instead. |

## How to re-run

The scripts are in `.scratchpad/context/` (not in git):

```bash
cd /home/ray/Chula/CCTV/.scratchpad/context
python fetch_weather.py    # weather_grid_hourly.csv + weather_airports_observed.csv
python fetch_places.py     # places_bangkok.csv + places_dropped.csv
```

Real station data (scripts in `.scratchpad/realweather/`, needs `uv`):

```bash
cd /home/ray/Chula/CCTV/.scratchpad/realweather
uv run python decode.py        # weather_stations_observed.csv (from the saved synop_*.txt files)
uv run python hourly_rain.py   # rain_observed_hourly.csv
uv run python check.py         # prints all cross-checks
```

Only the Python standard library is needed. No extra packages.

The events file and `reference_counts.md` were made by hand-guided web research, so there is no script for them.

## Map viewer

```bash
cd /home/ray/Chula/CCTV/places_app
uv run streamlit run app.py
```

It shows schools, offices, malls and the 100 CCTV cameras on a map, with an area ring around each camera.

## Licenses

- **OpenStreetMap data:** © OpenStreetMap contributors, [ODbL](https://opendatacommons.org/licenses/odbl/). If you share it, you must credit "© OpenStreetMap contributors".
- **Open-Meteo:** [CC BY 4.0](https://open-meteo.com/en/license). Credit "Weather data by Open-Meteo.com". The air quality data also comes from CAMS (Copernicus).
- **IEM / METAR:** Public data. Credit the Iowa Environmental Mesonet.
- **TMD SYNOP:** WMO data exchanged freely between countries. Credit "Thai Meteorological Department, via Ogimet".

## Checks we ran (all passed)

| Check | Result |
|---|---|
| Same airport, same hour: SYNOP vs METAR temperature | Don Mueang off by 0.26 °C on average, Suvarnabhumi by 0.51 °C. So the decoding and time zones are right. |
| Hottest hour of the day | Stations 14:00, model 13:00. So times are local. |
| Value ranges | Temperature 24–35.5 °C, humidity 40–98 %, wind ≤ 8.7 m/s, pressure 1004–1012 hPa. All normal for August. |
| Largest 1-hour rain (41 mm) | Checked in the raw message. Temperature fell from 32 to 25 °C at the same time, so it was a real storm. |
| Airport rain vs nearby gauge | When the gauge saw rain, the airport METAR saw it too: 3 of 3 hours at Bang Na/VTBS, 6 of 9 hours at Bangkok/VTBD. |
| Model rain vs gauge | **Failed.** The model rains far too often (see section 1). This is why the observed files exist. |
