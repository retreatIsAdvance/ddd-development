#!/usr/bin/env python3
"""Deterministic gate checker for the ddd-development skill.

Usage:
  python3 ddd_check.py --root <project_root> [--phase model|code|all] [--docs docs/ddd]
  python3 ddd_check.py --root <project_root> --json
  python3 ddd_check.py --init <project_root> [--arch layered|layered-cqrs]
                               [--module-layout single-module|multi-maven]
  python3 ddd_check.py --version

Exit code 0 when no FAIL; 1 otherwise. Stdlib only.
Waiver syntax (same line as the violation, or in model/db/architecture docs):
  ddd:ignore RULE-ID <non-empty reason>
"""
import argparse
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

VERSION = "0.1.0"

RULE_TEXT = {
    "DOC-001": "docs/ddd/model.md 存在且已填写（无占位标记）",
    "DOC-002": "docs/ddd/glossary.md 存在且至少有 1 条统一语言词汇",
    "DOC-003": "docs/ddd/rules.md 存在，含 ID/规则描述/实现位置/验证用例列且至少 1 条规则",
    "DOC-004": "model.md 仅使用业务语言，不出现技术实现术语",
    "DOC-005": "db.md 存在且已填写（包含表清单/建表说明）",
    "DOC-006": "rules.md 每条规则的实现位置与验证用例可在源码/测试中找到（可追溯闭环）",
    "DOC-007": "log.md 存在且已填写（执行日志闭环）",
    "ARCH-001": "domain 层不依赖 application/adapter/SQL/持久化框架",
    "ARCH-002": "Repository 接口位于 domain，实现不在 domain",
    "ARCH-003": "domain 层对外签名不出现应用层 DTO（*Request/*Response）",
    "ARCH-004": "domain 层不出现 SQL 语句",
    "ARCH-005": "docs/ddd/architecture.md 存在且首行声明「架构形式：layered | layered-cqrs」",
    "ARCH-006": "分层与分包：adapter 文件位于 driving/driven；application 不依赖 adapter；driving 不依赖 driven 与 Repository",
    "ARCH-007": "application 层存在 Request/Command 与 Response/QueryDto/View 的 DTO 类/record",
    "CQRS-001": "layered-cqrs：application 层存在 CommandService/QueryService，且 @Service 类名以其结尾",
    "CQRS-002": "layered-cqrs：QueryService/查询包不引用 Repository，且存在 QueryDao 文件",
    "CQRS-003": "layered-cqrs：adapter/driven 下至少一个 QueryDao 实现包含直接查询（select ... from 或 MyBatis-Plus BaseMapper/Wrapper 查询）",
    "MOD-001": "docs/ddd/architecture.md 声明「模块结构：single-module | multi-maven」",
    "MOD-002": "multi-maven：根 pom packaging=pom、声明 ≥2 个子模块且模块目录/pom.xml 齐全（single-module 时 SKIP）",
    "MOD-003": "multi-maven：模块角色命名可识别，Maven 依赖方向符合外层依赖内层，domain/common 零框架依赖（single-module 时 SKIP）",
    "ENCAP-001": "domain 实体/值对象不暴露 public setter",
    "ENCAP-002": "非聚合根的 AuditableEntity 子类构造器不为 public",
    "ENCAP-003": "domain getter 返回集合时必须包装为不可变视图",
    "TEST-001": "每个聚合根（extends AggregateRoot）有对应测试类 XxxTest",
    "SHAPE-001": "方法/构造器有效代码行数不超过 20（建议 ≤10；record 声明不误判）",
    "SHAPE-002": "方法/构造器参数不超过 4 个（record 静态工厂与 JPA 映射构造器豁免）",
    "PKG-001": "主源码单包类文件数不超过 9（按聚合根/子域/协议/技术再分子包；package-info.java 不计）",
    "DOC-008": "model.md 含「领域事件」章节与至少 1 条完成时领域事件（命名含「已」）",
    "COMMENT-001": "领域层类型与 CommandService/QueryService 具备类级业务注释（Javadoc/前导注释）",
}

FORBIDDEN_MODEL_TERMS = [
    r"外键", r"主键", r"字段", r"表结构", r"数据库表", r"数据表", r"\bDTO\b",
    r"缓存", r"JdbcTemplate", r"@Entity", r"@Table", r"@Column", r"索引", r"持久化",
]

COL_ALIASES = {
    "id": ("id", "编号"),
    "desc": ("规则描述", "规则", "描述"),
    "impl": ("实现位置", "实现"),
    "verify": ("验证用例", "验证"),
}


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def waiver_for(line, rule_id):
    m = re.search(r"ddd:ignore\s+" + re.escape(rule_id) + r"\b(.*)", line)
    if not m:
        return None
    reason = m.group(1).strip()
    if len(reason) >= 3:
        return reason
    return None


ARCH_FORM_LINE_RE = re.compile(
    r"^(?:[#>\-*]+\s*)?(?:[*_`]+\s*)?架构形式(?:[*_`]+\s*)?\s*[:：]\s*(.+)$")


def detect_arch_form(text):
    """Return 'layered' / 'layered-cqrs' from the first 架构形式 key-value line, else None."""
    for raw in text.splitlines():
        s = raw.strip().lstrip("\ufeff")
        m = ARCH_FORM_LINE_RE.match(s)
        if not m:
            continue
        val = m.group(1).strip()
        val = re.split(r"\s*(?:<!--|//|#)\s*", val)[0].strip("`*_ ")
        vm = re.match(r"(?i)(layered-cqrs|layered)\b", val)
        return vm.group(1).lower() if vm else None
    return None


MODULE_LAYOUT_LINE_RE = re.compile(
    r"^(?:[#>\-*]+\s*)?(?:[*_`]+\s*)?模块结构(?:[*_`]+\s*)?\s*[:：]\s*(.+)$")


def normalize_module_layout(value):
    """Return 'single-module' / 'multi-maven' from a declaration value, else None."""
    v = (value or "").strip().strip("`*_ ").lower()
    compact = re.sub(r"[\s_-]+", "", v)
    if compact in ("singlemodule", "single", "单模块"):
        return "single-module"
    if compact in ("multimaven", "multimodule", "multi", "多maven模块", "多maven", "多模块"):
        return "multi-maven"
    return None


def detect_module_layout(text):
    """Return 'single-module' / 'multi-maven' from the first 模块结构 key-value line, else None."""
    for raw in text.splitlines():
        s = raw.strip().lstrip("\ufeff")
        m = MODULE_LAYOUT_LINE_RE.match(s)
        if not m:
            continue
        val = m.group(1).strip()
        val = re.split(r"\s*(?:<!--|//|#)\s*", val)[0].strip("`*_ ")
        return normalize_module_layout(val)
    return None


def waiver_in_text(text, rule_id):
    for line in text.splitlines():
        reason = waiver_for(line, rule_id)
        if reason:
            return reason
    return None


def under_adapter_driving(path):
    return "/adapter/driving/" in path.replace(os.sep, "/")


def under_adapter_driven(path):
    return "/adapter/driven/" in path.replace(os.sep, "/")


def in_query_package(path):
    return bool(re.search(r"/application/(?:[^/]+/)*query/", path.replace(os.sep, "/")))


def declared_type_names(text):
    return set(re.findall(r"\b(?:class|record|interface|enum)\s+(\w+)", text))


def cqrs_skip_detail(arch_form):
    if arch_form == "layered":
        return "仅 layered-cqrs 启用（当前架构形式：layered，跳过）"
    if arch_form is None:
        return "仅 layered-cqrs 启用（未声明有效架构形式，参考 ARCH-005，跳过）"
    return None


def record_violations(res, rule, violations, extra_waiver_texts=None):
    """Apply waivers to violations and record WAIVED/FAIL items.

    violation = {"detail": str, "text": file source or "", "line_text": source line or ""}.
    A line waiver is checked first, then the whole file; existence-level violations
    without a file scan extra_waiver_texts (e.g. architecture.md).
    """
    bad, waived = [], []
    for v in violations:
        reason = None
        if v.get("line_text"):
            reason = waiver_for(v["line_text"], rule)
        if not reason and v.get("text"):
            reason = waiver_in_text(v["text"], rule)
        if not reason and not v.get("text"):
            for t in (extra_waiver_texts or []):
                reason = waiver_in_text(t, rule)
                if reason:
                    break
        if reason:
            waived.append("%s | waiver: %s" % (v["detail"], reason))
        else:
            bad.append(v["detail"])
    for w in waived:
        res.add(rule, "WAIVED", w)
    if bad:
        res.add(rule, "FAIL", "; ".join(bad[:8]))


