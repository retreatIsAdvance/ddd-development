# 02 架构与代码实现手册：分层 · 富领域模型 · 应用服务

> 适用主题：分层架构、富领域模型、应用服务与代码实现。
> 确定性门禁：本手册的硬规则由 `scripts/ddd_check.py --phase code` 检查（`ARCH-001`～`ARCH-007`、`CQRS-001`～`CQRS-003`、`ENCAP-001`～`ENCAP-003`、`TEST-001`、`SHAPE-001`～`SHAPE-002`、`PKG-001`、`COMMENT-001`，对照表见 `05-checklists.md`）；通过脚本后按文末清单人工评审。
> 架构形式（`layered` / `layered-cqrs`）与 CQRS 四层面的显式声明见 `docs/ddd/architecture.md`，选择与迁移细节见 `06-architecture-profiles.md`。

## 一、分层架构（六边形/依赖倒置思想）

> **先声明架构形式**：Phase 2 以 `docs/ddd/architecture.md` 首行「架构形式」为准——`layered`（分层）或 `layered-cqrs`（CQRS，默认推荐）；缺失或无效由 `ARCH-005` 判定 FAIL。两种形式都必须满足下面的分层与分包硬约束（`ARCH-006`/`ARCH-007`），`layered-cqrs` 额外强制命令/查询分离（`CQRS-001`/`002`/`003`）。

### 1. 层与职责
```
adapter.driving       主动适配器：Controller、RPC/页面/导入入口、调度/MQ 触发
application           应用层：用例编排、事务、权限、日志、DTO 转换
domain                领域层：实体、值对象、领域服务、工厂/Builder、仓库接口
adapter.driven        被动适配器：仓库实现（JDBC/MyBatis/JPA）、查询 DAO、缓存、领域事件/发件箱、外部网关/存储
common.framework/util 公共支撑：AuditableEntity/AggregateRoot 基类、工具类（零框架依赖）
```
- 依赖规则：**只能外层依赖内层**；domain 不依赖任何其他层；application 依赖 domain；adapter 依赖 application/domain；内层绝不反向依赖外层。
- **分包硬约束（`ARCH-006`）**：`adapter/` 下的文件必须位于 `adapter/driving/` 或 `adapter/driven/` 子路径；`application` 下的 import 不得出现 `.adapter.`；`adapter/driving` 不得 import `.adapter.driven.`，也不得 import/引用 `*Repository`（Controller 不得绕过应用层直连仓库）。
- 必须分离**领域层**，这是 DDD 的基本要求。
- 仓库接口 `XxxRepository` 定义在 **domain**，实现 `XxxRepositoryJdbc` 放在 `adapter.driven.persistence`——**依赖倒置**。
- 领域层方法对外的入参/返回值只用：领域对象、基本类型、领域层内部 DTO；**不能出现应用层 DTO**。
- 应用层 DTO 放 application；每个功能有独立的 Request DTO / Response DTO（不要一个类复用于多用例）；`ARCH-007` 要求应用层至少存在 `*Request`/`*Command` 与 `*Response`/`*QueryDto`/`*View` 类/record。

