# 03 战术模式手册：聚合 · 值对象 · 限定 · 泛化

> 适用主题：聚合、值对象、限定、泛化及其建模与实现。
> 确定性门禁：封装规则由 `scripts/ddd_check.py --phase code` 检查（`ENCAP-001`～`ENCAP-003`、`ARCH-002`、`TEST-001`；乐观锁/事务/聚合入口等语义规则需人工评审），对照表见 `05-checklists.md`。

## 一、聚合（Aggregate）

### 1. 识别聚合的两个特征
1. **整体—部分关系**：对象之间是「整体与其组成部分」（不是泛化、不是普通关联）。
2. **不变规则（Invariant）**：存在跨多个部分、在并发修改下可能被破坏的业务规则（如「一个组织的子组织层级限制」「技能不得重复」）。

两者同时满足才需要划为聚合；若只为了把关联画成整体—部分而没有并发保护需求，不必强行划聚合。

### 2. 聚合边界准则
- 一个聚合有且仅有一个**聚合根**（Aggregate Root）；外部只能通过聚合根访问聚合内部对象。
- 部分对象（子实体/值对象）**只属于一个聚合**，不能转移到另一个聚合。
- 删除聚合根时其组成部分一并删除。
- 聚合内部对象之间用**对象引用（关联）**；**跨聚合只能用 ID 关联**（不持有另一聚合的对象引用）。
- 非根对象只有**局部标识**（在聚合内有意义，如排序号）；聚合根有**全局标识**（全局唯一 id）。值对象无标识。
- 一致性边界：一次事务只修改一个聚合（聚合 = 事务最小边界）；需要修改多个聚合时用领域服务协调，或最终一致性（领域事件）。

### 3. UML 表达
- 聚合根类标 `<<aggregate root>>` 衍型；聚合根与部分之间用**空心菱形**（聚合关系）。
- 可用包（package）把整个聚合包起来，包名即聚合根名。
- 派生关联/属性用 `/` 前缀（可由其他属性计算得到）。
- 局部/全局标识的关注点：局部标识只在聚合内唯一。

### 4. 实现要点（Java）
```java
// 聚合根继承 AggregateRoot；子实体继承 AuditableEntity
// 子实体构造器、setter 包级私有（仅同包聚合根/仓库可访问）
// 聚合根方法提供所有合法入口：
public void addSkill(String category, String name, int level) {
    onlyXxxCanYyy();               // 权限/状态约束
    categoryShouldNotDuplicated(category);
    Skill skill = new Skill(category, name, level); // 子实体包级私有构造
    skills.add(skill);
    setChanged(UPDATED);           // 追踪变更状态
}
public List<Skill> getSkills() { return Collections.unmodifiableList(skills); }
```
- 子对象集合查询返回 `unmodifiableList` / `unmodifiableCollection(values)`；外部不能直接加删改。
- 聚合根提供表意方法：`becomeRegular()`、`terminate()`、`addSkill()`、`updateSkill()`、`deleteSkill()`、`isEffective()`。
- 校验私有方法命名：`xxxShouldNotYyy()`、`onlyXxxCanYyy()`、`xxxShouldNotDuplicated()`；失败抛 `BusinessException("中文提示")`。
- 值对象 `Period` / 状态枚举 `EmpStatus` 同样不暴露 setter，状态迁移走 `becomeRegular()` / `terminate()`。

### 5. 规则校验放哪（规则跟着数据走）
| 规则性质 | 放置位置 |
|---|---|
| 只需内存数据即可判断 | 领域对象 / 聚合根内部方法（私有 `xxxShouldNotYyy`） |
| 需要查数据库 | 领域服务（`XxxValidator` / `XxxHandler` / `XxxBuilder.validate`） |
| 多个子对象之间 | 聚合根入口方法统一校验一次（子实体自身不重复校验） |
| 涉及跨聚合 | 领域服务编排；聚合内只校验自身一致性 |

### 6. 创建、修改、重建（Java 落地模式）

