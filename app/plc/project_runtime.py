"""FieldFlow cyclic POU runtime for a documented IEC-style ST subset.

Implemented: PROGRAM, FUNCTION_BLOCK, FUNCTION, GVL, simple STRUCT/ENUM/alias
DUT declarations, IF/ELSE, assignments, named FB calls, TON/TOF/TP, R_TRIG/F_TRIG,
basic arithmetic/comparisons and absolute I/O references. Not a full IEC compiler.
"""
from __future__ import annotations

import ast
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app.plc.project_model import PLCProject, POU

IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
IO_TOKEN = re.compile(r"%(?:I|Q)\.(?:0x[0-9A-Fa-f]{1,2}|[0-9]{1,3})\.[0-7]|%I\.NIO[1-8]", re.I)
BUILTIN_TYPES = {"BOOL", "REAL", "LREAL", "INT", "DINT", "UINT", "UDINT", "WORD", "DWORD", "SINT", "USINT", "TIME", "STRING", "TON", "TOF", "TP", "R_TRIG", "F_TRIG"}


def strip_comments(source: str) -> str:
    source = re.sub(r"\(\*.*?\*\)", "", source, flags=re.S)
    return re.sub(r"//[^\n]*", "", source)


def split_args(text: str) -> list[str]:
    result, start, depth = [], 0, 0
    for index, char in enumerate(text):
        if char == "(": depth += 1
        elif char == ")": depth -= 1
        elif char == "," and depth == 0:
            result.append(text[start:index].strip())
            start = index + 1
    tail = text[start:].strip()
    if tail: result.append(tail)
    return result


