import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ddd_check.py"

DOCS_MODEL = """# 领域模型：订单

## 模块与依赖
订单模块依赖库存模块（订单 → 库存）。

## 类图
- 订单与订单行是一对多整体部分关系。
- 订单状态包括待确认、已确认和已取消。

## 关键不变式
- R-001：订单金额必须大于零。

## 领域事件
| 领域事件 | 触发命令/执行者 | 触发时机 | 携带业务信息 | 关注方 |
|---|---|---|---|---|
| 订单已确认 | 确认订单/客服 | 订单由待确认变为已确认时 | 订单编号、金额 | 库存 |
"""

DOCS_GLOSSARY = """# 统一语言词汇表

| 中文 | 英文 | 缩写 | 说明 |
|---|---|---|---|
| 订单 | Order | - | 客户购买商品的记录 |
| 订单行 | OrderLine | - | 订单中的一项商品 |
"""

DOCS_RULES = """# 业务规则表

| ID | 模块 | 规则描述 | 不变式 / 约束 | 实现位置 | 验证用例 |
|---|---|---|---|---|---|
| R-001 | 订单 | 订单金额必须大于零 | 金额 > 0 | Order#confirm | OrderTest#confirmOrder |
"""

DOCS_DB = """# 数据模型

## 表清单
| 表名 | 业务含义 | 所属聚合 |
|---|---|---|
| t_order | 订单 | 订单 |

## 建表说明
订单主记录使用独立标识，并包含租户、审计和版本列。
"""

DOCS_LOG = """# DDD 执行日志

| 时间 | 阶段 | 动作 / 决策 | 理由 | 验证证据 |
|---|---|---|---|---|
| 2026-12-17 | model | 完成初始建模 | 新建示例工程 | ddd_check --phase model PASS |
"""

JAVA_FILES = {
    "src/main/java/example/domain/order/Order.java": """package example.domain.order;

/**
 * 订单聚合根：负责维护订单状态与确认、取消规则。
 */
public class Order extends AggregateRoot {

    private String status;

    private Order(String status) {
        this.status = status;
    }

    public static Order create() {
        return new Order("待确认");
    }

    public void confirm() {
        if (!"待确认".equals(status)) {
            throw new IllegalStateException("仅待确认订单可以确认");
        }
        this.status = "已确认";
    }

    public void cancel() {
        this.status = "已取消";
    }
}
""",
    "src/main/java/example/application/order/CreateOrderRequest.java": """package example.application.order;

/** 创建订单请求。 */
public record CreateOrderRequest(String customerId) {
}
""",
    "src/main/java/example/application/order/OrderResponse.java": """package example.application.order;

/** 订单展示结果。 */
public record OrderResponse(Long id, String status) {
}
""",
    "src/main/java/example/application/order/OrderCommandService.java": """package example.application.order;

/**
 * 订单命令服务：编排订单创建与确认。
 */
@Service
public class OrderCommandService {

    public OrderResponse confirm(Long orderId) {
        return new OrderResponse(orderId, "已确认");
    }
}
""",
    "src/main/java/example/application/order/OrderQueryService.java": """package example.application.order;

/**
 * 订单查询服务：读取订单展示结果。
 */
@Service
public class OrderQueryService {

    private final OrderQueryDao queryDao;

    public OrderQueryService(OrderQueryDao queryDao) {
        this.queryDao = queryDao;
    }

    public OrderResponse findById(Long orderId) {
        return queryDao.selectOrder(orderId);
    }
}
""",
    "src/main/java/example/application/order/OrderQueryDao.java": """package example.application.order;

/** 订单查询端口：直接读取展示数据。 */
public interface OrderQueryDao {

    OrderResponse selectOrder(Long orderId);
}
""",
    "src/main/java/example/adapter/driven/persistence/order/OrderQueryDaoJdbc.java": """package example.adapter.driven.persistence.order;

/**
 * 订单查询实现：直接执行查询并返回展示结果。
 */
public class OrderQueryDaoJdbc implements OrderQueryDao {

    public OrderResponse selectOrder(Long orderId) {
        return query("select id, status from t_order where id = ?", orderId);
    }

    private OrderResponse query(String sql, Long orderId) {
        return new OrderResponse(orderId, sql);
    }
}
""",
    "src/main/java/example/adapter/driving/restful/order/OrderController.java": """package example.adapter.driving.restful.order;

/**
 * 订单控制器：绑定请求并委托应用服务。
 */
public class OrderController {

    private final OrderCommandService commandService;

    public OrderController(OrderCommandService commandService) {
        this.commandService = commandService;
    }

    public OrderResponse confirm(Long orderId) {
        return commandService.confirm(orderId);
    }
}
""",
    "src/test/java/example/domain/order/OrderTest.java": """package example.domain.order;

/**
 * 订单聚合根规则测试。
 */
public class OrderTest {

    public void confirmOrder() {
    }
}
""",
}

