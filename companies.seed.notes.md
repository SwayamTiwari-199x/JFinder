# Starter company list — how it was built

Verified **2026-11-28**. Every board in `companies.seed.toml` was queried live and
returned at least one posting that is both an internship and located in India.

## Method

1. **Common Crawl index** (`CC-MAIN-2026-47`) enumerated every
   `boards.greenhouse.io/*` and `jobs.lever.co/*` URL it has crawled.
   1,777 unique Greenhouse tokens were recovered.
2. Each token was checked against the public board API
   (`boards-api.greenhouse.io/v1/boards/<token>/jobs`), then filtered with the
   app's own adapters (`fetch_greenhouse`), so the counts below are what JFinder
   will actually see — India location **and** an intern title.

## Results

| | |
|---|---|
| Greenhouse tokens found | 1,777 |
| Valid boards (HTTP 200) | 1,362 |
| Boards with India internships | **15** |
| Lever tokens found | 0 |
| Workday boards verified | 0 |

All 15 shipped boards are Greenhouse. They are ordinary employers, not an
India-only list, because the filter is the posting's location, not the company.

## What was deliberately left out

- **Workday.** Eight real Workday tenants were found on employers' careers pages
  (Accenture, Citi, Intel, Mastercard, Micron, Target, BrowserStack, Workday
  itself), but `myworkdayjobs.com` answered **HTTP 429** for every one, even when
  probed one at a time with a 4-second gap. Not shipped rather than shipped
  unverified. Re-check later with the command below.
- **Lever.** The Common Crawl index held only one Lever URL, so there was nothing
  to verify.
- **Guessed tokens.** 85 hand-guessed Greenhouse/Lever tokens were tried first;
  84 returned 404. Guessing does not work — board tokens are not derivable from
  company names.
- **Boards with zero India internships today.** Razorpay's real board
  (`razorpaysoftwareprivatelimited`) is live but had none at check time. Boards
  come and go; this is a snapshot, not a promise.

## Re-verifying or extending

```python
import httpx
from jfinder.ingest.greenhouse import fetch_greenhouse

with httpx.Client(timeout=30, follow_redirects=True) as http:
    print(len(fetch_greenhouse("groww", http)))   # India internships, not total jobs
```

To extend the list, page through the Common Crawl index:

```
https://index.commoncrawl.org/CC-MAIN-2026-47-index?url=boards.greenhouse.io/*&output=json&fl=url&page=0
```

`showNumPages=true` reports how many pages exist. Extract the token from each URL
and check it as above.

## Known limits

- This is a snapshot. A board that is empty today may have internships next week,
  and vice versa. `/refresh` re-reads them live each time.
- Coverage is thin: 15 employers is a starting point, not a job market. Adding
  Workday tenants and an Adzuna key (both free) widens it the most.
