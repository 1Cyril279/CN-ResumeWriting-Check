import shutil

import pytest
from pypdf import PdfReader

from cn_resume.files import export


@pytest.mark.skipif(not shutil.which("xelatex"), reason="Requires TeX Live with ctex")
def test_academic_pdf(tmp_path):
    text = "# 林同学\n## 研究背景\n索引与评估 SQL 85% & a_b\n## 未来研究\n拟在相同条件下复测。"
    report = export(text, ["tex", "pdf"], tmp_path / "academic", "xelatex")
    print(report, repr(PdfReader(tmp_path / "academic.pdf").pages[0].extract_text()))
    assert report["pdf"]["text_order_ok"]
    assert len(PdfReader(tmp_path / "academic.pdf").pages) == 1
