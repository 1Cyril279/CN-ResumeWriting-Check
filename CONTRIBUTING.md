# 贡献 / Contributing

使用虚构数据。新增规则请给出适用范围、证据、反例、修复方式及兼容性说明。修改权重时递增规则版本并验证旧分数不会直接比较。

Use synthetic data. Include expected behavior, counterexamples, migration notes and tests. Keep the Chinese and English guides aligned. Run the following from the repository root.

```sh
python -m pip install ".[dev,docs,web,mcp]"
ruff check src tests scripts
mypy src
python -m pytest
python -m build
python scripts/package.py
```

Respect applicants and contributors. Do not disclose private information, harass contributors or submit materials without permission. Maintainers may remove abusive content.