class Result:
    def __init__(self):
        self.items = []

    def add(self, rule, status, detail=""):
        self.items.append({"rule": rule, "status": status, "detail": detail})

    def fail(self, rule, detail, line="", waivable=True):
        if waivable and line:
            reason = waiver_for(line, rule)
            if reason:
                self.add(rule, "WAIVED", detail + " | waiver: " + reason)
                return
        self.add(rule, "FAIL", detail)

    def ok(self, rule, detail=""):
        self.add(rule, "PASS", detail)

    def skip(self, rule, detail=""):
        self.add(rule, "SKIP", detail)

    @property
    def failed(self):
        return sum(1 for i in self.items if i["status"] == "FAIL")


def parse_table(text):
    """Return (headers, rows, line_numbers) for the first markdown table."""
    lines = text.splitlines()
    header, rows, lines_no = None, [], []
    for idx, line in enumerate(lines, 1):
        s = line.strip()
        if not s.startswith("|"):
            if header is not None and rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            header = cells
            continue
        if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) or c == "" for c in cells):
            continue
        if len(cells) < len(header):
            cells += [""] * (len(header) - len(cells))
        rows.append(cells)
        lines_no.append(idx)
    return header or [], rows, lines_no


def col_index(header, key):
    for i, h in enumerate(header):
        hl = h.lower().replace(" ", "")
        if any(a.lower() in hl for a in COL_ALIASES[key]):
            return i
    return None


def check_docs(root, docs_dir, phase, res):
    docs = docs_dir if os.path.isabs(docs_dir) else os.path.join(root, docs_dir)

    # DOC-001
    model_path = os.path.join(docs, "model.md")
    model = read(model_path)
    if not model.strip():
        res.add("DOC-001", "FAIL", "%s 缺失或为空" % model_path)
    elif "待填写" in model:
        res.add("DOC-001", "FAIL", "%s 仍含占位内容「待填写」" % model_path)
    else:
        res.ok("DOC-001", "%s" % model_path)

    # DOC-002
    gloss_path = os.path.join(docs, "glossary.md")
    gloss = read(gloss_path)
    h, rows, _ = parse_table(gloss)
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not gloss.strip():
        res.add("DOC-002", "FAIL", "%s 缺失或为空" % gloss_path)
    elif not rows:
        res.add("DOC-002", "FAIL", "%s 尚无词汇条目" % gloss_path)
    else:
        res.ok("DOC-002", "%d 条词汇" % len(rows))

    # DOC-003
    rules_path = os.path.join(docs, "rules.md")
    rules_text = read(rules_path)
    rh, rrows, rlines = parse_table(rules_text)
    if not rules_text.strip():
        res.add("DOC-003", "FAIL", "%s 缺失或为空" % rules_path)
    else:
        idx = {k: col_index(rh, k) for k in ("id", "desc", "impl", "verify")}
        missing_cols = [k for k, v in idx.items() if v is None]
        data_rows = [(r, ln) for r, ln in zip(rrows, rlines) if any(c.strip() for c in r)]
        if missing_cols:
            res.add("DOC-003", "FAIL", "%s 缺少列(需 ID/规则描述/实现位置/验证用例): %s" % (rules_path, missing_cols))
        elif not data_rows:
            res.add("DOC-003", "FAIL", "%s 尚无业务规则条目" % rules_path)
        else:
            bad = []
            for r, ln in data_rows:
                for k in ("id", "desc", "impl", "verify"):
                    if not r[idx[k]].strip():
                        bad.append("第%d行 %s 为空" % (ln, k))
            if bad:
                res.add("DOC-003", "FAIL", "; ".join(bad))
            else:
                res.ok("DOC-003", "%d 条规则" % len(data_rows))

    # DOC-004
    if model.strip():
        bad_lines = []
        for ln, line in enumerate(model.splitlines(), 1):
            hits = [t for t in FORBIDDEN_MODEL_TERMS if re.search(t, line)]
            if hits:
                reason = waiver_for(line, "DOC-004")
                if reason:
                    res.add("DOC-004", "WAIVED", "line %d: %s | waiver: %s" % (ln, ",".join(hits), reason))
                else:
                    bad_lines.append("line %d: %s" % (ln, ",".join(hits)))
        if bad_lines:
            res.add("DOC-004", "FAIL", "model.md 出现技术术语: " + "; ".join(bad_lines))
        elif not any(i["rule"] == "DOC-004" and i["status"] == "WAIVED" for i in res.items):
            res.ok("DOC-004", "未发现技术术语")

    # DOC-008 领域事件建模
    if not model.strip():
        res.skip("DOC-008", "model.md 缺失或为空，跳过领域事件检查")
    else:
        section, in_events = [], False
        for line in model.splitlines():
            if re.match(r"^#{1,6}\s+.*领域事件", line.strip()):
                in_events = True
                continue
            if in_events and re.match(r"^#{1,3}\s+", line.strip()):
                break
            if in_events:
                section.append(line)
        event_lines = []
        for line in section:
            s = line.strip()
            if not s or s.startswith("<!--") or s.startswith("|") and re.fullmatch(r"\|[\s:\-|]+\|?", s):
                continue
            if s.startswith("|"):
                cells = [c.strip() for c in s.strip("|").split("|")]
                if cells and "已" in cells[0] and not re.fullmatch(r":?-{2,}:?", cells[0].replace(" ", "")):
                    event_lines.append(cells[0])
            elif re.match(r"^[-*]\s+", s) and "已" in s:
                event_lines.append(s)
        if event_lines:
            res.ok("DOC-008", "领域事件 %d 条" % len(event_lines))
        else:
            reason = waiver_in_text(model, "DOC-008")
            if reason:
                res.add("DOC-008", "WAIVED", "model.md 缺少领域事件章节/事件 | waiver: %s" % reason)
            else:
                res.add("DOC-008", "FAIL",
                        "model.md 缺少「## 领域事件」章节或至少 1 条含「已」的完成时领域事件")

    # DOC-005 / DOC-007 only after architecture phase
    db_path = os.path.join(docs, "db.md")
    db_text = read(db_path)
    log_path = os.path.join(docs, "log.md")
    log_text = read(log_path)
    if phase in ("code", "all"):
        if not db_text.strip():
            res.add("DOC-005", "FAIL", "%s 缺失或为空" % db_path)
        elif "待填写" in db_text:
            res.add("DOC-005", "FAIL", "%s 仍含占位内容「待填写」" % db_path)
        else:
            res.ok("DOC-005", db_path)
        if phase == "all":
            lh, lrows, _ = parse_table(log_text)
            lrows = [r for r in lrows if any(c.strip() for c in r)]
            if not log_text.strip():
                res.add("DOC-007", "FAIL", "%s 缺失或为空" % log_path)
            elif not lrows:
                res.add("DOC-007", "FAIL", "%s 尚无日志条目" % log_path)
            else:
                res.ok("DOC-007", "%d 条日志" % len(lrows))

    # ARCH-005 (code/all): architecture.md exists and declares 架构形式
    arch_path = os.path.join(docs, "architecture.md")
    arch_text = read(arch_path)
    arch_form = None
    if phase in ("code", "all"):
        if not arch_text.strip():
            res.add("ARCH-005", "FAIL", "%s 缺失或为空" % arch_path)
        else:
            arch_form = detect_arch_form(arch_text)
            if arch_form:
                res.ok("ARCH-005", "%s (架构形式=%s)" % (arch_path, arch_form))
            else:
                reason = waiver_in_text(arch_text, "ARCH-005")
                if reason:
                    res.add("ARCH-005", "WAIVED", "architecture.md 未声明有效架构形式 | waiver: " + reason)
                else:
                    res.add("ARCH-005", "FAIL",
                            "%s 缺少有效声明「架构形式：layered | layered-cqrs」（首行键值，支持中英文冒号）" % arch_path)
    module_layout = None
    if phase in ("code", "all"):
        if not arch_text.strip():
            res.add("MOD-001", "FAIL", "%s 缺失或为空" % arch_path)
        else:
            module_layout = detect_module_layout(arch_text)
            if module_layout:
                res.ok("MOD-001", "%s (模块结构=%s)" % (arch_path, module_layout))
            else:
                reason = waiver_in_text(arch_text, "MOD-001")
                if reason:
                    res.add("MOD-001", "WAIVED", "architecture.md 未声明有效模块结构 | waiver: " + reason)
                else:
                    res.add("MOD-001", "FAIL",
                            "%s 缺少有效声明「模块结构：single-module | multi-maven」（首行键值区，支持中英文冒号与别名：单模块/多 Maven 模块）" % arch_path)
    return rh, rrows, rlines, idx if rules_text.strip() else {}, arch_form, module_layout, arch_text


