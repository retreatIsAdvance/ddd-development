# 贡献指南

感谢参与 `ddd-development` 的改进。本项目是一个开放的 Agent Skill，同时附带可独立运行的 Python 校验脚本；文档、模板与脚本三者需要保持同步。

## 基本原则

- 校验脚本只使用 **Python 3 标准库**，不访问网络，兼容 Python 3.9+。
- 仓库根目录必须保留 `SKILL.md` 与 YAML frontmatter（`name: ddd-development`、单行 `description`），确保仓库可直接克隆为 `<skills-dir>/ddd-development` 使用。
- 面向用户的文本使用中文技术表述，不引入外部课程来源指纹；引用演示项目（如 `logistics-payroll`）时保持包名、类名与仓库实际实现一致。
- 模板占位符统一使用 `待填写`，因为 `DOC-001` / `DOC-005` 依赖该标记识别未填写产物。

## 修改门禁规则

新增或调整一条规则时，请同时完成：

1. **脚本**：在 `scripts/ddd_check.py` 中更新 `RULE_TEXT` 与对应检查逻辑；保持 `--json` 输出结构、退出码（0/1）与豁免语法 `ddd:ignore RULE-ID 原因` 不变。
2. **规则文档**：同步 `references/05-checklists.md` 的规则对照表与自检项；如涉及阶段门禁、任务路由或 Operating contract，同步 `SKILL.md`。
3. **架构说明**：涉及架构形式、模块结构、CQRS 或分包约定时，同步 `references/06-architecture-profiles.md` 与 `assets/templates/architecture.md`。
4. **自测**：在 `tests/test_ddd_check.py` 中至少补一条会触发该规则的**失败**用例，以及（如适用）合法豁免用例；保持既有夹具全绿。
5. **变更记录**：在 `CHANGELOG.md` 的 Unreleased / 新版本段落记录用户可见的变化。

## 修改模板或文档

- `assets/templates/*.md` 需保持表头列名稳定（脚本按列名识别 ID/规则描述/实现位置/验证用例），并与 `--init` 行为一致。
- 修改 `SKILL.md` 时控制篇幅（body 建议 < 500 行），详细内容放入 `references/`。
- 修改示例类名/包名时，检查 `references/`、`assets/templates/`、`scripts/ddd_check.py` 与 `SKILL.md` 中的说法是否一致。

## 本地验证

提交前在仓库根目录运行：

```bash
python3 -m py_compile scripts/ddd_check.py
python3 -m unittest discover -s tests -v
```

只运行单个用例：

```bash
python3 -m unittest tests.test_ddd_check.ClassName.test_method -v
```

CI（`.github/workflows/ci.yml`）会在 Ubuntu、macOS、Windows 及 Python 3.9 / 3.12 上运行相同检查，提交前请确保本地通过。

## 提交与 Pull Request

- 建议小步提交，提交说明写清「为什么改 / 改了什么 / 如何验证」。
- 新增或调整规则时，在 PR 描述中列出规则 ID、触发条件、豁免方式与测试覆盖。
- 不要在仓库中提交 `__pycache__`、编辑器配置、个人产物模板或真实业务项目文件。

## 许可证

提交贡献即表示同意以 [MIT License](LICENSE) 授权你的贡献。
