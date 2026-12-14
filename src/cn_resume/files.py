"""Bounded input and single-column output. No document macros or repository code."""

import hashlib
import http.client
import ipaddress
import os
import re
import shutil
import socket
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit
from zipfile import ZipFile

LIMIT = 8_000_000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def masked(text):
    return re.sub(
        r"[\w.+-]+@[\w.-]+|(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)|\b\d{17}[\dXx]\b",
        "[已遮盖]",
        text,
    )


def fetch(url):
    headers = {"User-Agent": "CNResume/1.0"}
    if urlsplit(url).hostname == "doi.org":
        headers["Accept"] = "application/vnd.citationstyles.csl+json"
    for _ in range(5):
        u = urlsplit(url)
        if (
            u.scheme != "https"
            or not u.hostname
            or u.port not in (443, None)
            or u.username is not None
        ):
            raise ValueError("仅支持公开 HTTPS 地址")
        host = u.hostname.encode("idna").decode()
        addresses = [
            str(x[4][0]) for x in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        ]
        if not addresses or any(
            not ipaddress.ip_address(a).is_global
            or ipaddress.ip_address(a).is_multicast
            for a in addresses
        ):
            raise ValueError("仅允许公网地址")
        conn = http.client.HTTPSConnection(host, 443, timeout=10)
        # Pin the checked address while preserving TLS hostname verification.
        conn._create_connection = lambda pair, timeout, source_address: (  # type: ignore[attr-defined]
            socket.create_connection((addresses[0], 443), timeout)
        )  # type: ignore[attr-defined]
        try:
            conn.request(
                "GET",
                quote(u.path or "/", safe="/%:@-._~")
                + ("?" + quote(u.query, safe="=&%") if u.query else ""),
                headers=headers,
            )
            res = conn.getresponse()
            if res.status in (301, 302, 303, 307, 308):
                url = urljoin(url, res.getheader("Location") or "")
                continue
            if res.status != 200:
                raise ValueError("链接未核验，请提供本地副本")
            data = res.read(LIMIT + 1)
            if len(data) > LIMIT:
                raise ValueError("文件超过 8 MB")
            return data, res.headers.get_content_type(), url
        finally:
            conn.close()
    raise ValueError("重定向次数过多")


def convert(data, suffix, target):
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        raise ValueError("缺少 LibreOffice，请提供 DOCX")
    with tempfile.TemporaryDirectory() as t:
        file = Path(t) / ("source." + suffix)
        file.write_bytes(data)
        subprocess.run(
            [
                exe,
                "-env:UserInstallation=" + (Path(t) / "profile").as_uri(),
                "--headless",
                "--convert-to",
                target,
                "--outdir",
                t,
                str(file),
            ],
            cwd=t,
            timeout=40,
            check=True,
            capture_output=True,
        )
        return file.with_suffix("." + target).read_bytes()


def extract(data, ext):
    if ext == ".pdf":
        from pypdf import PdfReader

        doc = PdfReader(BytesIO(data))
        if len(doc.pages) > 80:
            raise ValueError("请先选择相关页")
        return [
            (f"p{i}", page.extract_text() or "") for i, page in enumerate(doc.pages, 1)
        ]
    if ext == ".doc":
        data, ext = convert(data, "doc", "docx"), ".docx"
    if ext == ".docx":
        from docx import Document
        from docx.table import Table

        if sum(i.file_size for i in ZipFile(BytesIO(data)).infolist()) > 40_000_000:
            raise ValueError("解压后过大")
        return [
            (
                f"block{i}",
                " ".join(c.text for row in item.rows for c in row.cells)
                if isinstance(item, Table)
                else item.text,
            )
            for i, item in enumerate(Document(BytesIO(data)).iter_inner_content(), 1)
        ]
    if ext == ".html":
        from bs4 import BeautifulSoup

        html = BeautifulSoup(data, "html.parser")
        if html.title and re.search(
            r"client challenge|just a moment|access denied|captcha|验证访问",
            html.title.get_text(),
            re.I,
        ):
            raise ValueError("网页要求人工验证，请提供获准的本地副本")
        for elem in html.select("script,style,nav,footer"):
            elem.decompose()
        text = html.get_text("\n", strip=True)
    else:
        text = data.decode("utf-8-sig")
    return [(f"L{i}", line) for i, line in enumerate(text.splitlines(), 1)]


