# What drives traffic at Bangkok CCTV cameras? Final pilot results

72 cameras · 25–31 Aug 2026 · 06:00–21:00 · one frame per camera about every 10 minutes · 7,270 camera-hours.
Every number below comes from `pipeline/outputs/results.txt`, which `pipeline/run.py` reproduces in about 15 s.

---

## 1. The question

How does the number of vehicles a camera sees change with **time** (hour, weekday/weekend, weather) and with **place** (junction, lanes, rail stations, schools, offices, malls)?

This is an **exploratory pilot study**. The results are associations, not proven causes.

## 2. What we measured

- **Traffic (count):** vehicles in each frame, counted by the Co-DETR detector, averaged per camera per hour.
  This is a **snapshot count** (cars on screen), **not a flow** (cars passing per hour), and **not a direct measure of jams**.
- **Occupancy (congestion proxy):** for each direction, (car + 2.5·bus + 2.5·truck) ÷ how many cars fit on that road.
  "How many fit" was estimated by an AI, then reviewed. Occupancy is reported **in occupancy points**: 0.10 = 10% of the road's capacity.
  The typical occupancy is 0.23.
- **Place:** from OpenStreetMap and our own labels.
  - Junction or not
  - Lanes
  - Rail stations (BTS/MRT/ARL/Red Line) within 1 km
  - Schools and offices within 500 m
  - Malls within 1 km
  - Bus stops, traffic signals, distance to the center, main road or not
- **Time:** hour, weekend, observed rain, temperature, PM2.5.

**Scale.**
- Counts use **log(vehicles)**. No hour has zero vehicles, so "+X%" really means "+X% vehicles".
- Place variables are standardized: "1 step" (1 SD) = the typical difference between two cameras, e.g. about 1.3 rail stations or about 1.4 lanes.

## 3. How (plain words)

- **Time effects:** each camera is compared only **with itself** (camera fixed effects).
- **Place effects:** cameras are compared with each other **at the same moment** (time fixed effects).
- **Honest error bars:** all cameras share the same hours and weather, so we use Driscoll-Kraay or camera-clustered SE. Normal SE were about 3× too small.
- **Many tests:** p-values are corrected with Benjamini–Hochberg (BH).
- **Not significant ≠ no effect.** It means **not enough evidence** with this data.

## 4. What we found

| # | Finding | Size (95% CI) | How sure |
|---|---|---|---|
| 1 | **Weekends are quieter**, mostly in the morning commute | −23% overall (−29 to −17); −49% at 7am, −5% at noon (not significant) | ✅ Very: the real weekend beats all 20 fake "weekends" |
| 2 | **Weekday traffic peaks at 17:00** | +25% vs the camera's own average | ✅ Very |
| 3 | **Junction cameras: more cars and a fuller road** | +56% vehicles (+21 to +100); occupancy **+0.16 points** (+0.10 to +0.23), i.e. about **+71%** of a typical road | ✅ Strong (BH p ≤ 0.006); holds in 100% of capacity re-draws (§6) |
| 4 | **More lanes → more cars, but not a fuller road** | +22% vehicles per step (+7 to +38); occupancy +0.006 (n.s.) | ✅ As expected; confirms that occupancy removes road size |
| 5 | **Near rail stations, the morning rush is smaller** | −5.3% per step (−8.1 to −2.5) | ✅ Passes every check: center/office controls, weekday −6.3% vs weekend −1.8%, ceiling, all SE choices |
| 6 | **Wide roads have a smaller evening spike** | −4.3% per step (−6.8 to −1.7) | ✅ Holds under all SE choices |
| 7 | **School areas: bump at 4 pm, weaker evening rush** | per step of schools vs noon: +2.2% at 16:00 (p 0.017); −5.6% at 17:00, −7.8% at 18:00 (p < 0.001) | ✅ Controls for rail × hour and lanes × hour |

**Weaker (not robust):**
- Rail × evening rush: −2.6%, BH p 0.013, but p 0.22 with two-way clustered SE.
- Junction × evening rush: −2.7%, BH p 0.013, but p 0.47 with two-way clustered SE.

Treat both as hints only.

## 5. What we did NOT find (not enough evidence ≠ no effect)

| Thing | Result |
|---|---|
| Rain | −4.3% (p 0.04), but rain moved to other days gives −6.1% to +11.6%. **We can't tell rain apart from day-to-day noise.** |
| Payday (25th / end of month) | not busier than other weekday pairs (3rd of 10) |
| Schools / offices / malls / rail / bus stops / signals / distance to center (overall level) | no clear level effect after correction (offices +10%, p 0.06, closest) |
| Main road vs smaller road | no clear effect once lanes are known |
| Temperature, PM2.5 | no clear effect |
| Darkness | can't be measured: night is always the same clock hours within one week |

## 6. Robustness checks (all in `pipeline/outputs/results.txt`)

| Check | Result |
|---|---|
| Road capacity ±30% at random for each camera direction (200 draws) | Junction occupancy +0.15 to +0.20 points, significant in **100%** of draws. Lanes and rail stay small. |
| Standard errors (DK bandwidth 3/6/12, two-way cluster) | Weekend, rail × morning, lanes × evening hold in all. Rail × evening and junction × evening fail two-way clustering. |
| Camera selection (72 picked vs 28 not picked) | Similar traffic (9.6 vs 9.1 vehicles, old counts) and similar rail density. Picked cams are more often on arterial roads (68% vs 39%) and a bit farther from rail. The weekend effect is the same: −23.9% (100 cams) vs −25.2% (72 cams). |
| Ceiling / hidden cars | Busy cameras don't explain the rail result (rail × morning −5.3% with busyness × rush controlled). |

