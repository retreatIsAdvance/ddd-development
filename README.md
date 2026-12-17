# ddd-development

面向 **Java + Maven** 工程的领域驱动设计（DDD）开发 Skill：用三阶段强制门禁串联建模、实现与闭环，并附带可运行的确定性校验脚本 `scripts/ddd_check.py` 和项目产物模板。

- **Make it Work**：事件风暴 → 领域建模 → 规则先测后码（`--phase model`）
- **Make it Right**：分层与分包、战术模式、代码形状与模块结构（`--phase code`）
- **Follow Practice**：模型/规则/词汇/数据/代码一致、执行日志与交付闭环（`--phase all`）

门禁失败即阻断下一阶段；只允许修复，或通过显式记录的 `ddd:ignore` 豁免。

## 演示项目

完整参考实现：[logistics-payroll](https://github.com/retreatIsAdvance/logistics-payroll)（物流薪酬系统 DDD 演示项目）。

项目采用本 Skill 的 `layered-cqrs` + `multi-maven` 形态，覆盖多组织算薪（分拨与车队平级、司机跨车队按实际作业组织匹配方案）、可配置薪酬方案与版本、按组织跑批与工资单钻取、事务性发件箱与可切换 RabbitMQ 事件传输、CQRS 查询隔离；可对照其 `docs/ddd/` 产物、`payroll-domain`/`payroll-application`/`payroll-adapter-*`/`payroll-bootstrap` 源码与八页 `物流薪酬-领域模型与架构.drawio` 阅读。

## 包含内容

| 路径 | 内容 |
|---|---|
| `SKILL.md` | Skill 入口：Operating contract、任务路由、三阶段门禁、常见反模式 |
| `references/01-modeling.md` | 事件风暴、领域建模 14 步、多重性、模块划分、数据库映射 |
| `references/02-architecture-and-code.md` | 分层架构、基础设施职责落位、富领域模型、表意接口、代码形状与包规范、领域事件落地 |
| `references/03-tactical-patterns.md` | 聚合、值对象、限定、泛化及其建模、建表与实现策略 |
| `references/04-strategic-and-adoption.md` | 限界上下文、上下文集成与 ACL、CQRS、分析模式、落地推广、AI 协作边界 |
| `references/05-checklists.md` | 阶段自检、评审红线、门禁规则对照、建模练习与书目 |
| `references/06-architecture-profiles.md` | `layered` / `layered-cqrs`、`single-module` / `multi-maven` 选择、基础设施落位与迁移 |
| `assets/templates/` | 项目产物模板：`architecture.md`、`model.md`、`glossary.md`、`rules.md`、`db.md`、`log.md` |
| `scripts/ddd_check.py` | 确定性门禁脚本（Python 3 标准库，无网络依赖） |
| `tests/` | 校验脚本自测（`unittest`，临时目录生成夹具） |
| `.github/workflows/ci.yml` | GitHub Actions：Python 3.9 / 3.12 多平台矩阵 |

## 适用范围与限制

- 确定性门禁面向 **Java + Maven** 工程（`single-module` 或 `multi-maven`），按 Spring / MyBatis-Plus 常见约定检查（如 `@Service`、`BaseMapper` / Wrapper 查询）。
- 其他语言或框架可以复用建模流程、产物模板与评审清单，但需要自行适配或扩展 `scripts/ddd_check.py`。
- 方法/构造器行数（`SHAPE-001`/`SHAPE-002`）、单包类文件数（`PKG-001`）、类级注释（`COMMENT-001`）与分包约定是团队工程约定，不是 DDD 的唯一做法；可按项目调整并在 `architecture.md` / `log.md` 记录决策或豁免。
- 脚本只做确定性结构检查，不替代领域专家评审、自动化测试与架构评审。
- 运行环境：Python 3.9+（CI 覆盖 3.9 与 3.12，已在 3.12 验证）。

## 安装

仓库根目录就是 Skill 目录，可将其克隆或软链接到任意兼容 Agent Skill 的 skills 目录（下文用 `<skill-dir>` 指代实际安装路径）：

```bash
git clone https://github.com/retreatIsAdvance/ddd-development.git <skill-dir>
```

也可以把已有本地仓库软链接过去：

```bash
ln -s /path/to/ddd-development <skill-dir>
```

安装后按所用 Agent 的机制重新加载技能，或直接在任务中引用 `ddd-development`。

## 快速开始

```bash
# 1. 在目标项目生成 docs/ddd 产物骨架（默认 layered-cqrs + single-module）
python3 <skill-dir>/scripts/ddd_check.py \
  --init /path/to/project \
  --arch layered-cqrs \
  --module-layout single-module

# 2. 分阶段跑门禁
python3 <skill-dir>/scripts/ddd_check.py --root /path/to/project --phase model
python3 <skill-dir>/scripts/ddd_check.py --root /path/to/project --phase code
python3 <skill-dir>/scripts/ddd_check.py --root /path/to/project --phase all

# 3. 机器读取与版本
python3 <skill-dir>/scripts/ddd_check.py --root /path/to/project --phase all --json
python3 <skill-dir>/scripts/ddd_check.py --version
```

`--init` 不会覆盖已存在的产物文件。退出码：`0` = PASS，`1` = FAIL。

### 常用参数

| 参数 | 说明 |
|---|---|
| `--root <dir>` | 目标项目根目录，默认 `.` |
| `--docs <dir>` | 产物目录（相对项目根），默认 `docs/ddd` |
| `--phase model\|code\|all` | 检查阶段，默认 `all` |
| `--json` | 输出 JSON（`root` / `phase` / `result` / `summary` / `items`） |
| `--src` / `--tests` | 覆盖 Java 源码/测试根目录；`multi-maven` 默认自动扫描各子模块 |
| `--init <dir>` | 生成 `docs/ddd` 产物骨架 |
| `--arch layered\|layered-cqrs` | `--init` 写入的架构形式，默认 `layered-cqrs` |
| `--module-layout single-module\|multi-maven` | `--init` 写入的模块结构，默认 `single-module` |
| `--version` | 输出脚本版本 |

## 门禁规则概览

完整说明见 `references/05-checklists.md` 与脚本内 `RULE_TEXT`。

| 类别 | 规则 | 阶段 |
|---|---|---|
| 产物文档 | `DOC-001`～`DOC-004`、`DOC-008`（模型/词汇/规则/业务语言/领域事件） | model |
| 数据模型与闭环 | `DOC-005`（db）、`DOC-006`（规则-实现-测试可追溯）、`DOC-007`（执行日志） | code / all |
| 分层与依赖 | `ARCH-001`～`ARCH-004`、`ARCH-006`、`ARCH-007` | code / all |
| 架构声明 | `ARCH-005`（架构形式）、`MOD-001`（模块结构） | code / all |
| CQRS | `CQRS-001`～`CQRS-003`（仅 `layered-cqrs` 启用，`layered` 下 SKIP） | code / all |
| 多 Maven 模块 | `MOD-002`（父 pom 与子模块齐全）、`MOD-003`（角色与依赖方向） | code / all（仅 `multi-maven` 启用） |
| 战术封装 | `ENCAP-001`～`ENCAP-003`、`TEST-001` | code / all |
| 代码形状与组织 | `SHAPE-001`、`SHAPE-002`、`PKG-001`、`COMMENT-001` | code / all |

### 豁免

确属过渡期或不适用时，在违规行（文档或同行代码）写：

```java
// ddd:ignore RULE-ID 简短原因
```

原因必填（至少 3 个字符），并在 `docs/ddd/log.md` 记录豁免与移除计划。无条件或空原因的豁免视为 FAIL。

### 架构形式与模块结构

- `layered`：只强制分层与分包；`layered-cqrs`：分层 + `XxxCommandService` / `XxxQueryService` 分离 + 查询走 `XxxQueryDao` 直接 SQL。
- `single-module`：按包分层分包；`multi-maven`：父 pom + 按层拆 Maven 子模块，编译期约束依赖方向，要求至少包含 `*-domain` 与 `*-application`，且 `domain`/`common` 模块零框架依赖（test/provided 除外）。
- 基础设施不单设顶层 `infrastructure` 层：持久化/查询/缓存/事件发件箱/外部 ACL/对象存储归 `adapter.driven`，HTTP/RPC/页面/导入/调度/MQ 触发归 `adapter.driving`，启动/配置/装配/资源/DB 迁移归 `bootstrap`（单模块为启动类根包 `config` + `resources`），`common` 仅放零框架依赖基类与工具；详见 `references/06-architecture-profiles.md` 与 `docs/ddd/architecture.md` 模板。

选择、目录示例与渐进迁移见 `references/06-architecture-profiles.md`，并在 `docs/ddd/architecture.md` 首部显式声明。

## 仓库结构

```text
ddd-development/
├── SKILL.md
├── references/
│   ├── 01-modeling.md
│   ├── 02-architecture-and-code.md
│   ├── 03-tactical-patterns.md
│   ├── 04-strategic-and-adoption.md
│   ├── 05-checklists.md
│   └── 06-architecture-profiles.md
├── assets/
│   └── templates/
│       ├── architecture.md
│       ├── model.md
│       ├── glossary.md
│       ├── rules.md
│       ├── db.md
│       └── log.md
├── scripts/
│   └── ddd_check.py
├── tests/
│   └── test_ddd_check.py
├── .github/workflows/ci.yml
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

仓库根目录即 Skill 根目录（`SKILL.md` 在根），可直接克隆或软链接为 `<skills-dir>/ddd-development` 使用。

## 开发与自测

只依赖 Python 3 标准库，无需安装第三方包：

```bash
python3 -m py_compile scripts/ddd_check.py
python3 -m unittest discover -s tests -v
```

测试会在临时目录生成 `single-module` / `multi-maven` 夹具，覆盖 `--version`、`--json`、`--init` 幂等、三阶段门禁、合法与违规样例、豁免、模块依赖倒挂，以及来源指纹回归扫描。CI 在 Ubuntu（Python 3.9 与 3.12）、macOS（3.12）和 Windows（3.12）上运行相同命令。

## 贡献

欢迎提交 Issue 与 Pull Request。修改规则或模板前请先阅读 `CONTRIBUTING.md`：新增/调整门禁规则时，需要同步更新脚本规则文案、`references/05-checklists.md`、`SKILL.md` 中相关门禁说明以及正反自测，并保持文档与模板一致。

## 版本

当前版本 `0.1.0`，变更记录见 `CHANGELOG.md`。

## 许可证

采用 [MIT License](LICENSE)。版权人：abel_yang（GitHub：[@retreatIsAdvance](https://github.com/retreatIsAdvance)）。