def read_source(ref, root, urls):
    if ref.startswith("https://"):
        if ref not in urls:
            raise ValueError("请在启动时用 CN_RESUME_URLS 指定此完整网址")
        data, mime, final = fetch(ref)
        if urlsplit(ref).hostname == "doi.org" and mime in (
            "application/vnd.citationstyles.csl+json",
            "application/json",
        ):
            import json

            meta = json.loads(data)
            if (
                not meta.get("title")
                or not meta.get("DOI")
                or meta["DOI"].lower() != urlsplit(ref).path.lstrip("/").lower()
            ):
                raise ValueError("DOI 与返回元数据不符")
            data = json.dumps(
                {
                    k: meta[k]
                    for k in [
                        "DOI",
                        "title",
                        "author",
                        "issued",
                        "container-title",
                        "volume",
                        "issue",
                        "page",
                        "type",
                    ]
                    if k in meta
                },
                ensure_ascii=False,
                indent=2,
            ).encode()
            mime = "text/plain"
        ext = {
            "text/html": ".html",
            "application/pdf": ".pdf",
            "text/plain": ".txt",
        }.get(mime)
        if not ext:
            raise ValueError("不支持的网页类型")
        label = final.split("?")[0]
    else:
        if not root:
            raise ValueError("请先配置 CN_RESUME_ROOT")
        path = (root / ref).resolve()
        if not path.is_relative_to(root) or any(
            x.startswith(".") for x in path.relative_to(root).parts
        ):
            raise ValueError("文件不在允许的范围内")
        if path.is_dir():
            return {
                "files": [
                    f.name
                    for f in sorted(path.iterdir())
                    if f.is_file() and not f.is_symlink() and not f.name.startswith(".")
                ][:80],
                "hint": "选择具体文件逐个读取",
            }
        ext = path.suffix.lower()
        if (
            ext
            not in ".pdf .docx .doc .md .txt .py .js .ts .toml .json .java .go .rs .cpp .tex .yaml .yml .csv".split()
            or not path.is_file()
            or path.stat().st_size > LIMIT
        ):
            raise ValueError("格式或大小不支持")
        data = path.read_bytes()
        label = str(path.relative_to(root))
    rows = extract(data, ext)
    spans = [{"at": at, "text": masked(t)} for at, t in rows if t.strip()]
    if not spans:
        raise ValueError("没有可提取文本，请提供文字版")
    warnings = []
    if ext in (".pdf", ".doc", ".docx"):
        warnings.append("请对照原件确认顺序、文本框和页眉内容")
    if ext == ".pdf" and len(rows) != len(spans):
        warnings.append("部分页面无文字层")
    return {
        "source": label,
        "sha256": digest(data),
        "spans": spans,
        "warnings": warnings,
    }


def lines(text):
    for line in text.splitlines():
        if line.strip():
            yield min(3, len(line) - len(line.lstrip("#"))), line.lstrip("# ").strip()


def word(text):
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2)
    section.top_margin = section.bottom_margin = Cm(1.9)
    for level, s in lines(text):
        p = doc.add_paragraph(style=f"Heading {level}" if level else "Normal")
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.18
        r = p.add_run(s)
        r.font.name = "Arial"
        r._element.rPr.rFonts.set(  # type: ignore[union-attr]
            qn("w:eastAsia"),
            "Arial Unicode MS" if os.name != "nt" else "Microsoft YaHei",
        )
        r.font.size = Pt([10.5, 20, 14, 12][level])
        r.font.bold = bool(level)
        r.font.color.rgb = RGBColor.from_string("153F66" if level else "202E39")
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def tex(text):
    escapes = {c: "\\" + c for c in "#$%&_{}"}
    escapes.update(
        {
            "_": r'\char"005F{}',
            "\\": r"\textbackslash{}",
            "~": r"\textasciitilde{}",
            "^": r"\textasciicircum{}",
        }
    )
    body = [
        r"\documentclass[UTF8,11pt,fontset=fandol]{ctexart}",
        r"\usepackage[a4paper,margin=20mm]{geometry}",
        r"\XeTeXgenerateactualtext=1",
        r"\IfFontExistsTF{WenQuanYi Zen Hei}{%",
        r"\setCJKmainfont[AutoFakeBold=2]{WenQuanYi Zen Hei}%",
        r"\setCJKsansfont[AutoFakeBold=2]{WenQuanYi Zen Hei}%",
        r"}{}",
        r"\pagestyle{empty}\setlength{\parindent}{0pt}\sloppy\begin{document}",
    ]
    for level, s in lines(text):
        s = "".join(escapes.get(c, c) for c in s)
        body.append(
            ["", r"\section*", r"\subsection*", r"\subsubsection*"][level]
            + "{"
            + s
            + r"}\par\smallskip"
        )
    return ("\n".join(body) + r"\end{document}").encode()