## 7. Plot holes: where this could still be wrong

| # | Weak spot | How bad | Fix |
|---|---|---|---|
| 1 | **Detector not validated by humans.** No ground-truth counts yet (plan 4.5), so night/rain/occlusion errors are unknown. | 🔴 | Hand-count ~600 stratified frames; measure count MAE/RMSE by condition; re-run with the error in mind |
| 2 | **Snapshots, not flow.** A jam shows *more* cars while *fewer* pass. | 🔴 | Speed or flow data; consecutive frames |
| 3 | **We looked many times** (v1 → final, several radii; rail 1 km chosen after seeing 500 m). BH does not cover the model search. | 🔴 | Appendix A lists everything tried. Fix hypotheses **before** new data. |
| 4 | **7 days, 1 weekend, one city-wide rain series** | 🔴 | More weeks (≈10 for rain) |
| 5 | **Junction may be queues at the light, not demand** | 🟡 | Compare cameras before/after junctions |
| 6 | **Capacity from an AI** (27 of 72 low confidence) | 🟡 | Reviewed, and ±30% tested (§6); humans should still check the low-confidence ones |
| 7 | **OSM incomplete** (about half of schools, few signals); labels wrong for cams 112 and 169 | 🟡 | Official school/BMA lists; redraw the 2 labels |
| 8 | **Camera selection** | 🟢 | Tested (§6): little effect on the main time result |
| 9 | **Pattern ≠ cause** | 🔴 for causal claims | Say "associated with" only |

## 8. The story (for the presentation)

> Using still images from 72 Bangkok CCTV cameras over one week, we built a pipeline that turns photos into vehicle counts and a road-occupancy proxy, linked to time, weather and location.
>
> The time patterns are clear. Weekends are about 23% quieter, mostly because the morning commute disappears, and weekday traffic peaks at 17:00.
>
> Location matters in specific ways. Junction cameras see more cars and fuller roads. Wider roads see more cars but a smaller evening spike. Cameras near rail stations have a smaller weekday morning rush, which fits commuters taking the train. School areas show a bump at 4 pm and a weaker evening rush.
>
> Rain, payday and most points of interest showed no reliable association. One week is not enough to see them.
>
> These are associations from a pilot, not causes. Counts from still images measure how many cars are visible, not how fast traffic moves. The detector still needs human validation. The pipeline is reproducible, and it can test these hypotheses properly on more weeks and more cameras.

---

## Appendix A: everything we tried (to make the data-snooping risk visible)

| Version | Outcome / data | What was tried |
|---|---|---|
| v1 | YOLO+RF-DETR mean, 100 cams | 7 models (pooled, FE, RE, Mundlak, mixed, Poisson), 6 interactions, 9 robustness rounds |
| v2 | Co-DETR, 76 cams | Same pipeline as v1 |
| v3 | Co-DETR, 72 cams | +rail 500/700/1000 m, distance, road type, lanes, bus stops, signals, clean malls, payday, 5 interactions |
| final | Co-DETR, 72 cams, log(vehicles), standardized | Rail 1 km chosen **after** seeing v3; 4 interactions; checks in §6 |

## Appendix B: fixes made after the external review

| Review point | Fix |
|---|---|
| log(1+Y) read as % of Y | Counts now use log(vehicles) (no zeros), so % is exact. Occupancy is reported in points. Junction occupancy was **understated** before (+14% → really about +71% of a typical road). |
| Error text inside a results file | All results regenerated by one script; old files moved to `archive_before_review/` |
| 76 vs 72 cameras in figures | All figures redrawn from the final 72-camera data (`pipeline/outputs/fig1`–`fig5`) |
| Hard-coded paths / not reproducible | `pipeline/` is self-contained: inputs, relative paths, `pyproject.toml` + `uv.lock`, README with data dictionary. Re-run in a fresh copy gives identical results. |
| Capacity uncertainty | ±30% random sensitivity test (§6) |
| Selection bias | Picked vs not-picked comparison (§6) |
| No effect vs insufficient evidence | Wording fixed (§3, §5); confidence intervals reported |
| Detector validation | **Not done yet.** Needs human counts (§7 #1) |

## Sources for literature checks

- Rail and car use: [CARB 2025 policy brief](https://ww2.arb.ca.gov/sites/default/files/2025-09/Residential%20Transit%20Access%20-%202025%20Policy%20Brief.pdf), [UC review on causation](https://escholarship.org/content/qt5bd1w6n1/qt5bd1w6n1.pdf)
- School traffic: [UC Irvine working paper](https://escholarship.org/content/qt69h09913/qt69h09913.pdf?t=rkmczg), [UCLA shifting PM peak](https://www.its.ucla.edu/publication/peaked-too-soon), [Samsen Road school jams](https://thethaiger.com/news/national/major-traffic-jams-hit-samsen-road-as-schools-reopen-in-bangkok)
- Bangkok peaks: [Bangkok Post](https://bangkokpost.com/life/travel/1851724/jam-packed-bangkok)
- Image counts vs density: [camera-based density estimation](https://arxiv.org/abs/2111.00941v1)
