#!/usr/bin/env python3
"""List recent videos from YouTube channels, optionally filtered by keywords.

Uses each channel's public RSS feed (latest ~15 videos, with title, date and
description). Works from cloud machines, where transcripts usually do not:
YouTube blocks transcript requests from datacenter IPs. Transcripts are only
attempted with --transcripts and only if `youtube_transcript_api` is installed.

Usage:
  youtube_feed.py --since 2026-11-01 @anthropic-ai @claude UCxxxxxxxx https://www.youtube.com/@someone
  youtube_feed.py --since 2026-11-01 --keywords 'opus|sonnet|claude code|claude\\.md' @anthropic-ai
  youtube_feed.py --since 2026-11-01 --transcripts --max-transcript-chars 8000 @claude
Output: Markdown list (default) or --json.
"""
import argparse, json, re, sys, urllib.request
import xml.etree.ElementTree as ET

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def channel_id(ref):
    ref = ref.strip()
    m = re.search(r"(UC[0-9A-Za-z_-]{22})", ref)
    if m:
        return m.group(1)
    handle = ref if ref.startswith("@") else "@" + ref.rstrip("/").split("/")[-1].lstrip("@")
    html = fetch(f"https://www.youtube.com/{handle}")
    m = re.search(r'"externalId":"(UC[0-9A-Za-z_-]{22})"', html) or \
        re.search(r'<link rel="canonical" href="https://www.youtube.com/channel/(UC[^"]+)"', html)
    if not m:
        raise ValueError(f"could not resolve {ref}")
    return m.group(1)


def transcript(video_id, limit):
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        return None, "youtube_transcript_api not installed"
    try:
        t = YouTubeTranscriptApi().fetch(video_id, languages=["en", "de"])
        text = " ".join(s.text for s in t.snippets)
        return text[:limit], None
    except Exception as e:
        return None, type(e).__name__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("channels", nargs="+", help="@handle, channel URL or UC... id")
    ap.add_argument("--since", required=True, help="YYYY-MM-DD")
    ap.add_argument("--keywords", help="regex matched against title+description (case-insensitive)")
    ap.add_argument("--transcripts", action="store_true")
    ap.add_argument("--max-transcript-chars", type=int, default=6000)
    ap.add_argument("--max-desc-chars", type=int, default=1000)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    kw = re.compile(a.keywords, re.I) if a.keywords else None

    results, errors, seen_channels, seen_videos = [], [], set(), set()
    for ref in a.channels:
        try:
            cid = channel_id(ref)
            if cid in seen_channels:
                continue
            seen_channels.add(cid)
            root = ET.fromstring(fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
        except Exception as e:
            errors.append(f"{ref}: {e}")
            continue
        cname = root.findtext("a:title", default=ref, namespaces=NS)
        for e in root.findall("a:entry", NS):
            pub = e.findtext("a:published", default="", namespaces=NS)[:10]
            if pub < a.since:
                continue
            title = e.findtext("a:title", default="", namespaces=NS)
            desc = e.findtext("media:group/media:description", default="", namespaces=NS)
            if kw and not kw.search(title + " " + desc):
                continue
            vid = e.findtext("yt:videoId", default="", namespaces=NS)
            if vid in seen_videos:
                continue
            seen_videos.add(vid)
            item = {"channel": cname, "channel_ref": ref, "published": pub, "title": title,
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "description": desc[: a.max_desc_chars]}
            if a.transcripts:
                item["transcript"], item["transcript_error"] = transcript(vid, a.max_transcript_chars)
            results.append(item)

    results.sort(key=lambda r: r["published"], reverse=True)
    if a.json:
        print(json.dumps({"videos": results, "errors": errors}, ensure_ascii=False, indent=1))
        return
    for r in results:
        print(f"- {r['published']} | {r['channel']} | [{r['title']}]({r['url']})")
        d = re.sub(r"\s+", " ", r["description"]).strip()
        if d:
            print(f"  desc: {d}")
        if a.transcripts:
            if r.get("transcript"):
                print(f"  transcript ({len(r['transcript'])} chars): {r['transcript']}")
            else:
                print(f"  transcript: unavailable ({r.get('transcript_error')})")
    if not results:
        print("(no videos in range)")
    for err in errors:
        print(f"ERROR {err}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        pass
