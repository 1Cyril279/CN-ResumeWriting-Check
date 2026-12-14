# Release checklist / 发布检查

1. Verify owner, license, dependencies, package availability and namespace. Confirm the authorized registry owner before replacing the provisional GitHub namespace. Synchronize pyproject.toml, server.json, README and CHANGELOG. Verify the Skill and wheel reference hashes with scripts/package.py.
2. Require green CI for all supported environments. Test the installed wheel with a CJK font. Run a live client session in Codex and Claude Desktop. Record app version, OS, outcome, known limits and screenshots using synthetic material only.
3. Confirm OIDC trusted publishers and protected environments testpypi and pypi. Create the matching v-prefixed version tag. Dispatch Release for TestPyPI. Verify clean installation and signatures before dispatching production. Review the draft GitHub Release and checksums before publishing.
4. Validate server.json against the current MCP Registry schema and the real installer. The optional MCP extra must be installed for the stdio command. Resolve packaging and namespace verification before submitting. Never claim registration until verified.
5. For rollback, stop publishing, mark affected versions, direct users to the last known good wheel and restore a trusted profile backup into a new profile. Publish a fixed version without overwriting the original.

本地检查不代表远程 CI、客户端兼容性或发布成功。核对项目授权、包名、字体许可、分发内容、版本标签和回退方案。示例只含虚构数据。
