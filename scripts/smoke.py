"""Verify both adapters using only an installed wheel and synthetic data."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client


async def verify():
    demo = (Path(__file__).resolve().parents[1] / "examples/demo.jsonl").read_text(
        "utf8"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        left, right = root / "cli", root / "mcp"
        left.mkdir()
        right.mkdir()
        proc = subprocess.run(
            [sys.executable, "-m", "cn_resume.cli", "run"],
            input=demo.encode(),
            capture_output=True,
            check=True,
            env=dict(os.environ, CN_RESUME_OUT=str(left)),
            cwd=tmp,
        )
        results = [json.loads(line) for line in proc.stdout.splitlines()]
        assert len(results) == len(demo.splitlines()) and all(
            r["ok"] and not r["warnings"] for r in results
        ), results
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "cn_resume.cli", "serve"],
            cwd=tmp,
            env={
                "CN_RESUME_OUT": str(right),
                "CN_RESUME_FONT": os.getenv("CN_RESUME_FONT", ""),
            },
        )
        async with (
            stdio_client(params) as (reader, writer),
            ClientSession(reader, writer) as client,
        ):
            await client.initialize()
            tools = (await client.list_tools()).tools
            assert len(tools) == 16
            session = ""
            last = ""
            for line, ref in zip(demo.splitlines(), results, strict=True):
                request = json.loads(line)
                name = request["tool"]
                args = request.get("args", {})
                if session and name != "target_map":
                    args["session"] = session
                if args.get("id") == "$last":
                    args["id"] = last
                reply = await client.call_tool(name, args)
                result = reply.structured_content
                assert result and result["ok"] and not result["warnings"], reply
                data = result["data"]
                session = data.get("session", session)
                last = data.get("id", last)
                if name == "target_map":
                    assert data == ref["data"]
                if name == "document_export":
                    for fmt in ["docx", "pdf"]:
                        assert data["files"][fmt]["text_order_ok"]
                    for fmt in ["md", "tex"]:
                        f = data["files"][fmt]["file"]
                        assert (left / f).read_bytes() == (right / f).read_bytes()
            print("16 MCP tools, both tracks, four exports, CLI/stdio parity OK")


if __name__ == "__main__":
    asyncio.run(verify())
