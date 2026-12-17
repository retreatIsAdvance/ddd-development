# 06 架构形式、模块结构与分层分包手册：layered · layered-cqrs · single-module · multi-maven

> 适用主题：架构形式（`layered` / `layered-cqrs`）、模块结构（`single-module` / `multi-maven`）与分层分包约束。
> 确定性门禁：`scripts/ddd_check.py --phase code|all` 检查 `ARCH-005`～`ARCH-007`、`CQRS-001`～`CQRS-003` 与 `MOD-001`～`MOD-003`（对照表见第七节与 `05-checklists.md`）；架构形式与模块结构声明落在项目产物 `docs/ddd/architecture.md` 头部键值区（模板 `assets/templates/architecture.md`）。
> 核心原则：**必须分离领域层**、**只能外层依赖内层**（依赖倒置，仓库接口在 domain、实现在 adapter）；**命令走领域模型，查询不改数据、直接 SQL + DTO 返回**，查询不重建聚合；应用服务只做用例编排与事务，不写业务规则。

## 一、两种架构形式

`docs/ddd/architecture.md` 头部键值区用键值显式声明架构形式（支持中英文冒号）：

```
架构形式：layered-cqrs
```

| 架构形式 | 含义 | 强制门禁 | 适用场景 |
|---|---|---|---|
| `layered` | 分层模式：严格分层 + 分包约定，应用服务统一 `XxxService`，不强制命令/查询分离 | `ARCH-005` `ARCH-006` `ARCH-007`；`CQRS-001/002/003` **SKIP** | 简单系统、团队/项目过渡期、遗留系统先稳住分层再演进 |
| `layered-cqrs`（默认推荐） | 分层 + CQRS：在分层基础上强制命令/查询分离，查询走 `XxxQueryService → XxxQueryDao` 直接查询返回 DTO | `ARCH-005` `ARCH-006` `ARCH-007` + `CQRS-001` `CQRS-002` `CQRS-003` | 新项目、读写关注点差异明显、查询复杂或希望默认守住 CQRS 代码结构分离 |

- 初始化时显式选择：`python3 <skill-dir>/scripts/ddd_check.py --init <project_root> --arch layered|layered-cqrs --module-layout single-module|multi-maven`（默认 `--arch layered-cqrs --module-layout single-module`，同时生成其余 5 份产物模板并写入两行键值）。
- `architecture.md` 缺失或架构形式不是上述两个值之一，`ARCH-005` 直接 FAIL；`ARCH-006`/`ARCH-007` 仍照常检查（未声明不豁免基本分层检查）。
- 架构形式不是一次性标签：变化时同步修改 `architecture.md` 键值区、CQRS 四层面表与 `log.md`。

## 二、选择时机与决策表

在 Phase 2 架构设计开始前（Operating contract 第 2 步）确认**两个正交选择**——架构形式（分层/CQRS 约束）与模块结构（单模块/多 Maven 模块）——先看 `docs/ddd/architecture.md` 是否存在：

- 已存在且声明有效：沿用；若与当前切片明显不匹配，向用户说明影响后再调整。
- 缺失：向用户确认两个选择，默认推荐 `layered-cqrs` + `single-module`；随后 `--init --arch <选择> --module-layout <选择>`。

| 判断问题 | 倾向 `layered` | 倾向 `layered-cqrs` |
|---|---|---|
| 系统是否以读写分离的查询为主（列表/报表/连表展示多）？ | 查询简单、几乎是一对一 CRUD | 查询复杂、需要按界面组装多个数据来源 |
| 团队是否接受「查询不重建聚合、直接 SQL + DTO」？ | 暂不接受或需要时间过渡 | 接受并把其作为默认约定 |
| 是否处于遗留改造早期、现有代码全是 `XxxService`？ | 先用 `layered` 让分层与分包达标 | 直接按 `layered-cqrs` 新建/改造模块 |
| 是否新建项目或新模块？ | 极简原型、一次性工具 | 生产级新系统，默认推荐 |
| 是否需要门禁强制区分命令与查询？ | 不需要 | 需要（`CQRS-001/002/003`） |

