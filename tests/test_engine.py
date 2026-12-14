import asyncio
import json
import os
import subprocess
import sys

import pytest

from cn_resume import api, files, review, store


def use(tool, **kw):
    r = api.tools[tool](**kw)
    assert r["ok"], r.get("error")
    return r["data"]


@pytest.fixture
def task(monkeypatch, tmp_path):
    monkeypatch.setenv("CN_RESUME_ROOT", str(tmp_path))
    monkeypatch.setenv("CN_RESUME_OUT", str(tmp_path))
    sid = use("session_start")["session"]

    def call(tool, **kw):
        return use(tool, session=sid, **kw)

    yield call
    use("session_close", session=sid)
    assert sid not in api.sessions


def test_versions(task):
    def fact(v, rev):
        p = task("fact_propose", name="duration", value=v, expected=rev)
        return task("fact_confirm", id=p["id"])

    fact("200ms", 0)
    for k in ("ai", "web", "cv", "sent"):
        p = task(
            "draft_save",
            name=k,
            template="研究问题" if k == "cv" else "耗时{{duration}}",
            submitted=k == "sent",
        )
        task("draft_save", id=p["id"])
    assert {x["name"] for x in fact("250ms", 1)["affected"]} == {"ai", "web"}
    change = task("version_diff", names=["web"])
    applied = task("version_apply", id=change["id"])
    assert task("version_apply", id=change["id"]) == applied
    assert task("version_list", name="web")["text"] == "耗时250ms"
    assert task("version_list", name="web", rev=1)["text"] == "耗时200ms"
    assert task("version_list", name="sent")["text"] == "耗时200ms"
    assert task("version_list")["affected"][0]["name"] == "ai"
    pending = task("version_diff", names=["ai"])
    fact("270ms", 2)
    with pytest.raises(AssertionError, match="重新预览"):
        task("version_apply", id=pending["id"])


def test_storage(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "directory", lambda: tmp_path)
    s = store.Store("test")
    p = s.request("fact", dict(name="test", value="abc", rev=0))
    with pytest.raises(ValueError):
        s.execute(p["id"], "fact")
    assert s.latest("fact", "test") is None
    with s.db:
        s.db.execute("update pending set approved=1")
    s.execute(p["id"], "fact")
    s.db.close()
    t = store.Store("test")
    assert t.latest("fact", "test")["value"] == "abc"
    t.db.close()


def test_score():
    args = dict(
        text="项目材料 SQL",
        jd="SQL Java C",
        requirements=[
            {"quote": "SQL"},
            {"quote": "Java"},
            {"quote": "C", "required": False},
        ],
    )
    checks = use("resume_check", **args)["checks"]
    js = {
        k: dict(
            value=0 if k == "目标覆盖.3" else 0.5 if k == "成果表达.1" else 1,
            quote="项目",
            reason="测试",
            fix="补充",
        )
        for k in checks
    }
    a = use("review_score", **args, judgments=js)
    assert a["total"] == 91.3
    assert use("review_score", **args, judgments=js, previous=a)["delta"] == 0
    generic = {k: v for k, v in js.items() if not k.startswith("目标")}
    assert (
        use("review_score", text=args["text"], judgments=generic, previous=a)["delta"]
        is None
    )
    js["目标覆盖.1"]["quote"] = "未出现"
    assert use("review_score", **args, judgments=js)["total"] is None
    assert use("review_score", text="test", judgments={})["total"] is None
    assert not api.review_score(
        text="test", judgments={"a": {"value": 0.7, "quote": "x", "reason": "y"}}
    )["ok"]


def test_read(tmp_path, task):
    (tmp_path / "data.md").write_text("user@example.org\n协助完成测试", encoding="utf8")
    a = task("source_read", ref="data.md")
    assert "@" not in str(a)
    preview = task(
        "fact_propose",
        name="task",
        value="协助完成测试",
        source_hash=a["sha256"],
        at="L2",
    )
    assert preview["preview"]["source"]["at"] == "L2"
    with pytest.raises(ValueError):
        files.read_source("../file", tmp_path, [])
    with pytest.raises(ValueError):
        files.read_source("https://example.org", tmp_path, [])
    with pytest.raises(ValueError):
        files.fetch("https://127.0.0.1/")
    assert use("resume_check", text="2026.01—2025.01")["blocking"]
    assert (
        "学术规范.1"
        not in use(
            "resume_check", text="研究计划", track="academic", publications=False
        )["checks"]
    )


