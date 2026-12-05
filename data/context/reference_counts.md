# Reference counts: Bangkok schools and malls

For sanity-checking map datasets (e.g. OSM POI counts). Counts below are only those I could confirm; gaps are marked.

## Schools in Bangkok

| Group | Count | Year | Confidence | Source |
|---|---|---|---|---|
| BMA schools (สังกัดกรุงเทพมหานคร, run by BMA Education Office) | 437 | Academic year 2566-2567 (2023-2024) | high | The Standard, 27 Nov 2023: https://thestandard.co/2024-semester-open-education-development/ ; BMA education data PDF (data as of 14 Nov 2567) cited in search results: https://webportal.bangkok.go.th/user_files/116/2087937271673596812dd081.06837638.pdf (PDF could not be text-extracted by me) |
| Private schools (สช. / OPEC) | ~683 | 2566 (2023) | low | MOE table t1_2566 seen only as search snippet: https://catalog.moe.go.th/dataset/4f25479f-1558-4da3-aab1-9c3cc998409b/resource/c97f97bc-7abd-43aa-ad4c-b4fa253ebc79/download/t1_2566.pdf (could not open; column labels unclear) |
| OBEC government schools (สพฐ.) | ~159 | 2566 (2023) | low | same MOE t1_2566 snippet as above |
| Vocational (สอศ. / OVEC) | ~81 | 2566 (2023) | low | same MOE t1_2566 snippet as above |
| All institutions, all agencies | ~1,477 | 2566 (2023) | low | same snippet; NSO Statistical Yearbook 2025 table (scrambled text) https://www.nso.go.th/public/e-book/Statistical-Yearbook/SYB-2025/173/ |
| Universities / higher education | not found | - | - | - |

Notes:
- The authoritative table is MOE "Educational Statistics 2567 (2024)", Table 1 (institutions by agency, Bangkok vs regions): https://www.moe.go.th/wp-content/uploads/2025/09/138-AW-ES24-e-Book.pdf . It is an image/compressed PDF I could not read. A machine-readable CSV exists: https://catalog.moe.go.th/dataset/4f25479f-1558-4da3-aab1-9c3cc998409b/resource/24768c3c-8a5e-4b35-8e9c-91a74b0182b9/download/t1_2567.csv (redirect loop for my fetcher; try in a browser).
- The "all institutions" total includes kindergartens, special/non-formal and religious schools, so it will be higher than a "school" POI count.
- Rough expectation for a map: about 437 (BMA) + ~160 (OBEC) + ~680 (private) = ~1,280 K-12 schools, plus vocational colleges and universities. Treat as order-of-magnitude until the MOE 2567 table is checked.

## Shopping malls / department stores in Bangkok

| Measure | Count | Year | Confidence | Source |
|---|---|---|---|---|
| Wikipedia "List of shopping malls in Bangkok" entries (malls + department stores, mixed) | ~84 | page as fetched Dec 2026 | low-medium | https://en.wikipedia.org/wiki/List_of_shopping_malls_in_Bangkok |
| Department stores, whole Thailand (Central, Robinson, The Mall only) | 83 | 2023 | low (seen in search snippet, not opened) | https://www.statista.com/statistics/1105694/thailand-number-of-department-stores |
| Business listings tagged "shopping mall" in Bangkok (directory count, includes small retail) | 2,487 | n/a | low, not a mall inventory | https://poidata.io/index.php/report/shopping-mall/thailand (search snippet only) |

Notes:
- No official government count of Bangkok malls was found. Property consultants (Knight Frank, Colliers, CBRE) report retail space in sq m, not mall counts. Knight Frank 1H2025 report: https://content.knightfrank.com/research/2759/documents/en/bangkok-retail-market-1h-2025-12428.pdf (could not extract text).
- For a map check (my own estimate, unsourced): the Wikipedia list (~84) is a floor for large malls/department stores; a count many times higher likely includes community malls, markets or small plazas.