注意：**选择 `layered-cqrs` 只强制「代码结构分离 + 应用服务分离」，不自动要求数据库结构分离/数据库实例分离**；后两者是数据库层面的重方案，按查询复杂度与规模按需启用（见第五节），避免过度设计。

## 三、模块结构：单模块 vs 多 Maven 模块

`architecture.md` 头部第二行声明模块结构（支持中英文冒号与别名「单模块 / 多 Maven 模块 / multi-module」）：

```
模块结构：single-module
```

| 模块结构 | 含义 | 强制门禁 | 适用场景 |
|---|---|---|---|
| `single-module`（默认） | 单个 Maven 工程/单模块，按包分层分包（`com.xxx.domain`、`com.xxx.application`、`com.xxx.adapter.*`、`common.*`） | `ARCH-001`～`ARCH-007` + CQRS（视架构形式）；`MOD-002/003` **SKIP** | 轻量原型、单团队、单包部署、包边界靠 ArchUnit/门禁守护即可 |
| `multi-maven` | 父 pom（`packaging=pom`）声明 ≥2 个子模块，按层拆 Maven 模块，编译期强制依赖方向 | 上述规则 + `MOD-001` `MOD-002` `MOD-003`（脚本自动扫描各子模块 `src/main/java`、`src/test/java`） | 需要编译期隔离层级（领域层零框架依赖可验证）、多团队并行、长期演进的中大型系统 |

### 1. 推荐模块拆分（5 模块）

| Maven 模块（按角色命名） | 角色 / 职责 | 允许依赖的内部模块 | 外部依赖约束 |
|---|---|---|---|
| `<app>-domain` | 纯 Java 领域层：聚合/子实体/值对象/领域服务/工厂、`XxxRepository` 接口、端口接口 | 无（或 `*-common`） | 不得声明编译/运行外部依赖（仅 test/provided scope 允许） |
| `<app>-application` | 应用层：`XxxCommandService`/`XxxQueryService`、独立 Request/Response DTO、Assembler/Updator、`XxxQueryDao` 接口 | `*-domain`、`*-common` | 事务/注解等应用框架依赖（如 `spring-context`、`spring-tx`） |
| `<app>-adapter-driven` | 被动适配器：持久化实现、`XxxQueryDaoJdbc`、重建类 `RebuiltXxx`、gateway ACL | `*-domain`、`*-application`、`*-common` | JPA/JDBC/Jackson 等驱动侧依赖 |
| `<app>-adapter-driving` | 主动适配器：REST Controller、页面控制器、Excel 导入解析器 | `*-domain`、`*-application`、`*-common` | Web/模板/导入库依赖；**不得依赖 `*-adapter-driven`** |
| `<app>-bootstrap` | 启动入口、配置类、资源文件（`application.yml`/模板/静态资源）、打包插件与集成测试 | 以上各模块 | Spring Boot 启动器、测试依赖；`spring-boot-maven-plugin` 配在此模块 |
| `<app>-common`（可选） | 纯 Java 公共基类/工具（如 `AggregateRoot`、`AuditableEntity`） | 无 | 与 domain 相同：不得声明编译/运行外部依赖 |
| `<app>-test-support`（可选） | 跨模块测试夹具（仅 test scope 依赖） | `*-domain`、`*-application`、`*-adapter-*`、`*-common` | 注意避免与 domain 形成 reactor 循环依赖；简单项目可把所有测试放 `bootstrap` |

依赖方向（禁止倒挂）：

```
bootstrap ──► adapter-driving ──┐
        │                        ├──► application ──► domain
        ├──► adapter-driven ─────┘
        └──► domain / common（按需）
```

### 2. 约定与注意事项