### 2. 典型包结构（Java/Spring 示例）
```
com.xxx
├── adapter
│   ├── driving.restful.<module>        XxxController (+ Request/Response 若放此处)
│   └── driven
│       ├── persistence.<module>        XxxRepositoryJdbc, XxxQueryDaoJdbc, XxxDao, RebuiltXxx
│       └── gateway.<module>            防腐层实现（跨上下文 ACL）
├── application.<module>                XxxCommandService, XxxQueryService, CreateXxxRequest, XxxResponse,
│                                       XxxAssembler, XxxUpdator（可选 query 子包：XxxQueryDao, XxxQueryDto）
├── domain.<module>                     Xxx, XxxStatus(值对象/枚举), XxxRepository(接口), XxxValidator, XxxHandler, XxxBuilder, XxxBuilderFactory
└── common
    ├── framework.domain                AuditableEntity, AggregateRoot, ChangingStatus
    └── util
```
- 应用服务命名：`layered-cqrs` 下写用例 `XxxCommandService`、读用例 `XxxQueryService`，`@Service` 类名必须以 `CommandService`/`QueryService` 结尾（`CQRS-001`）；`layered` 下可统一 `XxxService`（CQRS-001/002/003 SKIP）。应用服务无状态、`@Service`、构造器注入；方法 `@Transactional`；方法内是「查聚合 → 调领域对象/领域服务 → 保存 → 组装 DTO」的编排。
- 查询实现（`layered-cqrs` 强制）：`Controller → XxxQueryService → XxxQueryDao` 直接查询返回 DTO（`XxxResponse`/`XxxQueryDto`/`XxxView`），**不重建聚合、不引用 Repository**（`CQRS-002`）；`adapter.driven` 下至少一个名字含 `QueryDao` 的实现包含直接查询（`select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper，`CQRS-003`）。
- Controller 很薄：只做参数绑定、调用应用服务、返回 Response，不写业务逻辑。
- 包组织可「先横后竖」（先按层再按模块）；单包主源码类文件 **≤9**（`PKG-001`，`package-info.java` 与测试源码不计；约 5–9 的认知负载），超过时按聚合根/子域/用例族/协议/技术职责再分子包，拆分原则见下文「包组织与体量规范（`PKG-001`）」。

> 演示项目对照（[logistics-payroll](https://github.com/retreatIsAdvance/logistics-payroll)）：`payroll-domain` 按聚合根分包（`payee`/`team`/`scheme`/`price`/`allocation`/`work`/`attendance`/`payrollrun`/`payslip`/`paydetail`/`exception`/`tax`）；`payroll-application` 按 `payroll.run`/`payroll.query` 与 `scheme.command.*`/`scheme.query.*` 组织命令、查询与独立 Request/Response；`payroll-adapter-driven` 的 `persistence.payroll.PayrollQueryDaoMybatisPlus` 实现 `PayrollQueryDao`，`payroll-adapter-driving` 分 `restful`/`web`/`importer`；启动、配置与全量测试在 `payroll-bootstrap`。

### 3. 基础设施职责落位

本 Skill 采用六边形/端口-适配器分层，**默认不新增顶层 `infrastructure` 层或 `-infrastructure` Maven 模块**，避免与 `adapter.driven`/`adapter.driving` 形成两套重叠的基础设施层。传统 DDD 中的基础设施职责按下列约定落位；同一职责只选一处，跨模块装配统一由 `bootstrap` 完成：

| 基础设施职责 | 落位包 / 模块 | 约定 |
|---|---|---|
| 持久化、查询、重建 | `adapter.driven.persistence.<module>` | `XxxRepositoryJdbc`、`XxxQueryDao`、`RebuiltXxx`；聚合持久化含乐观锁 `version`；建表/迁移脚本（`schema.sql`、Flyway/Liquibase）放 `bootstrap` 资源或启动模块 |
| 缓存 | `adapter.driven.cache.<module>` | 实现 domain/application 定义的端口；缓存不作为业务事实源，业务规则不得依赖缓存是否命中；键、TTL、序列化细节封装在实现内 |
| 领域事件传输、发件箱/收件箱 | `adapter.driven.event.<module>`、`adapter.driven.persistence.outbox.<module>` | 本地/MQ 发布与消费桥接、编解码、事务性发件箱/幂等收件箱按「领域事件落地规范」实现；按配置切换实现，领域与用例不感知传输 |
| 外部系统 / 跨上下文 ACL | `adapter.driven.gateway.<module>` | 第三方协议、模型、异常转换只在这里发生；不把外部 DTO 泄漏到 domain/application |
| 对象存储、文件、邮件/短信等外部资源 | `adapter.driven.storage.<module>` 或 `adapter.driven.gateway.<module>` | 通过端口调用；实现类只做技术适配，不写业务规则 |
| HTTP / RPC / 页面 / 文件导入入口 | `adapter.driving.<protocol>.<module>` | Controller、RPC、Excel 导入解析等保持薄：绑定参数 → 调用应用服务 → 返回 Response/视图 |
| 定时任务 / 调度触发 | `adapter.driving.scheduler.<module>` | 只负责触发和调用应用服务；幂等、业务规则与状态判断在领域/应用层 |
| 驱动应用用例的 MQ 入口 | `adapter.driving.mq.<module>` | 只做消息解码与用例调用；若为领域事件传输适配器（发布/消费桥接/发件箱配套），与发布、收件箱统一放 `adapter.driven.event` |
| 启动、配置、装配、资源 | `multi-maven`：`bootstrap` 模块；`single-module`：启动类所在根包下的 `config` 与 `src/main/resources` | 启动入口、配置属性绑定、Bean 装配、`application.yml`、模板/静态资源、数据库迁移；不写业务规则 |
| 框架无关基类与工具 | `common.framework` / `common.util` | 仅纯 Java、零框架依赖；Spring/MyBatis/Redis/MQ/存储等 SDK 不得放入 `common` |

硬约束：

- 业务内核只依赖**端口**：Repository、QueryDao、事件发布端口、外部网关端口、时钟等接口定义在 domain（或 application 的查询 DTO/端口），具体实现放 adapter；`bootstrap` 负责把实现装配进端口。
- `domain` 不 import `application`/`adapter`/SQL/持久化框架（`ARCH-001`/`ARCH-004`），不读取配置/环境变量；`application` 不 import `.adapter.`（`ARCH-006`）；`common` 保持零框架依赖（multi-maven 由 `MOD-003` 校验 POM，single-module 仍按本约定人工把关）。
- `adapter/driving` 不依赖 `adapter/driven`，两者只在 `bootstrap` 汇合；`adapter/` 下文件必须位于 `driving/` 或 `driven/` 子路径（`ARCH-006`）。
- 适配器、Controller、MQ 监听、定时任务和网关只做技术转换与编排，不写业务规则；领域模型不依赖缓存、MQ、存储、安全或监控 SDK，业务审计/集成经领域事件或端口进行。
- 连接串、账号、密钥等只通过 `bootstrap` 配置/环境变量注入，不硬编码在源码或文档；配置切换基础设施实现（如本地事件与 MQ 适配器）时不得改动领域模型与应用用例。

### 4. 自检
- [ ] `docs/ddd/architecture.md` 已声明架构形式且与代码一致；`layered-cqrs` 已拆分 `CommandService`/`QueryService`。
- [ ] 依赖方向正确；domain 无对 application/adapter 的 import。
- [ ] Repository 接口在 domain、实现在 adapter；`adapter/driving` 未引用 `*Repository` 或 `adapter/driven`。
- [ ] DTO 在 application（每个功能独立 Request/Response）；domain 方法签名不含应用层 DTO。
- [ ] 查询走 `QueryService → QueryDao` 直接查询返回 DTO，未重建聚合；QueryDao 实现含 `select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper 查询。
- [ ] Controller/Repository 实现里没有业务规则判断。
- [ ] 基础设施已按落位表放置：持久化/缓存/事件/网关/存储→`adapter.driven`，主动入口/调度/MQ 触发→`adapter.driving`，启动/配置/资源/迁移→`bootstrap`（单模块根包 `config`+`resources`），`common` 只放零框架依赖内容。
- [ ] 未另建与 adapter 重叠的 `infrastructure` 顶层层；domain/application 只依赖端口，不直接依赖具体基础设施实现或环境变量；适配器/监听器无业务规则，缓存不作事实源，密钥未硬编码。