**创建**（两条路径，团队统一）：
- 领域层 Builder/工厂：`XxxBuilder`（非单例）+ `XxxBuilderFactory` + `Validator`，`build()` 产出 `NEW` 状态聚合。
- 应用层 Assembler：`XxxAssembler.fromCreateRequest(request)` 把 Request DTO 转为聚合对象并触发领域校验；`toResponse(agg)` 转 Response DTO。

**修改**：
- 应用服务查聚合 → 调领域对象表意方法 → `Updator` 按**集合差量算法**处理子对象变化：
  - `deleteXxxAbsent(request)`：聚合有、请求无 → 删除
  - `operateXxxPresent(request)`：两边都有 → 更新；请求有、聚合无 → 新增
- 聚合根内每个子实体/聚合根自身维护变更状态 `ChangingStatus { NEW, UNCHANGED, UPDATED, DELETED }`。

**重建（从数据库加载）**：
- 仓库使用 `RebuiltXxx extends Xxx`，绕过业务校验构造：protected 字段 + `resetXxx()` / `reAddXxx()` 回填 id 等；`changingStatus = UNCHANGED`；类/方法包级私有，仅同包 Repository 可用。
- 聚合对象 `save()` 按自身及子对象状态分发到各表 insert/update/delete（`XxxRepositoryJdbc` 调 `XxxDao`）。
- insert 后主键回填：通过 `forceSet(entity, "id", createdId)`（`JdbcTemplate`/`SimpleJdbcInsert` 返回主键；或反射赋值）。

### 7. 乐观锁与事务
- 聚合根基类 `AggregateRoot` 加 `version` 字段；对应表加 `version` 列。
- `update ... set ..., version = version + 1 where tenant_id = ? and id = ? and version = ?`，`affectedRows == 1` 才算成功；否则 `save()` 返回 false。
- 返回 false 时：不保存子对象，应用服务（`@Transactional`）抛 `BusinessException` 触发回滚。
- 事务边界在应用服务方法；一次事务只动一个聚合 → 并发冲突范围最小。

### 8. 聚合反模式
- [ ] 子实体/子值对象构造器、setter 为 public，外部可 `new` 或直接 `setXxx`。
- [ ] `getSkills()` 返回可变集合或内部引用。
- [ ] 跨子对象规则写在子实体里或散在应用服务；或校验只在入口方法的某个分支做。
- [ ] 跨聚合持有对象引用而非 ID。
- [ ] 没有 `version` 字段 / 更新不带 version 条件 / 受影响行数不检查。
- [ ] 事务边界不在应用服务，或在领域层开事务。
- [ ] 重建对象走业务校验或把 `NEW` 当 `UNCHANGED`。
- [ ] 一次事务提交多个聚合，或将聚合设计得过大（一个聚合横跨巨量数据）。

## 二、值对象（Value Object）

### 1. 定义与判定
- **无独立标识**；同一性由**全部属性整体**决定；概念上**不可变**（修改产生新对象）。
- 判定按**业务语义**：业务上是否需要「把它当作同一个东西追踪」——需要身份是实体，不需要是值对象（如 地址、时间段 Period、电话、金额）。
- 值对象不是 DTO：可以内含领域逻辑（如 `Period.merge(other)`、`Period.overlap(other)`）。

### 2. 实现模板
```java
public class Period {
    private final LocalDate start;
    private final LocalDate end;
    private Period(LocalDate start, LocalDate end) { // 私有构造
        if (start != null && end != null && start.isAfter(end))
            throw new IllegalArgumentException("开始日期不能晚于结束日期");
        this.start = start; this.end = end;
    }
    public static Period of(LocalDate start, LocalDate end) { return new Period(start, end); }
    public Period merge(Period other) { ... return new Period(...); } // 返回新对象
    // 无 setter；按全部属性实现 equals / hashCode
}
```
- 用 `LocalDate` / `LocalDateTime`（不用 `java.util.Date`）；关键不变量在私有构造器/工厂方法内校验（用 `IllegalArgumentException`）。
- 状态也用值对象枚举表达：`enum EmpStatus { REGULAR, TERMINATED; ... }`，状态迁移方法在枚举上或聚合根上，并由聚合根协调一个状态 + 状态值对象。