def parse_time(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().upper()
    match = re.fullmatch(
        r"T#(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?(?:(\d+(?:\.\d+)?)MS)?",
        text,
    )
    if not match:
        raise ValueError(f"TIME literal tidak valid: {value}")
    h, m, s, ms = (float(part or 0) for part in match.groups())
    return h * 3600 + m * 60 + s + ms / 1000


def parse_literal(value: str):
    text = value.strip()
    if text.upper() == "TRUE": return True
    if text.upper() == "FALSE": return False
    if text.upper().startswith("T#"): return text.upper()
    if len(text) >= 2 and text[0] == text[-1] == "'": return text[1:-1]
    try: return float(text) if any(c in text for c in ".eE") else int(text, 0)
    except ValueError: return text


def default_value(type_name: str):
    t = type_name.upper()
    if t == "BOOL": return False
    if t in {"REAL", "LREAL"}: return 0.0
    if t in {"INT", "DINT", "UINT", "UDINT", "WORD", "DWORD", "SINT", "USINT"}: return 0
    if t == "TIME": return "T#0S"
    if t == "STRING": return ""
    return {}


def parse_declarations(source: str):
    values, types = {}, {}
    block_re = re.compile(r"(?is)\bVAR(?:_INPUT|_OUTPUT|_IN_OUT|_TEMP|_GLOBAL)?\b(.*?)\bEND_VAR\b")
    for block in block_re.finditer(source):
        for raw in block.group(1).split(";"):
            line = raw.strip()
            if not line: continue
            match = re.fullmatch(rf"({IDENT})\s*:\s*({IDENT})(?:\s*:=\s*(.+))?", line, re.I)
            if not match:
                raise ValueError(f"Deklarasi variabel tidak didukung: {line}")
            name, type_name, initial = match.groups()
            if name in values: raise ValueError(f"Variabel duplikat: {name}")
            types[name] = type_name.upper()
            values[name] = parse_literal(initial) if initial else default_value(type_name)
    return values, types


@dataclass
class Statement:
    kind: str
    target: str = ""
    expression: str = ""
    arguments: list[str] = field(default_factory=list)
    line_no: int = 0


def _blank_preserving_lines(match):
    return "".join("\n" if char == "\n" else " " for char in match.group(0))


def parse_statements(source: str) -> list[Statement]:
    # Mask comments, declarations and POU headers without changing source line
    # positions. This keeps execution trace line numbers aligned with the editor.
    text = re.sub(r"\(\*.*?\*\)", _blank_preserving_lines, source, flags=re.S)
    text = re.sub(r"//[^\n]*", _blank_preserving_lines, text)
    text = re.sub(r"(?is)\bVAR(?:_INPUT|_OUTPUT|_IN_OUT|_TEMP|_GLOBAL)?\b.*?\bEND_VAR\b", _blank_preserving_lines, text)
    text = re.sub(r"(?im)^\s*(?:PROGRAM|FUNCTION_BLOCK|FUNCTION)\s+[^\n]+", _blank_preserving_lines, text)
    text = re.sub(r"(?im)^\s*END_(?:PROGRAM|FUNCTION_BLOCK|FUNCTION)\s*$", _blank_preserving_lines, text)
    token_re = re.compile(r"(?is)\s*(IF\b.*?\bTHEN\b|ELSE\b|END_IF\s*;?|(?!(?:IF\b|ELSE\b|END_IF\b))[^;]+;)")
    statements = []
    for match in token_re.finditer(text):
        raw = match.group(0).strip()
        if not raw: continue
        leading = len(match.group(0)) - len(match.group(0).lstrip())
        line_no = text.count("\n", 0, match.start() + leading) + 1
        upper = raw.upper().rstrip(";").strip()
        if upper.startswith("IF "):
            condition = re.sub(r"(?is)^IF\s+|\s+THEN$", "", raw).strip()
            validate_expression(condition)
            statements.append(Statement("IF", expression=condition, line_no=line_no))
        elif upper == "ELSE":
            statements.append(Statement("ELSE", line_no=line_no))
        elif upper == "END_IF":
            statements.append(Statement("END_IF", line_no=line_no))
        elif upper == "RETURN":
            statements.append(Statement("RETURN", line_no=line_no))
        else:
            statement = raw.rstrip(";").strip()
            call = re.fullmatch(rf"({IDENT})\s*\((.*)\)", statement, re.S)
            if call:
                statements.append(Statement("CALL", target=call.group(1), arguments=split_args(call.group(2)), line_no=line_no))
            elif ":=" in statement:
                target, expression = (part.strip() for part in statement.split(":=", 1))
                valid_target = re.fullmatch(IDENT, target) or re.fullmatch(rf"{IDENT}(?:\.{IDENT})+", target) or IO_TOKEN.fullmatch(target)
                if not valid_target: raise ValueError(f"Target assignment tidak valid: {target}")
                validate_expression(expression)
                statements.append(Statement("ASSIGN", target=target, expression=expression, line_no=line_no))
            else:
                raise ValueError(f"Statement ST belum didukung: {statement[:100]}")
    depth = 0
    for statement in statements:
        if statement.kind == "IF": depth += 1
        elif statement.kind == "END_IF":
            depth -= 1
            if depth < 0: raise ValueError("END_IF tanpa IF")
    if depth: raise ValueError("Blok IF belum ditutup END_IF")
    return statements


def replace_io_tokens(expression: str):
    mapping = {}
    def replace(match):
        token = match.group(0).upper()
        key = f"__IO_{len(mapping)}"
        mapping[key] = token
        return key
    return IO_TOKEN.sub(replace, expression), mapping


def normalise_expression(expression: str):
    value = re.sub(r"\bTRUE\b", "True", expression, flags=re.I)
    value = re.sub(r"\bFALSE\b", "False", value, flags=re.I)
    value = re.sub(r"\bAND\b", "and", value, flags=re.I)
    value = re.sub(r"\bOR\b", "or", value, flags=re.I)
    value = re.sub(r"\bNOT\b", "not", value, flags=re.I)
    value = value.replace("<>", "!=")
    # Protect named FUNCTION arguments while converting IEC equality (=) to Python (==).
    value = value.replace(":=", "__FF_NAMED_ARGUMENT__")
    value = re.sub(r"(?<![<>=!])=(?!=)", "==", value)
    value = value.replace("__FF_NAMED_ARGUMENT__", "=")
    value = re.sub(r"\bT#\d+(?:\.\d+)?(?:MS|H|M|S)", lambda m: repr(m.group(0)), value, flags=re.I)
    return value


def validate_expression(expression: str):
    safe, _ = replace_io_tokens(expression)
    try: tree = ast.parse(normalise_expression(safe), mode="eval")
    except SyntaxError as exc: raise ValueError(f"Ekspresi ST tidak valid: {expression}") from exc
    allowed = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not,
               ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
               ast.Name, ast.Constant, ast.Load, ast.BinOp, ast.Add, ast.Sub,
               ast.Mult, ast.Div, ast.Mod, ast.USub, ast.UAdd, ast.Attribute,
               ast.Call, ast.keyword)
    for node in ast.walk(tree):
        if not isinstance(node, allowed): raise ValueError(f"Ekspresi belum didukung: {type(node).__name__}")
        if isinstance(node, ast.Call) and not isinstance(node.func, ast.Name):
            raise ValueError("FUNCTION harus dipanggil menggunakan nama langsung")
    return tree