## 二、富领域模型 vs 贫血模型

### 1. 观点
- 贫血模型：领域对象只有属性 + getter/setter，业务逻辑散落在 Service 中。
- 更推荐直接表述原则：**在领域对象不直接或间接访问数据库的前提下，尽量面向对象**；不必纠结「贫血/充血」这类标签。
- 允许整体上偏过程式：ID 关联、领域服务承担部分逻辑是合理折中；不是非黑即白，找到平衡点。

### 2. 面向对象重构武器
| 武器 | 要点 |
|---|---|
| **表意接口（Intention-Revealing Interface）** | 方法和类名表达意图，而非实现手段；调用方不看实现就知道做什么 |
| **抽取函数** | 长方法拆小：有效代码行建议 ≤10、硬上限 20（`SHAPE-001`）；每行代码做一件事；拆出的方法要有业务含义，避免无语义碎片 |
| **参数对象** | 参数硬上限 4 个（`SHAPE-002`）；多个参数共同构成业务概念时收敛为不可变 record/值对象（如演示项目中的 `PayrollFacts`、`PayrollRunContext`），不造可变贫血袋子 |
| **方法对象** | 多步骤计算需要共享上下文/分阶段推进时，抽包级私有的方法对象（如 `PayrollRunProcessor` 与 `PayrollRunFactsLoader`/`PayrollRunStore` 等协作分工），保持业务规则在领域/应用层内聚 |
| **Builder / Draft** | 属性多、分步组装的创建过程用 Builder 或草稿对象（如 `OrderDraft`），避免超长构造调用和超多参数工厂 |
| **消除注释坏味道** | 需要注释解释「在做什么」的代码先重构让代码自解释；注释用于解释「为什么」 |
| **封装** | 三层保护：① API 用 DTO 而非领域对象（不暴露内部）；② 领域对象 setter 收窄（包级私有）或只读构造器；③ 提供表意方法（`cancel()`、`isEffective()`）消除「Tell, Don't Ask」/特性依恋 |
| **消除特性依恋** | 某段逻辑大量使用另一对象的数据 → 把逻辑搬到数据所在的对象（`emp.isRegular()` 而非 `if (emp.getStatus() == ...)`） |
| **继承** | 仅用于**语义分类**（is-a）；为复用字段而继承是错的，往往说明应组合（如审计字段：`AuditableEntity` 继承需语义成立，否则用组合） |

