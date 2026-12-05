# What drives traffic at Bangkok CCTV cameras? Final pilot results

72 cameras · 25–31 Aug 2026 · 06:00–21:00 · one frame per camera about every 10 minutes · 7,270 camera-hours.
Every number below comes from `analysis/outputs/results.txt`, which `./run_all.sh` reproduces in under a minute.

---

## 1. The question

How does the number of vehicles a camera sees change with **time** (hour, weekday/weekend, weather) and with **place** (junction, lanes, rail stations, schools, offices, malls)?

This is an **exploratory pilot study**. The results are associations, not proven causes.

## 2. What we measured

- **Traffic (count):** vehicles in each frame, counted by the Co-DETR detector, averaged per camera per hour.
  This is a **snapshot count** (vehicles visible on screen), **not a flow** (vehicles passing per hour), and **not a direct measure of congestion**.
- **Estimated road storage occupancy (proxy):** for each direction, (car + 2.5·bus + 2.5·truck) ÷ the estimated number of cars that fit on that stretch of road.
  The capacity was estimated by an AI and then reviewed; it is not a measured road area. Reported **in occupancy points**: 0.10 = 10% of estimated capacity. The typical value is 0.23.
- **Place:** from OpenStreetMap and our own labels: junction or not, lanes, rail stations (BTS/MRT/ARL/Red Line) within 1 km, schools and offices within 500 m, malls within 1 km, bus stops, traffic signals, distance to the center, main road or not.
- **Time:** hour, weekend, observed rain, temperature, PM2.5.

**Scale and interpretation.**
- Counts use **log(vehicles)** (no camera-hour has zero vehicles). A coefficient of "+X%" means the **conditional geometric mean** of vehicles is X% higher, holding the other terms fixed. It is not automatically the change in the arithmetic mean.
- Place variables are standardized: "1 SD" = the typical difference between two cameras, e.g. about 1.3 rail stations or about 1.4 lanes.

## 3. How (plain words)

- **Time effects:** each camera is compared only **with itself** (camera fixed effects).
- **Place effects:** cameras are compared with each other **at the same moment** (time fixed effects).
- **Error bars:** all cameras share the same hours and weather, so we use Driscoll-Kraay (bandwidth 6) or camera-clustered SE. Ordinary SE were about 3× too small.
- **Many tests:** p-values are corrected with Benjamini–Hochberg (BH) within each family of tests, using unrounded p-values.
- **Not significant ≠ no effect.** It means **not enough evidence** with this data.

### Sample size of every model

| Model | Cameras | Camera-hours | Why fewer |
|---|---:|---:|---|
| Vehicle count models (time, place, interactions, school) | 72 | 7,270 | — |
| Incoming occupancy | 69 | 6,964 | 3 cameras have no labeled incoming direction or capacity |
| Outgoing occupancy | 35 | 3,511 | Many cameras show only one direction (one-way roads, far side out of view) |
| Rain placebo (all 7 runs) | 72 | 5,986 | Common sample: hours that have rain data in the real and all shifted series |
| Junction occupancy, medium-confidence capacity only | 44 | 4,440 | Low-confidence capacity cameras removed |

The junction occupancy result therefore describes the **69 cameras with incoming occupancy**, not all 72. On that same 69-camera sample the vehicle-count effects are unchanged: junction +55% (vs +56% on 72), lanes +20% (vs +22%).

## 4. What we found

| # | Finding | Size (95% CI) | How sure |
|---|---|---|---|
| 1 | **Weekends are quieter, mostly in the morning** | −23% overall (−29 to −17); −49% at 07:00, −5% at noon (n.s.) | ✅ Very: the real weekend beats all 20 fake "weekends" |
| 2 | **Weekday traffic peaks at 17:00** | +25% vs each camera's own average (descriptive) | ✅ Very |
| 3 | **Junction cameras: more vehicles and higher occupancy** | +56% vehicles (+21 to +100, 72 cams); occupancy **+0.16 points** (+0.10 to +0.23, 69 cams), about +71% of a typical value | ✅ Strong: BH p ≤ 0.006; holds with medium-confidence capacity only (+0.18), in 100% of ±30% capacity re-draws, and without cams 112/169 |
| 4 | **More lanes → more vehicles, occupancy not clearly higher** | +22% vehicles per SD (+7 to +38); occupancy +0.006 points (−0.018 to +0.030, n.s.) | ✅ Consistent with the occupancy proxy partly adjusting for road size; it does not prove the adjustment is complete |
| 5 | **Near rail stations, the weekday morning rush is smaller** | −5.3% per SD (−8.1 to −2.5). Weekday −6.3% (−8.0 to −4.7); the weekend differs by +4.7 points (+2.3 to +7.2, p < 0.001) | ✅ The weekday/weekend difference is now tested directly. Holds with center/office controls, ceiling control, DK bw 3/6/12. Borderline under two-way clustering with BH (p_bh 0.056). Weaker with a 700 m buffer (−3.1%) and not visible at 500 m (−1.1%, n.s.) |
| 6 | **Wide roads have a smaller evening rush** | −4.3% per SD (−6.8 to −1.7) | ✅ Holds under DK bw 3/6/12; borderline under two-way clustering with BH (p_bh 0.064) |
| 7 | **School areas have a weaker evening rush** | per SD of schools vs noon: −5.6% at 17:00, −7.8% at 18:00, −3.7% at 19:00 | ✅ BH over 14 hours: p_bh 0.0009, 0.0003, 0.030. Controls for rail × hour and lanes × hour |

