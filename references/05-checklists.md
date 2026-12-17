# 05 检查清单与自测手册

> 各阶段自检汇总、确定性门禁对照、评审红线、建模练习与自测、推荐书目与学习路径。

## 零、确定性门禁（先跑脚本，再人工清单）

> 下文 `<skill-dir>` 指本 Skill 的克隆/安装目录；若在仓库根目录执行，也可直接用相对路径 `scripts/ddd_check.py`。

```bash
# 首次：生成项目产物骨架 docs/ddd/{architecture,model,glossary,rules,db,log}.md
# --arch 选择架构形式：layered（分层 + 分包）| layered-cqrs（CQRS，默认推荐）
# --module-layout 选择模块结构：single-module（单模块，默认）| multi-maven（多 Maven 模块）
python3 <skill-dir>/scripts/ddd_check.py --init <project_root> --arch layered-cqrs --module-layout single-module

# 阶段门禁（退出码 0=PASS，1=FAIL；加 --json 输出机器可读结果）
python3 <skill-dir>/scripts/ddd_check.py --root <project_root> --phase model
python3 <skill-dir>/scripts/ddd_check.py --root <project_root> --phase code
python3 <skill-dir>/scripts/ddd_check.py --root <project_root> --phase all
```

> 架构形式与模块结构必须先在 `docs/ddd/architecture.md` 头部键值区显式声明：`架构形式：layered` 或 `架构形式：layered-cqrs`（`ARCH-005`）；`模块结构：single-module` 或 `模块结构：multi-maven`（`MOD-001`，支持中英文冒号）；均在 `code`/`all` 阶段校验。两种架构形式、两种模块结构及 CQRS 四层面选择见 `06-architecture-profiles.md`。`multi-maven` 时脚本自动扫描根 pom `<modules>` 下各模块的 `src/main/java` 与 `src/test/java`。