class ProjectCompiler:
    def __init__(self, project: PLCProject):
        self.project = project
        self.pou_meta = {}
        self.gvl_values = {}
        self.gvl_types = {}
        self.dut_types = {}
        self.skipped_pous = []
        # POU names are resolved case-insensitively, as in IEC-style identifiers.
        self.pou_names = {name.casefold(): name for name in self.project.pous}
        self.main_name = self.pou_names.get("main")

    def resolve_pou_name(self, name):
        return self.pou_names.get(str(name).casefold())

    def compile(self):
        main_name = self.main_name
        if not main_name or self.project.pous[main_name].pou_type != "PROGRAM":
            raise ValueError("Project wajib memiliki PROGRAM MAIN berbahasa ST")
        if self.project.pous[main_name].language != "ST":
            raise ValueError("PROGRAM MAIN harus menggunakan Structured Text (ST)")
        self._compile_duts()
        for _name, source in self.project.gvls.items():
            values, types = parse_declarations(source)
            overlap = set(values) & set(self.gvl_values)
            if overlap: raise ValueError(f"GVL variable duplikat: {', '.join(sorted(overlap))}")
            self._apply_dut_defaults(values, types)
            self.gvl_values.update(values); self.gvl_types.update(types)
        # LD POUs remain saved in the project tree, but are not sent through
        # the ST parser until the Ladder compiler is implemented.
        for name, pou in self.project.pous.items():
            if pou.language == "LD":
                self.skipped_pous.append(name)
                continue
            # Older project files may contain an empty LD_Main PROGRAM that
            # was created before the POU language selector existed. Keep it
            # in the project tree, but do not pass that empty placeholder to
            # the ST parser. A real ST POU must have a valid ST header.
            has_st_header = re.search(
                r"(?im)^\s*(PROGRAM|FUNCTION_BLOCK|FUNCTION)\s+[A-Za-z_][A-Za-z0-9_]*",
                strip_comments(pou.source),
            )
            if name.casefold().startswith("ld_") and not has_st_header:
                self.skipped_pous.append(name)
                continue
            self.pou_meta[name] = self._compile_pou(pou)

        known_pou_types = {name.casefold(): name for name in self.pou_meta}
        known_dut_types = {name.casefold(): name for name in self.dut_types}
        known_builtin_types = {name.casefold() for name in BUILTIN_TYPES}

        for pou_name, meta in self.pou_meta.items():
            for variable, type_name in meta["types"].items():
                folded_type = type_name.casefold()
                if (folded_type not in known_builtin_types
                        and folded_type not in known_pou_types
                        and folded_type not in known_dut_types):
                    raise ValueError(f"Tipe tidak dikenal pada {pou_name}.{variable}: {type_name}")
                if folded_type in known_pou_types:
                    canonical = known_pou_types[folded_type]
                    if self.project.pous[canonical].pou_type != "FUNCTION_BLOCK":
                        raise ValueError(f"{variable}: {type_name} bukan FUNCTION_BLOCK")
        self._apply_dut_defaults(self.gvl_values, self.gvl_types)
        return self

    def _apply_dut_defaults(self, values, types):
        dut_lookup = {name.casefold(): definition for name, definition in self.dut_types.items()}
        for variable, type_name in types.items():
            dut = dut_lookup.get(type_name.casefold())
            if not dut: continue
            if dut["kind"] == "STRUCT": values[variable] = dict(dut["fields"])
            elif dut["kind"] == "ENUM": values[variable] = dut["values"][0]
            elif dut["kind"] == "ALIAS": values[variable] = default_value(dut["base"])

    def _compile_duts(self):
        for name, source in self.project.duts.items():
            text = strip_comments(source)
            if not re.search(rf"(?is)\bTYPE\s+{re.escape(name)}\s*:", text):
                raise ValueError(f"DUT {name}: header TYPE tidak ditemukan")
            struct = re.search(r"(?is)\bSTRUCT\b(.*?)\bEND_STRUCT\b", text)
            if struct:
                fields = {}
                for raw in struct.group(1).split(";"):
                    line = raw.strip()
                    if not line: continue
                    item = re.fullmatch(rf"({IDENT})\s*:\s*({IDENT})(?:\s*:=\s*(.+))?", line, re.I)
                    if not item: raise ValueError(f"DUT {name}: field tidak valid: {line}")
                    field_name, field_type, initial = item.groups()
                    fields[field_name] = parse_literal(initial) if initial else default_value(field_type)
                self.dut_types[name] = {"kind": "STRUCT", "fields": fields}
            elif re.search(r"(?is):\s*\(.*?\)", text):
                enum_match = re.search(r"(?is):\s*\((.*?)\)\s*;", text)
                enum_values = [part.strip() for part in enum_match.group(1).split(",") if part.strip()]
                if not enum_values or any(not re.fullmatch(IDENT, item) for item in enum_values):
                    raise ValueError(f"DUT {name}: daftar ENUM tidak valid")
                self.dut_types[name] = {"kind": "ENUM", "fields": {item: item for item in enum_values}, "values": enum_values}
            elif re.search(r"(?is):\s*(BOOL|REAL|LREAL|INT|DINT|UINT|UDINT|STRING)\s*;", text):
                alias = re.search(r"(?is):\s*(BOOL|REAL|LREAL|INT|DINT|UINT|UDINT|STRING)\s*;", text).group(1).upper()
                self.dut_types[name] = {"kind": "ALIAS", "fields": {}, "base": alias}
            else:
                raise ValueError(f"DUT {name}: gunakan STRUCT, ENUM, atau alias tipe dasar")

    def _compile_pou(self, pou: POU):
        source = strip_comments(pou.source)
        header = re.search(r"(?im)^\s*(PROGRAM|FUNCTION_BLOCK|FUNCTION)\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s*:\s*([A-Za-z_][A-Za-z0-9_]*))?", source)
        if not header: raise ValueError(f"POU {pou.name}: header tidak ditemukan")
        kind, declared_name, return_type = header.groups()
        if declared_name.casefold() != pou.name.casefold() or kind.upper() != pou.pou_type:
            raise ValueError(f"Header source POU {pou.name} tidak cocok dengan project tree")
        values, types = parse_declarations(source)
        if pou.pou_type == "FUNCTION":
            values.setdefault(pou.name, default_value(return_type or "REAL"))
            types.setdefault(pou.name, (return_type or "REAL").upper())
        self._apply_dut_defaults(values, types)
        return {"pou": pou, "values": values, "types": types,
                "statements": parse_statements(source), "return_type": return_type}


