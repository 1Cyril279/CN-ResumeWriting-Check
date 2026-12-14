"""Install a pinned, temporary test-only font for all GitHub runners."""

import hashlib
import os
import urllib.request
from pathlib import Path

revision = "2894aab31764f10f29c421bdfd2340d3b382d384"
url = f"https://raw.githubusercontent.com/google/fonts/{revision}/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf"
expected = "a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da"
target = Path(os.environ["RUNNER_TEMP"]) / "NotoSansSC.ttf"
with urllib.request.urlopen(url, timeout=90) as response:
    data = response.read()
if hashlib.sha256(data).hexdigest() != expected:
    raise ValueError("Unexpected test font checksum")
target.write_bytes(data)
with open(os.environ["GITHUB_ENV"], "a", encoding="utf8") as env:
    print(f"CN_RESUME_FONT={target}", file=env)