| 规则 ID | 阶段 | 检查 | 修复指引 |
|---|---|---|---|
| `DOC-001` | model | `docs/ddd/model.md` 存在且已填写（无「待填写」） | 按 `assets/templates/model.md` 补模块依赖/类图/不变式 |
| `DOC-002` | model | `glossary.md` ≥1 条词汇 | 补统一语言表行（中文/英文/缩写/说明） |
| `DOC-003` | model | `rules.md` 必需列齐全且每行 ID/规则/实现位置/验证用例非空 | 补规则行，给每条规则编号 `R-xxx` |
| `DOC-004` | model | `model.md` 不含技术术语（外键/主键/字段/表结构/DTO/缓存/JdbcTemplate/@Entity/@Table/@Column/索引/持久化等） | 改为业务语言，技术内容移到 `db.md`/代码 |
| `DOC-005` | code/all | `db.md` 已填写 | 补表清单与建表说明（主键、租户、审计、version、外键、唯一索引） |
| `DOC-006` | code/all | `rules.md` 每条 `实现位置`（类#方法）在源码存在、`验证用例`（测试类#方法）在测试存在 | 补/改名实现与测试，保持规则表为契约 |
| `DOC-007` | all | `log.md` ≥1 条日志 | 按模板记录决策/理由/验证证据 |
| `ARCH-001` | code | domain 不 import application/adapter/SQL/持久化框架 | 依赖倒置；仓库接口留 domain，实现移入 adapter |
| `ARCH-002` | code | Repository 接口在 domain、实现不在 domain | 移动文件/重命名 `XxxRepositoryJdbc` |
| `ARCH-003` | code | domain 方法签名不出现 `*Request`/`*Response` | 应用层 DTO 不出现在领域层；用领域对象/领域 DTO |
| `ARCH-004` | code | domain 不出现 SQL 语句 | SQL 移到适配器 DAO/Repository 实现 |
| `ARCH-005` | code/all | `docs/ddd/architecture.md` 存在且首行键值「架构形式」为 `layered` 或 `layered-cqrs`（支持中英文冒号） | 执行 `--init --arch <选择>` 或补全首行声明；不要删除该文件 |
| `ARCH-006` | code/all | 分层与分包：`adapter/` 下文件必须位于 `adapter/driving/` 或 `adapter/driven/`；`application` 不 import `.adapter.`；`adapter/driving` 不 import `.adapter.driven.`、不 import/引用 `*Repository` | 移动文件到正确子包；Controller 改调应用服务；应用层依赖 domain 接口 |
| `ARCH-007` | code/all | `application/` 下至少 1 个以 `Request`/`Command` 结尾的类/record，且至少 1 个以 `Response`/`QueryDto`/`View` 结尾 | 为用例补独立 Request/Response DTO，不复用单类服务多用例 |
| `CQRS-001` | code/all（仅 `layered-cqrs`） | application 层至少各 1 个 `*CommandService`、`*QueryService`；所有 `@Service` 类名以 `CommandService`/`QueryService` 结尾；`layered` 形式 SKIP | 拆分 `XxxCommandService` / `XxxQueryService`，去掉普通 `XxxService`；或改用 `layered`（需用户确认并更新 architecture.md） |
| `CQRS-002` | code/all（仅 `layered-cqrs`） | 所有 `*QueryService` 与 `application/query/`（`application.*.query`）不得出现 `Repository` 标识；存在名字含 `QueryDao` 的文件（位于 application 或 adapter/driven）；`layered` 形式 SKIP | 查询改走 QueryDao 直接 SQL 返回 DTO；删除查询侧 Repository 依赖 |
| `CQRS-003` | code/all（仅 `layered-cqrs`） | `adapter/driven` 下至少 1 个名字含 `QueryDao` 的实现文件，且包含直接查询（`select ... from`，或 MyBatis-Plus `BaseMapper`/`QueryWrapper`/`Wrappers` 配合 `selectList/selectOne` 等）；`layered` 形式 SKIP | 新增/完善 `XxxQueryDaoJdbc`（原生 SQL）或 `XxxQueryDaoMybatisPlus`（`BaseMapper` + Wrapper） |
| `MOD-001` | code/all | `docs/ddd/architecture.md` 声明「模块结构」为 `single-module` 或 `multi-maven`（支持中英文冒号与别名「单模块 / 多 Maven 模块」） | 执行 `--init --module-layout <选择>` 或补全声明 |
| `MOD-002` | code/all（仅 `multi-maven`） | 根 `pom.xml` 存在且可解析、`packaging=pom`、`<modules>` ≥2 个子模块、模块目录与 `pom.xml` 齐全；`single-module` 形式 SKIP | 补齐/修正根 pom 与子模块目录及 `pom.xml` |
| `MOD-003` | code/all（仅 `multi-maven`） | 模块按角色命名可识别（domain/application/adapter-driven/adapter-driving/bootstrap，可选 common/test-support）；必须含 domain 与 application；内部依赖方向外层→内层（driving 不依赖 driven）；`domain`/`common` 不声明 test/provided 以外的外部依赖；`single-module` 形式 SKIP | 重命名模块/目录、修正子模块 pom 依赖、移走 domain/common 的框架依赖 |
| `ENCAP-001` | code | domain 无 public setter | 收窄为包级私有，提供表意方法 |
| `ENCAP-002` | code | 非聚合根的 `AuditableEntity` 子类构造器不为 public | 改包级私有，由聚合根内部创建 |
| `ENCAP-003` | code | 集合 getter 返回不可变视图 | `return Collections.unmodifiableList(...)` 等 |
| `TEST-001` | code | 每个 `extends AggregateRoot` 类有 `XxxTest` | 为聚合根建立行为测试类 |
| `SHAPE-001` | code | `src/main/java` 方法/构造器有效代码行建议 ≤10、硬上限 20（record 声明、测试夹具不计入） | 抽上下文 record/方法对象/协作者/私有步骤；保持业务规则在领域层，不要拆成无语义碎片 |
| `SHAPE-002` | code | `src/main/java` 方法/构造器参数硬上限 4（同文件 record 的静态 `of`/`from` 工厂、record 构造器、JPA 映射构造器豁免） | 收敛为值对象/上下文 record/Builder/Draft/表单 record；按聚合或用例族拆应用服务 |
| `PKG-001` | code | 主源码单包类文件数 ≤9（不计 `package-info.java` 与测试源码） | 按聚合根/子域/用例族/命令与查询/协议/技术职责再分子包；保持内聚与最小 public 面（如演示项目的 `domain.scheme` + `domain.scheme.item`、`application.payroll.run`/`.query`、`persistence.payroll`、`web.form`） |
| `DOC-008` | model/all | `model.md` 含「领域事件」章节且至少 1 条含「已」的完成时领域事件（表格首列或列表项） | 按事件风暴产出补齐事件表：事件名 / 触发命令与执行者 / 触发时机与代码位置 / 携带业务信息 / 关注方 |
| `COMMENT-001` | code/all | 领域层主类型（`record`/`class`/`interface`/`enum`，`package-info.java` 不计）与 `*CommandService`/`*QueryService` 具备紧邻类型声明的类级业务注释（Javadoc 或连续 `//`，内容 ≥4 字符） | 补类级 Javadoc：业务含义、关键不变式、用例职责；方法级 Javadoc 按需覆盖聚合关键行为、领域服务与用例服务重要方法，不做全量机械门禁 |

