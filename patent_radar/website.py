"""GitHub Pages 공개 사이트(docs/).

claude.ai 브리핑 페이지(artifact/briefing.html)를 그대로 docs/index.html로 쓰고, 그날그날의 브리핑을
docs/data/ 아래 JSON으로 내보낸다. 페이지는 GitHub Pages에서도 claude.ai에서도 이 JSON 파일들을 읽는다.
claude.ai에는 Claude가 같은 파일을 페이지 파일로 올린다(claude_files가 올릴 파일을 고른다).
★ 관심 특허만 claude.ai 페이지 데이터베이스에 있다.
"""

import hashlib
import json
import re
import sqlite3
from datetime import date, datetime

from . import briefing, monthly, patents, weekly
from .config import KST, ROOT

DOCS = ROOT / "docs"
PAGE = ROOT / "artifact" / "briefing.html"
MAX_DAYS = 60
MAX_WEEKS = 26
MAX_MONTHS = 24

SITE = "https://chojiwon00.github.io/patent-radar/"
TITLE = "LFP · 이차전지 특허 레이더 | Patent Radar"
DESCRIPTION = ("리튬인산철(LFP) 양극재를 연구한 배터리 소재 연구자가 만든 특허 레이더. 매일 이차전지·ESS·반도체 뉴스에서 기술 키워드를 뽑아 "
               "한·미·중 특허를 찾고 청구항을 한국어로 해설합니다.")

