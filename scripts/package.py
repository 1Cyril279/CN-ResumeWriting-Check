"""Assemble the portable skill and verify packaged resources."""

import json
import tomllib
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
dist = root / "dist"
skill = root / "skills" / "cn-resume"
wheel = dist / f"cn_resume-{version}-py3-none-any.whl"
bundle = dist / f"cn-resume-skill-{version}.zip"
with ZipFile(wheel) as w, ZipFile(bundle, "w", compression=ZIP_DEFLATED) as z:
    z.write(root / "LICENSE", "cn-resume/LICENSE")
    for f in sorted(skill.rglob("*")):
        if f.is_file() and f.suffix in (".md", ".json", ".yaml"):
            if f.parent.name == "references":
                assert w.read("cn_resume/resources/" + f.name) == f.read_bytes()
            z.write(f, f.relative_to(skill.parent))
manifest = json.loads((root / "server.json").read_text(encoding="utf8"))
assert manifest["version"] == manifest["packages"][0]["version"] == version
files = [wheel, dist / f"cn_resume-{version}.tar.gz", bundle, root / "server.json"]
(dist / "SHA256SUMS").write_text(
    "".join(f"{sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in files),
    encoding="utf8",
)