**豁免（豁免也是闭环的一部分）**：确属不适用或过渡期时，在代码违规行行尾或文档违规行内写：
`ddd:ignore <RULE-ID> <原因>`（原因必填，少于 3 字符或缺失仍判 FAIL），并在 `docs/ddd/log.md` 记录豁免原因与移除计划。禁止无理由 `Skip` 或改脚本放水。
- `ARCH-006`/`ARCH-007`/`CQRS-001`/`002`/`003` 的违规：先查违规行 waiver，再查整个违规文件；文件级失败（缺失 DTO/QueryService/QueryDao、命名不满足等）查找违规文件、相关层文件或 `architecture.md` 中的 waiver，找不到则 FAIL。
- `ARCH-005` / `MOD-001` 的文件存在性失败无法在缺失文件内豁免；文件存在但声明无效时可在 `architecture.md` 内写 waiver（仍须在 `log.md` 记录）。
- `MOD-002` / `MOD-003` 的违规记录来自 `pom.xml`：在违规 pom 或 `architecture.md` 写 `ddd:ignore MOD-00x <原因>`；`single-module` 下这两条为 SKIP，不需要豁免。
- `SHAPE-001` / `SHAPE-002`：在违规声明行或上一行写 `// ddd:ignore SHAPE-00x <原因>`；仅限框架签名等不可改场景，常规长方法/多参数应重构，豁免须在 `log.md` 记录原因与移除计划。
- `PKG-001`：在违规包任一源文件的 `package` 声明附近（或 `architecture.md`）写 `ddd:ignore PKG-001 <原因>`；常规超限应直接拆包，豁免须在 `log.md` 记录原因与移除计划。
- `DOC-008`：在 `model.md` 写 `ddd:ignore DOC-008 <原因>`（仅限无领域事件的纯查询/工具项目），须在 `log.md` 记录。
- `COMMENT-001`：在违规类型声明上一行写 `// ddd:ignore COMMENT-001 <原因>`（仅限生成/框架代理代码），业务类型不得豁免；须在 `log.md` 记录。

**注意**：脚本是确定性的结构/契约门，不等于全部 DDD 质量；通过脚本后仍须走完本文件的人工检查清单与领域专家评审。

## 一、全流程阶段自检

### 阶段 1 事件风暴
- [ ] 领域事件用「……已 ……」命名，业务术语优先，无技术事件、无查询功能。
- [ ] 每个事件对应命令与执行者（角色，非人名）；查询数据已标出。
- [ ] 领域名词已从命令/事件/执行者/查询数据中提取并聚类。
- [ ] 业务规则表已建立并持续维护（含模块列）；统一语言约定已记录。
- [ ] 领域事件表写入 `model.md`「领域事件」章节（`DOC-008`），且已判断事件落码范围：抽取领域事件类型 + 发布端口 + 发布适配器（本地默认 + 可按配置切换的 MQ 适配器），并有至少一个真实订阅方消费（审计监听等）。
- [ ] 产出物已电子化（图/表）。

### 阶段 2 领域建模
- [ ] 每个需求条目都能映射到模型元素（实体/值对象/关系/聚合/状态/规则），无遗漏。
- [ ] 关联多重性已用四问确定；一对一按关注点判断是否合并。
- [ ] 自关联、多关联已写角色名；多对多已判断是否拆关联实体。
- [ ] 约束 `{…}` 已登记业务规则表并计划在代码中实现。
- [ ] 模块划分合理、包图依赖方向正确（依赖方 → 被依赖方）。
- [ ] 模型只用业务语言，无表/字段/缓存/外键/DTO 等技术术语。
- [ ] 词汇表（中文/英文全称/缩写）已更新并与领域专家对齐。