# artifact 파일은 본문만 있어서(Artifact 도구가 머리말을 붙인다) 사이트용으로 감싼다.
# 제목·설명·링크 미리보기(og) 태그는 <head> 안에 있어야 메신저·메일의 미리보기가 읽는다.
HEAD = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{TITLE}</title>
<meta name="description" content="{DESCRIPTION}">
<meta property="og:type" content="website">
<meta property="og:title" content="{TITLE}">
<meta property="og:description" content="{DESCRIPTION}">
<meta property="og:url" content="{SITE}">
<meta property="og:image" content="{SITE}og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%2315201b'/%3E%3Ctext x='16' y='22' font-size='16' text-anchor='middle' fill='%23f2f5f4' font-family='monospace'%3EPR%3C/text%3E%3C/svg%3E">
<style>body{{margin:0}}[hidden]{{display:none!important}}img{{max-width:100%}}</style>
</head>
<body>
"""


def page_html() -> str:
    """docs/index.html. artifact의 <title>은 머리말에 다시 넣었으니 본문에서 뺀다."""
    body = re.sub(r"<title>.*?</title>\s*", "", PAGE.read_text(encoding="utf-8"), count=1)
    return HEAD + body + "\n</body>\n</html>\n"


def _write(path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def export(conn: sqlite3.Connection) -> dict:
    days = sorted({r[0] for r in conn.execute("SELECT day FROM briefings UNION SELECT day FROM patent_briefings")},
                  reverse=True)[:MAX_DAYS]
    for d in days:
        day = date.fromisoformat(d)
        _write(DOCS / "data" / "days" / f"{d}.json",
               {"day": d, "briefing": briefing.for_page(found) if (found := briefing.get(conn, day)) else None,
                "patents": patents.for_page(conn, day)})
    weeks = [r[0] for r in conn.execute("SELECT end_day FROM weekly_reports ORDER BY end_day DESC LIMIT ?", (MAX_WEEKS,))]
    for w in weeks:
        _write(DOCS / "data" / "weeks" / f"{w}.json", weekly.get(conn, date.fromisoformat(w)))
    months = [r[0] for r in conn.execute("SELECT month FROM monthly_reports ORDER BY month DESC LIMIT ?", (MAX_MONTHS,))]
    for m in months:
        _write(DOCS / "data" / "months" / f"{m}.json", monthly.get(conn, m))
    index = {"generated_at": datetime.now(KST).isoformat(timespec="seconds"), "days": days, "weeks": weeks,
             "months": months}
    _write(DOCS / "data" / "index.json", index)

    (DOCS / "index.html").write_text(page_html(), encoding="utf-8")
    (DOCS / ".nojekyll").touch()  # GitHub Pages가 파일을 그대로 내보내게 한다
    return index


# claude.ai 페이지에 올리는 파일. data/는 GitHub에 올리지 않으니 이 컴퓨터(예약 작업이 도는 컴퓨터)에만 있다.
CLAUDE_DIR = ROOT / "data" / "claude-page"   # 올릴 파일(페이지, 읽기 쉬운 데이터 사본, claude.ai용 index.json)
CLAUDE_SENT = ROOT / "data" / "claude-page-files.json"   # 올린 파일(file)과 DB에 이미 있던 문서(db)의 해시
# claude.ai 페이지 문서의 머리말. artifact 파일은 본문만 있어서 처음 올릴 때 Artifact 도구가 붙인 것과 같게 감싼다.
CLAUDE_HEAD = ('<!doctype html><html><head><meta charset=utf8><meta name=viewport content="width=device-width,'
               'initial-scale=1,viewport-fit=cover"><style>:root{color-scheme:light;box-sizing:border-box;'
               'padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}'
               'html{scroll-padding-top:env(safe-area-inset-top,0px)}body{margin:0;padding:0;'
               'font:14px -apple-system,BlinkMacSystemFont,sans-serif;background:#fff;color:#000}img{max-width:100%}'
               '[hidden]:not([hidden=until-found i]){display:none!important}</style></head><body>\n')


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _key(rel: str) -> str:
    """data/days/2026-12-22.json → 2026-12-22"""
    return rel.rsplit("/", 1)[-1].removesuffix(".json")


def claude_files(mark: bool = False, baseline: str | None = None, docs=None, out=None, sent_file=None,
                 page=None) -> dict:
    """claude.ai 페이지에 올릴 파일을 고르고 out/에 올릴 사본을 만든다.

    페이지는 claude.ai에서 페이지 DB 컬렉션(예전에 올린 문서)과 페이지 파일을 합쳐 보여 준다. 그래서 DB에 이미 같은
    내용이 있는 문서(db)와 지난번에 올린 뒤 바뀌지 않은 파일(file)은 빼고, 새로 생기거나 바뀐 날짜·주·달 파일만 고른다.
    데이터 사본은 들여쓰기한 JSON이라 올리기 전에 Read로 끝까지 읽기 쉽다. claude.ai용 data/index.json에는 페이지
    파일로 올린(올릴) 것만 적어서, 페이지가 없는 파일을 찾지 않게 한다. 60일 범위에서 빠진 파일은 remove로 돌려준다.
    페이지 문서(artifact/briefing.html을 감싼 index.html)도 바뀌었으면 함께 고른다.

    mark=True: 올리기에 성공한 뒤 부른다. 지금 고른 파일을 '올림'으로 적는다.
    baseline='YYYY-MM-DD': 처음 한 번만. 열쇠(날짜·주 마지막 날·달)가 이 날보다 앞인 문서는 DB에 이미 있다고 적는다.
    돌려주는 값: {"files": [{"as", "path", "bytes"}], "remove": [...], "total": 페이지가 읽는 문서 수}
    """
    docs = DOCS if docs is None else docs
    out = CLAUDE_DIR if out is None else out
    sent_file = CLAUDE_SENT if sent_file is None else sent_file
    page = PAGE if page is None else page
    index = json.loads((docs / "data" / "index.json").read_text(encoding="utf-8"))
    groups = {"days": index.get("days", []), "weeks": index.get("weeks", []), "months": index.get("months", [])}
    wanted = [f"data/{g}/{k}.json" for g, keys in groups.items() for k in keys]
    wanted = [rel for rel in wanted if (docs / rel).exists()]
    sent = json.loads(sent_file.read_text(encoding="utf-8")) if sent_file.exists() else {}
    held, filed = dict(sent.get("db", {})), dict(sent.get("file", {}))
    content = {rel: (docs / rel).read_bytes() for rel in wanted}
    content["index.html"] = (CLAUDE_HEAD + page.read_text(encoding="utf-8").rstrip("\n") + "\n\n</body></html>").encode()
    now = {rel: _digest(data) for rel, data in content.items()}
    if baseline:
        held.update({rel: now[rel] for rel in wanted if _key(rel) < baseline and rel not in filed})
    send = [rel for rel in ["index.html"] + wanted if now[rel] not in (filed.get(rel), held.get(rel))]
    remove = sorted(rel for rel in filed if rel not in now and rel != "data/index.json")
    on_page = set(send) | {rel for rel in filed if rel in now}

    files = []
    if send or remove:
        for rel in send:
            target = out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if rel == "index.html":
                target.write_bytes(content[rel])
            else:
                target.write_text(json.dumps(json.loads(content[rel]), ensure_ascii=False, indent=1), encoding="utf-8")
        page_index = {"generated_at": index.get("generated_at"),
                      **{g: [k for k in keys if f"data/{g}/{k}.json" in on_page] for g, keys in groups.items()}}
        (out / "data").mkdir(parents=True, exist_ok=True)
        (out / "data" / "index.json").write_text(json.dumps(page_index, ensure_ascii=False, indent=1), encoding="utf-8")
        files = [{"as": rel, "path": str(out / rel), "bytes": (out / rel).stat().st_size}
                 for rel in ["data/index.json"] + send]
    if mark or baseline:
        if mark:
            filed = {rel: now[rel] for rel in on_page}
        sent_file.parent.mkdir(parents=True, exist_ok=True)
        sent_file.write_text(json.dumps({"db": {rel: h for rel, h in held.items() if rel in now}, "file": filed},
                                        ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return {"files": files, "remove": remove, "total": len(wanted)}
