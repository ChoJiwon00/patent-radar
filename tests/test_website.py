import re

from patent_radar import website


def test_site_page_puts_title_and_link_preview_in_head():
    page = website.page_html()
    head, body = page.split("</head>", 1)
    assert "<title>LFP · 이차전지 특허 레이더 | Patent Radar</title>" in head
    assert '<meta property="og:image" content="https://chojiwon00.github.io/patent-radar/og.png">' in head
    assert 'name="description"' in head
    assert "<title>" not in body  # artifact 본문의 제목은 머리말로 옮겼다
    assert body.rstrip().endswith("</html>")


def test_three_pages_share_one_menu_and_footer():
    """사이트 첫 화면·청구항 숫자 지도·가이드는 같은 메뉴·바닥글을 쓴다. 다른 점은 지금 페이지 표시뿐."""
    pages = {"index": website.PAGE, "claims": website.DOCS / "claims.html", "guide": website.DOCS / "guide.html"}
    parts = {}
    for name, path in pages.items():
        html = path.read_text(encoding="utf-8")
        nav = re.search(r'<nav class="sitenav".*?</nav>', html, re.S).group(0)
        current = re.findall(r'<a href="([^"]+)"[^>]*aria-current="page"', nav)
        assert len(current) == 1, name
        parts[name] = (
            nav.replace(' aria-current="page"', ""),
            re.search(r'<footer class="sitefoot">.*?</footer>', html, re.S).group(0),
            re.search(r"/\* 공통 메뉴·바닥글:.*?공통 메뉴·바닥글 끝 \*/", html, re.S).group(0),
            re.search(r"// 공통 메뉴:.*?\}\)\(\);", html, re.S).group(0),
        )
        parts[name + "-current"] = current[0]
    assert parts["index"] == parts["claims"] == parts["guide"]
    assert parts["index-current"] == website.SITE
    assert parts["claims-current"] == website.SITE + "claims.html"
    assert parts["guide-current"] == website.SITE + "guide.html"



def test_claude_files_sends_new_or_changed_files_and_lists_only_those(tmp_path):
    import json as _json
    docs, out, sent = tmp_path / "docs", tmp_path / "out", tmp_path / "sent.json"
    page = tmp_path / "briefing.html"
    page.write_text("<title>t</title>\n<p>본문</p>\n", encoding="utf-8")
    (docs / "data" / "days").mkdir(parents=True)
    (docs / "data" / "weeks").mkdir()

    def write(rel, data):
        (docs / rel).write_text(_json.dumps(data, ensure_ascii=False), encoding="utf-8")

    write("data/index.json", {"generated_at": "g1", "days": ["2026-12-22", "2026-12-21"], "weeks": ["2026-12-21"]})
    write("data/days/2026-12-22.json", {"day": "2026-12-22", "t": "가"})
    write("data/days/2026-12-21.json", {"day": "2026-12-21"})
    write("data/weeks/2026-12-21.json", {"end": "2026-12-21"})

    # 처음 한 번: 12-22보다 앞의 문서(12-21 날짜와 12-21로 끝나는 주)는 페이지 DB에 이미 있다.
    first = website.claude_files(baseline="2026-12-22", docs=docs, out=out, sent_file=sent, page=page)
    assert [f["as"] for f in first["files"]] == ["data/index.json", "index.html", "data/days/2026-12-22.json"]
    html = (out / "index.html").read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>") and "<p>본문</p>" in html and html.endswith("</body></html>")
    assert first["remove"] == [] and first["total"] == 3
    page_index = _json.loads((out / "data" / "index.json").read_text(encoding="utf-8"))
    assert page_index == {"generated_at": "g1", "days": ["2026-12-22"], "weeks": [], "months": []}
    copy = (out / "data" / "days" / "2026-12-22.json").read_text(encoding="utf-8")
    assert "\n" in copy and _json.loads(copy) == {"day": "2026-12-22", "t": "가"}  # 읽기 쉬운 사본, 내용은 같다
    assert first["files"][2]["path"] == str(out / "data" / "days" / "2026-12-22.json")

    # 올리기 전에는 다시 불러도 같은 파일을 고른다. 올린 뒤 mark하면 더 올릴 것이 없다.
    assert website.claude_files(docs=docs, out=out, sent_file=sent, page=page)["files"] == first["files"]
    website.claude_files(mark=True, docs=docs, out=out, sent_file=sent, page=page)
    assert website.claude_files(docs=docs, out=out, sent_file=sent, page=page) == {"files": [], "remove": [], "total": 3}

    # 다음 날: 새 날짜, DB에 있던 주간 리포트가 다시 만들어짐, 12-21은 60일 범위에서 빠짐
    write("data/index.json", {"generated_at": "g2", "days": ["2026-12-23", "2026-12-22"], "weeks": ["2026-12-21"]})
    write("data/days/2026-12-23.json", {"day": "2026-12-23"})
    write("data/weeks/2026-12-21.json", {"end": "2026-12-21", "again": True})
    later = website.claude_files(docs=docs, out=out, sent_file=sent, page=page)
    assert [f["as"] for f in later["files"]] == ["data/index.json", "data/days/2026-12-23.json", "data/weeks/2026-12-21.json"]
    assert later["remove"] == []  # 12-21은 파일로 올린 적이 없으니 지울 것도 없다
    page_index = _json.loads((out / "data" / "index.json").read_text(encoding="utf-8"))
    assert page_index["days"] == ["2026-12-23", "2026-12-22"] and page_index["weeks"] == ["2026-12-21"]
    website.claude_files(mark=True, docs=docs, out=out, sent_file=sent, page=page)

    # 올린 파일이 범위에서 빠지면 페이지에서 지운다
    write("data/index.json", {"generated_at": "g3", "days": ["2026-12-23"], "weeks": ["2026-12-21"]})
    page.write_text("<title>t</title>\n<p>바뀐 본문</p>\n", encoding="utf-8")
    dropped = website.claude_files(docs=docs, out=out, sent_file=sent, page=page)
    assert dropped["remove"] == ["data/days/2026-12-22.json"]
    assert [f["as"] for f in dropped["files"]] == ["data/index.json", "index.html"]  # 페이지가 바뀌면 페이지도 올린다
    assert _json.loads((out / "data" / "index.json").read_text(encoding="utf-8"))["days"] == ["2026-12-23"]
