架构形式：layered-cqrs
模块结构：single-module
<!-- 可选值：
     架构形式：layered（分层：只强制分层与分包）| layered-cqrs（CQRS，默认推荐：分层 + 命令/查询分离）
     模块结构：single-module（单模块，默认）| multi-maven（父 pom + 多个 Maven 子模块）
     两行键值分别由 scripts/ddd_check.py 的 ARCH-005 / MOD-001 校验；
     --init --arch layered|layered-cqrs --module-layout single-module|multi-maven 会自动改写这两行。 -->

# 架构设计

> 本文件显式声明架构形式、模块结构与 CQRS 层面，是 Phase 2 架构设计与 `ddd_check.py` 门禁（ARCH-005/006/007、CQRS-001/002/003、MOD-001/002/003）的依据。
> 架构形式、模块结构、CQRS 层面或分包约定变化时，同步更新本文件并在 `log.md` 记录理由。

## 一、架构形式与模块结构

- 当前架构形式：以首行「架构形式」键值为准（`layered` | `layered-cqrs`，默认推荐 `layered-cqrs`）。
- 当前模块结构：以「模块结构」键值为准（`single-module` | `multi-maven`，默认 `single-module`）。
- 选择理由：`layered-cqrs` 默认把命令与查询分离：命令走领域模型，查询走 `XxxQueryService` → `XxxQueryDao` 直接 SQL 返回 DTO，不重建聚合。
- `layered` 仅强制分层与分包（`ARCH-006`/`ARCH-007`），CQRS-001/002/003 跳过；可在需要时按 `references/06-architecture-profiles.md` 渐进升级。

| 模块结构 | 说明 | 强制门禁 |
|---|---|---|
| `single-module`（默认） | 单 Maven 工程/单模块，按包分层分包 | `ARCH-001`～`ARCH-007` + CQRS（视架构形式）；`MOD-002/003` SKIP |
| `multi-maven` | 父 pom（`packaging=pom`）声明 ≥2 个子模块，按层拆模块，Maven 依赖方向与包边界一致 | 上述规则 + `MOD-001/002/003`（扫描各模块源码，校验 pom 结构与模块依赖方向） |

### 模块划分（multi-maven 必填；single-module 可删除本表）

| Maven 模块 | 角色 / 职责 | 允许依赖的内部模块 |
|---|---|---|
| `<app>-domain` | 纯 Java 领域层：聚合/值对象/领域服务/Repository 接口 | 无（或 `*-common`，零框架依赖） |
| `<app>-application` | 应用层：CommandService/QueryService、DTO、QueryDao 接口 | `*-domain`（及可选 `*-common`） |
| `<app>-adapter-driven` | 被动适配器：持久化、QueryDao 实现、gateway ACL | `*-domain`、`*-application` |
| `<app>-adapter-driving` | 主动适配器：REST/Web/Importer | `*-domain`、`*-application` |
| `<app>-bootstrap` | 启动入口、配置、资源与集成测试 | 以上各模块 |
| `<app>-common`（可选） | 纯 Java 公共基类/工具 | 无 |
| `<app>-test-support`（可选） | 跨模块测试夹具（仅 test scope 依赖） | `*-domain`、`*-application` |

> 模块命名须包含层级角色（`-domain` / `-application` / `-adapter-driven` / `-adapter-driving` / `-bootstrap`，可选 `-common` / `-test-support`），`MOD-003` 据此校验 Maven 依赖方向；`domain`/`common` 模块不得声明编译/运行外部依赖（测试 scope 除外）。

## 二、CQRS 四个层面

| 层面 | 是否启用 | 说明 |
|------|----------|------|
| 代码结构分离（命令处理与查询处理分开实现） | 是（必选） | 命令走聚合与领域模型；查询走 `Controller → QueryService → QueryDao` 直接 SQL 返回 DTO，不重建聚合 |
| 应用服务分离（`XxxCommandService` / `XxxQueryService`） | 是（layered-cqrs）/ 否（layered） | `layered-cqrs` 由 `CQRS-001` 强制；`layered` 只要求 `XxxService` |
| 数据库结构分离（读模型/物化视图/反规范化表） | 否 | 查询复杂、性能要求高时启用，并用 `<<trace>>` 说明读模型数据来源与同步机制 |
| 数据库实例分离（读写库分离/独立数据库） | 否 | 大规模、高并发时启用，避免在简单 CRUD 中过度设计 |