def test_documents(tmp_path, task):
    text = (
        "# 林同学\n## 项目与研究\n完成接口测试 85% & x_y #1\nhttps://example.org/"
        + ("sample/" * 15)
    )
    p = task("draft_save", name="cv", template=text)
    task("draft_save", id=p["id"])
    result = task(
        "document_export", name="cv", filename="draft", formats=["docx", "md", "tex"]
    )
    assert result["files"]["docx"]["text_order_ok"]
    assert r'85\% \& x\char"005F{}y \#1' in (tmp_path / "draft.tex").read_text("utf8")
    assert (
        "error" in task("document_export", name="cv", filename="draft")["files"]["md"]
    )
    assert "林同学" in str(task("source_read", ref="draft.docx"))


def test_pdf(tmp_path):
    try:
        files.pdf("中文")
    except ValueError:
        if os.environ.get("CN_RESUME_FONT"):
            raise
        pytest.skip("CJK font missing")
    result = files.export(
        "# 示例\n" + ("中文 10% & A_B\n" * 90), ["pdf"], tmp_path / "test", "reportlab"
    )
    assert result["pdf"]["text_order_ok"] and result["pdf"]["pages"] > 1


def test_cli():
    proc = subprocess.run(
        [sys.executable, "-m", "cn_resume.cli", "run"],
        input='{"tool":"session_start"}\n{"tool":"version_list"}\n{"tool":"session_close"}\n',
        capture_output=True,
        text=True,
        check=True,
    )
    assert [json.loads(line)["ok"] for line in proc.stdout.splitlines()] == [True] * 3


def test_stdio():
    from mcp import ClientSession, StdioServerParameters, stdio_client

    async def run():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "cn_resume.cli", "serve"]
        )
        async with (
            stdio_client(params) as (reader, writer),
            ClientSession(reader, writer) as client,
        ):
            await client.initialize()
            assert {t.name for t in (await client.list_tools()).tools} == set(api.tools)
            for tool, args in [
                ("workflow_get", {}),
                ("resume_check", {"text": "参与项目测试"}),
                (
                    "target_map",
                    {"text": "SQL", "jd": "SQL", "requirements": [{"quote": "SQL"}]},
                ),
            ]:
                out = await client.call_tool(tool, args)
                assert out.structured_content["data"] == use(tool, **args)

    asyncio.run(run())


@pytest.mark.parametrize(
    "case",
    ["后端", "数据", "AI", "前端", "产品", "运营", "测试", "竞赛", "科研", "课程项目"],
)
def test_no_invented_results(case):
    raw = "参与" + case
    result = use("resume_check", text=raw)
    assert result["hints"][0]["id"] == "R01"
    assert "主导" not in str(result)
    assert use("review_score", text=raw, judgments={})["total"] is None


def test_support():
    assert len(review.RULES["risks"]) == 20
    assert len(review.RULES["checks"]) == 10
    assert "@" not in str(
        use("evidence_pack", project="x", approved={"说明": "x@example.com"})
    )
    assert "基线" in str(
        use("interview_prepare", project="研究", track="academic", gaps=["作者顺序"])
    )


def test_contact(task, tmp_path, monkeypatch):
    monkeypatch.setenv("CN_RESUME_CONTACT", "demo@example.org")
    p = task("draft_save", name="private", template="# 示例\n[[contact]]")
    task("draft_save", id=p["id"])
    result = task("document_export", name="private", filename="private")
    version = task("version_list", name="private")
    assert version["exports"][0]["sha256"] == result["files"]["md"]["sha256"]
    assert "demo@" not in str(version) + str(result)
    assert "demo@" in (tmp_path / "private.md").read_text("utf8")