### 3. 值对象分类（建模维度）
- 原子 vs 复合（如 地址由省市街道组成）
- 独立 vs 依附（是否必须依附实体存在）
- 离散 vs 连续（如 金额 vs 时间段）
- 预定义 vs 非预定义（枚举值 vs 自由值）

### 4. 持久化三方案
| 方案 | 做法 | 优缺点/适用 |
|---|---|---|
| 嵌入式（最常见） | 值对象属性展开为实体表的列 | 简单、查询方便；适合依附型/复合值对象 |
| 独立表—不共享 | 每个实体各有一份值对象行（含独立主键），修改=删旧插新 | 实践中最常用；隔离性好；避免共享引用带来的清理/删除复杂度 |
| 独立表—共享 | 实体表存 `addr_id` 指向值对象表；多个实体共用同一行 | 空间省，但需引用计数/清理与删除复杂度，实践少用 |

- 选择从内存布局与数据库布局两个角度考虑：内存中值对象可共享（不可变，同值共址）也可不共享；数据库同样。

### 5. UML 表达
- 类标 `<<value>>` 衍型；枚举标 `<<enumeration>>`。
- 实体与实体之间用**关联**；实体与其值对象之间用**属性**（值对象作为实体的属性字段）。

## 三、限定（Qualification）

### 1. 概念
- 在一对多关联中，若「1 端对象 + 多端对象的某个属性（组合）」可以**唯一确定**一条多端记录，则用**限定符**把多端多重性从 `0..*` 降为 `0..1`。
- 例：员工—工作经验（按时间段唯一）、员工—技能（按技能类别/名称唯一）、客户—联系人（按联系人类型）。

### 2. 建模表达与作用
- 在「1」端画限定方框写限定属性名，多端标 `0..1`。
- 作用：显式化唯一性约束、简化查找、明确聚合内集合以限定属性为 key。
- 例：员工-工作经验按时间段限定，但时间重叠仍要保留原约束（两个时间段不能重叠）；员工-技能按技能类别限定后可去掉原唯一约束；项目-成员若不存在唯一维度则不要硬加限定。
- 限定与聚合结合时：限定后的子对象天然适合放进 `Map<限定属性, 子对象>`。

### 3. 落库与落码
- 数据库：为限定属性组合建立**唯一索引**（如 `(tenant_id, emp_id, category)`）；带时间段的需考虑时间段约束。
- 代码：`Map<Long, Skill>` / `Map<Period, WorkExperience>`；通过聚合根 `addXxx` / `updateXxx` / `deleteXxx` 操作，查询返回 `Collections.unmodifiableCollection(values)`。

## 四、泛化（Generalization）

### 1. 是否建模泛化
- **触发信号**：概念之间是**互斥或**关系（要么是这个要么是那个）；多个概念共享大量属性或能力；新概念需要复用已有能力。
- UML：子类指向父类的**空心三角箭头**（实线，继承）；泛化是一个 is-a / is-kind-of 的分类。
- 自然语言中四种等价表达：「……是一种……」「……是……的一种」「……属于……」「……分为……」。
- 显式化**隐式概念**：如「工时项」本身在需求里没出现但是抽象出来的父类 → 必须加入统一语言与术语表。
- 父类命名用业务统称（如 `EffortItem`、`Party`），**不要**用 `BaseXxx`/`AbstractXxx`。

### 2. 泛化决策三准则（什么时候不要泛化）
1. 概念之间**只有特性值不同** → 用特性值区分，不泛化。
2. **特性的种类不同** → 很可能需要泛化。
3. 业务规则/操作接口/实现中有**共性与个性** → 先看能否用**策略模式**（接口+组合）解决，能则不泛化。

