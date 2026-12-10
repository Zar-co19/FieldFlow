
"""FieldFlow cyclic Structured Text runtime.

Supported subset:
- PROGRAM / END_PROGRAM
- VAR: BOOL, REAL, INT, TON, TOF, TP
- Assignment and IF / THEN / ELSE / END_IF
- Boolean logic, comparisons and arithmetic
- TON / TOF / TP timer instances
- TIME literals: T#3S, T#500MS, T#1M30S
- Timer outputs: Timer_1.Q and Timer_1.ET

ET is exposed in seconds in this prototype.
This is not yet a complete IEC 61131-3 compiler.
"""

import ast
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app.runtime.io_address import parse_absolute_io_address


TIMER_TYPES = {"TON", "TOF", "TP"}

SCALAR_DEFAULTS = {
    "BOOL": False,
    "REAL": 0.0,
    "LREAL": 0.0,
    "INT": 0,
    "DINT": 0,
    "UINT": 0,
    "UDINT": 0,
}


@dataclass
class Instruction:
    op: str
    target: str = ""
    expression: str = ""
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class TimerState:
    """State for one independent timer instance."""

    kind: str
    q: bool = False
    et: float = 0.0
    started_at: float | None = None
    previous_in: bool = False

    @property
    def Q(self):
        return self.q

    @property
    def ET(self):
        return self.et

    def update(self, signal, preset_seconds, now):
        preset = max(0.0, float(preset_seconds))
        signal = bool(signal)

        if self.kind == "TON":

            if not signal:
                self.q = False
                self.et = 0.0
                self.started_at = None

            else:
                if self.started_at is None:
                    self.started_at = now

                self.et = max(0.0, now - self.started_at)
                self.q = self.et >= preset

                if self.q:
                    self.et = preset

        elif self.kind == "TOF":

            if signal:
                self.q = True
                self.et = 0.0
                self.started_at = None

            elif self.previous_in:
                self.started_at = now
                self.et = 0.0
                self.q = preset > 0.0

            elif self.started_at is not None and self.q:
                self.et = max(0.0, now - self.started_at)

                if self.et >= preset:
                    self.et = preset
                    self.q = False
                    self.started_at = None

            else:
                self.q = False
                self.et = 0.0
                self.started_at = None

        elif self.kind == "TP":

            # Start pulse only on rising edge.
            if signal and not self.previous_in and self.started_at is None:
                self.started_at = now
                self.et = 0.0
                self.q = preset > 0.0

            if self.started_at is not None:
                self.et = max(0.0, now - self.started_at)

                if self.et >= preset:
                    self.et = preset
                    self.q = False
                    self.started_at = None

            if self.started_at is None and not self.q:
                self.et = 0.0

        else:
            raise ValueError(f"Unknown timer type: {self.kind}")

        self.previous_in = signal


def _strip_comments(source):
    source = re.sub(r"\(\*.*?\*\)", "", source, flags=re.S)
    source = re.sub(r"//[^\n]*", "", source)
    return source


def _parse_time_literal(value):
    """Convert IEC TIME literal into seconds."""

    text = value.strip().upper()

    match = re.fullmatch(r"(?:T|TIME)#(.+)", text)

    if not match:
        raise ValueError(
            f"Invalid TIME literal: {value}. "
            "Example: T#3S or T#500MS"
        )

    body = match.group(1)

    pattern = re.compile(r"(\d+(?:\.\d+)?)(MS|D|H|M|S)")

    factors = {
        "MS": 0.001,
        "S": 1.0,
        "M": 60.0,
        "H": 3600.0,
        "D": 86400.0,
    }

    position = 0
    total = 0.0

    for part in pattern.finditer(body):

        if part.start() != position:
            raise ValueError(f"Invalid TIME literal: {value}")

        total += float(part.group(1)) * factors[part.group(2)]
        position = part.end()

    if position != len(body) or position == 0:
        raise ValueError(f"Invalid TIME literal: {value}")

    return total


