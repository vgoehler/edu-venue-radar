# Digital Education Venue Radar

Keeps track of conferences on digital education, AI in education, computing education and the Scholarship of Teaching and Learning. It publishes one page through GitHub Pages, grouped by conference year and continent, with every call of an edition (workshops, papers, special sessions, ...), its deadline, the organizer, the ICORE rank and the languages a contribution may be written in.

The radar lists venues and nothing else. Which venue suits which project is decided elsewhere, by whoever uses the list.

## Idea

- `registry.yaml` holds what a person has confirmed: per series the organizer, topics, ICORE acronym, URL pattern, submission, talk and proceedings languages (marked as stated in the call or inferred), and per edition location, dates, the call page if it has its own (`call_url`) and its calls with their deadlines. It is the only thing edited by hand.
- The **crawler** fetches each series' current page (plus its call page and separate dates page, where entered) once a week, notices when it changed, lists future dates that stand next to the call keywords, probes whether the next edition's page is online yet, and notes explicit language statements ("must be submitted in English", "Beiträge auf Deutsch oder Englisch") and proceedings publishers that the registry does not list. It writes `data/crawl/<id>.json` and never touches the registry.
- The **report** compares a crawl with the run before and lists only what is new: changed dates on a page, a date that is neither in the last run nor a confirmed deadline (only when the page's dates changed, so a candidate that moves up after another one passed is no news), a next-edition page that went online, a page, call page or dates page that stopped answering, a new warning, a series the crawl skipped. The weekly job posts it as a GitHub issue labelled `crawl-report`.
- **ICORE** ranks come from the portal (`data/icore.json`), always from the newest ranking edition it offers.
- The **page** (`docs/index.html`) shows per series the first edition that still has a call open. When all calls of an edition are over and the next edition is not entered yet, the page guesses it: same month one year later, each call's previous deadline as "typically", previous page as link. So a 2027 edition moves to 2028 by itself. A clickable world map in the header filters by continent, next to the filters for topic and submission language.

## Use

```sh
poetry install
poetry run edu-venue-radar list            # current edition and call of every series
poetry run edu-venue-radar check           # typos and invalid values in registry.yaml
poetry run edu-venue-radar crawl [ids...]  # fetch pages, record changes and candidate deadlines
poetry run edu-venue-radar report --before <copy of data/crawl>  # what is new since that copy
poetry run edu-venue-radar icore           # look up ICORE ranks
poetry run edu-venue-radar build           # write docs/index.html
poetry run edu-venue-radar roll <id>       # append the next edition to registry.yaml
```

`--today 2027-03-01` pretends another day, to see how the page will roll over.

## Updating the registry

When the crawler flags a change, a candidate date or a next-edition page, open the link, check, and enter the facts in `registry.yaml`: confirmed `deadline`s under `calls`, `start`/`end`, `location`, and the edition's own `url`. To move a series to the next year by hand, `edu-venue-radar roll <id>` appends the edition with each call's previous deadline as `deadline_hint`. Field reference is at the top of `registry.yaml`. Run `edu-venue-radar check` afterwards; CI runs it together with ruff and the tests on every push and pull request, and only publishes when they pass.

For pages that list "date, label, date, label" (like DELFI's Termine page), set `layout: date-first`, so the crawler reads the label after each date. `deadlines_pattern` adds a separate dates page to the crawl.

## Automation

`.github/workflows/update.yml` runs every Monday: ICORE, crawl, report, build, commit `data/` and `docs/`. When the report is not empty, it opens an issue labelled `crawl-report`, assigned to the repository owner, or comments on the one that is still open; this happens before the commit, so a failed issue step leaves the old records and the hints come again next week. The job only publishes from `main`. Close the issue once its hints are checked. A push that changes the registry or the code rebuilds the page without crawling. GitHub Pages serves `docs/` from `main`. The countdown to each deadline is computed in the reader's browser, so it stays right between weekly builds.

## Layout

| Path | Role |
|---|---|
| `registry.yaml` | series and editions, the hand-kept truth |
| `edu_venue_radar/registry.py` | loading, current edition, guessing the next one, `roll` |
| `edu_venue_radar/dates.py` | dates in English and German spellings, deadline candidates |
| `edu_venue_radar/crawl.py` | fetching, change detection, next-edition probes |
| `edu_venue_radar/report.py` | what is new since the last crawl, as Markdown for the weekly issue |
| `edu_venue_radar/icore.py` | ICORE portal lookup |
| `edu_venue_radar/site.py` | the static page |
| `data/` | crawl state and ranks, written by the tools |
| `docs/index.html` | the published page |