- 区分**归纳法**（从子类提炼共性到父类）与**演绎法**（从父类推导子类）建模思路。
- 特性（property）在 UML 里是属性 + 关联的统称；从 5 个方面比较共性/个性：属性、关联、业务规则、操作、实现。
- 不泛化 ≠ 不分类：仍可用分类属性（枚举/分类值对象）区分，如客户项目/内部项目改用「合同 0..1 + 是否客户项目 + 是否分配成员」两个独立属性与约束来表达，而不是建子类。
- 三个关系层次要分清：实例-实例（关联）、类-类（泛化）、类-实例（分类/类型对象）。

### 3. 泛化的实现三方式
| 方式 | 做法 | 适用 |
|---|---|---|
| 类继承 | 子类继承父类 | 语义分类明确，演进稳定（如 `Project extends AggregateRoot implements EffortItem`） |
| 接口实现 | 定义接口表达共性能力 | 子类已继承其他基类（Java 单继承）或仅共享接口契约（如 `EffortItem` 接口，`Project` 与 `SubProject` 各自继承不同基类） |
| 特性值 | 不建子类，用分类字段/值对象 + 约束 | 仅特性值不同、规则差异小（避免过度设计） |

### 4. 泛化落库：三种建表策略
| 策略 | 做法 | 权衡 |
|---|---|---|
| 每类一个表（Class Table Inheritance） | 父类一张表 + 每个子类一张表存个性字段，主键可共享（父表主键）或不共享 | 空间较省、字段无冗余、需 join；复杂度和性能平衡；**犹豫时先用它** |
| 每个子类一个表（Concrete Table Inheritance） | 每个子类各自一张完整表，无父表 | 查询简单、单表全字段；共性字段重复、跨子类查询需 union |
| 整个体系一张表（Single Table Inheritance） | 所有子类字段放一张表，用类型字段区分 | 简单快；大量 NULL 字段、字段借用、易腐化、约束难表达 |

- 主键共享 vs 不共享：**本质上是同一类事物** → 共享主键（如 客户项目/内部项目同一张项目表）；**仅有个别共性** → 不共享主键。
- 权衡维度：空间效率、时间效率、可维护性、NOT NULL 约束可行性。
- 例：工时项采用「每子类一表 + 不共享主键」，但 `effort_item_id` 由同一生成机制产生；`effort_record` 引用改为 `effort_item_id + source` 区分来源表。
- 客户泛化采用「每类一表 + 共享主键」，`version` 放在父表。
- 组织类采用分类值对象/自关联，不强行泛化。

### 5. 代码与仓库
- 接口/抽象父类只定义共性契约；子类各自实现个性。
- 抽象方法用业务命名（如 `Client` 抽象类 `getClientType()`，子类返回常量）。
- Repository 内部拆 `XxxDao`：DAO 命名 `insert` / `update` / `selectByXxx`；仓库对外保持 `save` / `findByXxx`。**连表查询放对应子类 DAO**，Repository 屏蔽建表策略差异（调用方无需知道背后是三张表还是一张表）。
- 泛型复用集合查询结果：`appendResult(ItemType type, Collection<? extends EffortItem> items, List<...> result)`。
- 领域层用接口（如 `EffortItem`）统一对外暴露能力，实现类可继承不同聚合根基类（`Project extends AggregateRoot implements EffortItem`、`SubProject extends AggregateRoot implements EffortItem`）。

### 6. 泛化反模式
- [ ] 只因为「字段有点不一样」就建子类（应先看特性值）。
- [ ] 父子类之间是为了复用代码而非语义分类；继承导致父类塞入不相关字段。
- [ ] 「整个体系一张表」滥用，出现大量空字段、字段语义复用、难以加 NOT NULL。
- [ ] 泛化后隐式概念（新父类）未加入统一语言。
- [ ] 继承层级过深、每层只加一个字段。
- [ ] 主键共享判断错误：仅个别共性却共享主键，或本质同类却不共享导致重复。
