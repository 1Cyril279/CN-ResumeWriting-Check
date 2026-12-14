# CN Resume

A local toolkit for industry resumes, academic CVs and research statements. The host model interviews the applicant and drafts text. Python validates evidence references, scores supplied judgments and manages immutable revisions. No extra model key is required. The bundled guidance and diagnostics are primarily Chinese.

## Quick start
From the project root, activate a Python 3.11+ virtual environment.

```sh
python -m pip install ".[docs,web,mcp]"
mkdir -p out
CN_RESUME_OUT="$PWD/out" cn-resume run < examples/demo.jsonl
```

Open the fictional industry and academic examples. The exporter refuses overwrites. Set CN_RESUME_FONT to a licensed CJK TrueType font if needed. Review PDF extraction and page breaks manually. Legacy DOC needs LibreOffice. Scanned pages require a text transcript.

## Client setup
Copy skills/cn-resume into the host skill directory and expose the CLI on PATH. Alternatively configure the installed cn-resume-mcp executable as a stdio server using [this example](../../examples/mcp.json). Replace all paths. Call workflow_get for templates and rubric details. Only use one adapter for a given write.

## Data boundaries
Use session_start with no profile for memory-only work. CN_RESUME_ROOT grants access to selected files under one folder. CN_RESUME_OUT selects an existing output directory. CN_RESUME_URLS is a JSON array of exact public HTTPS addresses. Public redirects can change hosts. Use [[contact]] with a local CN_RESUME_CONTACT for export-time substitution only.

Set CN_RESUME_PROFILE and pass the same profile explicitly for local persistence. Inspect pending changes using cn-resume approve in a trusted terminal. Changes affect referenced facts only. Review version_diff before version_apply. Confirmed snapshots remain available. Archive with cn-resume archive, restore into a new profile with restore, and close sessions before delete. Remove exports and backups separately. Uninstall with pip uninstall cn-resume and remove the client entry.

Local files are unencrypted. Hosting applications may retain or transmit text. Share redacted excerpts only. Missing evidence, parse failures and conflicting claims require human review. Scores are rubric results, never hiring probabilities. Without a JD the denominator excludes targeting. Do not compare different scoring contexts.

Run pytest to contribute. See [release checks](../RELEASE.md), [security](../../SECURITY.md) and [contribution rules](../../CONTRIBUTING.md).