### 阶段 3 架构设计
- [ ] `docs/ddd/architecture.md` 已声明架构形式（`layered` / `layered-cqrs`，默认推荐 `layered-cqrs`）、模块结构（`single-module` / `multi-maven`，默认 `single-module`）与 CQRS 四个层面（代码结构分离必选 / 应用服务分离 / 数据库结构分离 / 数据库实例分离：是/否）。
- [ ] 若为 `multi-maven`：根 pom `packaging=pom` 且 `<modules>` ≥2；子模块按 `-domain` / `-application` / `-adapter-driven` / `-adapter-driving` / `-bootstrap`（可选 `-common` / `-test-support`）命名；依赖方向为 bootstrap → adapter / application → domain，driving 不依赖 driven；`domain`/`common` 无编译/运行外部依赖；启动类、配置、资源与测试归属 `bootstrap`。
- [ ] 分层为 domain / application / adapter.driving / adapter.driven / common；`adapter/` 下文件均在 `adapter/driving/` 或 `adapter/driven/`；依赖方向只有外→内。
- [ ] `application` 不依赖 adapter；`adapter/driving` 不依赖 `adapter/driven` 且不 import/引用 `*Repository`。
- [ ] 基础设施职责已按落位表分配：持久化/查询/缓存/事件发件箱/外部 ACL/对象存储→`adapter.driven`，HTTP/RPC/页面/导入/调度/MQ 触发→`adapter.driving`，启动/配置/装配/资源/DB 迁移→`bootstrap`（单模块启动类根包 `config`+`resources`），`common` 只放零框架依赖基类与工具；未另建与 adapter 重叠的顶层 `infrastructure` 层（已有该包的项目在决策记录中映射）。
- [ ] 业务内核只依赖端口（Repository、QueryDao、DomainEventPublisher、外部网关端口、时钟等），实现由 `bootstrap` 注入；domain/application 不直接依赖具体基础设施实现或读取配置/环境变量；适配器、监听器、调度与网关不写业务规则，缓存不作事实源，连接串/账号/密钥未硬编码。
- [ ] 仓库接口在 domain、实现在 adapter；DTO 在 application（独立 Request/Response）；domain 不依赖应用层 DTO；`application.<module>` 含 `XxxCommandService`/`XxxQueryService`、`XxxAssembler`/`XxxUpdator`（`layered-cqrs`）。
- [ ] `domain.<module>` 按聚合根命名包；查询走 `Controller → QueryService → QueryDao` 直接查询返回 DTO，不重建聚合；`adapter/driven` 至少一个 QueryDao 实现含 `select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper 查询。
- [ ] 领域逻辑 vs 应用逻辑已分清（领域专家关心的下沉到领域层）。
- [ ] 若是大系统：限界上下文已划分、映射方向正确、防腐层方案明确。
- [ ] 若查询复杂：已决定 CQRS 层面组合并画出查询模型图；启用数据库结构/实例分离时说明理由与同步机制（详见 `06-architecture-profiles.md`）。

### 阶段 4 数据库设计
- [ ] 每个实体 ↔ 表、属性 ↔ 字段一一对应；多对多/关联实体有对应表。
- [ ] 每张表含 `id`（无业务含义）、`tenant_id`、`created_at`、`created_by`、`last_updated_at`、`last_updated_by`；聚合根表含 `version`。
- [ ] 外键与多重性一致（NOT NULL 正确）；关联表主键选择合理。
- [ ] 表名/字段名与词汇表一致；表结构大致满足 3NF。
- [ ] 泛化建表策略明确（每类一表/每子类一表/整个体系一表 + 主键是否共享）并有理由。

### 阶段 5 代码实现
- [ ] 领域对象不访问数据库；集合返回不可变；构造器/setter 包级私有。
- [ ] 状态变更走表意方法；规则校验在正确位置（内存→对象，查库→领域服务，跨子对象→聚合根入口）。
- [ ] 聚合根带 `version`，更新带 version 条件并检查影响行数；事务在应用服务方法；一次事务一个聚合。
- [ ] 创建走工厂/Builder 或 Assembler；重建走 `RebuiltXxx` 绕过校验并标 `UNCHANGED`。
- [ ] 修改用 Updator 集合差量算法；`save()` 按 `ChangingStatus` 分发。
- [ ] 值对象不可变、无 setter、按全属性 equals/hashCode、用 `LocalDate`。
- [ ] 限定落唯一索引 + Map；泛化落接口/继承/特性值且仓库屏蔽建表策略。
- [ ] 命名符合词汇表与规范（领域服务按含义命名、DAO/Repository 方法分离）。
- [ ] `layered-cqrs`：`@Service` 仅有 `XxxCommandService`/`XxxQueryService`；查询侧无 `Repository` 引用，`QueryDao` 实现含直接查询（`select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper，`CQRS-001/002/003`）。
- [ ] `adapter/` 只有 `driving`/`driven` 子包；Controller 不 import `adapter.driven`、不引用 `*Repository`；application 不 import `.adapter.`（`ARCH-006`）。
- [ ] 基础设施实现已按落位表放置（`persistence`/`cache`/`event`/`outbox`/`gateway`/`storage` 在 `adapter.driven`，协议入口/`scheduler`/`mq` 在 `adapter.driving`，配置/装配/资源在 `bootstrap`）；`common` 零框架依赖，domain/application 只依赖端口，无硬编码密钥/连接串。
- [ ] `multi-maven`：各子模块 pom 无依赖倒挂、未在 domain/common 引入框架依赖，门禁 `MOD-002/003` 通过。
- [ ] 方法/构造器有效代码行建议 ≤10、硬上限 20（`SHAPE-001`）；参数 ≤4（`SHAPE-002`）；超限已用值对象/上下文 record、方法对象、Builder/Draft、协作者拆分、表单 record 收敛，而非 `Map` 袋子/可变参数/字段暂存伪装。
- [ ] 拆分未破坏 DDD 边界：规则仍在领域对象/领域服务，应用服务只编排且事务边界不变；Controller 保持薄；无未记录的 `SHAPE-*` 豁免。
- [ ] 主源码单包类文件 ≤9（`PKG-001`）；拆分按聚合根/子域/用例族/命令查询/协议/技术职责，未按类机械建包；包级私有协作者与调用方同包，不因拆包扩大 public 面；无未记录的 `PKG-001` 豁免。
- [ ] 领域层类型与 Command/Query Service 有类级业务注释（`COMMENT-001`）；聚合关键行为、领域服务与用例服务重要方法按需有方法 Javadoc；事件触发点注释（`// 领域事件：……`）与 `model.md` 事件表一致；无未记录的 `COMMENT-001` 豁免。
- [ ] 领域事件已抽取为领域层事件模型（事件契约/不可变事件类型/发布端口），由应用层在触发点真实发布，并由订阅方（审计监听或业务消费者）消费；不是只有注释或文档。
- [ ] 生产多副本部署：已实现事务性发件箱（业务同事务写入、提交后与定时中继、失败指数退避重试、租约过期回收、原子领取、成功标记已发送），事件发布适配器可按配置切换本地/MQ（RabbitMQ/Kafka 等），MQ 信封复用稳定 eventId/事件类型，消费端按「消费者 + eventId」收件箱幂等，队列竞争/广播语义与发件箱运维差距已记录。

