import json
from datetime import date

from edu_venue_radar import cli, report

SERIES = {
    "id": "x",
    "name": "X",
    "editions": {2027: {"url": "https://x.org/2027/", "calls": {"workshops": {"deadline": date(2027, 2, 1)}}}},
}


NOW = "2026-12-21T05:20:00+00:00"
LAST_WEEK = "2026-12-14T05:20:00+00:00"


def record(**extra):
    base = {"id": "x", "edition": 2027, "url": "https://x.org/2027/", "checked": NOW}
    return {**base, **extra}


def earlier(**extra):
    return record(checked=LAST_WEEK, **extra)


def cand(when, context="Deadline for workshops"):
    return {"when": when, "keyword": "deadline", "context": context}


def test_nothing_new_reports_nothing():
    same = {"changed_on": "2026-11-02T05:20:00+00:00", "candidates": [cand("2027-03-01")]}
    assert report.compare(SERIES, earlier(**same), record(**same)) == []


def test_a_candidate_moving_up_on_an_unchanged_page_is_not_new():
    before = earlier(changed_on=LAST_WEEK, candidates=[cand("2026-12-15"), cand("2027-03-01")])
    after = record(changed_on=LAST_WEEK, candidates=[cand("2027-03-01"), cand("2027-05-01")])
    assert report.compare(SERIES, before, after) == []


def test_a_first_crawl_or_a_moved_page_is_a_baseline():
    after = record(changed_on="2026-12-21T05:20:00+00:00", candidates=[cand("2027-03-01")])
    assert report.compare(SERIES, None, after) == []
    assert report.compare(SERIES, earlier(url="https://x.org/old/"), after) == []


def test_a_change_and_a_new_date_are_reported():
    before = earlier(changed_on="2026-11-02T05:20:00+00:00", candidates=[cand("2027-03-01")])
    after = record(changed_on=NOW, candidates=[cand("2027-03-01"), cand("2027-04-15")])
    lines = report.compare(SERIES, before, after)
    assert lines[0] == "dates on the page changed"
    assert lines[1] == 'new date 2027-04-15 near "deadline": `Deadline for workshops`'
    assert len(lines) == 2


def test_a_date_already_confirmed_in_the_registry_is_not_new():
    after = record(changed_on=NOW, candidates=[cand("2027-02-01")])
    assert report.compare(SERIES, earlier(), after) == ["dates on the page changed"]


def test_a_next_edition_page_and_a_new_error_are_reported():
    probe = {"url": "https://x.org/2028/", "status": 200, "final_url": "https://x.org/2028/"}
    before = earlier(probes=[{**probe, "exists": False}])
    after = record(probes=[{**probe, "exists": True}], error="HTTP 503")
    assert report.compare(SERIES, before, after) == ["edition page online: https://x.org/2028/", "page unreadable: `HTTP 503`"]
    assert report.compare(SERIES, {**after, "checked": LAST_WEEK}, after) == []


def test_a_series_the_crawl_skipped_is_reported():
    lines = report.compare(SERIES, record(), record())
    assert lines == ["not crawled in this run (the crawl of this series failed, see the job log)"]


def test_a_new_warning_and_a_dead_call_page_are_reported():
    call_page = {"url": "https://x.org/2027/call", "status": 404, "error": "HTTP 404"}
    after = record(warning="edition page unreadable (HTTP 503), read the call page instead", call_url=call_page)
    lines = report.compare(SERIES, earlier(call_url={"url": call_page["url"], "status": 200}), after)
    assert lines[0] == "warning: `edition page unreadable (HTTP 503), read the call page instead`"
    assert lines[1] == "call page unreadable: https://x.org/2027/call (`HTTP 404`)"
    assert report.compare(SERIES, earlier(**{k: after[k] for k in ("warning", "call_url")}), after) == []


def test_page_text_cannot_mention_or_break_out_of_the_code_span():
    assert report._quoted("a\n\n@someone\r\n[x](https://evil)") == "`a @someone [x](https://evil)`"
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
    write(before, earlier())
    write(tmp_path / "data" / "crawl", record())
    args = ["--root", str(tmp_path), "--today", "2026-12-21", "report", "--before", str(before), "--out", str(out)]
    assert cli.main(args) == 0
    assert not out.exists()
    write(tmp_path / "data" / "crawl", record(changed_on=NOW))
    assert cli.main(args) == 0
    assert "- dates on the page changed" in out.read_text()
    write(tmp_path / "data" / "crawl", record())
    assert cli.main(args) == 0
    assert not out.exists()


def test_report_command_refuses_a_missing_before_folder(tmp_path, capsys):
    (tmp_path / "registry.yaml").write_text(REGISTRY)
    args = ["--root", str(tmp_path), "report", "--before", str(tmp_path / "nope")]
    assert cli.main(args) == 2
    assert "is not a folder" in capsys.readouterr().err


def test_report_command_prints_without_out(tmp_path, capsys):
    (tmp_path / "registry.yaml").write_text(REGISTRY)
    write(tmp_path / "before", earlier())
    write(tmp_path / "data" / "crawl", record(changed_on=NOW))
    assert cli.main(["--root", str(tmp_path), "--today", "2026-12-21", "report", "--before", str(tmp_path / "before")]) == 0
    assert capsys.readouterr().out.startswith("Crawl of 2026-12-21: 1 series to check.")