def _normalise_expr(expr):
    value = expr.strip().rstrip(";")

    value = re.sub(r"\bTRUE\b", "True", value, flags=re.I)
    value = re.sub(r"\bFALSE\b", "False", value, flags=re.I)
    value = re.sub(r"\bAND\b", "and", value, flags=re.I)
    value = re.sub(r"\bOR\b", "or", value, flags=re.I)
    value = re.sub(r"\bNOT\b", "not", value, flags=re.I)

    value = value.replace("<>", "!=")

    value = re.sub(
        r"(?<![<>=!])=(?!=)",
        "==",
        value
    )

    return value


def _validate_expression(expr):
    safe = re.sub(
        r"%[IQ]\.0x[0-9a-fA-F]{1,2}\.[0-7]",
        "IO_VALUE",
        expr
    )

    safe = _normalise_expr(safe)

    try:
        tree = ast.parse(safe, mode="eval")
    except SyntaxError as exc:
        raise ValueError(
            f"Invalid ST expression: {expr}"
        ) from exc

    allowed = (
        ast.Expression,
        ast.BoolOp,
        ast.And,
        ast.Or,
        ast.UnaryOp,
        ast.Not,
        ast.Compare,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
        ast.Name,
        ast.Constant,
        ast.Load,
        ast.BinOp,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Mod,
        ast.USub,
        ast.UAdd,
        ast.Attribute,
    )

    for node in ast.walk(tree):

        if not isinstance(node, allowed):
            raise ValueError(
                f"Unsupported expression: {type(node).__name__}"
            )

        if isinstance(node, ast.Attribute):
            if node.attr not in {"Q", "ET"}:
                raise ValueError(
                    f"Unsupported timer attribute: {node.attr}"
                )

    return tree


def _extract_declarations(text):
    declarations = {}

    def replace_block(match):

        block = match.group(1)

        for raw in block.split(";"):

            declaration = raw.strip()

            if not declaration:
                continue

            item = re.fullmatch(
                r"([A-Za-z_][A-Za-z0-9_]*)\s*:\s*"
                r"([A-Za-z_][A-Za-z0-9_]*)"
                r"(?:\s*:=\s*(.+))?",
                declaration,
                flags=re.S
            )

            if not item:
                raise ValueError(
                    f"Invalid VAR declaration: {declaration}"
                )

            name = item.group(1)
            type_name = item.group(2).upper()

            if name in declarations:
                raise ValueError(
                    f"Duplicate variable: {name}"
                )

            if (
                type_name not in TIMER_TYPES
                and type_name not in SCALAR_DEFAULTS
            ):
                raise ValueError(
                    f"Unsupported variable type: {type_name}"
                )

            declarations[name] = type_name

        return "\n"

    cleaned = re.sub(
        r"\bVAR\b(.*?)\bEND_VAR\b",
        replace_block,
        text,
        flags=re.I | re.S
    )

    return cleaned, declarations


def _split_call_arguments(raw):
    result = {}

    for part in raw.split(","):

        if not part.strip():
            continue

        if ":=" not in part:
            raise ValueError(
                f"Invalid timer parameter: {part}"
            )

        name, value = part.split(":=", 1)

        key = name.strip().upper()

        if key not in {"IN", "PT"}:
            raise ValueError(
                f"Unsupported timer parameter: {key}"
            )

        if key in result:
            raise ValueError(
                f"Duplicate timer parameter: {key}"
            )

        result[key] = value.strip()

    if "IN" not in result or "PT" not in result:
        raise ValueError(
            "Timer call requires IN and PT"
        )

    return result