### 阶段 6 验证与评审
- [ ] 领域模型与实际代码一致：模型每个元素在实现中有对应，代码中的领域逻辑在模型中有对应。
- [ ] 模型、代码、数据库、词汇表、业务规则表五者同步。
- [ ] 单元测试覆盖领域对象/领域服务的关键规则与边界。
- [ ] 迭代回顾检查是否有需要回改模型的发现，并已与领域专家确认。

## 二、代码评审红线（评审时逐条对照）

- [ ] 应用服务里写了业务规则 `if`（应下沉领域对象/领域服务）。
- [ ] 贫血模型：逻辑全在 Service，领域对象只有 getter/setter。
- [ ] 外部直接 `new` 实体/子对象，或 `getXxx().add(...)` 修改集合。
- [ ] 技能/子实体重复校验只在某个调用路径做，未在聚合根入口统一。
- [ ] 跨聚合对象引用而非 ID 引用；跨聚合写操作同事务无解释。
- [ ] 领域层 import 了应用层/适配器层类型；domain 方法签名带应用 DTO。
- [ ] 领域对象直接注入仓库/JdbcTemplate 访问数据库。
- [ ] 更新 SQL 未带 `version` 条件或未判断 affected rows；乐观锁失败未抛异常回滚。
- [ ] 值对象被外部 setter 修改、可变、用 Date、equals 不完整。
- [ ] 拆出的私有校验方法命名晦涩或异常信息无业务含义。
- [ ] 为复用字段而继承（如非 is-a 继承 `AuditableEntity`）；继承层级过深。
- [ ] 长方法（有效代码行超过 20）、特性依恋、需要注释解释「在做什么」。
- [ ] 方法/构造器参数超过 4 个未收敛；用 `Map<String,Object>`、可变参数、线程上下文或字段暂存伪装参数减少；为凑行数拆出无语义碎片或把业务规则推给应用层/Controller。
- [ ] 常规使用 `// ddd:ignore SHAPE-001/002` 规避重构。
- [ ] 单包主源码类堆到 10+ 不拆（应过 `PKG-001`）；或机械按类建包打散内聚；或为跨包访问把包级私有协作者/方法全改 public 暴露内部细节。
- [ ] 领域模型没有领域事件建模（`model.md` 缺「领域事件」章节，`DOC-008`）；或领域事件只写注释/文档而未抽取模型、未发布、无订阅消费；或为没有订阅方的事件预建一堆事件类死代码；或本地事件写死无法切换 MQ，多副本实例互相收不到事件；或只在 after-commit 直接投递而无发件箱（宕机/MQ 异常丢事件），或消费端无按 eventId 的幂等去重。
- [ ] 领域类型/用例服务缺少类级业务注释（`COMMENT-001`）；或注释只是复述代码、与模型事件名不一致；或强行给所有取值方法堆砌机械注释而非按需注释重要方法。
- [ ] 领域服务一律命名 `XxxDomainService`；DAO/Repository 职责混杂。
- [ ] 查询强行重建聚合（应直接 SQL+DTO 读模型）；`layered-cqrs` 下 QueryService 引用 Repository 或出现普通 `XxxService`。
- [ ] Controller 直接注入/调用 Repository 或 `adapter.driven` 实现；`application` import `.adapter.`；`adapter/` 下有无归属子包的文件。
- [ ] 把 Spring/MyBatis/Redis/MQ/存储 SDK 放入 `domain`/`common`，或 `application` 直接依赖具体适配器实现/环境变量；另建与 `adapter.driven`/`adapter.driving` 重叠的顶层 `infrastructure` 层造成双轨；适配器/监听器/调度/网关里写业务规则；把缓存当作业务事实源；连接串/账号/密钥硬编码。
- [ ] 多 Maven 模块依赖倒挂（`application` 依赖 adapter、`adapter-driving` 依赖 `adapter-driven`），或 `domain`/`common` 的 pom 引入框架依赖。
- [ ] ACL 之外的地方出现其他上下文的 Service/DTO；上下文概念互相渗透。
- [ ] 泛化只按字段差异建子类；单表继承滥用导致 NULL 字段泛滥/字段借用。