- **包名不变**：拆模块只移动源码目录与 pom，不改 Java 包名；`src/main/java` 下包路径保持 `com.xxx.domain.*`、`com.xxx.application.*`、`com.xxx.adapter.*`、`com.xxx.common.*`，门禁与 ArchUnit 规则无需改写。
- **模块命名必须可识别角色**：`MOD-003` 按目录/`artifactId` 中的 token 识别 `domain`、`application`、`adapter-driven`（`driven` / `adapter-out` / `outbound`）、`adapter-driving`（`driving` / `adapter-in` / `inbound`）、`bootstrap`（`bootstrap` / `startup` / `starter`）、`common`、`test-support`；无法识别的叶子模块判 FAIL。
- **必需模块**：`multi-maven` 至少包含一个 `domain` 角色模块与一个 `application` 角色模块；模块总数 ≥2 且根 pom `packaging=pom`（`MOD-002`）。
- **资源与测试归属**：`application.yml`、`templates/`、`static/`、启动类与 `@SpringBootApplication` 配置放 `bootstrap`；没有循环依赖诉求时，测试统一放 `bootstrap/src/test/java`（可同时依赖全部模块，ArchUnit 仍能扫描全工程类）。
- 父 pom 可用 `spring-boot-starter-parent` 继承，也可 `dependencyManagement` 导入 BOM；子模块只需声明自己真正需要的依赖，避免在 `domain` 继承 starter。
- 门禁自动发现：`--phase code|all` 在 `multi-maven` 下从根 pom `<modules>` 递归收集各模块 `src/main/java` 与 `src/test/java` 汇总检查；显式 `--src`/`--tests` 仍可覆盖。

父 pom 结构示例：

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <parent>…spring-boot-starter-parent…</parent>
  <groupId>com.example</groupId>
  <artifactId>myapp</artifactId>
  <version>0.1.0-SNAPSHOT</version>
  <packaging>pom</packaging>
  <modules>
    <module>myapp-domain</module>
    <module>myapp-application</module>
    <module>myapp-adapter-driven</module>
    <module>myapp-adapter-driving</module>
    <module>myapp-bootstrap</module>
  </modules>