> 后三项渐进启用、按需组合（2^3 种组合）；未启用的层面不要提前引入复杂度，启用时同步更新本表。

## 三、分层与分包约定

### 1. 分层与依赖方向

| 层 | 包路径 | 职责 | 允许依赖 |
|---|---|---|---|
| 主动适配器 | `adapter.driving` | Controller / RPC / 页面 / 导入 / 调度触发 / MQ 监听：参数绑定、调用应用服务、返回 Response，不写业务规则 | domain、application、common |
| 应用层 | `application` | 用例编排、`@Transactional` 事务边界、权限/日志、DTO 转换；写用例 `XxxCommandService`、读用例 `XxxQueryService` | domain、common |
| 领域层 | `domain.<module>` | 聚合根与子实体、值对象、领域服务、工厂/Builder、`XxxRepository` 接口 | common |
| 被动适配器 | `adapter.driven` | `XxxRepositoryJdbc`、`XxxQueryDao`（原生 `select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper 直接查询）、`RebuiltXxx`、缓存、领域事件/发件箱、gateway 防腐层 ACL、对象存储 | domain、application（仅查询 DTO/接口）、common |
| 启动与配置 | `bootstrap` 模块（`single-module`：启动类根包 `config` + `resources`） | 启动入口、配置属性绑定、Bean 装配、`application.yml`、模板/静态资源、DB 迁移；不写业务规则 | 以上各模块（`single-module` 为各层） |
| 公共支撑 | `common.framework` / `common.util` | `AuditableEntity` / `AggregateRoot` / `ChangingStatus` 基类与工具类；零框架依赖，不放 Spring/MyBatis/Redis/MQ/存储 SDK | 无业务层依赖 |

硬约束（由 `ARCH-001`、`ARCH-006` 检查）：
- 只能外层依赖内层；`domain` 不依赖 `application`/`adapter`/SQL/持久化框架（沿用 `ARCH-001`）。
- `adapter/` 下的文件必须位于 `adapter/driving/` 或 `adapter/driven/` 子路径。
- `application` 下的 import 不得出现 `.adapter.`。
- `adapter/driving` 下的文件不得 import `.adapter.driven.`，也不得 import 或引用 `*Repository`（Controller 不得绕过应用层直连仓库）。
- 默认不单设顶层 `infrastructure` 层或 `-infrastructure` 模块，基础设施职责按下文第 4 小节落位。

### 2. 分包约定

- `adapter.driving.<protocol>.<module>`：如 `adapter.driving.restful.order.OrderController`、`adapter.driving.importer`、`adapter.driving.scheduler`。
- `adapter.driven.persistence.<module>`：`XxxRepositoryJdbc`、`XxxQueryDaoJdbc`、`RebuiltXxx`；`adapter.driven.gateway.<module>`：跨上下文 ACL；`adapter.driven.cache`/`event`/`storage`：缓存、事件传输、对象存储适配器。
- `application.<module>`：`XxxCommandService`、`XxxQueryService`、独立 `XxxRequest` / `XxxResponse` DTO、`XxxAssembler`（Request → 领域对象）、`XxxUpdator`（聚合修改与集合差量）；查询相关代码可按需放 `application.<module>.query`。
- `domain.<module>`：以聚合根命名的包，含聚合根、子实体、值对象、领域服务（`XxxValidator` / `XxxHandler`）、`XxxBuilder` / `XxxBuilderFactory`、`XxxRepository` 接口。
- `common.framework.domain` / `common.util`：技术基类与工具，保持零框架依赖。
- 单包类数量建议 ≤9；包名、类名一律查 `glossary.md`。

### 3. Repository 与查询约定

- 命令写路径：`Controller → XxxCommandService → 聚合根/领域服务 → XxxRepository.save()`；`XxxRepository` 接口在 `domain`，实现 `XxxRepositoryJdbc` 在 `adapter.driven.persistence`（`ARCH-002`）。
- 查询读路径：`Controller → XxxQueryService → XxxQueryDao` 直接 SQL 返回 DTO（`XxxResponse` / `XxxQueryDto` / `XxxView`），**不重建聚合、不引用 Repository**。
- 每个功能独立的 Request / Response DTO，不复用一个类服务多个用例（`ARCH-007`）；`XxxQueryDao` 实现必须包含直接查询（`select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper，`CQRS-003`）。