## 三、建模练习与自测（会议室预约）

> 完整参考实现：演示项目 [logistics-payroll](https://github.com/retreatIsAdvance/logistics-payroll) 展示了从 `docs/ddd/model.md`/`rules.md` 到 `payroll-domain` → `payroll-application` → `payroll-adapter-driven`/`payroll-adapter-driving` → `payroll-bootstrap` 的完整闭环（多组织算薪、薪酬方案版本、工资单确认、事务性发件箱与 CQRS 查询）；下面的「会议室预约」保留为轻量建模练习。

### 需求条目
1. 公司有多个办公地点，每个地点有多间可预约的会议室。
2. 员工可以创建会议室预约，填写主题、开始时间、结束时间和预计人数。
3. 每间会议室有容量上限与可用设备清单。
4. 预约人数不能超过会议室容量。
5. 同一间会议室的有效时段不能重叠；只有状态为「已确认」的预约才占用时段。
6. 预约状态包括待确认、已确认、已取消、已结束。
7. 预约创建人可取消尚未结束的预约；管理员可确认待确认预约。
8. 已取消或已结束的预约不可再次确认、修改或取消。
9. 管理员可为会议室设置维护时段；维护时段内不能新增或确认预约。
10. 预约可记录参会人员，创建人自动成为参会人员；参会人员只能由创建人在预约结束前调整。

### 练习交付
- 用业务语言绘制领域模型（类图 + 关键约束）。
- 将约束登记为带编号的业务规则，并写出对应不变式与验证思路。
- 标出状态流转、聚合边界和一致性要求，再对照下方清单自评。

### 自评清单
- [ ] 识别实体与值对象候选：办公地点、会议室、预约（实体）；时间段、人数、主题、状态（值对象/属性候选）。
- [ ] 识别聚合边界：会议室与预约是否应放在同一聚合以避免时段冲突？办公地点是否需要成为聚合根？跨聚合只以 ID 引用。
- [ ] 把「有效预约时段不能重叠」「预约人数不超过容量」「维护时段不可预约」写成显式不变式，并说明由哪个聚合负责校验。
- [ ] 识别状态机：待确认 / 已确认 / 已取消 / 已结束及各状态允许的动作；已取消和已结束为终态。
- [ ] 识别角色与行为归属：创建人、管理员、参会人员分别能触发哪些命令，不把权限判断散落在应用服务。
- [ ] 区分「业务时间段重叠」与实现细节：领域模型只使用业务语言描述时间与容量，不引入数据库或框架术语。
- [ ] 模型可扩展：如果增加重复预约（周期会议）、候补队列或设备单独借用，聚合边界与规则表应如何演进？

### 通用建模自检（可直接套用于任意新需求）
- [ ] 每个需求条目都能映射到模型元素，无遗漏。
- [ ] 业务规则写成显式不变式并归属具体聚合内校验。
- [ ] 状态迁移枚举完整，非法迁移有防护；权限/角色与状态变更点明确。
- [ ] 跨聚合只以 ID 引用；聚合根负责一致性边界。
- [ ] 避免贫血模型：行为归属于内聚对象，而非外部服务 + setter。
- [ ] 边界自检：「这属于业务概念还是技术概念？」——领域模型只留业务概念。

## 四、推荐书目与学习路径

### 阅读顺序建议
1. **面向对象分析与建模基础**（按需选读）：
   - 《UML和模式应用》Craig Larman（2005）：适合建立面向对象分析与迭代设计的基础认识，案例线索连贯。
   - 《面向对象分析与设计》Grady Booch 等（2012）：适合从方法学层面理解分析与设计的关系。
   - 说明：这是面向对象**方法学**（分析、设计、编码的整体方法），《设计模式》《Effective Java》等更适合作为补充，不宜直接替代方法学入门。
2. **UML 参考书**（按需查阅，不必一次读完）：
   - 《UML用户指南》Booch / Rumbaugh / Jacobson（2005）：术语和符号体系完整，适合作为规范参考；注意不同中译本对 `Stereotype` 等术语的译法可能不同。
   - 《UML精粹》Martin Fowler（2004）：聚焦常用子集，适合快速上手，部分术语和示例带有时代印记。
3. **DDD 主线**：
   - 《领域驱动设计——软件核心复杂性应对之道》Eric Evans（2004）：DDD 的奠基之作，建议先通读前几章建立整体框架，再结合实践回读。
4. **DDD 实现与扩展**（读完主线后按需选读）：
   - 《实现领域驱动设计》Vaughn Vernon（2013）：补充事件驱动、CQRS 与工程实现等内容，阅读时注意与 Evans 原书概念的对照。
   - 《领域驱动设计模式、原理与实践》Scott Millett（2015）：从模式与实践角度重新组织 DDD 概念。
5. **进阶与领域分析**：
   - 《分析模式》Martin Fowler（1997，后续有重译本）：面向组织、合同、财务等复杂领域的可复用建模模式，可先挑章节试读。
   - 《对象模型——策略、模式与应用》Peter Coad（1997）：提供较多建模策略与模式，可与分析模式对照阅读。
   - 《数据模型资源手册》Len Silverston（2001）：行业数据模型参考，适合拓宽领域建模的视野。

### 阅读与建模建议
- 遇到术语不通时，对照英文原版或原书术语表确认，区分「概念本身较难」与「译本表述差异」，不必因为一处译名卡住。
- 建模阶段只保留业务概念，实现阶段再引入技术概念；持续自问：「哪些是领域专家关心的业务概念，哪些是实现细节？」
- 如果阅读经典 DDD 著作感到吃力，先补面向对象分析与建模基础，再回头重读，通常比反复硬啃更有效。
- 书目中的评价仅作选读参考，不必追求全部读完；以能否改进当前项目的模型、规则与代码一致性为准。