def to_roots(value):
    if not value:
        return []
    if isinstance(value, (list, tuple, set)):
        return [v for v in value if v]
    return [value]


def gather_sources(src_roots, test_roots):
    main_files, test_files = [], []
    for bases, bucket in ((to_roots(src_roots), main_files), (to_roots(test_roots), test_files)):
        seen = set()
        for base in bases:
            if not base or not os.path.isdir(base):
                continue
            real = os.path.abspath(base)
            if real in seen:
                continue
            seen.add(real)
            for dp, _, fs in os.walk(base):
                for f in fs:
                    if f.endswith(".java"):
                        p = os.path.join(dp, f)
                        bucket.append((p, read(p)))
    return main_files, test_files


def check_traceability(rrows, idx, main_files, test_files, res):
    if not main_files and not test_files:
        res.skip("DOC-006", "未发现 Java 源码/测试目录，跳过追溯检查")
        return
    if not idx or idx.get("impl") is None or idx.get("verify") is None:
        res.add("DOC-006", "FAIL", "rules.md 缺少可识别的「实现位置 / 验证用例」列")
        return
    main_corpus = "\n".join(t for _, t in main_files)
    test_corpus = "\n".join(t for _, t in test_files)
    main_names = {os.path.splitext(os.path.basename(p))[0] for p, _ in main_files}
    test_names = {os.path.splitext(os.path.basename(p))[0] for p, _ in test_files}
    problems = []
    for r in rrows:
        if not any(c.strip() for c in r):
            continue
        if len(r) <= max(idx["impl"], idx["verify"]):
            continue
        impl_cell, verify_cell = r[idx["impl"]], r[idx["verify"]]
        if not impl_cell.strip() or not verify_cell.strip():
            continue
        for token in re.split(r"[,;，；]", impl_cell):
            token = token.strip()
            if not token:
                continue
            sym = token.split("#")[0].split(".")[0].replace(".java", "")
            if not re.fullmatch(r"[A-Za-z_]\w*", sym):
                continue
            if sym not in main_names and not re.search(r"\b(class|interface|enum|record)\s+" + re.escape(sym) + r"\b", main_corpus):
                problems.append("实现位置未找到: %s" % token)
            else:
                method = token.split("#", 1)[1].strip() if "#" in token else ""
                if method and not re.search(r"\b" + re.escape(method) + r"\s*\(", main_corpus):
                    problems.append("实现方法未找到: %s" % token)
        for token in re.split(r"[,;，；]", verify_cell):
            token = token.strip()
            if not token:
                continue
            if "#" in token:
                cls, method = token.split("#", 1)
            elif "." in token:
                parts = token.rsplit(".", 1)
                cls, method = parts[0], parts[1]
            else:
                cls, method = token, ""
            cls = cls.strip().replace(".java", "")
            method = method.strip()
            if not re.fullmatch(r"[A-Za-z_]\w*", cls):
                continue
            if cls not in test_names and not re.search(r"\bclass\s+" + re.escape(cls) + r"\b", test_corpus):
                problems.append("测试类未找到: %s" % token)
            elif method and not re.search(r"\b" + re.escape(method) + r"\s*\(", test_corpus):
                problems.append("测试方法未找到: %s" % token)
    if problems:
        res.add("DOC-006", "FAIL", "; ".join(problems[:8]))
    else:
        res.ok("DOC-006", "规则-实现-测试可追溯")


def layer_of(path):
    p = path.replace(os.sep, "/")
    if "/domain/" in p:
        return "domain"
    if "/application/" in p:
        return "application"
    if "/adapter/" in p:
        return "adapter"
    return "other"


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def pom_child_text(el, path):
    found = el.find(path)
    return (found.text or "").strip() if found is not None else ""


def parse_pom(path):
    try:
        tree = ET.parse(path)
    except (ET.ParseError, OSError):
        return None
    root = tree.getroot()
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    deps = []
    for dep in root.findall("./dependencies/dependency"):
        deps.append({
            "groupId": pom_child_text(dep, "groupId"),
            "artifactId": pom_child_text(dep, "artifactId"),
            "scope": pom_child_text(dep, "scope") or "compile",
        })
    return {
        "path": path,
        "artifactId": pom_child_text(root, "artifactId"),
        "packaging": pom_child_text(root, "packaging") or "jar",
        "modules": [(m.text or "").strip() for m in root.findall("./modules/module") if (m.text or "").strip()],
        "deps": deps,
    }


def module_role(name, packaging="jar", has_modules=False):
    n = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    compact = n.replace("-", "")
    tokens = set(n.split("-")) if n else set()
    if "adapterdriving" in compact or "driving" in tokens or "adapter-in" in n or "inbound" in tokens:
        return "adapter-driving"
    if "adapterdriven" in compact or "driven" in tokens or "adapter-out" in n or "outbound" in tokens:
        return "adapter-driven"
    if "domain" in tokens:
        return "domain"
    if "application" in tokens:
        return "application"
    if "bootstrap" in tokens or "startup" in tokens or "starter" in tokens or "start" in tokens:
        return "bootstrap"
    if "common" in tokens or "shared" in tokens:
        return "common"
    if "test" in tokens or "fixture" in tokens or "fixtures" in tokens:
        return "test-support"
    if packaging == "pom" and has_modules:
        return "aggregator"
    return None


def collect_reactor(root):
    root_pom = parse_pom(os.path.join(root, "pom.xml"))
    entries = []
    if root_pom is None:
        return None, entries

    def walk(pom_path, info, seen):
        base = os.path.dirname(pom_path)
        for mod in info["modules"]:
            mdir = os.path.normpath(os.path.join(base, mod))
            rel = os.path.relpath(mdir, root).replace(os.sep, "/")
            if rel in seen:
                continue
            seen.add(rel)
            mpom = os.path.join(mdir, "pom.xml")
            minfo = parse_pom(mpom) if os.path.isfile(mpom) else None
            packaging = minfo["packaging"] if minfo else ""
            has_mods = bool(minfo and minfo["modules"])
            role = None
            if minfo:
                role = module_role(os.path.basename(mdir), packaging, has_mods)
                if role is None:
                    role = module_role(minfo["artifactId"], packaging, has_mods)
                if role is None and packaging == "pom":
                    role = "aggregator"
            entries.append({
                "rel": rel,
                "dir": mdir,
                "pom": mpom,
                "pom_exists": os.path.isfile(mpom),
                "dir_exists": os.path.isdir(mdir),
                "info": minfo,
                "role": role,
                "artifactId": minfo["artifactId"] if minfo else "",
                "packaging": packaging,
                "has_modules": has_mods,
            })
            if minfo and minfo["modules"]:
                walk(mpom, minfo, seen)

    walk(os.path.join(root, "pom.xml"), root_pom, set())
    return root_pom, entries


MODULE_ROLE_ALLOWED_DEPS = {
    "domain": {"common"},
    "application": {"domain", "common"},
    "adapter-driven": {"domain", "application", "common"},
    "adapter-driving": {"domain", "application", "common"},
    "bootstrap": {"domain", "application", "adapter-driven", "adapter-driving", "common", "test-support"},
    "common": set(),
    "test-support": {"domain", "application", "adapter-driven", "adapter-driving", "common"},
}


