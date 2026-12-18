"""What a crawl turned up that a person should check: the text of the weekly GitHub issue.

The report compares each series' crawl record with the one from the run before and lists
only what is new: a page whose dates changed, a date near the call keywords that is neither
in the last run nor a confirmed deadline, an edition page that went online, a page that
stopped answering or was not crawled at all. It never edits the registry; it says where to look.
"""

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import cast

from .registry import edition
from .schema import CrawlRecord, RegistryData, SeriesData

MAX_CONTEXT = 200


@dataclass
class Finding:
    """Everything new about one series in this run."""

    series_id: str
    name: str
    url: str | None
    lines: list[str] = field(default_factory=list)


def _load(path: Path) -> CrawlRecord | None:
    return cast(CrawlRecord, json.loads(path.read_text())) if path.exists() else None


def _quoted(text: str) -> str:
    """Page text as inline code, so nothing on a crawled page turns into a mention or a link.

    Whitespace is collapsed here as well: a blank line would end the code span.
    """
    text = " ".join(text.replace("`", "'").split())
    if len(text) > MAX_CONTEXT:
        text = text[: MAX_CONTEXT - 1] + "…"
    return f"`{text}`"


def confirmed_deadlines(series: SeriesData) -> set[str]:
    """ISO dates of every deadline the registry already holds for the series."""
    found = set()
    for year in series["editions"]:
        for call in edition(series, int(year)).calls:
            if call.deadline:
                found.add(call.deadline.isoformat())
    return found


def _page_changed(before: CrawlRecord, after: CrawlRecord) -> bool:
    changed = after.get("changed_on")
    return bool(changed) and changed != before.get("changed_on")


def _new_dates(series: SeriesData, before: CrawlRecord, after: CrawlRecord) -> list[str]:
    """Dates that were not among last run's candidates and are not confirmed yet.

    Only when the dates on the page changed: the crawl keeps a few candidates, so when one
    of them passes, the next one moves up without anything new on the page.
    """
    if not _page_changed(before, after):
        return []
    known = {c["when"] for c in before.get("candidates", [])} | confirmed_deadlines(series)
    return [
        f"new date {c['when']} near \"{c['keyword']}\": {_quoted(c['context'])}"
        for c in after.get("candidates", [])
        if c["when"] not in known
    ]


def _new_editions(before: CrawlRecord, after: CrawlRecord) -> list[str]:
    was_online = {p["url"] for p in before.get("probes", []) if p["exists"]}
    return [f"edition page online: {p['url']}" for p in after.get("probes", []) if p["exists"] and p["url"] not in was_online]


def _new_problems(before: CrawlRecord, after: CrawlRecord) -> list[str]:
    """A series the crawl skipped, a page that stopped answering, a new warning."""
    if after["checked"] == before["checked"]:
        return ["not crawled in this run (the crawl of this series failed, see the job log)"]
    lines = []
    if "error" in after and "error" not in before:
        lines.append(f"page unreadable: {_quoted(after['error'])}")
    if "warning" in after and after["warning"] != before.get("warning"):
        lines.append(f"warning: {_quoted(after['warning'])}")
    return lines + _new_extra_page_errors(before, after)


def _new_extra_page_errors(before: CrawlRecord, after: CrawlRecord) -> list[str]:
    """The call page or the separate dates page stopped answering."""
    lines = []
    pages = (
        ("dates page", after.get("deadlines_url"), before.get("deadlines_url")),
        ("call page", after.get("call_url"), before.get("call_url")),
    )
    for label, page, earlier in pages:
        if page and "error" in page and not (earlier and "error" in earlier):
            lines.append(f"{label} unreadable: {page['url']} ({_quoted(page['error'])})")
    return lines


def compare(series: SeriesData, before: CrawlRecord | None, after: CrawlRecord) -> list[str]:
    """The lines to report for one series; empty when nothing new happened.

    A series without an earlier record, or whose edition page moved, is a baseline: its
    findings are new to the crawler, not news on the page.
    """
    if before is None or before.get("url") != after.get("url"):
        return []
    lines = ["dates on the page changed"] if _page_changed(before, after) else []
    return lines + _new_dates(series, before, after) + _new_editions(before, after) + _new_problems(before, after)


def findings(reg: RegistryData, before_dir: Path, after_dir: Path) -> list[Finding]:
    out = []
    for series in reg["series"]:
        after = _load(after_dir / f"{series['id']}.json")
        if after is None:
            continue
        lines = compare(series, _load(before_dir / f"{series['id']}.json"), after)
        if lines:
            out.append(Finding(series["id"], series["name"], after.get("url"), lines))
    return out


def render(found: list[Finding], today: date) -> str:
    """Markdown for the issue body; empty when there is nothing to check."""
    if not found:
        return ""
    parts = [
        f"Crawl of {today.isoformat()}: {len(found)} series to check.",
        "",
        "These are crawler hints. Check each on the official page, then enter confirmed dates in `registry.yaml`.",
    ]
    for f in found:
        where = f" ({f.url})" if f.url else ""
        parts += ["", f"### {f.name} (`{f.series_id}`){where}", ""]
        parts += [f"- {line}" for line in f.lines]
    return "\n".join(parts) + "\n"