### 3. 领域逻辑 vs 应用逻辑
- 判据：**需要和领域专家讨论、确认的** 就是领域逻辑；领域专家不关心的（DTO 转换、存库、权限、日志）是应用逻辑。
- 应用服务里不要出现业务规则 `if`；若有，下沉为领域对象方法或领域服务。

### 4. 三封装层面示例
- 外部不能 `payslip.organizationSubtotals().add(...)`：`Payslip` 为不可变 record，构造器内对集合 `List.copyOf` 防御拷贝，只读属性无 setter。
- 外部不能绕过聚合入口直接改成员：`Team` 构造器校验组织必填，按任职有效期通过 `membersAt(date)` 查询有效成员。
- 外部不能直接改状态：`Payslip.confirm()` 仅允许草稿确认并返回新状态；`PayScheme.publish(versionNo)` 发布新版本并收口旧版本生效区间，调用方不操作裸 setter。

### 5. 代码形状规范（`SHAPE-001` / `SHAPE-002`）

**硬约束（面向 `src/main/java`，测试夹具不计入）：**
- `SHAPE-001`：方法/构造器有效代码行（花括号内非空、非注释行）**建议 ≤10，硬上限 20**。record 声明不计入；对象创建等单行构造不算超长。
- `SHAPE-002`：方法/构造器参数**硬上限 4**。豁免仅限：同文件 record 的静态 `of`/`from` 工厂；record 自身构造器；`@Entity`/`@Embeddable`/`@MappedSuperclass` 映射构造器。
- 超限优先重构而非豁免；确属框架签名等不可改时，在声明行或上一行写 `// ddd:ignore SHAPE-001 <原因>`（或 `SHAPE-002`），并在 `docs/ddd/log.md` 记录豁免原因与移除计划。

**与 DDD 不冲突的收敛路径（按场景选，不要只做表面抽函数）：**