def check_module_layout_rules(root, layout, res, arch_text=""):
    if layout == "single-module":
        res.skip("MOD-002", "仅 multi-maven 启用（当前模块结构：single-module，跳过）")
        res.skip("MOD-003", "仅 multi-maven 启用（当前模块结构：single-module，跳过）")
        return
    if layout is None:
        res.skip("MOD-002", "未声明有效模块结构，参考 MOD-001，跳过")
        res.skip("MOD-003", "未声明有效模块结构，参考 MOD-001，跳过")
        return

    root_pom, entries = collect_reactor(root)
    violations = []
    if root_pom is None:
        violations.append({
            "detail": "%s 缺失或无法解析（multi-maven 需要父 pom）" % os.path.join(root, "pom.xml"),
            "text": "", "line_text": "",
        })
    else:
        if root_pom["packaging"] != "pom":
            violations.append({
                "detail": "根 pom.xml 的 packaging 应为 pom（当前：%s）" % root_pom["packaging"],
                "text": read(os.path.join(root, "pom.xml")), "line_text": "",
            })
        if len(root_pom["modules"]) < 2:
            violations.append({
                "detail": "根 pom.xml 的 <modules> 至少声明 2 个子模块（当前：%d）" % len(root_pom["modules"]),
                "text": read(os.path.join(root, "pom.xml")), "line_text": "",
            })
    for e in entries:
        if not e["dir_exists"]:
            violations.append({"detail": "模块目录不存在: %s" % e["rel"], "text": "", "line_text": ""})
        elif not e["pom_exists"]:
            violations.append({"detail": "模块缺少 pom.xml: %s/pom.xml" % e["rel"], "text": "", "line_text": ""})
        elif e["info"] is None:
            violations.append({"detail": "模块 pom.xml 无法解析: %s/pom.xml" % e["rel"],
                               "text": read(e["pom"]), "line_text": ""})
        elif not e["artifactId"]:
            violations.append({"detail": "模块 pom.xml 缺少 artifactId: %s/pom.xml" % e["rel"],
                               "text": read(e["pom"]), "line_text": ""})
    if violations:
        record_violations(res, "MOD-002", violations,
                          extra_waiver_texts=[arch_text, read(os.path.join(root, "pom.xml"))])
    else:
        res.ok("MOD-002", "根 pom packaging=pom，%d 个 Maven 模块目录与 pom.xml 齐全" % len(entries))

    violations = []
    if root_pom is not None and entries:
        valid = [e for e in entries if e["info"] and e["artifactId"]]
        by_artifact = {e["artifactId"]: e for e in valid}
        for e in valid:
            if e["role"] is None:
                violations.append({
                    "detail": "模块 %s（artifactId=%s）命名无法识别角色；按约定以 -domain / -application / -adapter-driven / -adapter-driving / -bootstrap 结尾（可选 -common / -test-support）" % (e["rel"], e["artifactId"]),
                    "text": read(e["pom"]), "line_text": "",
                })
        roles_present = {e["role"] for e in valid}
        if "domain" not in roles_present:
            violations.append({
                "detail": "multi-maven 至少需要 1 个 *-domain 模块承载纯领域层",
                "text": "", "line_text": "",
            })
        if "application" not in roles_present:
            violations.append({
                "detail": "multi-maven 至少需要 1 个 *-application 模块承载应用层",
                "text": "", "line_text": "",
            })
        for e in valid:
            role = e["role"]
            if role is None or role == "aggregator":
                continue
            allowed = MODULE_ROLE_ALLOWED_DEPS.get(role)
            if allowed is None:
                continue
            pom_text = read(e["pom"])
            for dep in e["info"]["deps"]:
                target = by_artifact.get(dep["artifactId"])
                if target is not None:
                    target_role = target["role"]
                    if target_role in ("aggregator", None):
                        continue
                    if target_role not in allowed:
                        violations.append({
                            "detail": "%s（%s）依赖 %s（%s）违反依赖方向；允许依赖角色: %s" % (
                                e["artifactId"], role, target["artifactId"], target_role,
                                ", ".join(sorted(allowed)) or "无内部模块依赖"),
                            "text": pom_text, "line_text": "",
                        })
                elif role in ("domain", "common") and dep["scope"] not in ("test", "provided"):
                    violations.append({
                        "detail": "%s 模块（%s）不应声明编译/运行外部依赖 %s:%s（scope=%s）；domain/common 必须纯 Java" % (
                            e["artifactId"], role, dep["groupId"], dep["artifactId"], dep["scope"]),
                        "text": pom_text, "line_text": "",
                    })
    else:
        violations.append({
            "detail": "未发现可解析的 Maven 模块，无法校验模块依赖方向",
            "text": "", "line_text": "",
        })
    if violations:
        record_violations(res, "MOD-003", violations,
                          extra_waiver_texts=[arch_text] + [read(e["pom"]) for e in entries])
    else:
        summary = ", ".join("%s=%s" % (e["artifactId"], e["role"]) for e in entries if e["artifactId"])
        res.ok("MOD-003", "模块角色与依赖方向符合分层约定: %s" % summary)


def default_source_roots(root, layout, main=True):
    sub = os.path.join("src", "main", "java") if main else os.path.join("src", "test", "java")
    roots = []
    if layout == "multi-maven":
        root_pom, entries = collect_reactor(root)
        if root_pom is not None:
            for e in entries:
                if e["dir_exists"]:
                    cand = os.path.join(e["dir"], sub)
                    if os.path.isdir(cand):
                        roots.append(cand)
        cand = os.path.join(root, sub)
        if os.path.isdir(cand) and cand not in roots:
            roots.append(cand)
        return roots
    cand = os.path.join(root, sub)
    if os.path.isdir(cand):
        roots.append(cand)
    elif main and os.path.isdir(os.path.join(root, "src")):
        roots.append(os.path.join(root, "src"))
    return roots


def resolve_cli_roots(root, value, defaults):
    if value is not None:
        p = value if os.path.isabs(value) else os.path.join(root, value)
        return [p]
    return defaults


JAVA_SHAPE_MAX_LINES = 20
JAVA_SHAPE_MAX_PARAMS = 4
JAVA_PACKAGE_MAX_FILES = 9
_JAVA_CONTROL_WORDS = {
    "if", "else", "for", "while", "do", "switch", "case", "default", "try",
    "catch", "finally", "synchronized", "return", "throw", "new", "assert",
    "class", "interface", "enum", "record", "package", "import", "module",
    "requires", "exports", "opens", "uses", "provides", "yield", "instanceof",
}
_JAVA_MODIFIERS = {
    "public", "protected", "private", "static", "final", "abstract",
    "synchronized", "native", "default", "strictfp", "transient", "volatile",
    "sealed", "non-sealed",
}


def sanitize_java(text):
    """Blank comments/strings/chars while preserving length and newlines."""
    out = list(text)
    i, n = 0, len(text)
    state = "code"
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if c == "/" and nxt == "/":
                out[i] = out[i + 1] = " "
                i += 2
                state = "line"
                continue
            if c == "/" and nxt == "*":
                out[i] = out[i + 1] = " "
                i += 2
                state = "block"
                continue
            if text[i:i + 3] == '"""':
                out[i] = out[i + 1] = out[i + 2] = " "
                i += 3
                state = "textblock"
                continue
            if c == '"':
                out[i] = " "
                i += 1
                state = "string"
                continue
            if c == "'":
                out[i] = " "
                i += 1
                state = "char"
                continue
            i += 1
            continue
        if state == "line":
            if c == "\n":
                state = "code"
            else:
                out[i] = " "
            i += 1
            continue
        if state == "block":
            if c == "*" and nxt == "/":
                out[i] = out[i + 1] = " "
                i += 2
                state = "code"
                continue
            if c != "\n":
                out[i] = " "
            i += 1
            continue
        if state in ("string", "char"):
            quote = '"' if state == "string" else "'"
            if c == "\\" and i + 1 < n:
                if c != "\n":
                    out[i] = " "
                if text[i + 1] != "\n":
                    out[i + 1] = " "
                i += 2
                continue
            if c == quote:
                out[i] = " "
                i += 1
                state = "code"
                continue
            if c == "\n":
                state = "code"
            else:
                out[i] = " "
            i += 1
            continue
        # text block
        if text[i:i + 3] == '"""':
            out[i] = out[i + 1] = out[i + 2] = " "
            i += 3
            state = "code"
            continue
        if c == "\\" and i + 1 < n:
            if c != "\n":
                out[i] = " "
            if text[i + 1] != "\n":
                out[i + 1] = " "
            i += 2
            continue
        if c != "\n":
            out[i] = " "
        i += 1
    return "".join(out)


