"""The CLI and MCP register exactly these operations."""

import functools
import inspect
import json
import os
import threading
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError, validate_call

from . import files, review
from .review import RULES, Judgment, Requirement, Track
from .store import Store, now, uid, validate

sessions: dict = {}
tools: dict = {}
lock = threading.RLock()


def operation(fn):
    validated = validate_call(fn)

    @functools.wraps(fn)
    def invoke(*args, **kwargs) -> dict:
        out = {"request_id": uid(), "rules": RULES["version"], "warnings": []}
        with lock:
            try:
                result = validated(*args, **kwargs)
                out.update(
                    ok=True,
                    data=result,
                    warnings=result.get("warnings", [])
                    if isinstance(result, dict)
                    else [],
                )
            except ValidationError as e:
                out.update(
                    ok=False, error="字段无效 " + str([x["loc"] for x in e.errors()])
                )
            except (KeyError, FileNotFoundError):
                out.update(ok=False, error="会话、版本或文件不存在")
            except ImportError:
                out.update(ok=False, error="请安装 cn-resume[docs,web]")
            except (UnicodeError, json.JSONDecodeError):
                out.update(ok=False, error="请提供 UTF-8 文本或有效 JSON")
            except ValueError as e:
                out.update(ok=False, error=str(e))
            except Exception as e:
                out.update(ok=False, error=type(e).__name__ + " 请检查输入、权限及格式")
        return out

    invoke.__signature__ = inspect.signature(fn).replace(  # type: ignore[attr-defined]
        return_annotation=dict[str, Any]
    )  # type: ignore[attr-defined]
    tools[fn.__name__] = invoke
    return invoke


@operation
def workflow_get():
    """Read the bilingual-track workflow, grading rubric and operation guide before starting."""
    return {
        "steps": (review.RES / "workflow.md").read_text(encoding="utf8"),
        "operations": (review.RES / "operations.md").read_text(encoding="utf8"),
        "rules": RULES,
        "templates": json.loads(
            (review.RES / "templates.json").read_text(encoding="utf8")
        ),
        "checklist": (review.RES / "checklist.md").read_text(encoding="utf8"),
    }


@operation
def session_start(profile: str = ""):
    """Open memory-only session by default. Persistent profile requires prior local enablement."""
    if profile and profile != os.getenv("CN_RESUME_PROFILE"):
        raise ValueError("请由用户在本地配置 CN_RESUME_PROFILE")
    sid = uid()
    sessions[sid] = Store(profile or None)
    return {"session": sid, "mode": "local" if profile else "temporary"}


@operation
def session_close(session: str):
    """Close session and discard its memory-only data."""
    sessions.pop(session).db.close()
    return {"closed": True}


@operation
def source_read(session: str, ref: str, offset: int = 0):
    """Read permitted relative file, directory listing or exact HTTPS URL. Offset counts spans."""
    if offset < 0:
        raise ValueError("无效偏移")
    db = sessions[session]
    root = os.getenv("CN_RESUME_ROOT")
    allowed = json.loads(os.getenv("CN_RESUME_URLS", "[]"))
    if not isinstance(allowed, list) or any(not isinstance(x, str) for x in allowed):
        raise ValueError("CN_RESUME_URLS 需要字符串数组")
    result = files.read_source(
        ref,
        Path(root).resolve() if root else None,
        allowed,
    )
    if "spans" in result:
        spans = result["spans"]
        result["spans"] = spans[offset : offset + 50]
        result["next"] = offset + 50 if len(spans) > offset + 50 else None
        result["read_at"] = now()
        cached = db.sources.setdefault(result["sha256"], dict(result, spans=[]))
        cached["spans"].extend({"at": x["at"]} for x in result["spans"])
    return result


@operation
def fact_propose(
    session: str,
    name: str,
    value: str,
    expected: int = 0,
    source_hash: str = "",
    at: str = "",
    context: str = "",
):
    """Preview atomic fact revision. context records role, metric unit, baseline and scope. Cite a loaded span or leave blank for self-report."""
    db = sessions[session]
    validate(name)
    if not value.strip() or "\n" in value or "{{" in value or "}}" in value:
        raise ValueError("请提供单行事实")
    old = db.latest("fact", name)
    if (old or {}).get("rev", 0) != expected:
        raise ValueError("请核对事实版本")
    source = {}
    if source_hash:
        record = getattr(db, "sources", {}).get(source_hash)
        if not record or not any(s["at"] == at for s in record["spans"]):
            raise ValueError("来源位置不存在，请读取对应片段")
        source = {k: record[k] for k in ("sha256", "source", "read_at")}
        source["at"] = at
    return db.request(
        "fact",
        dict(
            name=name,
            rev=expected,
            value=value,
            before=(old or {}).get("value"),
            context=context,
            source=source,
            status="有来源待核实" if source else "本人陈述",
        ),
    )


@operation
def fact_confirm(session: str, id: str):
    """Apply a fact preview ID. Persistent changes require independent terminal approval."""
    return sessions[session].execute(id, "fact")


