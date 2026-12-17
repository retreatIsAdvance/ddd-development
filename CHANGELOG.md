# Changelog

本项目的所有重要变更都记录在此文件。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.1.0] - 2026-12-17

首个版本。

### Added

- 三阶段 DDD 门禁工作流（Make it Work / Make it Right / Follow Practice）与 Operating contract。
- 基础设施职责落位规范：明确持久化/查询、缓存、领域事件与发件箱/收件箱、外部系统 ACL、对象存储、主动入口、调度/MQ 触发、启动配置与公共支撑在 `adapter.driven`、`adapter.driving`、`bootstrap`、`common` 的归属、端口依赖与边界。
- `scripts/ddd_check.py`：确定性门禁脚本，覆盖文档、分层、CQRS、多 Maven 模块、封装、测试、代码形状、包体量与注释等 29 条规则；支持 `--phase model|code|all`、`--json`、`--init`、`--arch`、`--module-layout`、`--docs`/`--src`/`--tests` 与 `--version`。
- 架构形式 `layered` / `layered-cqrs` 与模块结构 `single-module` / `multi-maven` 的显式声明、选择指南与渐进迁移说明。
- 项目产物模板：`architecture.md`、`model.md`、`glossary.md`、`rules.md`、`db.md`、`log.md`。
- 六份参考手册：事件风暴与领域建模、分层架构与代码规范、战术模式、战略设计与推广、检查清单、架构形式与模块结构。
- 演示项目关联：[logistics-payroll](https://github.com/retreatIsAdvance/logistics-payroll)，参考手册提供方案发布、工资单确认、领域服务命名、CQRS 查询隔离与多 Maven 模块对照示例。
- 安装与命令示例使用通用 Agent Skill 目录占位符（`<skill-dir>` / `<skills-dir>`），不绑定特定客户端。
- `tests/test_ddd_check.py` 自测套件（含演示项目回归与厂商名称扫描）与 GitHub Actions CI（Ubuntu Python 3.9 / 3.12，macOS / Windows Python 3.12）。
- 开源治理文件：`README.md`、`CONTRIBUTING.md`、`CHANGELOG.md`、`LICENSE`（MIT）、`.gitignore`、`.gitattributes`。