def pdf(text):
    from html import escape

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    font = next(
        (
            p
            for p in [
                os.getenv("CN_RESUME_FONT"),
                "/Library/Fonts/Arial Unicode.ttf",
                "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
                "C:/Windows/Fonts/simhei.ttf",
            ]
            if p and Path(p).is_file()
        ),
        None,
    )
    if not font:
        raise ValueError(
            "请配置可嵌入中文 TrueType 字体 CN_RESUME_FONT，或安装 LibreOffice"
        )
    face = TTFont("ResumeCJK", font)
    missing = {
        c for c in text if not c.isspace() and not face.face.charToGlyph.get(ord(c))
    }
    if missing:
        raise ValueError("字体缺字，请更换字体")
    pdfmetrics.registerFont(face)
    out = BytesIO()
    story = []
    for level, s in lines(text):
        size = [10.5, 21, 14, 12][level]
        style = ParagraphStyle(
            "body",
            fontName=face.fontName,
            fontSize=size,
            leading=size * 1.5,
            textColor="#153F66" if level else "#202E39",
            wordWrap="CJK",
            keepWithNext=bool(level),
            spaceBefore=7 if level else 0,
            spaceAfter=4,
        )
        story.append(Paragraph(escape(s), style))
    SimpleDocTemplate(
        out, pagesize=A4, leftMargin=48, rightMargin=48, topMargin=45, bottomMargin=45
    ).build(story)
    return out.getvalue()


def export(text, formats, base, engine="auto"):
    results: dict = {}
    for fmt in dict.fromkeys(formats):
        try:
            if fmt not in {"md", "tex", "docx", "pdf"}:
                raise ValueError("未知格式")
            file = base.with_suffix("." + fmt)
            backend = fmt
            if fmt == "pdf":
                backend = engine
                if engine == "auto":
                    backend = (
                        "office"
                        if shutil.which("soffice") or shutil.which("libreoffice")
                        else "reportlab"
                    )
                if backend == "office":
                    try:
                        data = convert(word(text), "docx", "pdf")
                    except (OSError, subprocess.SubprocessError, ValueError):
                        if engine != "auto":
                            raise
                        data = pdf(text)
                        backend = "reportlab-fallback"
                elif backend == "xelatex":
                    with tempfile.TemporaryDirectory() as t:
                        (Path(t) / "cv.tex").write_bytes(tex(text))
                        subprocess.run(
                            [
                                "xelatex",
                                "-no-shell-escape",
                                "-halt-on-error",
                                "-interaction=nonstopmode",
                                "cv.tex",
                            ],
                            cwd=t,
                            timeout=40,
                            capture_output=True,
                            check=True,
                        )
                        data = (Path(t) / "cv.pdf").read_bytes()
                else:
                    data = pdf(text)
            else:
                data = {"md": str.encode, "tex": tex, "docx": word}[fmt](text)
            check = {}
            if fmt in ("pdf", "docx"):
                rows = extract(data, "." + fmt)

                def compact(s):
                    return re.sub(r"\s+", "", s)

                ok = compact("".join(t for _, t in rows)) == compact(
                    "".join(s for _, s in lines(text))
                )
                if fmt == "pdf" and engine == "auto" and not ok:
                    data = pdf(text)
                    backend = "reportlab-fallback"
                    rows = extract(data, ".pdf")
                    ok = compact("".join(t for _, t in rows)) == compact(
                        "".join(s for _, s in lines(text))
                    )
                check = {
                    "text_order_ok": ok,
                    "pages": len(rows) if fmt == "pdf" else None,
                    "visual_review": "待人工确认",
                }
            with file.open("xb") as stream:
                stream.write(data)
            results[fmt] = {
                "file": file.name,
                "sha256": digest(data),
                "backend": backend,
                **check,
            }
        except FileExistsError:
            results[fmt] = {"error": "文件已存在，请另选名称"}
        except Exception as exc:
            results[fmt] = {
                "error": str(exc)
                if isinstance(exc, ValueError)
                else type(exc).__name__ + " 请检查转换器、字体和格式依赖"
            }
    return results