| 场景 | 做法 | 约束 |
|---|---|---|
| 长方法：领域计算/规则编排 | 抽不可变领域上下文 record（如演示项目 `AllocationFacts`）或领域服务（`PricingEngine`/`AllocationEngine`），按阶段拆私有方法 | 规则、校验、异常仍留在领域对象/领域服务；不把业务 `if` 推给应用层或 Controller |
| 长方法：对象/明细组装 | 用 Builder/Draft（如薪酬方案草稿项集合）收集字段，`build()` 一次校验并生成不可变对象 | 不暴露可变草稿给外部；快照/精度等不变量仍在领域对象构造器 |
| 长方法：应用层编排 | 拆职责协作者（如跑批的 `PayrollRunFactsLoader`/`PayrollRuleCatalogLoader`/`PayrollRunStore`/`PayrollRunProcessor`）或用例族服务；`@Transactional` 留在应用服务入口 | 不把业务规则搬进协作者；不把编排写成上帝服务；一次事务仍只改一个聚合 |
| 长方法：Controller / 适配器入口 | 表单解析、文本拼装、来源回退等抽私有方法；输出整理放到辅助方法 | Controller 保持薄：只做绑定、调用应用服务、返回视图/Response |
| 参数过多：领域方法 | 收敛为值对象/上下文 record，或用 `withXxx` 不可变链（如 `PayScheme.withVersions`、`PriceRule.withVersions`） | 参数必须共同构成业务概念；record 构造器内做不变量校验/防御性拷贝 |
| 参数过多：应用服务依赖 | 按聚合或用例族拆分服务（如 `PayslipCommandService` 负责确认、`PayrollRunCommandService` 负责跑批与重算）；协作者按职责分组 | 不把依赖塞进字段暂存或 `Map<String,Object>` 服务定位器袋子；Spring 构造器注入 |
| 参数过多：Web 入参 | 用适配层表单 record（如 `SchemeUpdateForm`）+ `@ModelAttribute`/DTO 绑定 | 表单 record 只做绑定，不承载业务规则；转换后调用应用服务 Request |
| 参数过多：装配/测试夹具 | Builder、草稿对象或专用 seed record（record 构造器豁免） | 只用于表达数据组合，不把语义藏进参数顺序 |

**反模式（评审红灯）：**
- 用 `Map<String,Object>`、`Object... args`、`String[]` 或线程上下文/字段暂存来伪装“参数变少”。
- 把参数对象做成只有 getter/setter 的可变贫血袋，或把领域规则移到参数对象里。
- 为凑行数盲目拆出 `helper1/doStep2` 之类无语义碎片，造成特性依恋、调用链跳转成本上升。
- 为了通过门禁把长方法拆到 Controller/Assembler 里，导致分层与规则归属被破坏。
- 把 `// ddd:ignore SHAPE-*` 当常规手段；无原因或原因不足 3 字符仍判 FAIL。

### 6. 包组织与体量规范（`PKG-001`）

**硬约束（面向 `src/main/java`，测试源码与 `package-info.java` 不计）：**
- 单个 Java 包内主源码类文件数 **≤9**；超过即 FAIL，优先细分包而非加豁免。
- 拆包按业务内聚，不按“一个类一个包”机械拆散；先按层（`domain` / `application` / `adapter.driving` / `adapter.driven`），层内按业务职责再分：

| 层 | 拆分依据 | 示例 |
|---|---|---|
| `domain` | 按聚合根；多个聚合混在一包时各自成包；单个聚合过大时可按聚合内内聚概念再分子包，聚合根/仓库接口/入口留主包 | 演示项目：`domain.payslip`（`Payslip`/`PayslipItem`/`OrganizationSubtotal`/`PayslipStatus`）、`domain.scheme` + `domain.scheme.item`、`domain.price`（`PriceRule`/`PriceVersion`）、`domain.payrollrun`（`PayrollRun`/`RunScope`/`RunStatus`） |
| `application` | 命令按用例族分子包（`order`/`command`/`command.pricing` 等）；查询统一收进 `query` 子包并可按查询概念再分（`query.order`/`query.pricing`）；每个 `XxxCommandService`/`XxxQueryService` 与它的 Request/Response DTO、协作者同包 | 演示项目：`application.payroll.run` / `application.payroll.query`；`application.scheme` + `scheme.command.*` + `scheme.query.*`；`application.fact` |
| `adapter.driving` | 先按协议（`web`/`restful`/`importer`），页面包再按绑定对象与支撑拆分 | 演示项目：`restful`（REST 控制器）、`web`（页面控制器）、`web.form`（表单 record）、`web.support`（标签/异常处理）、`importer`（Excel 解析） |
| `adapter.driven` | 先按技术（`persistence`/`gateway`），持久化按业务模块再分；公共编码器等放根包 | 演示项目：`persistence.payroll` / `.scheme` / `.fact` / `.party` / `.exception` / `.outbox`，根包 `PayloadCodec`/`PayloadRow` |