</project>
```

## 四、分层与分包硬约束

### 1. 层与依赖

```
adapter.driving      主动适配器：Controller、RPC/页面入口、文件导入、调度/MQ 触发（薄：参数绑定 → 调用应用服务 → 返回 Response）
application          应用层：用例编排、@Transactional 事务边界、权限/日志、DTO 转换
domain               领域层：聚合根/子实体、值对象、领域服务、工厂/Builder、XxxRepository 接口
adapter.driven       被动适配器：持久化/查询、缓存、领域事件/发件箱、外部网关 ACL、对象存储
common.framework/util 公共支撑：零框架依赖基类/工具（不放 Spring/MyBatis/Redis/MQ SDK）
bootstrap（多模块）   组合根：启动入口、配置/属性绑定、Bean 装配、resources（application.yml、模板/静态/schema/migration）
```

`single-module` 无 `bootstrap` 模块时，启动、配置、装配与资源放启动类所在根包下的 `config` 与 `src/main/resources`，不放进 domain/application/common。

- 依赖方向：只能外层依赖内层；`domain` 不依赖 `application`/`adapter`/SQL/持久化框架（`ARCH-001`）。
- 仓库接口 `XxxRepository` 在 `domain`，实现 `XxxRepositoryJdbc` 在 `adapter.driven.persistence`（`ARCH-002`）；领域层签名不出现应用层 DTO（`ARCH-003`）、不出现 SQL（`ARCH-004`）。

### 2. 硬约束清单（`ARCH-006`）

| 约束 | 说明 | 修复方式 |
|---|---|---|
| `adapter/` 下文件必须在 `adapter/driving/` 或 `adapter/driven/` 子路径 | 防止 `adapter/Foo.java`、`adapter/web/...` 等无归属分包 | 按主动/被动适配器移入 `adapter/driving.<protocol>.<module>` 或 `adapter/driven.<tech>.<module>` |
| `application` 下的 import 不得出现 `.adapter.` | 应用层不能反向依赖适配器 | 依赖倒置：应用层依赖 domain 的仓库/查询接口，实现放 `adapter.driven` |
| `adapter/driving` 不得 import `.adapter.driven.` | 请求入口不得直连仓库实现/DAO 实现 | 改为调用应用服务（`XxxCommandService`/`XxxQueryService`） |
| `adapter/driving` 不得 import/引用 `*Repository` | Controller 不得绕过应用层直连领域仓库 | Controller 只注入应用服务；写走 `CommandService`，读走 `QueryService` |

### 3. 分包与命名约定

- `adapter.driving.<protocol>.<module>`：`XxxController`（+ 入参出参绑定）；不写业务规则。
- `adapter.driven.persistence.<module>`：`XxxRepositoryJdbc`（聚合持久化、乐观锁 `version`）、`XxxQueryDao`（原生 `select ... from` 或 MyBatis-Plus `BaseMapper`/Wrapper 直接查询）、`RebuiltXxx`；`adapter.driven.gateway.<module>`：跨上下文防腐层 ACL。
- `application.<module>`：`XxxCommandService`（写用例）、`XxxQueryService`（读用例）、每功能独立 `XxxRequest` / `XxxResponse` DTO、`XxxAssembler`（Request → 领域对象）、`XxxUpdator`（聚合修改 + 集合差量）；查询代码可按需放 `application.<module>.query`。
- `domain.<module>`：**包名 = 聚合根名**，含聚合根、子实体、值对象、领域服务（`XxxValidator` / `XxxHandler`）、`XxxBuilder` / `XxxBuilderFactory`、`XxxRepository` 接口；单个聚合类过多时可按聚合内内聚概念再分子包（如 `domain.pricing.rule`），聚合根与仓库接口留主包。
- `common.framework.domain` / `common.util`：技术基类与工具；零框架依赖，不放 Spring/MyBatis/Redis/MQ/存储 SDK。
- **单包主源码类文件 ≤9（硬约束 `PKG-001`，`package-info.java` 与测试源码不计，约 5–9 认知负载）**；超过时按聚合根/子域/用例族/命令查询/协议/技术职责再分子包：`domain` 按聚合根、`application.<module>` 的命令按用例族（`order`/`command.*`）与查询统一收进 `query`（可再分 `query.order` 等）、`adapter.driving.web` 可分 `form`/`support`、`adapter.driven.persistence` 按业务模块分 `order`/`customer`/`pricing` 等；包级私有协作者与调用方同包，不因拆包扩大 public 面；包名/类名查 `glossary.md`。

### 4. 基础设施职责落位

默认不新增顶层 `infrastructure` 层或 `-infrastructure` 模块，避免与 `adapter` 形成两套重叠层。基础设施职责按下表落位；同一技术职责只选一处：

| 基础设施职责 | 落位包 / 模块 | 要点 |
|---|---|---|
| 持久化、查询、重建 | `adapter.driven.persistence.<module>` | `XxxRepositoryJdbc`、`XxxQueryDao`、`RebuiltXxx`、乐观锁；建表/迁移脚本放 `bootstrap` 资源 |
| 缓存 | `adapter.driven.cache.<module>` | 实现端口；缓存不作事实源，不决定业务规则 |
| 领域事件、MQ 适配、发件箱/收件箱 | `adapter.driven.event.<module>`、`adapter.driven.persistence.outbox.<module>` | 本地/MQ 按配置切换；发件箱/收件箱按事件落地规范实现 |
| 外部系统、跨上下文 ACL、对象存储 | `adapter.driven.gateway.<module>`、`adapter.driven.storage.<module>` | 外部协议/模型/异常只在此转换，不泄漏到内核 |
| HTTP / RPC / 页面 / 文件导入 | `adapter.driving.<protocol>.<module>` | 薄入口：绑定参数 → 调用应用服务 → 返回 Response/视图 |
| 定时任务 / 调度、驱动用例的 MQ 入口 | `adapter.driving.scheduler.<module>`、`adapter.driving.mq.<module>` | 只做触发与用例调用；规则、幂等在领域/应用层 |
| 启动、配置、装配、资源、DB 迁移 | `multi-maven`：`bootstrap`；`single-module`：启动类根包 `config` + `src/main/resources` | 组合根：启动入口、配置绑定、Bean 装配、`application.yml`、模板/静态资源、schema/migration |
| 框架无关基类与工具 | `common.framework` / `common.util` | 纯 Java、零框架依赖；不放 Spring/MyBatis/Redis/MQ/存储 SDK |

约束：

- 业务内核只依赖端口（Repository、QueryDao、DomainEventPublisher、外部网关端口、时钟等）；实现由 `bootstrap` 注入，domain/application 不导入具体基础设施实现、不直接读取环境变量；`application` 不 import `.adapter.`，`domain` 不依赖框架/SQL，`common` 零框架依赖（`MOD-003` 校验多模块 POM，单模块按本约定人工把关）。
- `adapter/driving` 不依赖 `adapter/driven`，两者只在 `bootstrap` 汇合；`adapter/` 下文件必须在 `driving/` 或 `driven/` 子路径（`ARCH-006`）。
- 适配器、Controller、MQ 监听、调度任务与网关只做技术转换，不写业务规则；缓存不作业务事实源；配置切换基础设施实现不得改动领域模型与应用用例；连接串、账号、密钥只经配置/环境变量注入，不硬编码。
- 事件传输适配器优先放 `adapter.driven.event`（与发布、编解码、发件箱/收件箱同包；演示项目即如此）；仅当 MQ 监听直接驱动应用用例时才放 `adapter.driving.mq.<module>`，同一项目需统一并在 `architecture.md` 决策记录说明。
- 已有 `infrastructure` 顶层包的项目：将其视为 `adapter.driven`/`adapter.driving` 的等价技术适配层，不得同时再建一套 adapter 层；在 `architecture.md` 决策记录映射关系，后续触碰时逐步归位。

## 五、CQRS 四层面如何渐进启用

CQRS 可拆成四个可独立组合的层面（后三项组合数 2^3=8），在 `architecture.md` 的「CQRS 四个层面」表中逐项声明「是/否」：

| 层面 | 内容 | 建议 | `layered-cqrs` 门禁 | 何时启用 |
|---|---|---|---|---|
| 1. 代码结构分离 | 命令处理与查询处理分开实现：命令走聚合与领域模型；查询不走领域模型，直接 SQL + DTO | **必选**（所有架构形式都要求查询不改数据、不重建聚合） | `CQRS-002`（查询侧不引用 Repository）、`ARCH-007`（DTO） | 始终 |
| 2. 应用服务分离 | `XxxCommandService` 与 `XxxQueryService` 分离，`@Service` 类名以 `CommandService`/`QueryService` 结尾 | `layered-cqrs` 默认**是**；`layered` 为否 | `CQRS-001`、`CQRS-002`、`CQRS-003` | `layered-cqrs` 启用；`layered` 可后续升级 |
| 3. 数据库结构分离 | 查询反馈模型（读模型/物化视图/反规范化表），由命令数据同步或领域事件同步 | 先否；查询复杂/性能要求高时再评估 | 无脚本门禁，靠 `architecture.md` 声明与评审 | 多表连查、报表、高性能读场景 |
| 4. 数据库实例分离 | 读写库分离或独立查询数据库 | 先否；大规模、高并发时再评估 | 无脚本门禁，靠 `architecture.md` 声明与评审 | 单库读写争用成为瓶颈、具备运维能力 |

渐进路径建议：`代码结构分离` → 需要时升级为 `layered-cqrs`（应用服务分离）→ 查询性能出现瓶颈再启用 `数据库结构分离` → 最后才是 `数据库实例分离`。不要为了「看起来像 CQRS」在简单 CRUD 系统里直接上后两层。

查询实现约定（`CQRS-002`/`CQRS-003`）：

- 路径：`Controller → XxxQueryService → XxxQueryDao` 直接查询返回 DTO（`XxxResponse` / `XxxQueryDto` / `XxxView`），**不重建聚合、不经过 Repository**。
- 查询 DTO 每个用例独立命名，不与命令 DTO 复用；`XxxQueryDao` 文件位于 `application`（接口）或 `adapter/driven`（实现），实现类名含 `QueryDao` 且必须含直接查询（`select ... from`，或 MyBatis-Plus `BaseMapper`/`QueryWrapper`/`Wrappers` + `selectList/selectOne` 等）。
- 命令过程中为完成业务校验而查库（如存在性校验）属于命令处理器内部，不算 CQRS 的 Q；查询模型需要冗余数据时，用 `<<query model>>` 与 `<<trace>>` 在模型/文档中说明数据来源与同步机制。

## 六、目录示例

### 1. `layered-cqrs` + `single-module`（默认推荐）

```
com.xxx
├── adapter
│   ├── driving
│   │   └── restful.order             OrderController（注入 OrderCommandService / OrderQueryService）
│   └── driven
│       ├── persistence.order         OrderRepositoryJdbc, OrderQueryDaoJdbc, RebuiltOrder
│       ├── cache.order               （可选）缓存适配器
│       ├── event                     （可选）领域事件发布/消费桥接
│       └── gateway.order             跨上下文 ACL 实现
├── application
│   └── order
│       ├── OrderCommandService       @Service，@Transactional 写用例编排
│       ├── OrderQueryService         @Service，查询走 QueryDao
│       ├── CreateOrderRequest        Request DTO（每功能独立）
│       ├── OrderResponse             Response DTO（每功能独立）
│       ├── OrderAssembler            Request → 领域对象
│       ├── OrderUpdator              聚合修改 + 集合差量
│       └── query                     （可选）OrderQueryDao、OrderQueryDto、查询专用 DTO
├── domain
│   └── order                         Order(聚合根), OrderItem, OrderStatus, OrderRepository,
│                                     OrderValidator, OrderBuilder, OrderBuilderFactory
├── common
│   ├── framework.domain              AuditableEntity, AggregateRoot, ChangingStatus
│   └── util
└── config + resources                启动入口、配置绑定与 Bean 装配（单模块放启动类根包）
```

### 2. `layered-cqrs` + `multi-maven`

```
myapp/                                父 pom（packaging=pom，<modules>）
├── myapp-domain/                     纯 Java，零编译期外部依赖
│   └── src/main/java/com/xxx/domain/order/…
├── myapp-application/                依赖 myapp-domain
│   └── src/main/java/com/xxx/application/order/…
├── myapp-adapter-driven/             依赖 myapp-domain、myapp-application
│   └── src/main/java/com/xxx/adapter/driven/{persistence,event,gateway}/…
├── myapp-adapter-driving/            依赖 myapp-domain、myapp-application（不依赖 driven）
│   └── src/main/java/com/xxx/adapter/driving/restful/order/…
└── myapp-bootstrap/                  依赖以上各模块 + 启动/配置/资源/测试
    ├── src/main/java/com/xxx/MyAppApplication.java + config/…（不写业务规则）
    ├── src/main/resources/application.yml, templates/, static/, schema.sql
    └── src/test/java/…               全部单元/集成/ArchUnit 测试