**Hints only (not significant after correction or not robust):**
- **School 16:00 pick-up bump:** +2.2% (raw p 0.017), but **BH p 0.059**, and 0.124 without cams 112/169. Not established.
- Rail × evening rush: −2.6% (BH p 0.013 with DK), but p_bh 0.27 with two-way clustered SE.
- Junction × evening rush: −2.7% (BH p 0.013 with DK), but p_bh 0.47 with two-way clustered SE.

## 5. What we did NOT find (not enough evidence ≠ no effect)

| Thing | Result |
|---|---|
| Rain | On a common sample of 5,986 camera-hours: real rain −5.2%; rain moved to the 6 other days gives −3.5% to +9.4%. The real value is the most negative of 7, but with only 7 runs the smallest possible rank p-value is 1/7 ≈ 0.14. **We cannot separate rain from day-to-day variation with one week.** |
| Payday (25th / end of month) | not busier than other weekday pairs |
| Schools / offices / malls / rail / bus stops / signals / distance to center (overall level) | no clear level effect after correction (offices +10%, p_bh 0.21, closest) |
| Main road vs smaller road | no clear effect once lanes are included |
| Temperature, PM2.5 | no clear association |
| Darkness | cannot be measured: night is always the same clock hours within one week |

## 6. Robustness checks (all in `analysis/outputs/results.txt`)

| Check | Result |
|---|---|
| Road capacity ±30% at random per camera direction (200 draws) | Junction occupancy +0.15 to +0.20 points (5–95%), significant in **100%** of draws |
| Medium-confidence capacity cameras only (44 cams) | Junction occupancy +0.175 points (+0.08 to +0.27), p_bh 0.003 |
| Without cams 112 and 169 (known wrong road labels) | Weekend −23.6%, junction +51%, lanes +22%, rail × morning −5.7%, lanes × evening −4.4%, school 17:00 p_bh 0.0002. Only school 16:00 changes (p_bh 0.124) |
| Standard errors with BH inside each choice (DK bw 3/6/12, two-way cluster) | Weekend holds everywhere. Rail × morning and lanes × evening hold with DK; under two-way clustering p_bh 0.056 and 0.064. Rail × evening and junction × evening fail two-way clustering |
| Rail buffer 500 / 700 / 1000 m | −1.1% (n.s.) / −3.1% / −4.8% per SD. The effect grows with radius; 1 km was chosen after seeing these (see Appendix A) |
| Common sample with occupancy (69 cams) | Vehicle place effects unchanged |
| Camera selection (72 picked vs 28 not picked) | Similar traffic (9.6 vs 9.1 vehicles, old counts) and rail density; picked cams are more often on arterial roads (68% vs 39%). Weekend effect −23.9% (100 cams) vs −25.2% (72 cams). Static and interaction effects could not be compared, because the 28 dropped cameras have no Co-DETR counts or labels |
| Ceiling / hidden cars | Busy cameras do not explain the rail result (rail × morning −5.3% with busyness × rush controlled) |

## 7. Plot holes: where this could still be wrong

| # | Weak spot | How bad | Status / fix |
|---|---|---|---|
| 1 | **Detector not validated against human counts.** Errors at night, in rain, with occlusion or far vehicles are unknown | 🔴 | Not done. Hand-count ~600 stratified frames; MAE, RMSE and bias by condition; re-run |
| 2 | **Snapshots, not flow or speed.** A jam can show *more* vehicles while *fewer* pass | 🔴 | Speed or flow data; consecutive frames |
| 3 | **Model search (data snooping).** v1 → final, several radii; rail 1 km chosen after seeing 500/700 m. BH does not cover the search | 🔴 | Appendix A lists everything tried. All findings are exploratory; fix hypotheses before new data |
| 4 | **7 days, 1 weekend, one city-wide rain series.** Few independent time events; DK treats the overnight gap (20:00 → 06:00) as adjacent periods | 🔴 | Results are similar for bandwidth 3/6/12, but only more weeks fix this (≈10 for rain) |
| 5 | **Junction may reflect queues at the light, not more demand** | 🟡 | Compare cameras before/after junctions |
| 6 | **Capacity from an AI** (27 of 72 low confidence) | 🟡 | Medium-confidence-only and ±30% tests pass; a systematic bias (e.g. all junction capacities too small) is not ruled out; human check still needed |
| 7 | **OSM incomplete** (about half of schools, few signals); labels wrong for cams 112 and 169 | 🟡 | Results without 112/169 reported; labels still need redrawing; official school/BMA lists |
| 8 | **Camera selection** | 🟢 | Weekend effect unchanged; static effects not testable for the dropped cameras |
| 9 | **Pattern ≠ cause** | 🔴 for causal claims | Use "associated with" only |