### 4. 基础设施职责落位

| 基础设施职责 | 落位包 / 模块 | 约定 |
|---|---|---|
| 持久化、查询、重建 | `adapter.driven.persistence.<module>` | `XxxRepositoryJdbc`、`XxxQueryDao`、`RebuiltXxx`、乐观锁；建表/迁移脚本放 `bootstrap` 资源 |
| 缓存 | `adapter.driven.cache.<module>` | 实现端口；不作事实源，不承载业务规则 |
| 领域事件、MQ 适配、发件箱/收件箱 | `adapter.driven.event.<module>`、`adapter.driven.persistence.outbox.<module>` | 本地/MQ 按配置切换；发件箱/收件箱按事件落地规范实现 |
| 外部系统、跨上下文 ACL、对象存储 | `adapter.driven.gateway.<module>`、`adapter.driven.storage.<module>` | 外部协议/模型/异常只在此转换，不泄漏到内核 |
| HTTP / RPC / 页面 / 文件导入 | `adapter.driving.<protocol>.<module>` | 薄入口：绑定参数 → 调用应用服务 → 返回 Response/视图 |
| 定时任务 / 调度、驱动用例的 MQ 入口 | `adapter.driving.scheduler.<module>`、`adapter.driving.mq.<module>` | 只做触发与用例调用；规则、幂等在领域/应用层 |
| 启动、配置、装配、资源、DB 迁移 | `multi-maven`：`bootstrap`；`single-module`：启动类根包 `config` + `src/main/resources` | 启动入口、配置绑定、Bean 装配、`application.yml`、模板/静态、schema/migration；不写业务规则 |
| 框架无关基类与工具 | `common.framework` / `common.util` | 纯 Java、零框架依赖；不放 Spring/MyBatis/Redis/MQ/存储 SDK |

边界规则：
- 业务内核只依赖端口（Repository、QueryDao、DomainEventPublisher、外部网关端口、时钟等），实现由 `bootstrap` 注入；`domain`/`application` 不导入具体基础设施实现或直接读取环境变量，`application` 不 import `.adapter.`，`domain` 不依赖框架/SQL，`common` 零框架依赖。
- `adapter/driving` 不依赖 `adapter/driven`，只在 `bootstrap` 汇合；`adapter/` 下文件必须在 `driving/` 或 `driven/` 子路径。
- 适配器、Controller、MQ 监听、调度任务与网关不写业务规则；缓存不作业务事实源；连接串、账号、密钥只经配置/环境变量注入，不硬编码；切换本地/MQ 等实现不得改动领域模型与应用用例。
- 事件传输适配器优先放 `adapter.driven.event`；MQ 监听直接驱动应用用例时放 `adapter.driving.mq.<module>`，同一项目统一并在决策记录说明。
- 已有顶层 `infrastructure` 包的项目，将其视为 `adapter.driven`/`adapter.driving` 的等价技术适配层并在决策记录中映射，不并行新建第二套层。

## 四、决策记录

| 时间 | 决策 | 理由 | 影响范围 |
|------|------|------|----------|
| 初始 | 声明架构形式、模块结构与 CQRS 四层面 | 新建项目默认推荐 layered-cqrs + single-module；按团队规模与查询复杂度调整 | 全模块 |
