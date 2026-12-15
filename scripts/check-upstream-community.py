#!/usr/bin/env python3
"""Collect recent upstream security and community signals for human review."""

import argparse
import html
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, NamedTuple
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


LOOKBACK_DAYS = 7
MAX_FEED_BYTES = 2 * 1024 * 1024
USER_AGENT = "WerkOS-UpstreamReview/1.0"


class Feed(NamedTuple):
    name: str
    url: str
    host: str
    path_prefix: str


class Signal(NamedTuple):
    source: str
    title: str
    url: str
    updated: datetime


FEEDS = (
    Feed(
        "Linux kernel CVE announcements",
        "https://lore.kernel.org/linux-cve-announce/new.atom",
        "lore.kernel.org",
        "/linux-cve-announce/",
    ),
    Feed(
        "sched-ext/scx discussions",
        "https://github.com/sched-ext/scx/discussions.atom",
        "github.com",
        "/sched-ext/scx/discussions/",
    ),
    Feed(
        "Void Linux news",
        "https://voidlinux.org/atom.xml",
        "voidlinux.org",
        "/news/",
    ),
)


class SameHostRedirectHandler(HTTPRedirectHandler):
    def __init__(self, expected_host: str) -> None:
        super().__init__()
        self.expected_host = expected_host

    def redirect_request(
        self, request, file, code, message, headers, new_url
    ):
        parts = urlsplit(new_url)
        if (
            parts.scheme != "https"
            or parts.hostname != self.expected_host
            or parts.username
            or parts.password
            or parts.port not in (None, 443)
        ):
            raise HTTPError(
                new_url,
                code,
                "Cross-origin or non-HTTPS feed redirect denied",
                headers,
                file,
            )
        return super().redirect_request(
            request, file, code, message, headers, new_url
        )


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(element: ET.Element, name: str) -> str:
    for child in element:
        if _local_name(child.tag) == name:
            return "".join(child.itertext()).strip()
    return ""


def _validated_link(feed: Feed, value: str) -> str:
    parts = urlsplit(value)
    if (
        parts.scheme != "https"
        or parts.hostname != feed.host
        or parts.username
        or parts.password
        or parts.port not in (None, 443)
        or not parts.path.startswith(feed.path_prefix)
    ):
        raise ValueError(f"Unexpected link in {feed.name} feed")
    safe_path = quote(parts.path, safe="/:@-._~!$&'*,;=+%")
    return urlunsplit(("https", feed.host, safe_path, "", ""))


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Feed timestamp does not include a timezone")
    return parsed.astimezone(timezone.utc)


def parse_feed(
    payload: bytes, feed: Feed, now: datetime
) -> List[Signal]:
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError(f"{feed.name} feed exceeds the size limit")
    lowered_payload = payload.lower()
    if b"<!doctype" in lowered_payload or b"<!entity" in lowered_payload:
        raise ValueError(f"DTD/entity declarations are not allowed in {feed.name}")

    root = ET.fromstring(payload)
    cutoff = now - timedelta(days=LOOKBACK_DAYS)
    signals = []
    seen = set()

    for entry in root.iter():
        if _local_name(entry.tag) != "entry":
            continue
        title = " ".join(_child_text(entry, "title").split())
        timestamp = _child_text(entry, "updated") or _child_text(entry, "published")
        entry_id = _child_text(entry, "id")
        link = ""
        for child in entry:
            if _local_name(child.tag) == "link" and child.get("href"):
                if child.get("rel", "alternate") == "alternate":
                    link = child.get("href", "")
                    break

        if not title or not timestamp or not link:
            raise ValueError(f"Incomplete entry in {feed.name} feed")
        if (
            feed.name == "Linux kernel CVE announcements"
            and title.startswith("REJECTED:")
        ):
            continue
        updated = _parse_datetime(timestamp)
        if updated > now + timedelta(hours=1):
            raise ValueError(f"Future timestamp in {feed.name} feed")
        if updated < cutoff or updated > now:
            continue

        safe_link = _validated_link(feed, link)
        identity = entry_id or safe_link
        if identity in seen:
            continue
        seen.add(identity)
        signals.append(Signal(feed.name, title[:300], safe_link, updated))

    return signals


def fetch_feed(feed: Feed) -> bytes:
    request = Request(
        feed.url,
        headers={
            "Accept": "application/atom+xml, application/xml;q=0.9",
            "User-Agent": USER_AGENT,
        },
    )
    opener = build_opener(SameHostRedirectHandler(feed.host))
    with opener.open(request, timeout=20) as response:
        payload = response.read(MAX_FEED_BYTES + 1)
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError(f"{feed.name} feed exceeds the size limit")
    return payload


def _markdown_text(value: str) -> str:
    escaped = html.escape(value, quote=False)
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|>])", r"\\\1", escaped)


def render_report(signals: List[Signal], now: datetime) -> str:
    lines = [
        "# Upstream community and security review",
        "",
        f"Checked {now.astimezone(timezone.utc):%Y-%m-%d %H:%M UTC}; "
        f"showing entries from the last {LOOKBACK_DAYS} days.",
        "",
        "> These are upstream signals for human review, not verified WerkOS vulnerabilities.",
        "",
    ]
    if not signals:
        lines.append("No new entries were found in the selected feeds.")
    else:
        for signal in sorted(signals, key=lambda item: item.updated, reverse=True):
            title = _markdown_text(signal.title)
            source = _markdown_text(signal.source)
            updated = signal.updated.strftime("%Y-%m-%d %H:%M UTC")
            lines.append(
                f"- **{source}** - [{title}]({signal.url}) ({updated})"
            )
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report_file", type=Path)
    args = parser.parse_args(argv)

    now = datetime.now(timezone.utc)
    signals = []
    for feed in FEEDS:
        signals.extend(parse_feed(fetch_feed(feed), feed, now))
    report = render_report(signals, now)

    args.report_file.parent.mkdir(parents=True, exist_ok=True)
    args.report_file.write_text(report, encoding="utf-8")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(report)

    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"has_signals={'true' if signals else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