- **最小 public 面**：包级私有协作者/方法与其调用方同包（如演示项目的 `SchemeAdminAssembler` 与 `SchemeAdminCommandService`、`PayeeNames` 与页面控制器、`PayrollRunContext`/`PayrollRunProcessor` 与 `PayrollRunCommandService`）；不要为跨包访问把内部细节全改 public。确需跨包仅暴露语义化 public 类/方法。
- 子包不得反向依赖父包内部细节，仍须遵守 `ARCH-001`/`ARCH-006` 分层方向与 `CQRS-002` 查询包不引用 Repository 的约束。
- 豁免：确属过渡期不能在拆分中出现例外时，在违规包任一源文件（建议 `package` 声明附近）或 `architecture.md` 写 `// ddd:ignore PKG-001 <原因>`（文档用同样格式），并在 `docs/ddd/log.md` 记录原因与移除计划；常规超限应直接拆包。

### 7. 注释与领域事件落地规范（`COMMENT-001`）

- **类级业务注释**：领域层主类型（`domain` 下 `record`/`class`/`interface`/`enum`，`package-info.java` 除外）与每个 `*CommandService`/`*QueryService` 必须有紧邻类型声明的类级业务注释（Javadoc `/** ... */` 或连续 `//` 前导注释，跳过注解与空行），说明「这个业务概念是什么、守住哪些关键不变式、承载哪个用例」。
- **方法注释按需覆盖重要方法**：优先给聚合关键行为、领域服务与用例服务的重要业务方法写 Javadoc，解释「为什么/业务约束」而非复述代码；关键不变量、版本覆盖规则、幂等与防重复逻辑、被拒绝的原因要写清。不要求给所有取值方法、简单 Request/Response DTO 与表单 record 机械补注释。
- **领域事件模型落地**：模型中的领域事件必须抽取为领域层模型——`domain.event.DomainEvent` 契约（发生时间、事件名）与 `domain.event.DomainEventPublisher` 发布端口；每条事件在所属模块 `domain.<模块>.event` 下定义同名不可变事件类型（如演示项目的 `PayslipConfirmed`、`PayrollRunCompleted`），携带业务标识与关键信息；应用层经统一的事件发射协作者（取时钟 + 调用发布端口）在状态变更/保存成功后发布，不能只写 `// 领域事件：……` 注释。
- **事件适配与订阅（可切换 MQ）**：发布端口实现放被动适配器，按部署形态提供多个可配置实现——本地适配器（单实例/开发默认，转交本地事件广播）与 MQ 适配器（多副本/跨实例/外部集成，如 RabbitMQ/`Kafka`：事件序列化为带 `eventId`、事件名、事件类型、发生时间与载荷的 JSON 信封，持久化投递到主题交换机/主题，按事件名路由；消费端适配器解码后转发为本地监听或直接调用消费者）。由配置属性（如演示项目的 `payroll.events.transport=local|rabbitmq`）选择实现，领域模型、用例服务与订阅方不感知传输；至少有一个真实消费者订阅并处理事件（审计监听器或读模型投影/通知/跨上下文集成），没有业务消费者时也要由审计/可观测监听器消费并在 `log.md` 记录理由。
- **事务性发件箱与可靠投递**：应用层事件发射协作者在与业务相同的本地事务中写入发件箱端口（`append(eventId, event)`，回滚则事件一并撤销），活动事务通过 `TransactionSynchronization#afterCommit` 触发中继，无事务时写入后立即触发；中继器定期轮询并独立事务领取待发事件：先回收租约过期的发送中记录（实例崩溃后由其他实例接手），再用条件更新原子领取（多副本不重复发送），投递成功才标记已发送，发布异常捕获后重置待发、递增重试次数并按指数退避设置下次时间，损坏载荷置死信；不引入 XA/2PC，以“至少一次投递 + 消费端幂等”达到最终一致。禁止仅在 after-commit 直接投递（宕机或 MQ 异常会丢事件）。
- **消费端幂等**：发布端口签名传递发件箱稳定 `eventId`（MQ 消息 ID/信封复用同一事件 ID，重试不变）；消费桥接或消费者以收件箱端口按「消费者 + eventId」唯一占位去重，重复投递忽略；业务消费者把收件箱占位与业务副作用放同一本地事务，失败整体回滚后由消息重投。明确多副本队列语义（共享队列=同组竞争消费，每条事件集群内处理一次；需每实例广播则每实例/消费者组独立队列）；发件箱清理归档、积压与最大重试监控、死信告警列入生产差距。切换 MQ 厂商只新增/替换发布与消费适配器，不改领域模型与用例。
- **触发点注释**：在发布处保留 `// 领域事件：……已……` 短注释，与 `model.md` 事件表同名，便于评审检索；模型新增/改名事件时同步事件类型与注释。
- **豁免**：个别生成代码/框架代理类确无法加注释时，在类型声明上一行写 `// ddd:ignore COMMENT-001 <原因>`，并在 `docs/ddd/log.md` 记录原因与移除计划；业务类型不得豁免。