class ProjectRuntime:
    def __init__(self, scan_period_ms: int = 50):
        self.scan_period_ms = max(1, int(scan_period_ms))
        self.project = None
        self.compiler = None
        self.running = False
        self.outputs = {}
        self.variables = {}
        self.instances = {}
        self._last_scan = None
        self.scan_count = 0
        self.scan_duration_ms = 0.0
        self.scan_interval_ms = 0.0
        self.last_scan_timestamp = None
        self.execution_trace = []
        self.trace_scan_count = 0

    def load(self, project: PLCProject):
        compiler = ProjectCompiler(project).compile()
        self.project, self.compiler = project, compiler
        self.outputs = {}
        self.variables = dict(compiler.gvl_values)
        self.instances = {}
        for name, meta in compiler.pou_meta.items():
            if meta["pou"].pou_type == "PROGRAM":
                self.instances[name] = {"locals": dict(meta["values"]), "types": dict(meta["types"]), "fb": {}, "timer": {}, "edge": {}}
        self._last_scan = None
        self.scan_count = 0
        self.scan_duration_ms = 0.0
        self.scan_interval_ms = 0.0
        self.last_scan_timestamp = None
        self.execution_trace = []
        self.trace_scan_count = 0
        return sum(len(meta["statements"]) for meta in compiler.pou_meta.values())

    def scan(self, read_input: Callable[[str], Any]):
        if not self.running or not self.compiler: return {}
        now = time.monotonic()
        started = time.perf_counter()
        self.scan_interval_ms = (
            0.0 if self._last_scan is None
            else max(0.0, (now - self._last_scan) * 1000.0)
        )
        dt = 0.0 if self._last_scan is None else min(max(now - self._last_scan, 0.0), 1.0)
        self._last_scan = now
        main_name = self.compiler.main_name
        main_state = self.instances[main_name]
        context = dict(self.variables)
        context.update(main_state["locals"])
        self.execution_trace = []
        self._execute_pou(main_name, context, main_state, read_input, dt, instance_path=main_name)
        for name in self.compiler.gvl_values:
            self.variables[name] = context.get(name, self.variables.get(name))
        for name in self.compiler.pou_meta[main_name]["values"]:
            main_state["locals"][name] = context.get(name, main_state["locals"].get(name))
        self.scan_count += 1
        self.trace_scan_count = self.scan_count
        self.scan_duration_ms = (time.perf_counter() - started) * 1000.0
        self.last_scan_timestamp = now
        return dict(self.outputs)

    @staticmethod
    def _display_value(value):
        if isinstance(value, bool):
            return "TRUE" if value else "FALSE"
        if isinstance(value, float):
            return f"{value:.3f}".rstrip("0").rstrip(".")
        if value is None:
            return "-"
        return str(value)

    def watch_snapshot(self):
        """Return a stable, flattened snapshot for the online Watch window."""
        rows = []

        def add(name, type_name, value, scope):
            rows.append({
                "name": str(name),
                "type": str(type_name or "VAR"),
                "value": self._display_value(value),
                "raw_value": value,
                "scope": str(scope),
            })

        def timer_rows(prefix, timer_name, memory, scope):
            base = f"{prefix}.{timer_name}" if prefix else timer_name
            preset = float(memory.get("preset", 0.0))
            elapsed = min(max(float(memory.get("elapsed", 0.0)), 0.0), preset) if preset > 0 else max(float(memory.get("elapsed", 0.0)), 0.0)
            remaining = max(0.0, preset - elapsed)
            add(f"{base}.IN", "BOOL", bool(memory.get("input", False)), scope)
            add(f"{base}.PT", "TIME", f"T#{preset:.3f}S", scope)
            add(f"{base}.ET", "TIME", f"T#{elapsed:.3f}S", scope)
            add(f"{base}.REMAINING", "TIME", f"T#{remaining:.3f}S", scope)
            add(f"{base}.Q", "BOOL", bool(memory.get("q", False)), scope)

        def walk_state(prefix, state, scope):
            if not state:
                return
            types = state.get("types", {})
            locals_ = state.get("locals", {})
            for variable, value in locals_.items():
                type_name = types.get(variable, "VAR")
                full_name = f"{prefix}.{variable}" if prefix else variable
                if str(type_name).upper() in {"TON", "TOF", "TP", "R_TRIG", "F_TRIG"}:
                    # Built-in stateful FBs are represented from their runtime
                    # memory below, rather than from the source-level placeholder.
                    continue
                fb_type = self.compiler.resolve_pou_name(type_name) if self.compiler else None
                if fb_type and fb_type in self.compiler.pou_meta:
                    # The persistent FB instance state is traversed below.
                    continue
                if isinstance(value, dict):
                    for field_name, field_value in value.items():
                        add(f"{full_name}.{field_name}", "FIELD", field_value, scope)
                else:
                    add(full_name, type_name, value, scope)

            for timer_name, memory in state.get("timer", {}).items():
                timer_rows(prefix, timer_name, memory, scope)

            for trigger_name, memory in state.get("edge", {}).items():
                base = f"{prefix}.{trigger_name}" if prefix else trigger_name
                add(f"{base}.CLK", "BOOL", bool(memory.get("clk", False)), scope)
                add(f"{base}.Q", "BOOL", bool(memory.get("q", False)), scope)

            for instance_name, child_state in state.get("fb", {}).items():
                child_prefix = f"{prefix}.{instance_name}" if prefix else instance_name
                walk_state(child_prefix, child_state, scope)

        for name, value in self.variables.items():
            type_name = self.compiler.gvl_types.get(name, "GVL") if self.compiler else "GVL"
            if isinstance(value, dict):
                for field_name, field_value in value.items():
                    add(f"{name}.{field_name}", "FIELD", field_value, "GVL")
            else:
                add(name, type_name, value, "GVL")

        for pou_name, state in self.instances.items():
            walk_state(pou_name, state, "POU")

        for address, value in sorted(self.outputs.items()):
            add(address, "BOOL", bool(value), "OUTPUT")

        return rows

    def runtime_metrics(self):
        return {
            "running": bool(self.running),
            "scan_count": int(self.scan_count),
            "scan_period_ms": float(self.scan_period_ms),
            "scan_interval_ms": float(self.scan_interval_ms),
            "scan_duration_ms": float(self.scan_duration_ms),
        }

    def _trace(self, pou_name, instance_path, statement, state, annotation="", result=None):
        self.execution_trace.append({
            "pou": pou_name,
            "instance_path": instance_path,
            "line": int(statement.line_no),
            "kind": statement.kind,
            "state": state,
            "annotation": str(annotation or ""),
            "result": result,
            "scan": self.scan_count + 1,
        })

    def _execute_pou(self, pou_name, context, state, read_input, dt, instance_path=None):
        instance_path = instance_path or pou_name
        active, branch_taken = [True], []
        for statement in self.compiler.pou_meta[pou_name]["statements"]:
            if statement.kind == "IF":
                parent = all(active)
                result = bool(self._eval(statement.expression, context, state, read_input, dt)) if parent else False
                active.append(parent and result)
                branch_taken.append(parent and result)
                trace_state = "CONDITION_TRUE" if parent and result else "CONDITION_FALSE" if parent else "SKIPPED"
                self._trace(pou_name, instance_path, statement, trace_state,
                            f"IF {statement.expression} => {'TRUE' if parent and result else 'FALSE' if parent else 'NOT EVALUATED'}", result if parent else None)
            elif statement.kind == "ELSE":
                if len(active) <= 1: raise ValueError("ELSE tanpa IF")
                parent_active = all(active[:-1])
                selected = parent_active and not branch_taken[-1]
                active[-1] = selected
                self._trace(pou_name, instance_path, statement, "BRANCH_ACTIVE" if selected else "SKIPPED",
                            f"ELSE => {'ACTIVE' if selected else 'SKIPPED'}")
            elif statement.kind == "END_IF":
                if len(active) <= 1: raise ValueError("END_IF tanpa IF")
                self._trace(pou_name, instance_path, statement, "STRUCTURE", "END_IF")
                active.pop(); branch_taken.pop()
            elif statement.kind == "RETURN":
                self._trace(pou_name, instance_path, statement, "EXECUTED", "RETURN")
                return
            elif all(active) and statement.kind == "ASSIGN":
                value = self._eval(statement.expression, context, state, read_input, dt)
                self._assign(statement.target, value, context)
                self._trace(pou_name, instance_path, statement, "EXECUTED",
                            f"{statement.target} = {self._display_value(value)}", value)
            elif all(active) and statement.kind == "CALL":
                self._call(statement, context, state, read_input, dt, instance_path)
                called_value = context.get(statement.target)
                annotation = self._format_call_annotation(statement.target, called_value)
                self._trace(pou_name, instance_path, statement, "EXECUTED", annotation)
            else:
                self._trace(pou_name, instance_path, statement, "SKIPPED", "BRANCH SKIPPED")

    @staticmethod
    def _format_call_annotation(target, value):
        if isinstance(value, dict):
            if {"Q", "ET", "PT", "REMAINING"}.issubset(value):
                return (f"{target}: Q={'TRUE' if value.get('Q') else 'FALSE'} "
                        f"ET={float(value.get('ET', 0.0)):.2f}s / "
                        f"PT={float(value.get('PT', 0.0)):.2f}s "
                        f"REMAINING={float(value.get('REMAINING', 0.0)):.2f}s")
            values = ", ".join(f"{key}={ProjectRuntime._display_value(item)}" for key, item in value.items() if not isinstance(item, dict))
            return f"{target}: {values}" if values else f"{target}: UPDATED"
        return f"{target}: {ProjectRuntime._display_value(value)}"

    def _call(self, statement, context, state, read_input, dt, instance_path=""):
        arguments = {}
        for raw in statement.arguments:
            if ":=" not in raw: raise ValueError(f"Gunakan named argument pada FB call: {raw}")
            name, expression = raw.split(":=", 1)
            arguments[name.strip()] = self._eval(expression.strip(), context, state, read_input, dt)
        instance_name = statement.target
        type_name = state.get("types", {}).get(instance_name)
        if not type_name: raise ValueError(f"Instance belum dideklarasikan: {instance_name}")
        builtin_type = type_name.upper()
        if builtin_type in {"TON", "TOF", "TP"}:
            context[instance_name] = self._timer(instance_name, builtin_type, arguments, state, dt)
            return
        if builtin_type in {"R_TRIG", "F_TRIG"}:
            context[instance_name] = self._edge_trigger(instance_name, builtin_type, arguments, state)
            return
        canonical_type = self.compiler.resolve_pou_name(type_name)
        meta = self.compiler.pou_meta.get(canonical_type) if canonical_type else None
        if not meta or meta["pou"].pou_type != "FUNCTION_BLOCK":
            raise ValueError(f"{type_name} bukan FUNCTION_BLOCK yang valid")
        fb_state = state["fb"].setdefault(instance_name, {
            "locals": dict(meta["values"]), "types": dict(meta["types"]), "fb": {}, "timer": {}, "edge": {}
        })
        fb_context = dict(fb_state["locals"])
        fb_context.update(arguments)
        child_path = f"{instance_path}.{instance_name}" if instance_path else instance_name
        self._execute_pou(canonical_type, fb_context, fb_state, read_input, dt, instance_path=child_path)
        fb_state["locals"].update(fb_context)
        context[instance_name] = dict(fb_context)

    def _edge_trigger(self, name, kind, args, state):
        """Evaluate IEC-style rising/falling edge detector for one scan.

        R_TRIG.Q is TRUE for exactly the scan in which CLK changes FALSE->TRUE.
        F_TRIG.Q is TRUE for exactly the scan in which CLK changes TRUE->FALSE.
        Each declared FB instance owns independent previous-input memory.
        """
        memory = state.setdefault("edge", {}).setdefault(
            name,
            {"previous": False, "clk": False, "q": False, "kind": kind},
        )
        clk = bool(args.get("CLK", False))
        previous = bool(memory.get("previous", False))
        if kind == "R_TRIG":
            pulse = clk and not previous
        else:  # F_TRIG
            pulse = (not clk) and previous
        memory["clk"] = clk
        memory["q"] = bool(pulse)
        memory["previous"] = clk
        memory["kind"] = kind
        return {"CLK": clk, "Q": bool(pulse)}

    def _timer(self, name, kind, args, state, dt):
        memory = state["timer"].setdefault(
            name,
            {"elapsed": 0.0, "q": False, "previous": False,
             "preset": 0.0, "input": False, "kind": kind},
        )
        inp = bool(args.get("IN", False)); preset = parse_time(args.get("PT", "T#0S"))
        memory["preset"] = preset
        memory["input"] = inp
        memory["kind"] = kind
        previous = memory["previous"]
        if kind == "TON":
            memory["elapsed"] = memory["elapsed"] + dt if inp else 0.0
            memory["q"] = inp and memory["elapsed"] >= preset
        elif kind == "TOF":
            if inp: memory["elapsed"] = 0.0; memory["q"] = True
            elif previous: memory["elapsed"] = 0.0; memory["q"] = True
            elif memory["q"]:
                memory["elapsed"] += dt; memory["q"] = memory["elapsed"] < preset
            else: memory["q"] = False
        else:  # TP
            if inp and not previous: memory["elapsed"] = 0.0; memory["q"] = True
            elif memory["q"]:
                memory["elapsed"] += dt; memory["q"] = memory["elapsed"] < preset
        memory["previous"] = inp
        elapsed = min(max(float(memory["elapsed"]), 0.0), preset) if preset > 0 else max(float(memory["elapsed"]), 0.0)
        return {
            "IN": inp,
            "Q": bool(memory["q"]),
            "PT": preset,
            "ET": elapsed,
            "REMAINING": max(0.0, preset - elapsed),
        }

    def _eval(self, expression, context, state, read_input, dt):
        safe, io_map = replace_io_tokens(expression)
        for key, address in io_map.items():
            context[key] = bool(read_input(address)) if address.startswith("%I.") else bool(self.outputs.get(address, False))
        tree = ast.parse(normalise_expression(safe), mode="eval")
        env = dict(context)
        for dut_name, dut in self.compiler.dut_types.items():
            if dut["kind"] == "ENUM": env[dut_name] = dict(dut["fields"])
        for name, meta in self.compiler.pou_meta.items():
            if meta["pou"].pou_type == "FUNCTION":
                env[name] = lambda *args, __name=name, **kwargs: self._call_function(__name, args, kwargs, read_input, dt)
                env[name.upper()] = env[name]
        return self._safe_eval(tree.body, env)

    def _call_function(self, name, positional, named, read_input, dt):
        canonical_name = self.compiler.resolve_pou_name(name) or name
        meta = self.compiler.pou_meta[canonical_name]
        context = dict(self.variables)
        context.update(meta["values"])
        input_names = [n for n in context if self._is_var_kind(canonical_name, n, "VAR_INPUT")]
        for variable, value in zip(input_names, positional): context[variable] = value
        context.update(named)
        state = {"locals": context, "types": dict(meta["types"]), "fb": {}, "timer": {}, "edge": {}}
        self._execute_pou(canonical_name, context, state, read_input, dt)
        return context.get(name, default_value(meta["return_type"] or "REAL"))

    def _is_var_kind(self, pou_name, variable, kind):
        source = self.compiler.pou_meta[pou_name]["pou"].source
        for block in re.finditer(rf"(?is)\b{kind}\b(.*?)\bEND_VAR\b", source):
            if re.search(rf"\b{re.escape(variable)}\s*:", block.group(1), re.I): return True
        return False

    def _safe_eval(self, node, env):
        if isinstance(node, ast.Constant): return node.value
        if isinstance(node, ast.Name): return env.get(node.id, False)
        if isinstance(node, ast.Attribute):
            base = self._safe_eval(node.value, env)
            return base.get(node.attr, False) if isinstance(base, dict) else getattr(base, node.attr, False)
        if isinstance(node, ast.Call):
            function = env.get(node.func.id)
            if not callable(function): raise ValueError(f"FUNCTION tidak ditemukan: {node.func.id}")
            args = [self._safe_eval(arg, env) for arg in node.args]
            kwargs = {item.arg: self._safe_eval(item.value, env) for item in node.keywords}
            return function(*args, **kwargs)
        if isinstance(node, ast.BoolOp):
            values = [bool(self._safe_eval(value, env)) for value in node.values]
            return all(values) if isinstance(node.op, ast.And) else any(values)
        if isinstance(node, ast.UnaryOp):
            value = self._safe_eval(node.operand, env)
            if isinstance(node.op, ast.Not): return not value
            if isinstance(node.op, ast.USub): return -value
            if isinstance(node.op, ast.UAdd): return +value
        if isinstance(node, ast.Compare):
            left = self._safe_eval(node.left, env)
            for op, right_node in zip(node.ops, node.comparators):
                right = self._safe_eval(right_node, env)
                valid = (left == right if isinstance(op, ast.Eq) else left != right if isinstance(op, ast.NotEq) else left < right if isinstance(op, ast.Lt) else left <= right if isinstance(op, ast.LtE) else left > right if isinstance(op, ast.Gt) else left >= right)
                if not valid: return False
                left = right
            return True
        if isinstance(node, ast.BinOp):
            left, right = self._safe_eval(node.left, env), self._safe_eval(node.right, env)
            if isinstance(node.op, ast.Add): return left + right
            if isinstance(node.op, ast.Sub): return left - right
            if isinstance(node.op, ast.Mult): return left * right
            if isinstance(node.op, ast.Div): return left / right
            if isinstance(node.op, ast.Mod): return left % right
        raise ValueError(f"Ekspresi tidak didukung: {type(node).__name__}")

    def _assign(self, target, value, context):
        if target.upper().startswith("%Q."):
            self.outputs[target.upper()] = bool(value)
            return
        parts = target.split(".")
        if len(parts) == 1:
            context[target] = value
            return
        current = context.setdefault(parts[0], {})
        for part in parts[1:-1]: current = current.setdefault(part, {})
        current[parts[-1]] = value
