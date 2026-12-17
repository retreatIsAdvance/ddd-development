---
name: ddd-development
description: 领域驱动设计（DDD）生产级开发 Skill：强制三阶段门禁工作流（Make it Work 建模与行为 → Make it Right 架构与实现 → Follow Practice 日志与闭环），内置可运行的确定性校验脚本 ddd_check.py 与项目产物模板（领域模型/统一语言/业务规则表/数据模型/日志），覆盖事件风暴、领域建模、数据库设计、分层架构、富领域模型（实体/聚合/值对象/限定/泛化/领域服务/工厂/仓库/乐观锁）、限界上下文与 CQRS、遗留系统改造和推广、AI 协作边界与局限。用于 DDD 设计/建模/编码/评审/重构/改造任务。
---

# DDD Development

Every DDD task runs three gates **in order**. No skipping, no silent waivers:

1. **Make it Work** — model the domain and prove behavior（建模 + 规则先测后码）
2. **Make it Right** — architecture, boundaries and code shape（分层 + 战术模式 + 确定性工程门）
3. **Follow Practice** — log, artifacts in sync, small commits（闭环与治理）

A failed gate stops the next phase. Fix the root cause; only an explicit, recorded waiver may bypass a check.

## 适用范围与前提

- **演示项目**：[logistics-payroll](https://github.com/retreatIsAdvance/logistics-payroll)（物流薪酬系统，`layered-cqrs` + `multi-maven`）。下文关于薪酬方案发布、工资单确认、组织小计、查询 DAO 与事务性发件箱的示例，可在其 `payroll-*` 模块、`docs/ddd/` 产物与八页架构图中找到对应实现。
- 确定性门禁面向 **Java + Maven** 工程（`single-module` 或 `multi-maven`），并按 Spring / MyBatis-Plus 的常见约定进行检查（如 `@Service`、`BaseMapper`/Wrapper）。其他语言或框架可以复用建模流程、产物模板和人工评审清单，但需要自行适配或扩展 `scripts/ddd_check.py`。
- 方法/构造器行数、参数个数、单包类文件数、注释与分包约束是本 skill 的**团队工程约定**，不等同于 DDD 的唯一正确做法；项目可按实际情况调整，并通过 `architecture.md` 与 `log.md` 记录决策或豁免。
- 校验脚本只依赖 Python 3 标准库，不访问网络。推荐 Python 3.9 及以上版本；已在 Python 3.12 上验证。
- 本 skill 不替代领域专家评审、自动化测试与架构评审；脚本通过只代表确定性结构约束通过。

## Operating contract（每次任务先执行）

1. **分类任务模式**（见「任务路由」），确定本次切片范围与领域专家/评审人。
2. **选择架构形式与模块结构（显式声明）**：先检查 `docs/ddd/architecture.md`；缺失时向用户确认两个选择：
   - 架构形式：`layered`（分层：分层 + 分包约束，不强制命令/查询分离）或 `layered-cqrs`（CQRS，默认推荐：分层 + `XxxCommandService`/`XxxQueryService` 分离 + 查询走 `QueryDao` 直接 SQL）
   - 模块结构：`single-module`（单模块工程，按包分层分包，默认）或 `multi-maven`（父 pom + 多个 Maven 子模块，按层拆模块、编译期约束依赖方向）
   再执行：`python3 <skill-dir>/scripts/ddd_check.py --init <project_root> --arch <layered|layered-cqrs> --module-layout <single-module|multi-maven>`（默认 `--arch layered-cqrs --module-layout single-module`）。后续 Phase 2 与门禁以 `architecture.md` 的「架构形式」「模块结构」键值为准。
3. **确保产物目录存在**：`docs/ddd/{architecture.md, model.md, glossary.md, rules.md, db.md, log.md}`。缺失时执行 `--init`（同上，保留已有文件；`<skill-dir>` 指本 Skill 所在目录；`--docs` 可改产物目录。）
4. **每完成一个可验证单元立即跑门禁**（不要攒到最后）：
   - 建模完成：`python3 <skill-dir>/scripts/ddd_check.py --root <root> --phase model`
   - 代码完成：`python3 <skill-dir>/scripts/ddd_check.py --root <root> --phase code`
   - 交付前：`python3 <skill-dir>/scripts/ddd_check.py --root <root> --phase all`
   - 需要机器读取时加 `--json`；退出码 0 = PASS，1 = FAIL。
5. **门禁失败处理**：定位根因并修复，重跑门禁。只允许三种合法出口：
   - 修复后 PASS；
   - 确属不适用/过渡期，在违规行（文档）或同行代码加 `// ddd:ignore <RULE-ID> <原因>`（原因必填；`ARCH-006`/`ARCH-007`、`CQRS-001`/`002`/`003`、`MOD-002`/`MOD-003` 的文件级失败可在违规文件（`pom.xml`）或 `architecture.md` 写 waiver），并在 `log.md` 记录豁免与移除计划；
   - 环境无 Java 源码时相关规则自动 `SKIP`，不得手工宣称通过。
6. **Definition of Done（缺一不可）**：
   - [ ] `--phase all` 输出 `RESULT: PASS`（豁免项已记录）
   - [ ] `architecture.md` 与 `model.md` / `glossary.md` / `rules.md` / `db.md` 随代码同步更新
   - [ ] `log.md` 新增本次决策、改动、验证证据
   - [ ] 提交说明含「为什么改 / 改了什么 / 如何验证（门禁输出）」
   - [ ] 代码评审按 `references/05-checklists.md` 红线自查

## 产物协议（项目内，非 skill 目录）

```
docs/ddd/
├── architecture.md 架构声明（架构形式 layered|layered-cqrs、模块结构 single-module|multi-maven、CQRS 四层面、分层分包约定、决策记录）
├── model.md      领域模型（业务语言；模块依赖、类图、不变式）
├── glossary.md   统一语言词汇表（中文 / 英文 / 缩写 / 说明）
├── rules.md      业务规则表（ID / 模块 / 规则描述 / 不变式 / 实现位置 / 验证用例）
├── db.md         数据模型（表清单 + 建表说明）
└── log.md        执行日志（时间 / 阶段 / 动作决策 / 理由 / 验证证据）
```

- `architecture.md` 头部键值区必须声明 `架构形式：layered | layered-cqrs`（`ARCH-005`）与 `模块结构：single-module | multi-maven`（`MOD-001`，支持中英文冒号与别名「单模块 / 多 Maven 模块」）；Phase 2 的分层/分包/CQRS/模块结构约束以它为准，模板见 `assets/templates/architecture.md`，细节见 `references/06-architecture-profiles.md`。
- `multi-maven` 时根 `pom.xml` 须为 `packaging=pom` 且 `<modules>` 至少 2 个子模块、模块目录与 `pom.xml` 齐全（`MOD-002`）；子模块按 `*-domain` / `*-application` / `*-adapter-driven` / `*-adapter-driving` / `*-bootstrap`（可选 `*-common` / `*-test-support`）命名，Maven 依赖方向符合外层依赖内层，`domain`/`common` 不声明编译/运行外部依赖（`MOD-003`）；门禁自动扫描所有子模块的 `src/main/java` 与 `src/test/java`。
- `rules.md` 每行即一条规则契约：...`实现位置` 写 `类名#方法名`，`验证用例` 写 `测试类#测试方法`；`ddd_check.py` 的 `DOC-006` 会核对二者在源码与测试中真实存在——**没有验证用例的规则视为未完成**。
- 模板见 `assets/templates/`；字段与示例参考模板表头，不要改动列名（脚本按列名识别）。

## 任务路由

| 任务模式 | 起点 | 必过门禁 | 主要参考 |
|---|---|---|---|
| 新建系统/新模块 | `--init --arch --module-layout` 选架构形式与模块结构 → 事件风暴 → 领域建模 | model → code → all | 01、02、03、06 |
| 增改业务规则/需求 | `rules.md` 先加/改规则与测试 → 改模型 → 改代码/库 | model → code（DOC-006 必须过） | 01、02、03、05 |
| 代码评审/重构 | 先跑 `--phase all` 拿基线 → 按红线逐条审 → 小步重构 | all | 02、03、05、06 |
| 遗留系统改造 | 反推领域模型 → 定目标模型 → 演进路线 → 精益切片 | 每个切片 model → code → all | 04、05、06 |
| 架构/上下文/CQRS 设计 | `architecture.md` 选架构形式、模块结构与 CQRS 四层面 → 上下文划分、防腐层、读模型设计 | ARCH-005/006/007 + CQRS-001/002/003（仅 layered-cqrs）+ MOD-001/002/003（multi-maven）+ 评审 | 04、06 |
| 团队推广 | 试点四条件 → 六节点流程 → 年度审计 | `--phase all` 纳入 CI | 04 |

## Phase 1 — Make it Work（建模与行为）

### 1.1 捕获行为需求：事件风暴
三步，只列主要步骤、宜粗不宜细：
1. **领域事件**（橙）：业务关注、已发生、产生影响的事；命名「……已 ……」（完成时被动语态），业务术语优先；**排除技术事件和查询**。
2. **命令**（水蓝，贴在事件上方）+ **执行者**（粉，角色非人名）+ **查询数据**（绿）。
3. **领域名词**（黄）：从命令/事件/执行者/查询数据提取并聚类；名词只是素材，不等于实体。

产出：事件/命令/角色/名词图表、**业务规则表**（含模块列）、**领域事件模型**（写入 `model.md` 的「领域事件」章节：事件名 / 触发命令与执行者 / 触发时机与代码位置 / 携带业务信息 / 关注方）、统一语言约定（如统一用「添加」）。细节见 `references/01-modeling.md`。

### 1.2 领域建模
按 14 步推进（详见 `references/01-modeling.md`）：名词候选实体 → 关联 → **多重性四问** → 1:1 按关注点决定是否合并 → 抽象分类 → 自关联写角色名 → 多对多拆解判断 → 多关联角色名 → 操作/方法 → 约束 `{…}` → 模块与包图（依赖方→被依赖方）→ 词汇表 → 领域专家评审。

生产级要求：
- **模型只用业务语言**，不得出现表、字段、DTO、缓存等技术概念（`DOC-004` 强制检查）。
- 每条约束/不变式必须有编号 `R-xxx` 并进入 `rules.md`，同时声明归属聚合与实现/验证位置（`DOC-003`、`DOC-006`）。
- **领域事件必须落成模型并真实使用**：`model.md` 含「领域事件」章节与至少 1 条完成时事件（`DOC-008`）；事件要抽取为领域层事件模型（事件契约 + 不可变事件类型 + 发布端口），在状态变更/保存成功后由应用层真实发布并被订阅方消费（审计、通知、读模型投影、跨上下文集成等），不能只停留在注释或文档；生产通常多副本实例，必须落实「事务性发件箱 + 至少一次投递 + 消费端幂等」：业务事务同写发件箱（回滚则事件撤销），提交后与定时轮询由中继器投递，失败指数退避重试，多副本用条件更新原子领取 + 租约过期回收，成功才标记已发送；发布端口须可按配置切换（本地广播默认 / MQ 适配器如 RabbitMQ、Kafka），MQ 信封复用稳定 `eventId`，消费端按「消费者 + eventId」收件箱幂等去重（业务消费者将占位与副作用放同一本地事务）；不得预建无人订阅的死事件类，无业务消费者时至少由审计监听器消费并在 `log.md` 记录理由。
- **把非法状态变成不可能**：分类、值对象、约束、状态机先于实现思考；边界处校验一次，内部信任。

### 1.3 先测后码（领域规则 TDD）
对 `rules.md` 中每条规则：
1. 先在测试中写一个**失败**测试，方法名与 `rules.md` 的 `验证用例` 一致。
2. 运行并确认它因预期原因失败。
3. 写最小实现使其通过；再重构。
4. 若无法写出诚实的测试（依赖外部/成本过高），不要造一个假测试；改用领域层可测切面或在 `log.md` 说明并挂豁免。

### 1.4 Gate G1 — model
运行 `--phase model`。必须 `DOC-001`～`DOC-004`、`DOC-008` 全部 PASS（或合规豁免）：
- [ ] `model.md` 已填写，无占位内容（`DOC-001`）
- [ ] `glossary.md` ≥1 条词汇（`DOC-002`）
- [ ] `rules.md` 含必需列且每条 ID/描述/实现/验证齐全（`DOC-003`）
- [ ] 模型图无技术术语（`DOC-004`）
- [ ] `model.md` 含「领域事件」章节且至少 1 条「……已……」完成时事件（`DOC-008`）
- [ ] 与领域专家评审通过，`log.md` 已记录建模决策

## Phase 2 — Make it Right（架构与代码）

### 2.1 架构设计
先读 `docs/ddd/architecture.md`，按声明的架构形式（`layered` 或 `layered-cqrs`，默认推荐 `layered-cqrs`）与模块结构（`single-module` 或 `multi-maven`，默认 `single-module`）执行；形式、模块结构或 CQRS 层面变化须同步修改该文件与 `log.md`。详见 `references/06-architecture-profiles.md`。

- 模块结构（`MOD-001/002/003`）：
  - `single-module`：单个 Maven 工程/单模块，按包分层分包；沿用现有分层与 CQRS 门禁，`MOD-002/003` SKIP。
  - `multi-maven`：父 pom（`packaging=pom`）+ 多个子模块，推荐 `<app>-domain`（纯 Java 零框架依赖）→ `<app>-application`（依赖 domain）→ `<app>-adapter-driven` / `<app>-adapter-driving`（依赖 domain、application，互不依赖）→ `<app>-bootstrap`（启动入口、配置、资源、集成测试）；可选 `<app>-common`（纯 Java）与 `<app>-test-support`（测试夹具，仅 test scope）。
  - Maven 依赖方向必须与包边界一致：外层模块依赖内层模块；`domain`/`common` 模块 POM 不声明编译/运行外部依赖（测试 scope 除外）；`adapter-driving` 不得依赖 `adapter-driven`；启动与资源放 `bootstrap`。包名/分类目录保持不变，脚本按各模块 `src/main/java`、`src/test/java` 汇总检查。

- 分层与分包（两种形式共同硬约束，`ARCH-005/006/007`）：
  - 层：`adapter.driving`（Controller/RPC/MQ）、`adapter.driven`（`XxxRepositoryJdbc`、`XxxQueryDao`、`RebuiltXxx`、gateway ACL）、`application`、`domain`、`common`；`adapter/` 下文件必须位于 `adapter/driving/` 或 `adapter/driven/`。
  - `application.<module>`：`XxxCommandService` / `XxxQueryService`、每功能独立 `XxxRequest` / `XxxResponse` DTO、`XxxAssembler` / `XxxUpdator`；不得 import `.adapter.`。
  - `domain.<module>`：按聚合根命名包（聚合根、子实体、值对象、领域服务、工厂/Builder、`XxxRepository` 接口）；`XxxRepositoryJdbc` 实现放 `adapter.driven.persistence`。
  - `adapter.driving` 不得 import `.adapter.driven.`，不得 import/引用 `*Repository`（Controller 不绕过应用层直连仓库）。
- 基础设施落位（默认不单设顶层 `infrastructure` 层）：持久化/查询 `adapter.driven.persistence`、缓存 `adapter.driven.cache`、领域事件/发件箱/收件箱 `adapter.driven.event` 与 `adapter.driven.persistence.outbox`、外部系统 ACL `adapter.driven.gateway`、对象存储 `adapter.driven.storage`；HTTP/RPC/页面/导入/调度/MQ 触发在 `adapter.driving.<protocol|scheduler|mq>`；启动、配置、装配、资源与迁移在 `bootstrap`（单模块放启动类根包 `config` 与 `src/main/resources`）；`common` 只放零框架依赖基类/工具。业务内核只依赖端口，由 `bootstrap` 注入实现；适配器/监听器不写业务规则，缓存不作事实源，密钥不硬编码；已有 `infrastructure` 包视为等价适配层并记录映射。详见 `references/06-architecture-profiles.md` 与 `references/02-architecture-and-code.md`。
- 查询：`Controller → XxxQueryService → XxxQueryDao` 直接查询返回 DTO（原生 SQL 或 MyBatis-Plus `BaseMapper`/Wrapper），**不重建聚合**（`CQRS-002`/`CQRS-003`）。
- `layered-cqrs`（默认）：application 层至少各 1 个 `XxxCommandService` / `XxxQueryService`，且所有 `@Service` 类名以 `CommandService`/`QueryService` 结尾（`CQRS-001`）；查询侧不得引用 `Repository`，`adapter.driven` 至少 1 个 `QueryDao` 实现含直接查询（`select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper，`CQRS-002`/`CQRS-003`）。
- `layered`：只强制分层与分包；CQRS-001/002/003 SKIP，可按需渐进升级。
- 依赖规则：**只能外层依赖内层**；仓库接口在 domain、实现在 adapter；领域层方法签名不出现应用层 DTO（沿用 `ARCH-001`～`ARCH-004`）。
- 大系统：划分**限界上下文**（局部一致，一上下文一套统一语言；粒度按认知负载 5–9 人、分工、概念耦合性；微服务边界不得与上下文边界交错）；跨上下文经**防腐层 ACL**；读多写少/查询复杂时按需启用 **CQRS 四层面**（代码结构分离必选 / 应用服务分离 / 数据库结构分离 / 数据库实例分离）并写入 `architecture.md`。详见 `references/04-strategic-and-adoption.md`。

### 2.2 数据库设计
由领域模型推导（详见 `references/01-modeling.md`）：实体→表；属性→列；1:N 多在端加外键（`NOT NULL` 由多重性决定）；M:N 必须关联表；关联实体独立表；所有表加 `id`（无业务含义）、`tenant_id`、`created_at/created_by/last_updated_at/last_updated_by`；聚合根表加 `version`；命名查词汇表；逻辑外键可用虚拟外键；3NF 反向验证。泛化建表策略见 `references/03-tactical-patterns.md`。产物落入 `db.md`。

### 2.3 战术模式实现（详见 `references/02-architecture-and-code.md`、`references/03-tactical-patterns.md`）
| 主题 | 硬性要求 |
|---|---|
| 富领域模型 | 属性私有；只读属性无 setter；setter/构造器包级私有（`ENCAP-001`/`ENCAP-002`）；状态变更用表意方法（`cancel()`、`becomeRegular()`）；集合查询返回 `unmodifiableList/unmodifiableCollection`（`ENCAP-003`）；异常用 `BusinessException`（说明业务原因） |
| 校验位置 | 规则跟着数据走：内存可判→领域对象/聚合根；需查库→领域服务（`XxxValidator`/`XxxHandler`/`Builder.validate`）；跨子对象规则只在聚合根入口校验一次；应用服务不写业务规则 `if` |
| 聚合 | 整全-部分 + 并发下需保护的不变式；聚合根唯一入口；非根只有局部标识；聚合内部关联、跨聚合只用 ID；聚合包名=聚合根名；非根构造器/集合写入收窄；聚合根方法暴露全部合法动作 |
| 创建/重建 | 创建走领域层 Builder/工厂 或应用层 Assembler（状态 `NEW`）；重建走 `RebuiltXxx extends Xxx` 绕过校验（`resetXxx`/`reAddXxx`，状态 `UNCHANGED`，包级私有仅仓库可用） |
| 修改/保存 | Updator + 集合差量算法（`deleteXxxAbsent`/`operateXxxPresent`）；`ChangingStatus { NEW, UNCHANGED, UPDATED, DELETED }`；`save()` 按状态分发；insert 回填 id |
| 乐观锁/事务 | 聚合根与表均有 `version`；`update ... set version = version + 1 where tenant_id=? and id=? and version=?`，检查影响行数=1；失败不存子对象并抛异常回滚；`@Transactional` 在应用服务方法；聚合 = 事务最小边界，一次事务只改一个聚合 |
| 值对象 | 无独立标识、概念不可变；私有构造 + 静态工厂 `of()`/`from()`，构造内校验不变量；无 setter；修改返回新对象；用 `LocalDate/LocalDateTime`；按全属性实现 `equals/hashCode`；可含领域逻辑 |
| 限定 | 「1 端 + 多端某属性」唯一确定记录才用；建模限定框 + `0..1`；落库唯一索引；落码 `Map<限定属性, 子对象>`，操作经聚合根 |
| 泛化 | 先问要不要分类，再问要不要泛化：仅特性值不同→用特性值；特性种类不同→很可能泛化；规则/接口/实现有共性→先看策略模式。三实现：继承/接口/特性值；建表：每类一表/每子类一表/整个体系一表 + 主键共享与否，犹豫先用每类一表；仓库屏蔽建表差异；新父类是隐式概念须入统一语言 |
| 应用服务 | 无状态编排：`XxxCommandService` 查聚合→调领域对象/领域服务→`save()`→Response DTO；`XxxQueryService` 经 `QueryDao` 直接 SQL 返回 DTO（不重建聚合）；`@Transactional`；不越层返回领域对象；按聚合/用例族拆分，依赖多时抽出职责协作者或上下文 record，不塞成上帝服务 |
| 代码形状 | 方法/构造器有效代码行建议 ≤10、硬上限 20（`SHAPE-001`）；参数硬上限 4（`SHAPE-002`）；优先用领域值对象/上下文 record、方法对象、Builder/Draft、表单 record 收敛参数与步骤，不用可变参数/Map 袋子凑数或把规则挤出领域层（详见 `references/02-architecture-and-code.md`） |
| 命名/包 | 一律查词汇表；领域服务按含义命名（如演示项目中的 `SchemeResolver`、`PricingEngine`、`AllocationEngine`），不要千篇一律 `XxxDomainService`；Repository 用 `save/findByXxx`，DAO 用 `insert/update/selectByXxx`；领域层方法签名不含应用层 DTO（`ARCH-003`）；单包主源码类文件 ≤9（`PKG-001`），超过时按聚合根/子域/用例族/协议/技术职责再分子包；跨包只暴露必要 public 入口，包级私有协作者与调用方同包 |
| 基础设施 | 持久化/缓存/事件/发件箱/网关/存储→`adapter.driven`；入口/调度/MQ 触发→`adapter.driving`；启动/配置/装配/资源/迁移→`bootstrap`（单模块根包 `config`+`resources`）；`common` 零框架依赖；端口在 domain/application、由 `bootstrap` 注入实现；适配器/监听器无业务规则；不另建重叠的顶层 `infrastructure` 层 |

### 2.4 小步验证单元
- 按「一个聚合 / 一个用例 / 一条规则」为单位推进：写测试 → 改代码 → 跑门禁 → 记录；完成一个再开下一个。
- 遇到失败先复现再修根因；不要用吞异常、放宽测试、注释掉检查来「通过」。
- 重构三步：固定现有行为 → 改结构 → 证明行为未变（测试保持绿）。

### 2.5 Gate G2 — code
运行 `--phase code`。必须全部 PASS（或合规豁免）：

| 规则 | 检查内容 |
|---|---|
| `ARCH-001` | domain 不 import application/adapter/SQL/持久化框架 |
| `ARCH-002` | Repository 接口在 domain，实现不在 domain |
| `ARCH-003` | domain 对外签名不出现 `*Request`/`*Response` |
| `ARCH-004` | domain 无 SQL 语句 |
| `ARCH-005` | `docs/ddd/architecture.md` 存在且首行「架构形式」为 `layered`/`layered-cqrs` |
| `ARCH-006` | 分层分包：adapter 位于 driving/driven；application 不依赖 adapter；driving 不依赖 driven 与 Repository |
| `ARCH-007` | application 层存在 Request/Command 与 Response/QueryDto/View DTO |
| `CQRS-001` | layered-cqrs：存在 CommandService/QueryService，且 `@Service` 类名以其结尾（layered 时 SKIP） |
| `CQRS-002` | layered-cqrs：查询侧不引用 Repository 且存在 QueryDao（layered 时 SKIP） |
| `CQRS-003` | layered-cqrs：adapter/driven 至少一个 QueryDao 含直接查询（`select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper；layered 时 SKIP） |
| `MOD-001` | `docs/ddd/architecture.md` 声明「模块结构：single-module」或「模块结构：multi-maven」 |
| `MOD-002` | multi-maven：根 pom `packaging=pom`、`<modules>` ≥2 个子模块、模块目录与 `pom.xml` 齐全（single-module 时 SKIP） |
| `MOD-003` | multi-maven：模块按角色命名，内部依赖符合外层依赖内层，`domain`/`common` 无编译/运行外部依赖（single-module 时 SKIP） |
| `ENCAP-001` | domain 无 public setter |
| `ENCAP-002` | 非聚合根的 `AuditableEntity` 子类构造器不为 public |
| `ENCAP-003` | domain 集合 getter 返回不可变视图 |
| `TEST-001` | 每个 `extends AggregateRoot` 的聚合根有 `XxxTest` |
| `SHAPE-001` | 主源码方法/构造器有效代码行 ≤20（建议 ≤10；record 声明与测试夹具不计入） |
| `SHAPE-002` | 主源码方法/构造器参数 ≤4（静态 `of`/`from` 同文件 record 工厂、record 构造器、JPA 映射构造器豁免） |
| `PKG-001` | 主源码单包类文件 ≤9（`package-info.java` 不计；按聚合根/子域/用例族/协议/技术职责再分子包） |
| `COMMENT-001` | 领域层主类型与 `*CommandService`/`*QueryService` 具备类级业务注释（紧邻类型声明的 Javadoc 或 `//` 前导注释） |
| `DOC-005` | `db.md` 已填写 |
| `DOC-006` | `rules.md` 每条规则实现位置/验证用例在源码与测试中存在 |
| `DOC-007` | `log.md` 已填写（`--phase all` 时强制） |
| `DOC-008` | `model.md` 含「领域事件」章节与至少 1 条含「已」的完成时领域事件（model 阶段检查） |

## Phase 3 — Follow Practice（闭环与治理）

- **Keep a log**：`log.md` 每次追加一行（时间 / 阶段 / 动作决策 / 理由 / 验证证据），完成时向用户汇报：做了什么决策、跑了哪些门禁、豁免了什么及原因。
- **产物同步**：每次改动检查「模型-规则表-词汇表-数据模型-架构声明-代码-测试」七者一致；`architecture.md` 的架构形式/模块结构/CQRS 层面/分包约定变化须同步更新；`model.md` 每个模型元素必须在实现中有对应，否则删除；代码中的领域逻辑必须在模型中有对应。
- **工程实践**：小步有序提交；提交说明写「为什么 / 改了什么 / 如何验证」；门禁脚本纳入 CI/本地钩子；配套整洁代码、重构、自动化测试、CI/CD、DevOps。
- **组织落地**（详见 `references/04-strategic-and-adoption.md`）：试点四条件（有价值、有痛点、有意愿、有时间）；新建/改造/流程改进三场景；改造四步（反推模型→定目标模型→演进路线→精益切片，3 个月最小闭环，每迭代约 30% 时间）；流程六节点与年度审计（模型约 3 个月没更新通常是名存实亡）；低配版 DDD 先保领域建模 + 统一语言。
- **AI 协作（边界原则）**：AI 不解决本质困难（复杂性、一致性、可变性、不可见性、社会性），输出既不保证正确也不保证最优——AI 生成的模型/代码/规则默认是待验证草稿，必须过门禁、测试与领域专家评审；业务概念一致性靠统一语言、词汇表、领域模型显式维护；AI 相关决策记录来源与理由。
- **Gate G3 — all**：`--phase all` 返回 `RESULT: PASS`；`log.md` 记录完整；六份产物（含 `architecture.md`）与代码一致；满足 Definition of Done。

## 关键决策速查

| 问题 | 选择 | 判断依据 |
|---|---|---|
| 实体还是值对象？ | 有独立标识、需追踪身份⇒实体；无标识、按全部属性判等且概念不可变⇒值对象 | 同一性来源 |
| 要不要划聚合？ | 整体-部分 + 并发下需保护的不变规则 ⇒ 聚合 | 仅锁子记录是否足够 |
| 多对多怎么处理？ | 关联有属性/需时间段历史 ⇒ 拆关联实体；纯关联保留，库阶段建连接表 | 属性是否属于关联本身 |
| 要不要用限定？ | 1 端+多端某属性唯一确定记录 ⇒ 用 | 唯一性维度 |
| 要不要泛化？ | 先问要不要分类；仅特性值不同→特性值；特性种类不同→很可能泛化；有共性先看策略模式 | 特性种类/值、规则、接口、实现 |
| 规则写在哪？ | 内存可判⇒领域对象/聚合根；需查库⇒领域服务；应用服务不写规则 | 规则跟着数据走 |
| 领域逻辑还是应用逻辑？ | 需要和领域专家讨论确认的⇒领域逻辑；专家不关心的（DTO 转换、存库）⇒应用逻辑 | 领域专家是否关心 |
| 查询怎么实现？ | 命令走领域模型；查询不改数据，直接 SQL+DTO 读模型（CQRS） | 查询无领域规则 |
| 架构形式怎么选？ | 新项目或需强制命令/查询分离 ⇒ `layered-cqrs`（默认推荐）；只要分层与分包或改造过渡期 ⇒ `layered` | 是否启用 `CQRS-001/002/003`，写入 `architecture.md` |
| 单模块还是多 Maven 模块？ | 轻量原型/小团队/单包部署 ⇒ `single-module`（默认）；需编译期隔离层级、多团队并行、领域零框架依赖可验证 ⇒ `multi-maven` | 是否按层拆模块并由 `MOD-002/003` 校验 pom 依赖方向，写入 `architecture.md` |
| 基础设施放哪一层？ | 持久化/缓存/事件发件箱/外部 ACL/存储 ⇒ `adapter.driven`；HTTP/RPC/页面/导入/调度/MQ 触发 ⇒ `adapter.driving`；启动/配置/装配/资源/迁移 ⇒ `bootstrap`（单模块根包 `config`+`resources`）；基类/工具 ⇒ `common`（零框架依赖） | 六边形/端口-适配器：业务内核只依赖端口；不另建与 adapter 重叠的顶层 `infrastructure` 层 |
| 何时微服务？ | 收益>成本、有运维技能与基础设施、有微服务经验，三者同时满足 | 否则单体更好 |
| 跨上下文怎么集成？ | 数据同步或 API；同步或异步事件；转换只在防腐层 ACL | 性能、时效、一致性、复杂度 |
| 创建用工厂还是 Assembler？ | 团队统一；领域逻辑封装彻底用 Builder/工厂，代码简洁用 Assembler | 领域层不能依赖应用层 DTO |
| 改需求先做什么？ | 先改 `rules.md` 并补失败测试，再改模型、代码、库 | 闭环契约先于实现 |
| 方法太长/参数太多怎么改？ | 领域内抽值对象/上下文 record 或方法对象；装配用 Builder/Draft；应用层拆协作者/用例族；Web 入参用表单 record；规则仍留在领域层 | 参数是否共同构成业务概念、步骤是否各有职责；见 `references/02-architecture-and-code.md`「代码形状规范（SHAPE-001 / SHAPE-002）」 |
| 单包类太多怎么拆？ | 先看是否混了多个聚合根/子域/用例族/协议/技术职责：domain 按聚合根拆（聚合内可按内聚概念再分子包）、application 按命令/查询与用例族拆、adapter 按模块/协议再分 `form`/`support` 等 | 单包主源码类文件 ≤9（`PKG-001`）；不为凑数机械按类建包或打散内聚；拆包后保持分层依赖方向与最小 public 面 |
| 注释写什么？ | 领域类型写明业务含义、关键不变式与「为什么」；方法注释按需优先覆盖聚合关键行为、领域服务与用例服务的重要方法，说明业务约束与拒绝原因；简单 DTO/record 不逐字段复述 | 注释解释「为什么/是什么业务概念」而非复述代码；类级注释覆盖领域类型与 Command/Query Service（`COMMENT-001`），方法级不搞全量机械注释 |
| 领域事件如何保证不丢、如何切 MQ？ | 事件进入模型后抽取为领域层事件类型 + 发布端口；应用层业务事务内写事务性发件箱，提交后与定时中继投递（失败退避重试、租约回收、原子领取），成功后标记已发送；订阅方消费，消费端按 eventId 收件箱幂等；本地适配器用于单实例/开发，多副本/跨实例按配置切换 MQ 适配器与消费桥接（信封带稳定 eventId/事件类型） | 领域模型与用例不感知传输；after-commit 直接投递在宕机/MQ 异常时会丢事件；发件箱保证最终一致且不引入 XA/2PC；本地事件不能满足多副本 |

## 常见反模式（红线）

- 跳过领域建模直接设计表/写代码；模型图混入技术概念；只建模型不维护规则表、词汇表，模型/代码/库用词不一致。
- 事件风暴当终点（只有形似）；领域事件只存在于便利贴、不写入 `model.md`，或只在代码里写 `// 领域事件：……` 注释却不抽取事件模型、不发布不消费；或反过来为无人订阅的事件预建一堆事件类；名词机械当实体；建模阶段堆满属性；约束只画图不落地。
- 领域层依赖应用层/适配器层；应用服务直接注入仓库实现；DTO 放错层；应用服务写业务规则；查询强行走领域模型。
- 贫血模型：逻辑全在 Service；领域对象只有 getter/setter；外部能 `new` 子对象或 `getXxx().add(...)`；状态用裸 setter 改。
- 代码无注释或注释复述代码：领域类型、用例服务不写「这是什么业务、守住什么规则」；或给简单字段/取值方法与无业务含义的方法机械堆废话注释（方法注释应按需覆盖聚合关键行为、领域服务与用例服务重要方法）。
- 跨子对象校验散落或只在某分支做；返回可变集合；子实体构造器 public；跨聚合持对象引用。
- 更新 SQL 不带 `version` / 不检查影响行数；事务不在应用服务；一次事务改多个聚合。
- 多对多用有属性的关联却不拆关联实体；自关联不写角色名；用业务字段（工号/证件号）当主键；每张表漏 `tenant_id`/审计列；泛化单表策略滥用。
- 限界上下文当普通分模块并追求全局一致；微服务边界与上下文边界交错（分布式单体）；绕过 ACL 直接调其他上下文 Service/DTO。
- 改造一上来全系统建模/要求冻结需求数月/只选琐碎项目试点；模型长期不更新。
- 为过门禁造假测试、无条件豁免、悄悄跳过检查；只在最后才跑一次校验。
- 方法超长或参数超 4 个不重构，靠 `// ddd:ignore SHAPE-*` 常态化豁免；用 `Map<String,Object>`/可变参数/ThreadLocal/字段暂存来「减少参数」；把参数对象做成可变贫血袋子；为凑行数盲目拆出无语义碎片方法，或把业务规则挪出领域层。
- 单包堆到 10+ 个主源码类文件仍不分子包；或反过来按每个类机械建包、打散内聚概念；为跨包访问把包级私有协作者/内部方法全改 public，或把测试夹具算进业务包。
- 多 Maven 模块下依赖倒挂（`application` 依赖 adapter、`adapter-driving` 依赖 `adapter-driven`）或 `domain`/`common` 的 pom 引入框架依赖；模块名无语义导致角色不可识别；只拆模块不守包边界。
- 把 Spring/MyBatis/Redis/MQ/存储 SDK 放进 domain/common，或 application 直接依赖具体适配器实现/环境变量；另建与 adapter 重叠的 `infrastructure` 顶层层；适配器/监听器/调度/网关写业务规则；缓存当业务事实源；配置/密钥硬编码。

## 资源

- `scripts/ddd_check.py`：确定性门禁脚本（`--init [--arch layered|layered-cqrs] [--module-layout single-module|multi-maven]` 生成产物骨架；`--phase model|code|all`；`--json`；`--docs`/`--src`/`--tests`；multi-maven 自动扫描各子模块；退出码 0/1）。规则清单见 `RULE_TEXT` 与 `references/05-checklists.md`。
- `assets/templates/`：`architecture.md`、`model.md`、`glossary.md`、`rules.md`、`db.md`、`log.md` 项目产物模板（由 `--init` 复制，`architecture.md` 按 `--arch` / `--module-layout` 写入架构形式与模块结构）。
- `references/01-modeling.md`：事件风暴、领域建模 14 步/多重性/多对多/模块、MDD 原理、数据库映射与反模式。
- `references/02-architecture-and-code.md`：分层、基础设施职责落位、富领域模型、表意接口/抽取函数、代码形状规范（短方法/参数对象/方法对象/Builder/Draft）、包组织与体量规范（`PKG-001`）、注释与领域事件落地规范（`COMMENT-001`）、工厂/Builder/领域服务/封装/继承、应用服务与事务、自检。
- `references/03-tactical-patterns.md`：聚合、值对象、限定、泛化（建模、DB、代码、反模式）。
- `references/04-strategic-and-adoption.md`：限界上下文、集成与 ACL、CQRS、分析模式、落地推广、AI 协作边界与局限。
- `references/05-checklists.md`：阶段自检、评审红线、门禁规则对照、建模练习与自测、书目与学习路径。
- `references/06-architecture-profiles.md`：架构形式（`layered` / `layered-cqrs`）与模块结构（`single-module` / `multi-maven`）选择、分层分包硬约束、基础设施职责落位、Maven 多模块划分与依赖方向、CQRS 四层面渐进启用、目录示例、门禁规则对应与迁移建议。
