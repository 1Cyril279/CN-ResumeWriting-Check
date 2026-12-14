import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .files import digest

RES = Path(__file__).parent / "resources"
if not RES.exists():
    RES = Path(__file__).resolve().parents[2] / "skills/cn-resume/references"
RULES = json.loads((RES / "rules.json").read_text(encoding="utf8"))
Track = Literal["industry", "academic"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Requirement(Strict):
    quote: str = Field(min_length=1)
    required: bool = True


class Judgment(Strict):
    value: float = Field(ge=0, le=1, multiple_of=0.5)
    quote: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    fix: str = ""


def target_map(jd, requirements, text):
    seen = set()
    rows = []
    for req in requirements:
        q = req.quote
        if q not in jd or q.casefold() in seen:
            raise ValueError("目标引用重复或无原文")
        seen.add(q.casefold())
        rows.append(
            {
                "quote": q,
                "weight": 2 if req.required else 1,
                "literal_lines": [
                    i
                    for i, t in enumerate(text.splitlines(), 1)
                    if q.casefold() in t.casefold()
                ],
            }
        )
    if jd.strip() and not rows:
        raise ValueError("请先拆解目标要求")
    return rows


def inspect_text(text, track, rows, publications):
    checks = {}
    for d in RULES[track]:
        if d == "目标覆盖":
            items = [(r["quote"], r["weight"]) for r in rows]
        elif d == "学术规范" and not publications:
            if re.search(
                r"doi\.org|10\.\d{4,9}/|在审|已发表|预印本|under review", text, re.I
            ):
                raise ValueError("请核实论文状态后纳入检查")
            continue
        else:
            items = [(name, 1) for name in RULES["anchors"][d]]
        for i, (name, w) in enumerate(items, 1):
            checks[f"{d}.{i}"] = {"criterion": name, "weight": w}
    diagnostics = []
    conflicts = []
    for i, line in enumerate(text.splitlines(), 1):
        for rid, pattern, fix in [
            (1, "参与|负责|协助", "补充个人动作，保留真实角色"),
            (4, "精通", "补充项目证据"),
            (13, r"影响因子|IF\s*=", "核对出处和年份"),
            (17, r"熟悉\s*(AI|大模型)", "补充任务、数据、流程、复核与结果"),
        ]:
            if re.search(pattern, line):
                diagnostics.append(
                    {
                        "id": f"R{rid:02}",
                        "line": i,
                        "issue": RULES["risks"][rid - 1],
                        "fix": fix,
                    }
                )
        for y, m, y2, m2 in re.findall(
            r"(\d{4})[./-](\d{1,2})\s*[-~至—–]\s*(\d{4})[./-](\d{1,2})", line
        ):
            if (
                not 1 <= int(m) <= 12
                or not 1 <= int(m2) <= 12
                or (int(y), int(m)) > (int(y2), int(m2))
            ):
                conflicts.append(f"第{i}行日期异常")
    if "\ufffd" in text or not text.strip():
        conflicts.append("文本提取异常")
    return {
        "checks": checks,
        "hints": diagnostics,
        "blocking": conflicts,
        "manual": RULES["checks"],
    }


def score(text, track, rows, publications, judgments, blockers, previous, jd=""):
    report = inspect_text(text, track, rows, publications)
    report["blocking"].extend(blockers)
    signature = digest(
        json.dumps(
            [
                track,
                jd,
                rows and [(x["quote"], x["weight"]) for x in rows],
                report["checks"],
                RULES,
            ],
            sort_keys=True,
        ).encode()
    )
    dims: dict = {}
    evidence = {}
    for k, rule in report["checks"].items():
        j = judgments.get(k)
        if not j or j.quote not in text or (j.value < 1 and not j.fix.strip()):
            report["blocking"].append(k + " 缺少判定、有效原文或修复建议")
            continue
        d = k.split(".")[0]
        a, b = dims.get(d, (0, 0))
        w = rule["weight"]
        dims[d] = (a + w * j.value, b + w)
        evidence[k] = {
            **j.model_dump(),
            "line": 1 + text[: text.index(j.quote)].count("\n"),
            "source": "host",
        }
    if judgments.keys() - report["checks"].keys():
        raise ValueError("存在未定义的评分项")
    weights = RULES[track]
    points = {
        d: weights[d] * a / b
        for d, (a, b) in dims.items()
        if b
        == sum(
            v["weight"] for k, v in report["checks"].items() if k.startswith(d + ".")
        )
    }
    maximum = sum(weights[d] for d in {key.split(".")[0] for key in report["checks"]})
    for key, record in evidence.items():
        dimension = key.split(".")[0]
        possible = sum(
            r["weight"]
            for k, r in report["checks"].items()
            if k.startswith(dimension + ".")
        )
        record["deduction"] = round(
            weights[dimension]
            * report["checks"][key]["weight"]
            * (1 - record["value"])
            / possible,
            3,
        )
        record["severity"] = "通过" if record["value"] == 1 else "建议修复"
    total = None
    if not report["blocking"] and maximum:
        total = float(
            (Decimal(str(sum(points.values()))) * 100 / maximum).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            )
        )
    delta = None
    if (
        previous
        and previous.get("signature") == signature
        and total is not None
        and previous.get("total") is not None
    ):
        delta = round(total - previous["total"], 1)
    return dict(
        report,
        signature=signature,
        total=total,
        points=points,
        applicable_weight=maximum,
        mode="targeted" if rows else "general",
        delta=delta,
        evidence=evidence,
    )