@operation
def target_map(jd: str, requirements: list[Requirement], text: str):
    """Match exact JD quotes against lines. Missing literal matches require host review."""
    return {"requirements": review.target_map(jd, requirements, text)}


@operation
def draft_save(
    session: str,
    name: str = "",
    template: str = "",
    track: Track = "industry",
    expected: int = 0,
    submitted: bool = False,
    id: str = "",
):
    """Preview a draft containing {{fact_id}} references. Repeat with returned id to store it."""
    db = sessions[session]
    if id:
        return db.execute(id, "draft")
    validate(name)
    if not template.strip():
        raise ValueError("空草稿")
    doc = db.document(template, track, submitted)
    return db.request("draft", dict(doc, name=name, rev=expected))


@operation
def resume_check(
    text: str,
    track: Track = "industry",
    jd: str = "",
    requirements: list[Requirement] = [],
    publications: bool = True,
):
    """Return applicable rubric keys, blocking conflicts and automatic hints for a draft."""
    return review.inspect_text(
        text, track, review.target_map(jd, requirements, text), publications
    )


@operation
def review_score(
    text: str,
    judgments: dict[str, Judgment],
    track: Track = "industry",
    jd: str = "",
    requirements: list[Requirement] = [],
    publications: bool = True,
    blockers: list[str] = [],
    previous: dict | None = None,
):
    """Compute weighted score from host-reviewed items with exact quotes. Pass unresolved conflicts in blockers."""
    return review.score(
        text,
        track,
        review.target_map(jd, requirements, text),
        publications,
        judgments,
        blockers,
        previous,
        jd,
    )


@operation
def version_list(
    session: str, name: str = "", rev: int = 0, kind: Literal["draft", "fact"] = "draft"
):
    """List history and stale drafts, or retrieve one named snapshot (rev zero means latest)."""
    db = sessions[session]
    if name:
        item = db.latest(kind, name, rev)
        if not item:
            raise ValueError("版本不存在")
        if kind == "draft":
            item["exports"] = [
                {"format": fmt, "sha256": sha, "time": date}
                for fmt, sha, date in db.db.execute(
                    "select fmt,sha,stamp from exports where name=? and rev=?",
                    (name, item["rev"]),
                )
            ]
        return item
    return db.history()


@operation
def version_diff(session: str, names: list[str]):
    """Preview synchronization of selected drafts only."""
    return sessions[session].preview(names)


@operation
def version_apply(session: str, id: str):
    """Apply reviewed differences once, preserving old snapshots."""
    return sessions[session].execute(id, "sync")


@operation
def evidence_pack(project: str, approved: dict[str, str]):
    """Return masked manifest of already authorized excerpts only; exclude original files."""
    fields = ["说明", "样本", "失败修订", "评估", "版本记录", "指标口径"]
    return {
        "project": files.masked(project),
        "excerpts": {k: files.masked(approved[k]) for k in fields if approved.get(k)},
        "missing": [k for k in fields if not approved.get(k)],
    }


@operation
def interview_prepare(project: str, gaps: list[str], track: Track = "industry"):
    """Build follow-up prompts around unresolved evidence. Host asks one at a time."""
    return {
        "project": project,
        "questions": [
            "你与协作者分别做了什么？",
            (
                "如何选择基线和对照实验？"
                if track == "academic"
                else "你为何选择这个方案，有哪些交付约束？"
            ),
            *[f"关于「{g}」，有什么原始记录或反例？" for g in gaps],
            "哪次尝试失败了？你怎样验证修改后的结果？",
        ],
        "policy": "先记录候选事实，经用户确认后更新",
    }


@operation
def document_export(
    session: str,
    name: str,
    filename: str,
    rev: int = 0,
    formats: list[Literal["md", "docx", "tex", "pdf"]] = ["md"],
    engine: Literal["auto", "office", "reportlab", "xelatex"] = "auto",
):
    """Export a saved revision into configured output directory. Existing files are never replaced."""
    db = sessions[session]
    doc = db.latest("draft", name, rev)
    if not doc:
        raise ValueError("草稿不存在")
    folder = os.getenv("CN_RESUME_OUT")
    if not folder:
        raise ValueError("请设置 CN_RESUME_OUT")
    base = Path(folder).resolve() / validate(filename)
    if not base.parent.is_dir():
        raise ValueError("输出目录不存在")
    text = doc["text"]
    if "[[contact]]" in text:
        contact = os.getenv("CN_RESUME_CONTACT", "")
        if not contact.strip() or len(contact.splitlines()) != 1:
            raise ValueError("请在本地设置单行 CN_RESUME_CONTACT")
        text = text.replace("[[contact]]", contact)
    results = files.export(text, formats, base, engine)
    with db.db:
        for fmt, item in results.items():
            if "sha256" in item:
                db.db.execute(
                    "insert into exports values(?,?,?,?,?)",
                    (name, doc["rev"], fmt, item["sha256"], now()),
                )
    return {
        "files": results,
        "rev": doc["rev"],
        "warnings": [
            k + " 未通过导出或文字复检"
            for k, v in results.items()
            if "error" in v or v.get("text_order_ok") is False
        ],
    }