## 8. The story (for the presentation)

> Using still images from 72 Bangkok CCTV cameras over one week, we built a pipeline that turns photos into vehicle counts and an estimated road-occupancy proxy, linked to time, weather and location.
>
> The time patterns are clear. Weekends have about 23% fewer vehicles than weekdays, and the gap is largest in the early morning, which fits a much smaller weekend commute. Weekday traffic peaks at 17:00.
>
> Location is associated with traffic in specific ways. Junction cameras see more vehicles and higher occupancy. Wider roads see more vehicles but a smaller evening rush. Cameras near rail stations have a smaller weekday morning rush, a pattern that fits commuters using the train but does not prove it. School areas have a weaker evening rush.
>
> Rain, payday and most points of interest showed no reliable association; one week is not enough to detect them.
>
> These are exploratory associations from a pilot, not causes. Counts from still images measure how many vehicles are visible, not how fast traffic moves, and the detector still needs human validation. The pipeline is reproducible and can test these hypotheses properly on more weeks and more cameras.

---

## Appendix A: everything we tried (to make the data-snooping risk visible)

| Version | Outcome / data | What was tried |
|---|---|---|
| v1 | YOLO+RF-DETR mean, 100 cams | 7 models (pooled, FE, RE, Mundlak, mixed, Poisson), 6 interactions, 9 robustness rounds |
| v2 | Co-DETR, 76 cams | Same pipeline as v1 |
| v3 | Co-DETR, 72 cams | +rail 500/700/1000 m, distance, road type, lanes, bus stops, signals, clean malls, payday, 5 interactions |
| final | Co-DETR, 72 cams, log(vehicles), standardized | Rail 1 km chosen **after** seeing v3; 4 interactions; checks in §6 |
| review 2 | same data | BH for school × hour, common-sample rain placebo, rail × morning × weekend, buffer, capacity-confidence and label checks (no new hypotheses) |

## Appendix B: fixes made after the external reviews

| Review point | Fix |
|---|---|
| log(1+Y) read as % of Y | log(vehicles); "%" now described as change in the conditional geometric mean |
| Occupancy wording | Renamed "estimated road storage occupancy proxy"; no claim that it fully removes road size |
| Sample sizes differ between models | Table in §3 with cameras and camera-hours per model and the reason; common-sample check |
| School × hour without correction | BH over the 14 hours, unrounded p-values; 16:00 bump downgraded to a hint |
| Rain placebo on different samples | All 7 runs on one common sample (5,986 camera-hours) |
| Rail weekday vs weekend not tested | Triple interaction rail × morning rush × weekend with lower-order terms; buffer sensitivity |
| Alternative SE without correction | BH inside each SE choice |
| Capacity uncertainty | ±30% random test plus medium-confidence-only re-run |
| Wrong labels on cams 112, 169 | Key results re-run without them (labels themselves not yet redrawn) |
| Overstated text | "Commute disappears" → "much smaller weekend commute"; associations only |
| Reproducibility | Whole repository: scraping, pixel health check, DuckLake, analysis, dashboard; `./run_all.sh` from a fresh clone gives identical results. GPU detection steps documented with outputs committed |
| Detector validation | **Not done.** Needs human counts (§7 #1) |

## Sources for literature checks

- Rail and car use: [CARB 2025 policy brief](https://ww2.arb.ca.gov/sites/default/files/2025-09/Residential%20Transit%20Access%20-%202025%20Policy%20Brief.pdf), [UC review on causation](https://escholarship.org/content/qt5bd1w6n1/qt5bd1w6n1.pdf)
- School traffic: [UC Irvine working paper](https://escholarship.org/content/qt69h09913/qt69h09913.pdf?t=rkmczg), [UCLA shifting PM peak](https://www.its.ucla.edu/publication/peaked-too-soon), [Samsen Road school jams](https://thethaiger.com/news/national/major-traffic-jams-hit-samsen-road-as-schools-reopen-in-bangkok)
- Bangkok peaks: [Bangkok Post](https://bangkokpost.com/life/travel/1851724/jam-packed-bangkok)
- Image counts vs density: [camera-based density estimation](https://arxiv.org/abs/2111.00941v1)