```

### 3. `layered` + `single-module`

```
com.xxx
├── adapter
│   ├── driving.restful.order         OrderController
│   └── driven.persistence.order      OrderRepositoryJdbc, OrderDao
├── application.order                 OrderService, CreateOrderRequest, OrderResponse, OrderAssembler, OrderUpdator
├── domain.order                      Order, OrderRepository, OrderValidator, OrderBuilder
└── common
```

`layered` 下 `application` 仍须满足 `ARCH-007`（有 Request/Command 与 Response/QueryDto/View DTO）；`CQRS-001/002/003` 输出 SKIP 并在 detail 说明「仅 layered-cqrs 启用」。

### 4. 真实演示项目对照：logistics-payroll

[logistics-payroll](https://github.com/retreatIsAdvance/logistics-payroll) 采用 `layered-cqrs` + `multi-maven`，可对照 `docs/ddd/architecture.md` 与源码阅读：

- `payroll-domain`：纯 Java 领域层，按聚合根分包（`payee`/`team`/`scheme`/`scheme.item`/`price`/`allocation`/`work`/`attendance`/`payrollrun`/`payslip`/`paydetail`/`exception`/`tax`），含 `SchemeResolver`/`PricingEngine`/`AllocationEngine`/`ReconciliationService` 等领域服务与 `domain.*.event` 事件类型。
- `payroll-application`：`payroll.run`/`payroll.query`、`scheme.command.*`/`scheme.query.*` 等命令/查询服务、独立 Request/Response 与 `PayrollQueryDao`/`SchemeAdminQueryDao`/`ExceptionQueryDao` 接口。
- `payroll-adapter-driven`：`persistence.*` 下的仓储适配器与 `*QueryDaoMybatisPlus`、`gateway.tax`、`event`（本地/RabbitMQ 发布与消费桥接）与 `outbox` 发件箱/收件箱适配器。
- `payroll-adapter-driving`：`restful`、`web`（`web.form`/`web.support`）与 `importer`；不依赖 `payroll-adapter-driven`。
- `payroll-bootstrap`：启动入口、配置、模板/静态资源与全量单元/集成/ArchUnit 测试。

## 七、与 ddd_check 规则对应

| 规则 | 阶段 | 检查内容 | 失败修复 |
|---|---|---|---|
| `ARCH-005` | code / all | `docs/ddd/architecture.md` 存在；首个「架构形式」键值行为 `layered` 或 `layered-cqrs`（支持中英文冒号） | 执行 `--init --arch <选择>` 或补全声明 |
| `ARCH-006` | code / all | ① `adapter/` 文件位于 `adapter/driving/` 或 `adapter/driven/`；② `application` 不 import `.adapter.`；③ `adapter/driving` 不 import `.adapter.driven.`、不 import/引用 `*Repository` | 按第四节硬约束移动文件或改为调用应用服务 |
| `ARCH-007` | code / all | `application/` 下至少 1 个名字以 `Request`/`Command` 结尾的类/record，且至少 1 个以 `Response`/`QueryDto`/`View` 结尾 | 拆分/补全独立 DTO，不复用单类服务多用例 |
| `CQRS-001` | code / all（仅 `layered-cqrs`） | application 层至少各 1 个 `*CommandService`、`*QueryService`；所有 `@Service` 类名以 `CommandService`/`QueryService` 结尾 | 拆分 `XxxCommandService` / `XxxQueryService`；`layered` 形式 SKIP |
| `CQRS-002` | code / all（仅 `layered-cqrs`） | `*QueryService` 文件与 `application/query/`（含 `application.*.query`）不出现 `Repository` 标识；存在 `QueryDao` 文件（位于 application 或 adapter/driven） | 查询改走 `QueryDao` 直接 SQL；补 QueryDao；`layered` 形式 SKIP |
| `CQRS-003` | code / all（仅 `layered-cqrs`） | `adapter/driven` 下至少 1 个名字含 `QueryDao` 的实现文件，且包含直接查询（`select ... from`，或 MyBatis-Plus `BaseMapper`/`QueryWrapper`/`Wrappers` 配合 `selectList/selectOne` 等） | 实现 `XxxQueryDaoJdbc` 原生 SQL 或 `XxxQueryDaoMybatisPlus`（`BaseMapper` + Wrapper）；`layered` 形式 SKIP |
| `MOD-001` | code / all | `docs/ddd/architecture.md` 声明首个「模块结构」键值为 `single-module` 或 `multi-maven`（支持中英文冒号与别名「单模块 / 多 Maven 模块」） | 执行 `--init --module-layout <选择>` 或补全声明 |
| `MOD-002` | code / all（仅 `multi-maven`） | 根 `pom.xml` 存在且可解析、`packaging=pom`、`<modules>` 声明 ≥2 个子模块、每个模块目录与 `pom.xml` 齐全且可解析 | 修正根 pom 或补齐子模块目录/`pom.xml`；`single-module` 形式 SKIP |
| `MOD-003` | code / all（仅 `multi-maven`） | 模块按角色命名可识别；必须含 domain 与 application 角色；内部依赖方向符合允许表（外层依赖内层、driving 不依赖 driven）；`domain`/`common` 模块不声明 test/provided 以外的外部依赖 | 调整模块 `artifactId`/目录名、修正子模块 pom 依赖或移走 `domain`/`common` 中的框架依赖；`single-module` 形式 SKIP |

- 沿用 `ARCH-001`～`ARCH-004`：domain 不依赖外层/SQL/持久化框架、Repository 分层正确、domain 签名无应用 DTO、domain 无 SQL。
- 基础设施落位规范由 `ARCH-001`/`ARCH-006`、`MOD-003` 与 `05-checklists.md` 的架构/代码评审项共同约束；脚本不检查包名里的 `cache`/`storage`/`scheduler` 等技术词，按业务职责与依赖方向审查。
- **豁免**：在违规行或违规文件/`architecture.md` 中写 `ddd:ignore <RULE-ID> <原因>`（原因必填 ≥3 字符），并在 `log.md` 记录豁免原因与移除计划；脚本对 `ARCH-006`/`ARCH-007`/`CQRS-001/002/003` 会先查违规行、再查整个违规文件（文件级缺失/命名类失败查 `architecture.md` 与相关层文件），找不到 waiver 则 FAIL；`MOD-002`/`MOD-003` 的违规记录来自 `pom.xml` 可在对应 pom 或 `architecture.md` 写 waiver，`MOD-001` 声明缺失/无效可在 `architecture.md` 写 waiver。
- 退出码语义不变：无 FAIL 为 0（WAIVED/SKIP 不算 FAIL），有 FAIL 为 1；`--json` 输出结构不变（新增规则作为 `items` 中的条目）。

## 八、迁移建议

1. **先声明、再达标**：老项目接入时先 `--init`（保留已有 5 份产物）并按现状选择 `layered`/`layered-cqrs` 与 `single-module`/`multi-maven`；若选 `layered-cqrs` 但存量全是 `XxxService`，要么先选 `layered` 过渡，要么为新增/改造模块逐个拆分并临时豁免存量（记录 `log.md`）。
2. **`layered` → `layered-cqrs` 小步走**：
   - 固定现有行为（测试保绿），先按用例拆 `XxxCommandService`（保留原 `@Service` 类名逐步改名，避免一次性大改）；
   - 把读用例搬到 `XxxQueryService` → `XxxQueryDaoJdbc`（或 `XxxQueryDaoMybatisPlus`）直接查询返回 DTO，不再重建聚合；
   - 把领域 `Repository` 接口的实现全部留在 `adapter.driven`，查询侧只依赖 QueryDao；
   - 每个切片跑 `--phase code`，通过后再改 `architecture.md` 为 `layered-cqrs` 并跑 `--phase all`。
3. **`single-module` → `multi-maven` 小步走**（行为不变，只动构建与目录）：
   - 固定基线：先跑全量测试与 `--phase all` 记录通过数；
   - 建父 pom（`packaging=pom` + `<modules>`）与 5 个子模块 pom，按层用 `git mv` 搬源码/资源/测试，**不改包名**；
   - 从 `domain` 模块开始逐模块去掉多余依赖：`domain`（及 `common`）pom 不留任何编译/运行外部依赖；`application` 只留应用框架依赖；`driven`/`driving` 互不依赖；启动类/配置/资源/测试统一归 `bootstrap`；
   - 用 `-pl <bootstrap> -am` 或等价方式跑全量测试与打包，确认测试数与行为不变；更新 `architecture.md` 的模块结构、模块划分表与决策记录；`log.md` 记录原因与验证；
   - 每个切片跑 `--phase code`，最后 `--phase all` 通过并提交。
4. **遗留系统改造（对应 `04` 的改造四步）**：反推模型 → 定目标模型 → 演进路线 → 精益切片；每个切片以「一个聚合 / 一个用例 / 一条规则」为单位，先过分层与分包（`ARCH-005/006/007`），再逐步启用应用服务分离；数据库结构/实例分离只在确有性能与规模诉求时按层面启用。
5. **不要倒退成分布式单体**：上下文边界（模型与语言边界）与微服务部署边界不得交错；跨上下文只经 `adapter.driven.gateway.<module>` ACL 转换，查询也不得绕过 ACL 直连其他上下文仓库/表。
6. **持续治理**：`architecture.md` 与 `model.md`、`rules.md`、`db.md`、代码同步；每次架构形式/模块结构/CQRS 层面变化写入 `architecture.md` 决策记录与 `log.md`；门禁纳入 CI，豁免必须有理由与移除计划。
7. **已有 `infrastructure` 包的项目**：把现有 `infrastructure` 视为 `adapter.driven`/`adapter.driving` 的等价技术适配层，保持外层依赖内层，不再并行新建第二套 adapter/基础设施层；在 `architecture.md` 决策记录中写明映射关系，后续触碰该目录时逐步迁入 `adapter/driven.<tech>` / `adapter/driving.<protocol>` 并保持包名与依赖方向清晰。