## 三、创建对象：工厂 / Builder / Assembler

| 方式 | 适用 | 要点 |
|---|---|---|
| 工厂 `XxxFactory` | 创建逻辑简单、校验集中 | 静态或实例工厂；返回已校验对象 |
| Builder `XxxBuilder` + `XxxBuilderFactory` | 属性多、可选属性多、需分步校验 | **Builder 非单例**（每次 `builderFactory.create()` 新实例）；`validate()` 调用多个 Validator；`build()` 生成对象 |
| 多个 Validator | 校验规则多且可复用 | `XxxValidator` 放领域层，`@Component`，需要查库的规则在这里 |
| 应用层 Assembler `XxxAssembler` | 团队追求代码简洁 | `fromCreateRequest(request)` 在应用层把 Request 转领域对象并调领域校验；`toResponse(domainObj)` 反向转换 |

- 选择：团队统一一种即可；原则是「领域层不能依赖应用层 DTO」——若用 Assembler，领域对象构造校验放领域层方法，Assembler 只负责转换。

## 四、领域服务

- 存在意义：不属于任何单一实体/值对象的领域逻辑（需查库的校验、跨对象计算、复杂业务规则协调、聚合间协作）。
- 命名按**含义**：如演示项目中的 `SchemeResolver`（按作业组织解析适用方案）、`PricingEngine`（按规则快照计价）、`AllocationEngine`（班组/共驾分摊）、`ReconciliationService`（作业与考勤对账）；**不要一律叫 `XxxDomainService`**。
- 领域服务 `@Component`，只读数据库（或只读仓库接口），不写事务；事务在应用服务方法上。
- 校验归属：内存可判断的规则放领域对象/聚合根；需查库的放领域服务；跨子对象规则必须在聚合根入口统一校验，子对象内部不重复查。

## 五、应用服务与事务

### 1. 形态
- `layered-cqrs`（默认推荐）：写用例 `XxxCommandService`，读用例 `XxxQueryService`；`@Service` 类名必须以 `CommandService`/`QueryService` 结尾（`CQRS-001`）。查询经 `XxxQueryDao` 直接查询返回 DTO，不重建聚合、不引用 Repository（`CQRS-002`/`CQRS-003`）。
- `layered`：统一 `XxxService`（CQRS-001/002/003 SKIP）；查询仍建议直接 SQL + DTO，不重建聚合。

```java
@Service
public class OrganizationCommandService {
  // 构造器注入 repository / validator / handler
  @Transactional
  public Long createOrg(CreateOrgRequest request) {
    // 1. 参数/应用层简单校验（非业务规则）
    // 2. 组装领域对象或调用工厂/assembler（内部完成领域校验）
    // 3. repository.save()
    // 4. 返回 Response
  }
}

@Service
public class OrganizationQueryService {
  // 构造器注入 OrganizationQueryDao
  public OrgResponse getOrg(Long id) {
    return organizationQueryDao.selectById(id); // 直接 SQL 返回 DTO，不重建聚合
  }
}
```
- **事务边界 = 应用服务方法（`@Transactional`）**；一个用例一个事务；领域层不标事务。
- 应用服务无状态；方法短、语义清晰（`SHAPE-001`/`002`）；不返回领域对象（返回 Response DTO）。编排步骤多时按职责拆协作者或方法对象（如加载器/存储/上下文/处理器），不要把所有流程堆在一个长方法里；依赖超过 4 个或职责明显混合时按聚合/用例族拆服务。
- 修改聚合时用 `XxxUpdator` + **集合差量算法**：请求中不存在但聚合中有的 → 删除（`deleteXxxAbsent`）；请求中有但聚合中没有的 → 新增；两边都有 → 更新（`operateXxxPresent`）。
- 复杂创建/嵌套子对象装配由 `XxxAssembler`/`XxxHandler` 承担，领域层方法不允许接触应用层类型。