def test_compare():
    args = dict(text="SQL", jd="SQL 岗位甲", requirements=[{"quote": "SQL"}])
    js = {
        k: dict(value=1, quote="SQL", reason="fixture")
        for k in use("resume_check", **args)["checks"]
    }
    a = use("review_score", **args, judgments=js)
    args["jd"] = "SQL 岗位乙"
    assert use("review_score", **args, judgments=js, previous=a)["delta"] is None
    assert (
        use("review_score", **args, judgments=js, blockers=["状态冲突"])["total"]
        is None
    )


def test_academic():
    args = dict(text="研究项目：评估数据质量", track="academic", publications=False)
    js = {
        k: dict(value=1, quote="研究项目", reason="fixture")
        for k in use("resume_check", **args)["checks"]
    }
    a = use("review_score", **args, judgments=js)
    assert a["applicable_weight"] == 60 and a["total"] == 100
    assert not api.resume_check("论文在审", track="academic", publications=False)["ok"]


def test_mocked_web(monkeypatch, task):
    url = "https://example.org/"
    monkeypatch.setenv("CN_RESUME_URLS", json.dumps([url]))
    monkeypatch.setattr(
        files, "fetch", lambda u: (b"<script>test</script><p>Demo</p>", "text/html", u)
    )
    assert task("source_read", ref=url)["spans"] == [{"at": "L1", "text": "Demo"}]


def test_templates():
    d = use("workflow_get")
    assert set(d["templates"]) == {"industry", "academic", "statement"}
    for i in range(1, 21):
        assert f"R{i:02}" in d["checklist"]


def test_challenge_is_not_evidence():
    with pytest.raises(ValueError, match="人工验证"):
        files.extract(
            b"<title>Client Challenge</title><p>Check your browser</p>", ".html"
        )


def test_doi_metadata(monkeypatch):
    url = "https://doi.org/10.1234/test"
    meta = {"DOI": "10.1234/test", "title": "Synthetic title", "internal": "omit"}
    monkeypatch.setattr(
        files,
        "fetch",
        lambda u: (
            json.dumps(meta).encode(),
            "application/vnd.citationstyles.csl+json",
            u,
        ),
    )
    result = files.read_source(url, None, [url])
    assert "Synthetic title" in str(result) and "omit" not in str(result)
    meta["DOI"] = "10.1234/other"
    with pytest.raises(ValueError, match="不符"):
        files.read_source(url, None, [url])


@pytest.mark.parametrize("track", ["academic", "industry"])
def test_score_scale(track):
    args = dict(text="材料", track=track, jd="SQL", requirements=[{"quote": "SQL"}])
    keys = use("resume_check", **args)["checks"]
    previous = None
    for value, expected in [(0, 0), (0.5, 50), (1, 100)]:
        verdicts = {
            k: dict(value=value, quote="材料", reason="合成标尺", fix="补齐")
            for k in keys
        }
        result = use("review_score", **args, judgments=verdicts, previous=previous)
        assert result["total"] == expected
        if previous:
            assert result["delta"] == 50
        previous = result


def test_backup_roundtrip(tmp_path, monkeypatch):
    from cn_resume import cli

    monkeypatch.setattr(store, "directory", lambda: tmp_path)
    source = store.Store("original")
    with source.db:
        source.append("fact", "role", {"value": "测试"}, 0)
    source.db.close()
    backup = tmp_path / "portable.db"
    cli.archive("original", backup)
    cli.restore("copy", backup)
    with pytest.raises(FileExistsError):
        cli.restore("copy", backup)
    restored = store.Store("copy")
    assert restored.latest("fact", "role")["value"] == "测试"
    restored.db.close()


def test_reread_changed_citation(task):
    def update(value, rev):
        p = task("fact_propose", name="score", value=value, expected=rev)
        task("fact_confirm", id=p["id"])

    update("第一次", 0)
    preview = task("draft_save", name="proposal", template="{{score}}")
    update("第二次", 1)
    with pytest.raises(AssertionError, match="重新预览"):
        task("draft_save", id=preview["id"])