def compile_st(source):

    text = _strip_comments(source)

    text, declarations = _extract_declarations(text)

    text = re.sub(
        r"(?im)^\s*PROGRAM\s+[A-Za-z_][A-Za-z0-9_]*\s*$",
        "",
        text
    )

    text = re.sub(
        r"(?im)^\s*END_PROGRAM\s*$",
        "",
        text
    )

    instructions = []

    for name, type_name in declarations.items():
        instructions.append(
            Instruction("DECLARE", name, type_name)
        )

    tokens = re.findall(
        r"(?is)\s*(IF\b.*?\bTHEN\b|ELSE\b|END_IF\s*;?|[^;]+;)",
        text
    )

    for raw in tokens:

        stmt = raw.strip()
        upper = stmt.upper().rstrip(";").strip()

        if not stmt:
            continue

        if upper.startswith("IF "):

            condition = re.sub(
                r"(?is)^IF\s+|\s+THEN$",
                "",
                stmt
            ).strip()

            if not condition:
                raise ValueError("IF requires a condition")

            _validate_expression(condition)

            instructions.append(
                Instruction("IF", expression=condition)
            )

            continue

        if upper == "ELSE":
            instructions.append(Instruction("ELSE"))
            continue

        if upper == "END_IF":
            instructions.append(Instruction("END_IF"))
            continue

        # Timer invocation:
        # Timer_1(IN := Start_Button, PT := T#3S);

        call = re.fullmatch(
            r"([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*;",
            stmt,
            flags=re.S
        )

        if call:

            instance = call.group(1)
            args = _split_call_arguments(call.group(2))

            _validate_expression(args["IN"])

            preset = _parse_time_literal(args["PT"])

            instructions.append(
                Instruction(
                    "TIMER_CALL",
                    target=instance,
                    arguments={
                        "in": args["IN"],
                        "pt_seconds": preset
                    }
                )
            )

            continue

        if ":=" in stmt:

            left, right = stmt.rstrip(";").split(":=", 1)

            target = left.strip()

            if target.startswith("%"):

                address = parse_absolute_io_address(target)

                if address.area != "Q":
                    raise ValueError(
                        "Assignment target must be output %Q"
                    )

                target = address.canonical

            elif not re.fullmatch(
                r"[A-Za-z_][A-Za-z0-9_]*",
                target
            ):
                raise ValueError(
                    f"Invalid assignment target: {target}"
                )

            expression = right.strip()

            _validate_expression(expression)

            instructions.append(
                Instruction(
                    "ASSIGN",
                    target,
                    expression
                )
            )

            continue

        if upper:
            raise ValueError(
                f"Unsupported ST statement: {stmt[:100]}"
            )

    # Validate IF / END_IF structure.

    depth = 0

    for ins in instructions:

        if ins.op == "IF":
            depth += 1

        elif ins.op == "END_IF":

            depth -= 1

            if depth < 0:
                raise ValueError("END_IF without IF")

    if depth:
        raise ValueError(
            "IF block is missing END_IF"
        )

    # Validate timer instance declarations.

    declared_timers = {
        name: kind
        for name, kind in declarations.items()
        if kind in TIMER_TYPES
    }

    for ins in instructions:

        if ins.op == "TIMER_CALL":

            if ins.target not in declared_timers:
                raise ValueError(
                    f"Timer '{ins.target}' must be declared "
                    "as TON, TOF or TP"
                )

    return instructions


def evaluate_expression(expr, variables, read_input):

    def replace_address(match):

        address = parse_absolute_io_address(
            match.group(0)
        )

        return (
            "True"
            if bool(read_input(address.canonical))
            else "False"
        )

    expr = re.sub(
        r"%[IQ]\.0x[0-9a-fA-F]{1,2}\.[0-7]",
        replace_address,
        expr
    )

    tree = _validate_expression(expr)

    return _safe_eval(tree.body, variables)