### 2. 编程风格 6 条
1. 领域对象不直接或间接访问数据库。
2. 领域服务只读数据库（经仓库接口）。
3. 应用服务可读写数据库（经仓库接口）。
4. 跨聚合只用 ID 关联，不持有其他聚合对象引用。
5. 领域对象配套领域服务（校验/处理）分离关注点。
6. 封装优先、继承谨慎（语义分类才继承）。

## 六、重构与代码评审清单

### 重构路线（从贫血到富模型）
1. 先分清领域逻辑 vs 应用逻辑，把规则从 Service 移到领域对象/聚合根/领域服务。
2. 收窄构造器与 setter（包级私有）；只读属性去 setter。
3. 提供表意方法替换「查 getter → if → setter」。
4. 集合访问返回不可变视图；内部增删改由聚合根方法完成。
5. 抽取函数、命名表意化、消除需要注释解释的代码。
6. 每步小步重构并跑测试保行为不变。

### 清单
- [ ] `architecture.md` 声明的架构形式与代码一致；`layered-cqrs` 已拆分 `CommandService`/`QueryService`、查询走 `QueryDao` 直接 SQL。
- [ ] 领域对象没有 setter 滥用；状态变更走表意方法并做合法性校验。
- [ ] 构造器/setter 包级私有；外部无法直接创建/修改子对象或集合。
- [ ] 返回集合为不可变；不泄漏内部集合引用。
- [ ] 校验放对位置：规则跟着数据走；查库规则在领域服务；聚合根入口校验跨子对象规则。
- [ ] 领域层无技术/应用层依赖；domain 方法签名只用领域类型。
- [ ] 应用服务只编排 + 事务，不写业务规则；事务边界在应用服务。
- [ ] 异常统一 `BusinessException` 带业务语义中文消息；构造器不变量用 `IllegalArgumentException`。
- [ ] 方法/构造器有效行数合理（建议 ≤10，硬上限 20，`SHAPE-001`）；无特性依恋；无「注释说明代码在干什么」。
- [ ] 方法/构造器参数 ≤4（`SHAPE-002`）；多参数已用值对象/上下文 record/方法对象/Builder/表单 record 收敛，未使用 Map 袋子或可变参数伪装。
- [ ] 拆分后业务规则仍在领域对象/领域服务，应用服务只编排且事务边界不变；无 `SHAPE-*` 常态豁免。
- [ ] 单包主源码类文件 ≤9（`PKG-001`）；按聚合根/子域/用例族/协议/技术职责分子包且未打散内聚；拆包未扩大 public 面。
- [ ] 领域层类型与 `*CommandService`/`*QueryService` 均有类级业务注释（`COMMENT-001`）；聚合关键行为、领域服务与用例服务的重要方法按需有 Javadoc 解释业务约束/「为什么」，无全量机械注释；无复述代码的废话注释。
- [ ] 领域事件已抽取为领域层事件类型与发布端口，在用例触发点真实发布并由订阅方消费（审计监听等）；`model.md` 事件表、事件类型名与触发点注释一致，未停留在纯注释。
- [ ] 事件可靠投递：同事务写发件箱，中继提交后与定时领取、失败退避重试、租约过期回收、原子领取防多副本重复、成功标记已发送；发布端口有本地与 MQ 适配器并由配置选择，MQ 信封复用稳定 eventId；消费端按消费者 + eventId 收件箱幂等；多副本队列语义与运维差距已在文档记录。
- [ ] 命名查词汇表；领域服务/仓库/DAO 命名符合含义约定。
- [ ] 领域对象实现 `equals`/`hashCode` 符合实体/值对象语义。