def _strip_java_annotations(s):
    out = []
    i, n = 0, len(s)
    while i < n:
        if s[i] != "@":
            out.append(s[i])
            i += 1
            continue
        i += 1
        while i < n and (s[i].isalnum() or s[i] in "_$."):
            i += 1
        while i < n and s[i].isspace():
            i += 1
        if i < n and s[i] == "(":
            depth = 0
            while i < n:
                if s[i] == "(":
                    depth += 1
                elif s[i] == ")":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
        out.append(" ")
    return "".join(out)


def _strip_leading_type_params(s):
    s = s.strip()
    if not s.startswith("<"):
        return s
    depth = 0
    for i, ch in enumerate(s):
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
            if depth == 0:
                return s[i + 1:].strip()
    return s


def _split_java_params(param_text):
    parts, buf = [], []
    paren = brace = bracket = angle = 0
    for ch in param_text:
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(0, paren - 1)
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace = max(0, brace - 1)
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(0, bracket - 1)
        elif ch == "<":
            angle += 1
        elif ch == ">":
            angle = max(0, angle - 1)
        if ch == "," and paren == 0 and brace == 0 and bracket == 0 and angle == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if p]


def _find_matching_brace(s, open_pos):
    depth = 0
    for i in range(open_pos, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _effective_body_lines(body):
    return sum(1 for ln in body.splitlines() if ln.strip())


def _has_top_level(header, chars):
    depth = 0
    for ch in header:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and ch in chars:
            return True
    return False


def _classify_java_header(header, enclosing, record_names):
    raw = header.strip()
    empty = {"kind": "block", "name": "", "entity": False, "record": False}
    if not raw:
        return empty
    type_match = re.search(r"\b(class|interface|enum|record)\s+([A-Za-z_]\w*)", raw)
    if type_match:
        kind = type_match.group(1)
        return {
            "kind": "type",
            "name": type_match.group(2),
            "entity": bool(re.search(r"@(?:Entity|Embeddable|MappedSuperclass)\b", raw)),
            "record": kind == "record",
            "type_kind": kind,
        }
    if "->" in raw or re.search(r"(?:^|\s)new\s+", raw) or _has_top_level(raw, "="):
        return empty
    close_idx = raw.rfind(")")
    if close_idx == -1:
        return empty
    tail = raw[close_idx + 1:].strip()
    if tail and not re.match(r"^throws\s+[\w$.,\s<>?]+$", tail):
        return empty
    depth, open_idx = 0, -1
    for idx in range(close_idx, -1, -1):
        if raw[idx] == ")":
            depth += 1
        elif raw[idx] == "(":
            depth -= 1
            if depth == 0:
                open_idx = idx
                break
    if open_idx < 0:
        return empty
    prefix = raw[:open_idx]
    name_m = re.search(r"([A-Za-z_]\w*)\s*$", prefix)
    if not name_m:
        return empty
    name = name_m.group(1)
    if name in _JAVA_CONTROL_WORDS:
        return empty
    before_name = prefix[:name_m.start()].strip()
    cleaned = _strip_java_annotations(before_name)
    tokens = [t for t in re.split(r"\s+", cleaned.strip()) if t]
    while tokens and tokens[0] == "@":
        tokens.pop(0)
    while tokens and tokens[0] in _JAVA_MODIFIERS:
        tokens.pop(0)
    remaining = " ".join(tokens).strip()
    remaining = _strip_leading_type_params(remaining).strip()
    enclosing_name = enclosing.get("name", "") if enclosing else ""
    is_ctor = bool(enclosing_name) and name == enclosing_name and remaining == ""
    if not remaining and not is_ctor:
        return empty
    record_names_local = record_names or set()
    factory_record = False
    if remaining and name in ("of", "from"):
        factory_record = any(
            re.search(r"\b" + re.escape(rn) + r"\b", remaining)
            for rn in record_names_local
        )
    param_text = raw[open_idx + 1:close_idx]
    params = _split_java_params(param_text)
    return {
        "kind": "method",
        "name": name,
        "is_constructor": is_ctor,
        "params": len(params),
        "remaining": remaining,
        "factory_record": factory_record,
        "enclosing": enclosing or {},
    }


def java_shape_items(text):
    sanitized = sanitize_java(text)
    record_names = set(re.findall(r"\brecord\s+([A-Za-z_]\w*)\b", sanitized))
    stack = []
    header_start = 0
    paren_depth = 0
    items = []
    i, n = 0, len(sanitized)
    while i < n:
        c = sanitized[i]
        if c == "(":
            paren_depth += 1
            i += 1
            continue
        if c == ")":
            if paren_depth > 0:
                paren_depth -= 1
            i += 1
            continue
        if paren_depth > 0:
            i += 1
            continue
        if c == ";":
            header_start = i + 1
            i += 1
            continue
        if c == "}":
            if stack:
                stack.pop()
            header_start = i + 1
            i += 1
            continue
        if c != "{":
            i += 1
            continue
        header = sanitized[header_start:i]
        enclosing = stack[-1] if stack else {}
        info = _classify_java_header(header, enclosing, record_names)
        stack.append(info)
        if info.get("kind") == "method":
            close = _find_matching_brace(sanitized, i)
            body = sanitized[i + 1:close] if close != -1 else sanitized[i + 1:]
            stripped = header.lstrip()
            decl_pos = header_start + (len(header) - len(stripped))
            items.append({
                "name": info["name"],
                "is_constructor": info["is_constructor"],
                "params": info["params"],
                "factory_record": info["factory_record"],
                "enclosing": info.get("enclosing") or {},
                "lines": _effective_body_lines(body),
                "decl_line": line_of(text, decl_pos),
                "open_line": line_of(text, i),
            })
        header_start = i + 1
        i += 1
    return items


def _shape_waiver(raw_lines, item, rule_id):
    start = max(1, item["decl_line"] - 1)
    end = min(len(raw_lines), item["open_line"])
    for ln in range(start, end + 1):
        reason = waiver_for(raw_lines[ln - 1], rule_id)
        if reason:
            return reason
    return None


def check_code_shape(main_files, root, res):
    rel = lambda p: os.path.relpath(p, root) if p.startswith(root) else p
    line_bad, param_bad = [], []
    line_waived, param_waived = [], []
    for p, t in main_files:
        raw_lines = t.splitlines()
        for item in java_shape_items(t):
            cls = (item.get("enclosing") or {}).get("name") or os.path.splitext(os.path.basename(p))[0]
            kind = "构造器" if item["is_constructor"] else "方法"
            label = "%s:%d %s#%s(%s)" % (rel(p), item["decl_line"], cls, item["name"], kind)
            if item["lines"] > JAVA_SHAPE_MAX_LINES:
                detail = "%s 有效行 %d > %d" % (label, item["lines"], JAVA_SHAPE_MAX_LINES)
                reason = _shape_waiver(raw_lines, item, "SHAPE-001")
                if reason:
                    line_waived.append("%s | waiver: %s" % (detail, reason))
                else:
                    line_bad.append(detail)
            enclosing = item.get("enclosing") or {}
            exempt_params = (
                item.get("factory_record")
                or (item["is_constructor"] and (
                    enclosing.get("record") or enclosing.get("entity")
                ))
            )
            if item["params"] > JAVA_SHAPE_MAX_PARAMS and not exempt_params:
                detail = "%s 参数 %d > %d" % (label, item["params"], JAVA_SHAPE_MAX_PARAMS)
                reason = _shape_waiver(raw_lines, item, "SHAPE-002")
                if reason:
                    param_waived.append("%s | waiver: %s" % (detail, reason))
                else:
                    param_bad.append(detail)
    for w in line_waived:
        res.add("SHAPE-001", "WAIVED", w)
    if line_bad:
        res.add("SHAPE-001", "FAIL", "; ".join(line_bad[:8]))
    elif not line_waived:
        res.ok("SHAPE-001", "方法/构造器有效行均 ≤%d" % JAVA_SHAPE_MAX_LINES)
    for w in param_waived:
        res.add("SHAPE-002", "WAIVED", w)
    if param_bad:
        res.add("SHAPE-002", "FAIL", "; ".join(param_bad[:8]))
    elif not param_waived:
        res.ok("SHAPE-002", "方法/构造器参数均 ≤%d" % JAVA_SHAPE_MAX_PARAMS)


def check_package_size(main_files, root, res, arch_text=""):
    packages = {}
    for p, t in main_files:
        if os.path.basename(p) == "package-info.java":
            continue
        pkg_dir = os.path.dirname(p).replace(os.sep, "/")
        packages.setdefault(pkg_dir, []).append((p, t))
    bad, waived = [], []
    for pkg_dir, items in sorted(packages.items()):
        if len(items) <= JAVA_PACKAGE_MAX_FILES:
            continue
        pkg_name = pkg_dir.split("/src/main/java/", 1)[-1].replace("/", ".")
        detail = "包 %s 有 %d 个类文件 > %d" % (pkg_name, len(items), JAVA_PACKAGE_MAX_FILES)
        reason = waiver_in_text(arch_text, "PKG-001")
        if not reason:
            for _, t in items:
                reason = waiver_in_text(t, "PKG-001")
                if reason:
                    break
        if reason:
            waived.append("%s | waiver: %s" % (detail, reason))
        else:
            bad.append(detail)
    for w in waived:
        res.add("PKG-001", "WAIVED", w)
    if bad:
        res.add("PKG-001", "FAIL", "; ".join(bad[:8]))
    elif not waived:
        res.ok("PKG-001", "单包类文件数均 ≤%d" % JAVA_PACKAGE_MAX_FILES)


def check_code_comments(main_files, root, res):
    rel = lambda p: os.path.relpath(p, root) if p.startswith(root) else p
    bad, waived = [], []
    for p, t in main_files:
        base = os.path.basename(p)
        if base == "package-info.java":
            continue
        needs = layer_of(p) == "domain" or base.endswith("CommandService.java") or base.endswith("QueryService.java")
        if not needs:
            continue
        if has_type_comment(t):
            continue
        relp = rel(p)
        reason = waiver_in_text(t, "COMMENT-001")
        if reason:
            waived.append("%s | waiver: %s" % (relp, reason))
        else:
            bad.append(relp)
    for w in waived:
        res.add("COMMENT-001", "WAIVED", w)
    if bad:
        res.add("COMMENT-001", "FAIL", "缺少类级业务注释: " + "; ".join(bad[:8]))
    elif not waived:
        res.ok("COMMENT-001", "领域类型与用例服务均有类级业务注释")


def has_type_comment(text):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not re.match(r"^(?:public\s+)?(?:final\s+|abstract\s+|sealed\s+)?(?:record|class|interface|enum)\s+\w+",
                        line):
            continue
        j = i - 1
        while j >= 0 and (not lines[j].strip() or lines[j].strip().startswith("@")):
            j -= 1
        if j < 0:
            return False
        s = lines[j].strip()
        if s.endswith("*/"):
            k = j
            while k >= 0 and "/*" not in lines[k]:
                k -= 1
            if k < 0:
                return False
            content = re.sub(r"/\*+|\*/|\*", " ", "\n".join(lines[k:j + 1])).strip()
            return len(content) >= 4
        if s.startswith("//"):
            parts, k = [], j
            while k >= 0 and lines[k].strip().startswith("//"):
                parts.append(lines[k].strip().lstrip("/").strip())
                k -= 1
            return len(" ".join(reversed(parts)).strip()) >= 4
        return False
    return True


def check_code(root, src_dirs, test_dirs, phase, res, arch_form=None,
               module_layout=None, arch_text=""):
    check_module_layout_rules(root, module_layout, res, arch_text)
    main_files, test_files = gather_sources(src_dirs, test_dirs)
    domain_files = [(p, t) for p, t in main_files if layer_of(p) == "domain"]
    if not main_files:
        for rid in ("ARCH-001", "ARCH-002", "ARCH-003", "ARCH-004",
                    "ARCH-006", "ARCH-007",
                    "ENCAP-001", "ENCAP-002", "ENCAP-003", "TEST-001",
                    "SHAPE-001", "SHAPE-002", "PKG-001", "COMMENT-001"):
            res.skip(rid, "未发现 Java 源码目录，跳过")
        skip_detail = cqrs_skip_detail(arch_form)
        for rid in ("CQRS-001", "CQRS-002", "CQRS-003"):
            res.skip(rid, "未发现 Java 源码目录，跳过" if skip_detail is None else skip_detail)
        return main_files, test_files

    rel = lambda p: os.path.relpath(p, root) if p.startswith(root) else p

    # ARCH-001
    bad = []
    for p, t in domain_files:
        for m in re.finditer(r"^\s*import\s+([^;]+);", t, re.M):
            imp = m.group(1)
            if re.search(r"(\.application\.|\.adapter\.|JdbcTemplate|javax\.sql\.|java\.sql\.)", imp):
                bad.append("%s:%d import %s" % (rel(p), line_of(t, m.start()), imp.strip()))
    if bad:
        res.add("ARCH-001", "FAIL", "; ".join(bad[:8]))
    else:
        res.ok("ARCH-001", "domain imports clean")

    # ARCH-002
    bad = []
    for p, t in main_files:
        lay = layer_of(p)
        for m in re.finditer(r"\binterface\s+(\w*Repository\w*)\b", t):
            if lay != "domain":
                bad.append("%s:%d interface %s 应在 domain" % (rel(p), line_of(t, m.start()), m.group(1)))
        for m in re.finditer(r"\bclass\s+(\w*Repository\w*)\b([^{]*)\{", t):
            if lay == "domain" and re.search(r"\bimplements\b[^{]*\bRepository\w*", m.group(0) + t[m.end():m.end() + 200]):
                bad.append("%s:%d class %s 实现类不应在 domain" % (rel(p), line_of(t, m.start()), m.group(1)))
    if bad:
        res.add("ARCH-002", "FAIL", "; ".join(bad[:8]))
    else:
        res.ok("ARCH-002", "Repository 接口/实现分层正确")

    # ARCH-003
    bad = []
    for p, t in domain_files:
        for m in re.finditer(r"\b(?:public|protected)\s+[\w<>\[\], ?]+\s+\w+\s*\([^)]*\)", t):
            sig = m.group(0)
            if re.search(r"\b\w+(?:Request|Response)\b", sig):
                bad.append("%s:%d %s" % (rel(p), line_of(t, m.start()), " ".join(sig.split())[:100]))
    if bad:
        res.add("ARCH-003", "FAIL", "; ".join(bad[:8]))
    else:
        res.ok("ARCH-003", "domain 签名未泄漏应用层 DTO")

    # ARCH-004
    sql_re = re.compile(r'"(?:[^"\\]|\\.)*(?:select\s+.+\s+from|insert\s+into|update\s+\w+\s+set|delete\s+from)\s', re.I | re.S)
    bad = []
    for p, t in domain_files:
        for m in sql_re.finditer(t):
            bad.append("%s:%d" % (rel(p), line_of(t, m.start())))
    if bad:
        res.add("ARCH-004", "FAIL", "domain 层出现 SQL: " + ", ".join(bad[:8]))
    else:
        res.ok("ARCH-004", "domain 无 SQL")

    # ARCH-006 layered & sub-package conventions
    violations = []
    for p, t in main_files:
        pn = p.replace(os.sep, "/")
        lay = layer_of(p)
        if "/adapter/" in pn:
            rest = pn.split("/adapter/", 1)[1]
            if not (rest.startswith("driving/") or rest.startswith("driven/")):
                violations.append({
                    "detail": "%s 位于 adapter 下但不在 adapter/driving 或 adapter/driven" % rel(p),
                    "text": t, "line_text": "",
                })
        if lay == "application":
            for m in re.finditer(r"^\s*import\s+(?:static\s+)?([^;]+);", t, re.M):
                imp = m.group(1).strip()
                if re.search(r"(?:^|\.)adapter\.", imp):
                    ln = line_of(t, m.start())
                    line = t.splitlines()[ln - 1]
                    violations.append({
                        "detail": "%s:%d application 不得 import adapter: %s" % (rel(p), ln, imp),
                        "text": t, "line_text": line,
                    })
        if under_adapter_driving(pn):
            for m in re.finditer(r"^\s*import\s+(?:static\s+)?([^;]+);", t, re.M):
                imp = m.group(1).strip()
                if re.search(r"(?:^|\.)adapter\.driven\.", imp):
                    ln = line_of(t, m.start())
                    line = t.splitlines()[ln - 1]
                    violations.append({
                        "detail": "%s:%d adapter/driving 不得 import adapter/driven: %s" % (rel(p), ln, imp),
                        "text": t, "line_text": line,
                    })
            for ln, line in enumerate(t.splitlines(), 1):
                if re.search(r"\b\w*Repository\b", line):
                    violations.append({
                        "detail": "%s:%d adapter/driving 不得 import/引用 Repository: %s" % (rel(p), ln, line.strip()[:80]),
                        "text": t, "line_text": line,
                    })
    if violations:
        record_violations(res, "ARCH-006", violations)
    else:
        res.ok("ARCH-006", "分层与分包符合 adapter driving/driven 约定")

    # ARCH-007 application DTO naming
    apps = [(p, t) for p, t in main_files if layer_of(p) == "application"]
    app_names = set()
    for p, t in apps:
        app_names.add(os.path.splitext(os.path.basename(p))[0])
        app_names.update(declared_type_names(t))
    command_names = sorted(n for n in app_names if re.search(r"(?:Request|Command)$", n))
    response_names = sorted(n for n in app_names if re.search(r"(?:Response|QueryDto|QueryDTO|View)$", n))
    violations = []
    if not command_names:
        violations.append({
            "detail": "application 层缺少名字以 Request/Command 结尾的类/record",
            "text": "", "line_text": "",
        })
    if not response_names:
        violations.append({
            "detail": "application 层缺少名字以 Response/QueryDto/View 结尾的类/record",
            "text": "", "line_text": "",
        })
    if violations:
        record_violations(res, "ARCH-007", violations,
                          extra_waiver_texts=[arch_text] + [t for _, t in apps])
    else:
        res.ok("ARCH-007", "应用层 DTO 命名齐全: %s / %s" % (
            ",".join(command_names[:3]), ",".join(response_names[:3])))

    # CQRS rules only apply to layered-cqrs
    skip_detail = cqrs_skip_detail(arch_form)

    # CQRS-001 CommandService/QueryService separation
    if skip_detail:
        res.skip("CQRS-001", skip_detail)
    else:
        violations = []
        has_command = any(n.endswith("CommandService") for n in app_names)
        has_query = any(n.endswith("QueryService") for n in app_names)
        if not has_command:
            violations.append({"detail": "application 层缺少 *CommandService 类", "text": "", "line_text": ""})
        if not has_query:
            violations.append({"detail": "application 层缺少 *QueryService 类", "text": "", "line_text": ""})
        for p, t in apps:
            for m in re.finditer(r"@Service\b", t):
                cm = re.search(r"\b(?:class|record)\s+(\w+)", t[m.end():m.end() + 500])
                if not cm:
                    continue
                cls = cm.group(1)
                if cls.endswith("CommandService") or cls.endswith("QueryService"):
                    continue
                ln = line_of(t, m.start())
                line = t.splitlines()[ln - 1]
                violations.append({
                    "detail": "%s:%d @Service 类 %s 应以 CommandService/QueryService 结尾（分离命令/查询）" % (rel(p), ln, cls),
                    "text": t, "line_text": line,
                })
        if violations:
            record_violations(res, "CQRS-001", violations,
                              extra_waiver_texts=[arch_text] + [t for _, t in apps])
        else:
            res.ok("CQRS-001", "CommandService/QueryService 分离且 @Service 命名规范")

    # CQRS-002 query side does not use Repository, QueryDao exists
    if skip_detail:
        res.skip("CQRS-002", skip_detail)
    else:
        violations = []
        repo_ident_re = re.compile(r"\b\w*Repository\w*\b")
        for p, t in main_files:
            bname = os.path.basename(p)
            is_query_service = bname.endswith("QueryService.java")
            is_query_pkg = layer_of(p) == "application" and in_query_package(p)
            if not (is_query_service or is_query_pkg):
                continue
            for ln, line in enumerate(t.splitlines(), 1):
                if repo_ident_re.search(line):
                    violations.append({
                        "detail": "%s:%d 查询侧不得引用 Repository（应走 QueryDao 直接 SQL）: %s" % (
                            rel(p), ln, line.strip()[:80]),
                        "text": t, "line_text": line,
                    })
        query_daos = [(p, t) for p, t in main_files
                      if "QueryDao" in os.path.basename(p)
                      and (layer_of(p) == "application" or under_adapter_driven(p))]
        if not query_daos:
            violations.append({
                "detail": "未找到以 QueryDao 命名且位于 application 或 adapter/driven 下的文件",
                "text": "", "line_text": "",
            })
        if violations:
            record_violations(res, "CQRS-002", violations,
                              extra_waiver_texts=[arch_text] + [t for _, t in apps] +
                              [t for p, t in main_files if under_adapter_driven(p)])
        else:
            res.ok("CQRS-002", "查询侧无 Repository 引用，存在 QueryDao: %s" % (
                ", ".join(os.path.basename(p) for p, _ in query_daos[:3])))

    # CQRS-003 QueryDao implementation performs direct query: raw SQL or MyBatis-Plus BaseMapper/Wrapper
    if skip_detail:
        res.skip("CQRS-003", skip_detail)
    else:
        violations = []
        driven_qdaos = [(p, t) for p, t in main_files
                        if under_adapter_driven(p) and "QueryDao" in os.path.basename(p)]
        select_from_re = re.compile(r"\bselect\b[\s\S]*?\bfrom\b", re.I)
        mp_query_re = re.compile(r"\b(?:BaseMapper|QueryWrapper|LambdaQueryWrapper|Wrappers)\b")
        mp_select_re = re.compile(r"\bselect(?:List|One|Objs|Page|Maps|Count)\b")
        direct_query = lambda text: bool(
            select_from_re.search(text) or (mp_query_re.search(text) and mp_select_re.search(text))
        )
        if not driven_qdaos:
            violations.append({
                "detail": "adapter/driven 下缺少名字含 QueryDao 的实现文件",
                "text": "", "line_text": "",
            })
        elif not any(direct_query(t) for _, t in driven_qdaos):
            for p, t in driven_qdaos:
                violations.append({
                    "detail": "%s 未包含直接查询（select ... from 或 MyBatis-Plus BaseMapper/Wrapper 查询）" % rel(p),
                    "text": t, "line_text": "",
                })
        if violations:
            record_violations(res, "CQRS-003", violations,
                              extra_waiver_texts=[arch_text] + [t for _, t in apps] +
                              [t for p, t in main_files if under_adapter_driven(p)])
        else:
            res.ok("CQRS-003", "QueryDao 直接查询: " + ", ".join(
                os.path.basename(p) for p, _ in driven_qdaos[:3]))

    # ENCAP-001
    bad = []
    for p, t in domain_files:
        for m in re.finditer(r"^\s*public\s+(?:[\w<>\[\], ?]+\s+)?set[A-Z]\w*\s*\(", t, re.M):
            ln = line_of(t, m.start())
            line = t.splitlines()[ln - 1]
            if waiver_for(line, "ENCAP-001"):
                res.add("ENCAP-001", "WAIVED", "%s:%d | waiver: %s" % (rel(p), ln, waiver_for(line, "ENCAP-001")))
            else:
                bad.append("%s:%d %s" % (rel(p), ln, line.strip()[:90]))
    if bad:
        res.add("ENCAP-001", "FAIL", "public setter: " + "; ".join(bad[:8]))
    elif not any(i["rule"] == "ENCAP-001" and i["status"] == "WAIVED" for i in res.items):
        res.ok("ENCAP-001", "无 public setter")

    # ENCAP-002
    bad = []
    for p, t in domain_files:
        for m in re.finditer(r"\bclass\s+(\w+)([^{]*)\{", t):
            name, header = m.group(1), m.group(2)
            if "AuditableEntity" in header and "AggregateRoot" not in header:
                body_region = t[m.end():]
                if re.search(r"^\s*public\s+" + re.escape(name) + r"\s*\(", body_region, re.M):
                    bad.append("%s:%d %s 的构造器应为包级私有" % (rel(p), line_of(t, m.start()), name))
    if bad:
        res.add("ENCAP-002", "FAIL", "; ".join(bad[:8]))
    else:
        res.ok("ENCAP-002", "子实体构造器未 public")

    # ENCAP-003
    bad = []
    getter_re = re.compile(
        r"public\s+(?:List|Collection|Set|Map)\s*<[^>]+>\s+(\w+)\s*\(\s*\)\s*\{\s*return\s+(?:this\.)?(\w+)\s*;\s*\}",
        re.M)
    for p, t in domain_files:
        for m in getter_re.finditer(t):
            ln = line_of(t, m.start())
            line = t.splitlines()[ln - 1]
            if waiver_for(line, "ENCAP-003"):
                res.add("ENCAP-003", "WAIVED", "%s:%d | waiver: %s" % (rel(p), ln, waiver_for(line, "ENCAP-003")))
            else:
                bad.append("%s:%d %s() 直接返回可变集合" % (rel(p), ln, m.group(1)))
    if bad:
        res.add("ENCAP-003", "FAIL", "; ".join(bad[:8]))
    elif not any(i["rule"] == "ENCAP-003" and i["status"] == "WAIVED" for i in res.items):
        res.ok("ENCAP-003", "集合 getter 已防御")

    # SHAPE-001 / SHAPE-002
    check_code_shape(main_files, root, res)

    # PKG-001
    check_package_size(main_files, root, res, arch_text)

    # COMMENT-001
    check_code_comments(main_files, root, res)

    # TEST-001
    if not test_files:
        res.skip("TEST-001", "未发现测试源码目录")
    else:
        bad = []
        test_corpus = "\n".join(t for _, t in test_files)
        test_names = {os.path.splitext(os.path.basename(p))[0] for p, _ in test_files}
        for p, t in domain_files:
            for m in re.finditer(r"\bclass\s+(\w+)([^{]*)\{", t):
                if re.search(r"\bextends\s+AggregateRoot\b", m.group(2)):
                    cls = m.group(1)
                    if cls + "Test" not in test_names and not re.search(r"\bclass\s+" + re.escape(cls + "Test") + r"\b", test_corpus):
                        bad.append("%s 缺测试类 %sTest" % (cls, cls))
        if bad:
            res.add("TEST-001", "FAIL", "; ".join(bad[:8]))
        else:
            res.ok("TEST-001", "聚合根均有测试类")
    return main_files, test_files


def build_architecture_doc(templates, arch, module_layout="single-module"):
    src = os.path.join(templates, "architecture.md")
    text = read(src) if os.path.isfile(src) else ""
    if not text.strip():
        return "架构形式：%s\n模块结构：%s\n" % (arch, module_layout)
    out, form_done, layout_done = [], False, False
    for line in text.splitlines():
        stripped = line.strip().lstrip("\ufeff")
        if not form_done and ARCH_FORM_LINE_RE.match(stripped):
            out.append("架构形式：%s" % arch)
            form_done = True
        elif not layout_done and MODULE_LAYOUT_LINE_RE.match(stripped):
            out.append("模块结构：%s" % module_layout)
            layout_done = True
        else:
            out.append(line)
    if not form_done:
        out.insert(0, "架构形式：%s" % arch)
    if not layout_done:
        out.insert(1 if out else 0, "模块结构：%s" % module_layout)
    return "\n".join(out) + "\n"


def do_init(root, templates, arch="layered-cqrs", module_layout="single-module"):
    docs = os.path.join(root, "docs", "ddd")
    os.makedirs(docs, exist_ok=True)
    created, skipped = [], []
    for name in ("model.md", "glossary.md", "rules.md", "db.md", "log.md", "architecture.md"):
        dst = os.path.join(docs, name)
        if os.path.exists(dst):
            skipped.append(dst)
            continue
        if name == "architecture.md":
            with open(dst, "w", encoding="utf-8") as f:
                f.write(build_architecture_doc(templates, arch, module_layout))
        else:
            src = os.path.join(templates, name)
            if os.path.isfile(src):
                shutil.copyfile(src, dst)
            else:
                with open(dst, "w", encoding="utf-8") as f:
                    f.write("# " + name + "\n\n待填写\n")
        created.append(dst)
    print("DDD artifacts dir: %s" % docs)
    for p in created:
        print("  created  %s" % p)
    for p in skipped:
        print("  kept     %s (already exists)" % p)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    templates = os.path.normpath(os.path.join(here, "..", "assets", "templates"))
    ap = argparse.ArgumentParser(description="Deterministic gate checker for ddd-development skill")
    ap.add_argument("--root", default=".", help="project root (default: .)")
    ap.add_argument("--docs", default="docs/ddd", help="artifact dir relative to root (default: docs/ddd)")
    ap.add_argument("--src", default=None, help="main java source root override (multi-maven auto-scans modules)")
    ap.add_argument("--tests", default=None, help="test java source root override (multi-maven auto-scans modules)")
    ap.add_argument("--phase", choices=["model", "code", "all"], default="all")
    ap.add_argument("--json", action="store_true", help="emit JSON result")
    ap.add_argument("--version", action="version", version="ddd-development checker %s" % VERSION)
    ap.add_argument("--init", metavar="ROOT", help="scaffold docs/ddd artifacts under ROOT")
    ap.add_argument("--arch", choices=["layered", "layered-cqrs"], default=None,
                    help="architecture profile for --init (default: layered-cqrs)")
    ap.add_argument("--module-layout", default=None,
                    help="single-module|multi-maven (aliases: single, multi-module) for --init (default: single-module)")
    args = ap.parse_args()

    module_layout_init = "single-module"
    if args.module_layout is not None:
        module_layout_init = normalize_module_layout(args.module_layout)
        if module_layout_init is None:
            ap.error("--module-layout 仅支持 single-module | multi-maven（别名 single | multi-module）")

    if args.init:
        do_init(os.path.abspath(args.init), templates, args.arch or "layered-cqrs", module_layout_init)
        return 0

    root = os.path.abspath(args.root)
    res = Result()
    rh, rrows, rlines, ridx, arch_form, module_layout, arch_text = check_docs(root, args.docs, args.phase, res)
    src = args.src
    tests = args.tests
    if args.phase in ("code", "all"):
        src_roots = resolve_cli_roots(root, src, default_source_roots(root, module_layout, main=True))
        test_roots = resolve_cli_roots(root, tests, default_source_roots(root, module_layout, main=False))
        main_files, test_files = check_code(root, src_roots, test_roots, args.phase, res,
                                            arch_form, module_layout, arch_text)
        check_traceability(rrows, ridx, main_files, test_files, res)

    order = ["DOC-001", "DOC-002", "DOC-003", "DOC-004", "DOC-005", "DOC-006", "DOC-007", "DOC-008",
             "ARCH-001", "ARCH-002", "ARCH-003", "ARCH-004", "ARCH-005", "ARCH-006", "ARCH-007",
             "CQRS-001", "CQRS-002", "CQRS-003",
             "MOD-001", "MOD-002", "MOD-003",
             "ENCAP-001", "ENCAP-002", "ENCAP-003", "TEST-001",
             "SHAPE-001", "SHAPE-002", "PKG-001", "COMMENT-001"]
    res.items.sort(key=lambda i: (order.index(i["rule"]) if i["rule"] in order else 99, i["status"]))
    failed = res.failed
    waived = sum(1 for i in res.items if i["status"] == "WAIVED")
    passed = sum(1 for i in res.items if i["status"] == "PASS")
    skipped = sum(1 for i in res.items if i["status"] == "SKIP")

    if args.json:
        print(json.dumps({
            "root": root, "phase": args.phase,
            "result": "FAIL" if failed else "PASS",
            "summary": {"pass": passed, "fail": failed, "waived": waived, "skip": skipped},
            "items": res.items,
        }, ensure_ascii=False, indent=2))
    else:
        print("DDD gate | phase=%s | root=%s" % (args.phase, root))
        for i in res.items:
            desc = RULE_TEXT.get(i["rule"], "")
            line = "[%s] %s %s" % (i["status"], i["rule"], desc)
            if i["detail"]:
                line += " :: " + i["detail"]
            print(line)
        print("RESULT: %s (pass=%d fail=%d waived=%d skip=%d)" % (
            "FAIL" if failed else "PASS", passed, failed, waived, skipped))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