def _safe_eval(node, env):

    if isinstance(node, ast.Constant):
        return node.value

    if isinstance(node, ast.Name):
        return env.get(node.id, False)

    if isinstance(node, ast.Attribute):

        owner = _safe_eval(node.value, env)

        if isinstance(owner, TimerState):

            if node.attr == "Q":
                return owner.Q

            if node.attr == "ET":
                return owner.ET

        raise ValueError(
            "Only timer Q and ET attributes are allowed"
        )

    if isinstance(node, ast.BoolOp):

        values = [
            _safe_eval(value, env)
            for value in node.values
        ]

        if isinstance(node.op, ast.And):
            return all(values)

        return any(values)

    if isinstance(node, ast.UnaryOp):

        value = _safe_eval(node.operand, env)

        if isinstance(node.op, ast.Not):
            return not value

        if isinstance(node.op, ast.USub):
            return -value

        if isinstance(node.op, ast.UAdd):
            return +value

    if isinstance(node, ast.Compare):

        left = _safe_eval(node.left, env)

        for operator, comparator in zip(
            node.ops,
            node.comparators
        ):

            right = _safe_eval(comparator, env)

            if isinstance(operator, ast.Eq):
                ok = left == right

            elif isinstance(operator, ast.NotEq):
                ok = left != right

            elif isinstance(operator, ast.Lt):
                ok = left < right

            elif isinstance(operator, ast.LtE):
                ok = left <= right

            elif isinstance(operator, ast.Gt):
                ok = left > right

            else:
                ok = left >= right

            if not ok:
                return False

            left = right

        return True

    if isinstance(node, ast.BinOp):

        left = _safe_eval(node.left, env)
        right = _safe_eval(node.right, env)

        if isinstance(node.op, ast.Add):
            return left + right

        if isinstance(node.op, ast.Sub):
            return left - right

        if isinstance(node.op, ast.Mult):
            return left * right

        if isinstance(node.op, ast.Div):
            return left / right

        if isinstance(node.op, ast.Mod):
            return left % right

    raise ValueError(
        "Expression cannot be evaluated"
    )


class PLCProgramRuntime:

    def __init__(self, clock=None):

        self.instructions = []
        self.variables = {}
        self.outputs = {}
        self.running = False

        # Monotonic clock prevents wall-clock adjustments
        # from changing timer behavior.
        self._clock = clock or time.monotonic

        self.timer_instances = {}

    def load(self, source):

        instructions = compile_st(source)

        variables = {}
        timers = {}

        for ins in instructions:

            if ins.op != "DECLARE":
                continue

            type_name = ins.expression.upper()

            if type_name in TIMER_TYPES:

                timer = TimerState(type_name)

                timers[ins.target] = timer
                variables[ins.target] = timer

            else:

                variables[ins.target] = (
                    SCALAR_DEFAULTS[type_name]
                )

        self.instructions = instructions
        self.variables = variables
        self.outputs = {}
        self.timer_instances = timers
        self.running = False

        return sum(
            1
            for ins in instructions
            if ins.op != "DECLARE"
        )

    def scan(self, read_input):

        if not self.running:
            return {}

        now = self._clock()

        active = [True]
        branch_taken = []

        for ins in self.instructions:

            if ins.op == "DECLARE":
                continue

            if ins.op == "IF":

                parent_active = all(active)

                condition = (
                    bool(
                        evaluate_expression(
                            ins.expression,
                            self.variables,
                            read_input
                        )
                    )
                    if parent_active
                    else False
                )

                active.append(
                    parent_active and condition
                )

                branch_taken.append(
                    parent_active and condition
                )

            elif ins.op == "ELSE":

                if len(active) <= 1:
                    raise ValueError(
                        "ELSE without IF"
                    )

                parent_active = all(active[:-1])

                active[-1] = (
                    parent_active and not branch_taken[-1]
                )

            elif ins.op == "END_IF":

                if len(active) <= 1:
                    raise ValueError(
                        "END_IF without IF"
                    )

                active.pop()
                branch_taken.pop()

            elif ins.op == "TIMER_CALL" and all(active):

                timer = self.timer_instances[ins.target]

                signal = bool(
                    evaluate_expression(
                        ins.arguments["in"],
                        self.variables,
                        read_input
                    )
                )

                timer.update(
                    signal,
                    ins.arguments["pt_seconds"],
                    now
                )

            elif ins.op == "ASSIGN" and all(active):

                value = evaluate_expression(
                    ins.expression,
                    self.variables,
                    read_input
                )

                if ins.target.startswith("%Q."):

                    self.outputs[ins.target] = bool(value)

                else:

                    self.variables[ins.target] = value

        return dict(self.outputs)