ALL_RULES = {
    "DOC-001", "DOC-002", "DOC-003", "DOC-004", "DOC-005", "DOC-006", "DOC-007", "DOC-008",
    "ARCH-001", "ARCH-002", "ARCH-003", "ARCH-004", "ARCH-005", "ARCH-006", "ARCH-007",
    "CQRS-001", "CQRS-002", "CQRS-003",
    "MOD-001", "MOD-002", "MOD-003",
    "ENCAP-001", "ENCAP-002", "ENCAP-003", "TEST-001",
    "SHAPE-001", "SHAPE-002", "PKG-001", "COMMENT-001",
}


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def run_check(*args):
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + [str(a) for a in args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


def item_map(report):
    return {item["rule"]: item for item in report["items"]}


def write_docs(root, arch="layered-cqrs", layout="single-module"):
    docs = root / "docs" / "ddd"
    write(docs / "architecture.md", "架构形式：%s\n模块结构：%s\n" % (arch, layout))
    write(docs / "model.md", DOCS_MODEL)
    write(docs / "glossary.md", DOCS_GLOSSARY)
    write(docs / "rules.md", DOCS_RULES)
    write(docs / "db.md", DOCS_DB)
    write(docs / "log.md", DOCS_LOG)


def write_valid_project(root, arch="layered-cqrs", layout="single-module"):
    write_docs(root, arch=arch, layout=layout)
    for rel, content in JAVA_FILES.items():
        write(root / rel, content)


def maven_pom(artifact_id, deps=(), packaging=None, extra_dependencies=""):
    packaging_xml = "<packaging>%s</packaging>" % packaging if packaging else ""
    deps_xml = "".join(
        "<dependency><groupId>example</groupId><artifactId>%s</artifactId></dependency>" % dep
        for dep in deps
    ) + extra_dependencies
    return """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>%s</artifactId>
  <version>1.0.0</version>
  %s
  <dependencies>%s</dependencies>
</project>
""" % (artifact_id, packaging_xml, deps_xml)


def write_multi_maven(root, invert_application_dep=False, domain_extra_dep=""):
    write_docs(root, layout="multi-maven")
    modules = ["demo-domain", "demo-application", "demo-adapter-driven", "demo-adapter-driving"]
    modules_xml = "".join("<module>%s</module>" % m for m in modules)
    write(root / "pom.xml", """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>demo-parent</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
  <modules>%s</modules>
</project>
""" % modules_xml)
    write(root / "demo-domain" / "pom.xml",
          maven_pom("demo-domain", extra_dependencies=domain_extra_dep))
    app_deps = ("demo-domain", "demo-adapter-driven") if invert_application_dep else ("demo-domain",)
    write(root / "demo-application" / "pom.xml", maven_pom("demo-application", deps=app_deps))
    write(root / "demo-adapter-driven" / "pom.xml",
          maven_pom("demo-adapter-driven", deps=("demo-domain", "demo-application")))
    write(root / "demo-adapter-driving" / "pom.xml",
          maven_pom("demo-adapter-driving", deps=("demo-domain", "demo-application")))


class DddCheckTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def run_json(self, *args):
        proc = run_check("--root", self.root, "--json", *args)
        self.assertNotEqual(proc.stdout.strip(), "", proc.stderr)
        return proc, json.loads(proc.stdout)

    def test_version(self):
        proc = run_check("--version")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ddd-development checker", proc.stdout)
        self.assertIn("0.1.0", proc.stdout)

    def test_init_creates_docs_and_preserves_existing_files(self):
        proc = run_check("--init", self.root)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        docs = self.root / "docs" / "ddd"
        for name in ("architecture.md", "model.md", "glossary.md", "rules.md", "db.md", "log.md"):
            self.assertTrue((docs / name).is_file(), name)
        arch = (docs / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("架构形式：layered-cqrs", arch)
        self.assertIn("模块结构：single-module", arch)
        self.assertIn("基础设施职责落位", arch)

        custom_model = "# 自定义模型\n"
        write(docs / "model.md", custom_model)
        proc2 = run_check("--init", self.root, "--arch", "layered", "--module-layout", "multi-maven")
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertEqual((docs / "model.md").read_text(encoding="utf-8"), custom_model)
        self.assertIn("架构形式：layered-cqrs", (docs / "architecture.md").read_text(encoding="utf-8"))

        other = self.root / "fresh"
        proc3 = run_check("--init", other, "--arch", "layered", "--module-layout", "multi-maven")
        self.assertEqual(proc3.returncode, 0, proc3.stderr)
        fresh_arch = (other / "docs" / "ddd" / "architecture.md").read_text(encoding="utf-8")
        self.assertIn("架构形式：layered", fresh_arch)
        self.assertIn("模块结构：multi-maven", fresh_arch)

    def test_init_rejects_unknown_module_layout(self):
        proc = run_check("--init", self.root, "--module-layout", "unknown")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--module-layout", proc.stderr)

    def test_empty_project_fails_model_phase(self):
        proc, report = self.run_json("--phase", "model")
        self.assertEqual(proc.returncode, 1)
        items = item_map(report)
        self.assertEqual(report["result"], "FAIL")
        self.assertEqual(items["DOC-001"]["status"], "FAIL")
        self.assertEqual(items["DOC-002"]["status"], "FAIL")
        self.assertEqual(items["DOC-003"]["status"], "FAIL")
        self.assertEqual(items["DOC-008"]["status"], "SKIP")

    def test_valid_single_module_project_passes_all_rules(self):
        write_valid_project(self.root)
        proc, report = self.run_json("--phase", "all")
        self.assertEqual(proc.returncode, 0, json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual(report["result"], "PASS")
        self.assertEqual({i["rule"] for i in report["items"]}, ALL_RULES)
        self.assertEqual(report["summary"], {"pass": 27, "fail": 0, "waived": 0, "skip": 2})
        items = item_map(report)
        self.assertEqual(items["MOD-002"]["status"], "SKIP")
        self.assertEqual(items["MOD-003"]["status"], "SKIP")
        self.assertEqual(items["CQRS-001"]["status"], "PASS")
        self.assertEqual(items["DOC-008"]["status"], "PASS")

    def test_model_phase_passes_on_valid_docs(self):
        write_valid_project(self.root)
        proc, report = self.run_json("--phase", "model")
        self.assertEqual(proc.returncode, 0, json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual({i["rule"] for i in report["items"]},
                         {"DOC-001", "DOC-002", "DOC-003", "DOC-004", "DOC-008"})
        self.assertEqual(report["summary"]["fail"], 0)

    def test_layered_profile_skips_cqrs_rules(self):
        write_valid_project(self.root, arch="layered")
        proc, report = self.run_json("--phase", "all")
        self.assertEqual(proc.returncode, 0, json.dumps(report, ensure_ascii=False, indent=2))
        items = item_map(report)
        for rule in ("CQRS-001", "CQRS-002", "CQRS-003"):
            self.assertEqual(items[rule]["status"], "SKIP")
        self.assertEqual(report["result"], "PASS")

    def test_model_technical_terms_fail_doc004(self):
        write_valid_project(self.root)
        model = self.root / "docs" / "ddd" / "model.md"
        model.write_text(model.read_text(encoding="utf-8") + "\n数据库表用于记录订单。\n", encoding="utf-8")
        proc, report = self.run_json("--phase", "model")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["DOC-004"]["status"], "FAIL")

    def test_model_missing_domain_events_fails_doc008(self):
        write_valid_project(self.root)
        write(self.root / "docs" / "ddd" / "model.md", """# 领域模型：订单

## 模块与依赖
订单模块依赖库存模块。

## 关键不变式
- R-001：订单金额必须大于零。
""")
        proc, report = self.run_json("--phase", "model")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["DOC-008"]["status"], "FAIL")

    def test_public_setter_fails_encap001(self):
        write_valid_project(self.root)
        order = self.root / "src/main/java/example/domain/order/Order.java"
        text = order.read_text(encoding="utf-8")
        setter = """
    public void setStatus(String status) {
        this.status = status;
    }
}
"""
        order.write_text(text.replace("\n}\n", setter), encoding="utf-8")
        proc, report = self.run_json("--phase", "code")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["ENCAP-001"]["status"], "FAIL")

    def test_waiver_with_reason_passes_and_empty_reason_fails(self):
        write_valid_project(self.root)
        order = self.root / "src/main/java/example/domain/order/Order.java"
        base = order.read_text(encoding="utf-8")
        waived = base.replace(
            "\n}\n",
            "\n    public void setStatus(String status) { // ddd:ignore ENCAP-001 兼容遗留入口\n"
            "        this.status = status;\n    }\n}\n",
        )
        order.write_text(waived, encoding="utf-8")
        proc, report = self.run_json("--phase", "all")
        self.assertEqual(proc.returncode, 0, json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual(item_map(report)["ENCAP-001"]["status"], "WAIVED")
        self.assertEqual(report["summary"]["waived"], 1)

        bad_waiver = base.replace(
            "\n}\n",
            "\n    public void setStatus(String status) { // ddd:ignore ENCAP-001\n"
            "        this.status = status;\n    }\n}\n",
        )
        order.write_text(bad_waiver, encoding="utf-8")
        proc2, report2 = self.run_json("--phase", "all")
        self.assertEqual(proc2.returncode, 1)
        self.assertEqual(item_map(report2)["ENCAP-001"]["status"], "FAIL")

    def test_missing_request_dto_fails_arch007(self):
        write_valid_project(self.root)
        (self.root / "src/main/java/example/application/order/CreateOrderRequest.java").unlink()
        proc, report = self.run_json("--phase", "code")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["ARCH-007"]["status"], "FAIL")

    def test_long_method_fails_shape001(self):
        write_valid_project(self.root)
        order = self.root / "src/main/java/example/domain/order/Order.java"
        body = "\n".join("        int a%d = %d;" % (i, i) for i in range(21))
        long_method = "\n    public void longOperation() {\n%s\n    }\n}\n" % body
        text = order.read_text(encoding="utf-8")
        order.write_text(text.replace("\n}\n", long_method), encoding="utf-8")
        proc, report = self.run_json("--phase", "code")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["SHAPE-001"]["status"], "FAIL")

    def test_too_many_classes_in_package_fail_pkg001(self):
        write_valid_project(self.root)
        pkg = self.root / "src/main/java/example/domain/order"
        for i in range(9):
            write(pkg / ("Extra%d.java" % i), "/** 辅助领域类型。 */\npublic class Extra%d {\n}\n" % i)
        proc, report = self.run_json("--phase", "code")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["PKG-001"]["status"], "FAIL")

    def test_missing_type_comment_fails_comment001(self):
        write_valid_project(self.root)
        order = self.root / "src/main/java/example/domain/order/Order.java"
        text = order.read_text(encoding="utf-8").replace(
            "/**\n * 订单聚合根：负责维护订单状态与确认、取消规则。\n */\n", ""
        )
        order.write_text(text, encoding="utf-8")
        proc, report = self.run_json("--phase", "code")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["COMMENT-001"]["status"], "FAIL")

    def test_multi_maven_project_passes(self):
        write_multi_maven(self.root)
        proc, report = self.run_json("--phase", "all")
        self.assertEqual(proc.returncode, 0, json.dumps(report, ensure_ascii=False, indent=2))
        items = item_map(report)
        self.assertEqual(items["MOD-002"]["status"], "PASS")
        self.assertEqual(items["MOD-003"]["status"], "PASS")
        self.assertEqual(report["result"], "PASS")

    def test_multi_maven_dependency_inversion_fails_mod003(self):
        write_multi_maven(self.root, invert_application_dep=True)
        proc, report = self.run_json("--phase", "all")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["MOD-003"]["status"], "FAIL")

    def test_multi_maven_domain_framework_dependency_fails_mod003(self):
        extra = ("<dependency><groupId>org.springframework</groupId>"
                 "<artifactId>spring-context</artifactId></dependency>")
        write_multi_maven(self.root, domain_extra_dep=extra)
        proc, report = self.run_json("--phase", "all")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["MOD-003"]["status"], "FAIL")

    def test_multi_maven_missing_module_pom_fails_mod002(self):
        write_multi_maven(self.root)
        (self.root / "demo-domain" / "pom.xml").unlink()
        proc, report = self.run_json("--phase", "all")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(item_map(report)["MOD-002"]["status"], "FAIL")

    def test_skill_metadata_stays_loadable(self):
        skill = ROOT / "SKILL.md"
        text = skill.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        front = text.split("---", 2)[1]
        self.assertIn("name: ddd-development", front)
        desc_lines = [line for line in front.splitlines() if line.startswith("description:")]
        self.assertEqual(len(desc_lines), 1)
        self.assertLessEqual(len(desc_lines[0]), 1024)
        self.assertLess(len(text.splitlines()), 500)
        for rel in ("references/01-modeling.md", "references/02-architecture-and-code.md",
                    "references/03-tactical-patterns.md", "references/04-strategic-and-adoption.md",
                    "references/05-checklists.md", "references/06-architecture-profiles.md",
                    "assets/templates/architecture.md", "assets/templates/model.md",
                    "assets/templates/glossary.md", "assets/templates/rules.md",
                    "assets/templates/db.md", "assets/templates/log.md",
                    "scripts/ddd_check.py"):
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_infrastructure_placement_guidance_is_documented(self):
        required = {
            "SKILL.md": ("基础设施落位", "adapter.driven.event", "bootstrap"),
            "references/02-architecture-and-code.md": ("基础设施职责落位", "adapter.driven.cache", "adapter.driving.scheduler"),
            "references/05-checklists.md": ("基础设施职责已按落位表分配", "缓存不作事实源"),
            "references/06-architecture-profiles.md": ("基础设施职责落位", "adapter.driven.storage", "single-module"),
            "assets/templates/architecture.md": ("基础设施职责落位", "adapter.driven.cache", "common"),
        }
        for rel, needles in required.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            for needle in needles:
                self.assertIn(needle, text, "%s missing %s" % (rel, needle))

    def test_demo_project_is_linked_and_used_as_example(self):
        url = "https://github.com/retreatIsAdvance/logistics-payroll"
        for rel in ("README.md", "SKILL.md"):
            self.assertIn(url, (ROOT / rel).read_text(encoding="utf-8"), rel)
        self.assertIn("PayScheme", (ROOT / "references" / "02-architecture-and-code.md").read_text(encoding="utf-8"))
        self.assertIn("PayrollQueryDao", (ROOT / "references" / "04-strategic-and-adoption.md").read_text(encoding="utf-8"))
        self.assertIn("payroll-domain", (ROOT / "references" / "06-architecture-profiles.md").read_text(encoding="utf-8"))

    def test_no_source_fingerprints_in_skill_content(self):
        banned = ("专栏", "铜弹", "加餐", "极客时间", "GeekTime")
        targets = [ROOT / name for name in ("SKILL.md", "README.md", "CONTRIBUTING.md", "CHANGELOG.md")]
        for directory in ("references", "assets", "scripts"):
            targets.extend(
                p for p in (ROOT / directory).rglob("*")
                if p.is_file() and p.suffix in (".md", ".py") and "__pycache__" not in p.parts
            )
        for path in targets:
            text = path.read_text(encoding="utf-8")
            vendor = "qo" + "der"
            self.assertNotIn(vendor, text.lower(), "%s contains a vendor-specific name" % path)
            for word in banned:
                self.assertNotIn(word, text, "%s contains %s" % (path, word))


if __name__ == "__main__":
    unittest.main()
