import json
from datetime import date

from edu_venue_radar import cli, report

SERIES = {
    "id": "x",
    "name": "X",
    "editions": {2027: {"url": "https://x.org/2027/", "calls": {"workshops": {"deadline": date(2027, 2, 1)}}}},
}


def record(**extra):
    base = {"id": "x", "edition": 2027, "url": "https://x.org/2027/", "checked": "2026-12-21T05:20:00+00:00"}
    return {**base, **extra}


def cand(when, context="Deadline for workshops"):
    return {"when": when, "keyword": "deadline", "context": context}


def test_nothing_new_reports_nothing():
    same = record(changed_on="2026-11-02T05:20:00+00:00", candidates=[cand("2027-03-01")])
    assert report.compare(SERIES, same, same) == []


def test_a_first_crawl_or_a_moved_page_is_a_baseline():
    after = record(changed_on="2026-12-21T05:20:00+00:00", candidates=[cand("2027-03-01")])
    assert report.compare(SERIES, None, after) == []
    assert report.compare(SERIES, record(url="https://x.org/old/"), after) == []


def test_a_change_and_a_new_date_are_reported():
    before = record(changed_on="2026-11-02T05:20:00+00:00", candidates=[cand("2027-03-01")])
    after = record(changed_on="2026-12-21T05:20:00+00:00", candidates=[cand("2027-03-01"), cand("2027-04-15")])
    lines = report.compare(SERIES, before, after)
    assert lines[0] == "dates on the page changed"
    assert lines[1].startswith('new date 2027-04-15 near "deadline"')
    assert len(lines) == 2


def test_a_date_already_confirmed_in_the_registry_is_not_new():
    assert report.compare(SERIES, record(), record(candidates=[cand("2027-02-01")])) == []


def test_a_next_edition_page_and_a_new_error_are_reported():
    probe = {"url": "https://x.org/2028/", "status": 200, "final_url": "https://x.org/2028/"}
    before = record(probes=[{**probe, "exists": False}])
    after = record(probes=[{**probe, "exists": True}], error="HTTP 503")
    assert report.compare(SERIES, before, after) == ["edition page online: https://x.org/2028/", "page unreadable: `HTTP 503`"]
    assert report.compare(SERIES, after, after) == []


def test_page_text_cannot_mention_or_break_out_of_the_code_span():
    quoted = report._quoted("ping @someone `rm` " + "x" * 300)
    assert quoted.startswith("`ping @someone 'rm' ")
    assert quoted.endswith("…`")
    assert len(quoted) == report.MAX_CONTEXT + 2


def test_render_is_empty_without_findings():
    assert report.render([], date(2026, 12, 21)) == ""
    text = report.render([report.Finding("x", "X", "https://x.org/2027/", ["dates on the page changed"])], date(2026, 12, 21))
    assert text.startswith("Crawl of 2026-12-21: 1 series to check.")
    assert "### X (`x`) (https://x.org/2027/)\n\n- dates on the page changed\n" in text


def write(folder, rec):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "x.json").write_text(json.dumps(rec))


REGISTRY = """series:
  - id: x
    name: X
    continent: Europe
    topics: [sotl]
    languages: [en]
    language_source: stated
    editions:
      2027:
        url: https://x.org/2027/
        calls:
          workshops:
            deadline: 2027-02-01
"""


def test_report_command_writes_a_file_only_when_there_is_news(tmp_path):
    (tmp_path / "registry.yaml").write_text(REGISTRY)
    before, out = tmp_path / "before", tmp_path / "report.md"
    write(before, record())
    write(tmp_path / "data" / "crawl", record())
    args = ["--root", str(tmp_path), "--today", "2026-12-21", "report", "--before", str(before), "--out", str(out)]
    assert cli.main(args) == 0
    assert not out.exists()
    write(tmp_path / "data" / "crawl", record(changed_on="2026-12-21T05:20:00+00:00"))
    assert cli.main(args) == 0
    assert "- dates on the page changed" in out.read_text()
