"""FPP formatter: walks the CST and produces formatted FPP source.

Formatting rules match fprime-python-model's FppWriter and the reference
Scala fpp-format tool, with the addition of preserving # comments.
"""

from typing import List, Optional

from fpp_format import cst

INDENT = "  "  # 2 spaces, matching FppWriter convention


def _indent(text: str, level: int) -> str:
    prefix = INDENT * level
    return prefix + text


def _indent_lines(lines: List[str], level: int) -> List[str]:
    return [_indent(line, level) if line.strip() else "" for line in lines]


class Formatter:
    def __init__(self):
        self._indent = 0

    def format(self, tu: cst.TransUnit) -> str:
        lines = self._format_members(tu.members, top_level=True)
        for c in tu.trailing_comments:
            lines.append(c.text)
        # Ensure trailing newline
        text = "\n".join(lines)
        if text and not text.endswith("\n"):
            text += "\n"
        return text

    def _format_members(self, members: List[cst.Member], top_level: bool = False) -> List[str]:
        result: List[str] = []
        for i, member in enumerate(members):
            member_lines = self._format_member(member)
            if i > 0 and member_lines:
                result.append("")
            result.extend(member_lines)
        return result

    def _format_member(self, member: cst.Member) -> List[str]:
        lines: List[str] = []

        # Leading comments
        for c in member.leading_comments:
            lines.append(self._i(c.text))

        # Pre-annotations
        for a in member.annotations.pre:
            lines.append(self._i(f"@ {a.text}"))

        # The member body
        body_lines = self._format_body(member)

        # Post-annotations: attach to last line of body
        if member.annotations.post and body_lines:
            post_text = " ".join(f"@< {a.text}" for a in member.annotations.post)
            body_lines[-1] = body_lines[-1] + " " + post_text
        elif member.annotations.post:
            for a in member.annotations.post:
                body_lines.append(self._i(f"@< {a.text}"))

        lines.extend(body_lines)
        return lines

    def _format_body(self, member: cst.Member) -> List[str]:
        if isinstance(member, cst.DefModule):
            return self._format_def_module(member)
        if isinstance(member, cst.DefComponent):
            return self._format_def_component(member)
        if isinstance(member, cst.DefInterface):
            return self._format_def_interface(member)
        if isinstance(member, cst.DefConstant):
            return self._format_def_constant(member)
        if isinstance(member, cst.DefAbsType):
            return self._format_def_abs_type(member)
        if isinstance(member, cst.DefAliasType):
            return self._format_def_alias_type(member)
        if isinstance(member, cst.DefArray):
            return self._format_def_array(member)
        if isinstance(member, cst.DefStruct):
            return self._format_def_struct(member)
        if isinstance(member, cst.DefEnum):
            return self._format_def_enum(member)
        if isinstance(member, cst.DefPort):
            return self._format_def_port(member)
        if isinstance(member, cst.DefComponentInstance):
            return self._format_def_component_instance(member)
        if isinstance(member, cst.DefTopology):
            return self._format_def_topology(member)
        if isinstance(member, cst.DefStateMachine):
            return self._format_def_state_machine(member)
        if isinstance(member, cst.DefState):
            return self._format_def_state(member)
        if isinstance(member, cst.DefAction):
            return self._format_def_action(member)
        if isinstance(member, cst.DefGuard):
            return self._format_def_guard(member)
        if isinstance(member, cst.DefSignal):
            return self._format_def_signal(member)
        if isinstance(member, cst.DefChoice):
            return self._format_def_choice(member)
        if isinstance(member, cst.SpecCommand):
            return self._format_spec_command(member)
        if isinstance(member, cst.SpecEvent):
            return self._format_spec_event(member)
        if isinstance(member, cst.SpecTlmChannel):
            return self._format_spec_tlm_channel(member)
        if isinstance(member, cst.SpecParam):
            return self._format_spec_param(member)
        if isinstance(member, cst.SpecGeneralPortInstance):
            return self._format_spec_general_port(member)
        if isinstance(member, cst.SpecSpecialPortInstance):
            return self._format_spec_special_port(member)
        if isinstance(member, cst.SpecInternalPort):
            return self._format_spec_internal_port(member)
        if isinstance(member, cst.SpecInclude):
            return [self._i(f'include "{member.file}"')]
        if isinstance(member, cst.SpecLoc):
            return self._format_spec_loc(member)
        if isinstance(member, cst.SpecContainer):
            return self._format_spec_container(member)
        if isinstance(member, cst.SpecRecord):
            return self._format_spec_record(member)
        if isinstance(member, cst.SpecPortMatching):
            return [self._i(f"match {member.port1} with {member.port2}")]
        if isinstance(member, cst.SpecTlmPackets):
            return self._format_tlm_packets(member)
        if isinstance(member, cst.TlmPacket):
            return self._format_tlm_packet(member)
        if isinstance(member, cst.SpecConnectionGraph):
            return self._format_spec_connection_graph(member)
        if isinstance(member, cst.SpecImport):
            return [self._i(f"import {member.interface}")]
        if isinstance(member, cst.SpecTopologyPortAssign):
            return [self._i(f"port {member.port_name} = {member.endpoint}")]
        if isinstance(member, cst.SpecTopologyInstance):
            prefix = f"{member.visibility} " if member.visibility else ""
            return [self._i(f"{prefix}instance {member.instance}")]
        if isinstance(member, cst.SpecStateMachineInstance):
            return self._format_spec_sm_instance(member)
        if isinstance(member, cst.SpecTransition):
            return self._format_spec_transition(member)
        if isinstance(member, cst.SpecInitialTransition):
            return self._format_spec_initial_transition(member)
        if isinstance(member, cst.SpecEntry):
            return self._format_spec_entry(member)
        if isinstance(member, cst.SpecExit):
            return self._format_spec_exit(member)
        assert False, f"Unhandled member type: {type(member).__name__}"

    # --- Indentation helpers ---

    def _i(self, text: str) -> str:
        return _indent(text, self._indent)

    def _enter(self):
        self._indent += 1

    def _leave(self):
        self._indent -= 1

    # --- Expression formatting ---

    def _fmt_expr(self, expr: cst.Expr) -> str:
        if isinstance(expr, cst.ExprLiteral):
            return expr.text
        if isinstance(expr, cst.ExprIdent):
            return expr.name
        if isinstance(expr, cst.ExprDot):
            return f"{self._fmt_expr(expr.left)}.{expr.right}"
        if isinstance(expr, cst.ExprBinop):
            return f"{self._fmt_expr(expr.left)} {expr.op} {self._fmt_expr(expr.right)}"
        if isinstance(expr, cst.ExprUnop):
            return f"{expr.op}{self._fmt_expr(expr.operand)}"
        if isinstance(expr, cst.ExprParen):
            return f"({self._fmt_expr(expr.inner)})"
        if isinstance(expr, cst.ExprIndex):
            return f"{self._fmt_expr(expr.base)}[{self._fmt_expr(expr.index)}]"
        if isinstance(expr, cst.ExprArray):
            elements = ", ".join(self._fmt_expr(e) for e in expr.elements)
            return f"[{elements}]"
        if isinstance(expr, cst.ExprStruct):
            members = ", ".join(
                f"{m.name} = {self._fmt_expr(m.value)}" for m in expr.members
            )
            return f"{{ {members} }}"
        if isinstance(expr, cst.ExprSizeof):
            return f"sizeof({self._fmt_type_name(expr.type_name)})"
        assert False, f"Unhandled expr type: {type(expr).__name__}"

    def _fmt_expr_multiline(self, expr: cst.Expr, col: int) -> List[str]:
        """Format an expression, potentially multi-line for struct literals.

        col is the starting column (for alignment of multi-line struct exprs).
        Returns a list of strings (lines).
        """
        if isinstance(expr, cst.ExprStruct):
            return self._fmt_struct_expr_multiline(expr, col)
        if isinstance(expr, cst.ExprUnop) and isinstance(expr.operand, cst.ExprDot):
            inner = expr.operand
            if isinstance(inner.left, cst.ExprStruct):
                # e.g. -{x=1, y=2}.member
                struct_lines = self._fmt_struct_expr_multiline(inner.left, col + 1)
                suffix = f".{inner.right}"
                # Check for further binary operations on the outer expression
                # Actually, unop wraps the postfix expr, but this is -struct.member
                # We need to be smarter. For now, handle the simpler form.
                if len(struct_lines) == 1:
                    return [f"{expr.op}{struct_lines[0]}{suffix}"]
                else:
                    lines = [f"{expr.op}{struct_lines[0]}"]
                    for line in struct_lines[1:-1]:
                        lines.append(line)
                    lines.append(f"{struct_lines[-1]}{suffix}")
                    return lines
            # Check if unop contains a deeper postfix chain
            inner_lines = self._fmt_expr_multiline(expr.operand, col + 1)
            if len(inner_lines) == 1:
                return [f"{expr.op}{inner_lines[0]}"]
            else:
                lines = [f"{expr.op}{inner_lines[0]}"]
                lines.extend(inner_lines[1:])
                return lines
        if isinstance(expr, cst.ExprBinop):
            left_lines = self._fmt_expr_multiline(expr.left, col)
            right_str = self._fmt_expr(expr.right)
            if len(left_lines) == 1:
                return [f"{left_lines[0]} {expr.op} {right_str}"]
            else:
                left_lines[-1] += f" {expr.op} {right_str}"
                return left_lines
        if isinstance(expr, cst.ExprUnop):
            inner_lines = self._fmt_expr_multiline(expr.operand, col + 1)
            if len(inner_lines) == 1:
                return [f"{expr.op}{inner_lines[0]}"]
            else:
                lines = [f"{expr.op}{inner_lines[0]}"]
                lines.extend(inner_lines[1:])
                return lines
        # Default: single line
        return [self._fmt_expr(expr)]

    def _fmt_struct_expr_multiline(self, expr: cst.ExprStruct, col: int) -> List[str]:
        """Format a struct expression with multi-line layout when it has members.

        col is the column position of the '{' character.
        Members are indented to col + 2 (past '{' + one space).
        Closing '}' aligns at col.
        """
        if not expr.members:
            return ["{}"]
        pad = " " * (col + 2)
        close_pad = " " * col
        lines = ["{"]
        for m in expr.members:
            lines.append(f"{pad}{m.name} = {self._fmt_expr(m.value)}")
        lines.append(f"{close_pad}" + "}")
        return lines

    def _fmt_type_name(self, tn: cst.TypeName) -> str:
        if isinstance(tn, cst.TypeNamePrimitive):
            return tn.text
        if isinstance(tn, cst.TypeNameString):
            if tn.size is not None:
                return f"string size {self._fmt_expr(tn.size)}"
            return "string"
        if isinstance(tn, cst.TypeNameQualIdent):
            return str(tn.name)
        assert False, f"Unhandled type name: {type(tn).__name__}"

    # --- Formal parameter list ---

    def _fmt_params(self, params: List[cst.FormalParam], prefix_len: int) -> List[str]:
        """Format a formal parameter list.

        prefix_len is the column width of the text before '(' (including indentation).
        Multi-line params are aligned to the column after '('.
        """
        if not params:
            return []

        # Always use multi-line format for params (matches fpp-format reference)
        # Multi-line format
        # ( is at column prefix_len
        # Params are indented to column prefix_len + 2 (past '(' + one space)
        # ) aligns at column prefix_len
        paren_col = prefix_len
        param_pad = " " * (paren_col + 2)
        close_pad = " " * paren_col

        lines = ["("]
        for p in params:
            for a in p.annotations.pre:
                lines.append(f"{param_pad}@ {a.text}")
            ref = "ref " if p.kind == "ref" else ""
            param_str = f"{ref}{p.name}: {self._fmt_type_name(p.type_name)}"
            if p.annotations.post:
                post = " ".join(f"@< {a.text}" for a in p.annotations.post)
                param_str += " " + post
            lines.append(f"{param_pad}{param_str}")

        lines.append(f"{close_pad})")
        return lines

    def _fmt_params_inline(self, params: List[cst.FormalParam]) -> str:
        parts = []
        for p in params:
            ref = "ref " if p.kind == "ref" else ""
            parts.append(f"{ref}{p.name}: {self._fmt_type_name(p.type_name)}")
        if not parts:
            return ""
        return "(" + ", ".join(parts) + ")"

    # --- Definition formatters ---

    def _format_braced_body(self, keyword_line: str, members: List[cst.Member]) -> List[str]:
        lines = [self._i(keyword_line + " {")]
        lines.append("")
        self._enter()
        member_lines = self._format_members(members)
        lines.extend(member_lines)
        self._leave()
        lines.append("")
        lines.append(self._i("}"))
        return lines

    def _format_def_module(self, m: cst.DefModule) -> List[str]:
        return self._format_braced_body(f"module {m.name}", m.members)

    def _format_def_component(self, m: cst.DefComponent) -> List[str]:
        return self._format_braced_body(f"{m.kind} component {m.name}", m.members)

    def _format_def_interface(self, m: cst.DefInterface) -> List[str]:
        return self._format_braced_body(f"interface {m.name}", m.members)

    def _format_def_constant(self, m: cst.DefConstant) -> List[str]:
        prefix = "dictionary " if m.is_dictionary else ""
        # For complex expressions involving struct literals, use multi-line format
        expr_prefix = f"{prefix}constant {m.name} = "
        col = len(INDENT * self._indent) + len(expr_prefix)
        expr_lines = self._fmt_expr_multiline(m.value, col)
        if len(expr_lines) == 1:
            return [self._i(f"{expr_prefix}{expr_lines[0]}")]
        else:
            lines = [self._i(f"{expr_prefix}{expr_lines[0]}")]
            lines.extend(expr_lines[1:])
            return lines

    def _format_def_abs_type(self, m: cst.DefAbsType) -> List[str]:
        return [self._i(f"type {m.name}")]

    def _format_def_alias_type(self, m: cst.DefAliasType) -> List[str]:
        prefix = "dictionary " if m.is_dictionary else ""
        return [self._i(f"{prefix}type {m.name} = {self._fmt_type_name(m.type_name)}")]

    def _format_def_array(self, m: cst.DefArray) -> List[str]:
        prefix = "dictionary " if m.is_dictionary else ""
        text = f"{prefix}array {m.name} = [{self._fmt_expr(m.size)}] {self._fmt_type_name(m.element_type)}"
        if m.default is not None:
            text += f" default {self._fmt_expr(m.default)}"
        if m.format is not None:
            text += f' format "{m.format}"'
        return [self._i(text)]

    def _format_def_struct(self, m: cst.DefStruct) -> List[str]:
        prefix = "dictionary " if m.is_dictionary else ""
        lines = [self._i(f"{prefix}struct {m.name} {{")]
        self._enter()
        for sm in m.members:
            for c in sm.leading_comments:
                lines.append(self._i(c.text))
            for a in sm.annotations.pre:
                lines.append(self._i(f"@ {a.text}"))

            text = f"{sm.name}:"
            if sm.size is not None:
                text += f" [{self._fmt_expr(sm.size)}]"
            text += f" {self._fmt_type_name(sm.type_name)}"
            if sm.format is not None:
                text += f' format "{sm.format}"'

            if sm.annotations.post:
                post = " ".join(f"@< {a.text}" for a in sm.annotations.post)
                text += " " + post

            lines.append(self._i(text))
        self._leave()
        line = self._i("}")
        if m.default is not None:
            line += f" default {self._fmt_expr(m.default)}"
        lines.append(line)
        return lines

    def _format_def_enum(self, m: cst.DefEnum) -> List[str]:
        prefix = "dictionary " if m.is_dictionary else ""
        header = f"{prefix}enum {m.name}"
        if m.type_name is not None:
            header += f": {self._fmt_type_name(m.type_name)}"

        lines = [self._i(header + " {")]
        self._enter()
        for ec in m.constants:
            for c in ec.leading_comments:
                lines.append(self._i(c.text))
            for a in ec.annotations.pre:
                lines.append(self._i(f"@ {a.text}"))
            text = ec.name
            if ec.value is not None:
                text += f" = {self._fmt_expr(ec.value)}"
            if ec.annotations.post:
                post = " ".join(f"@< {a.text}" for a in ec.annotations.post)
                text += " " + post
            lines.append(self._i(text))
        self._leave()
        close = self._i("}")
        if m.default is not None:
            close += f" default {self._fmt_expr(m.default)}"
        lines.append(close)
        return lines

    def _format_def_port(self, m: cst.DefPort) -> List[str]:
        prefix = f"port {m.name}"
        result = self._i(prefix)

        if m.params:
            param_lines = self._fmt_params(m.params, len(INDENT * self._indent) + len(prefix))
            if len(param_lines) == 1:
                result += param_lines[0]
            else:
                result += param_lines[0]  # "("
                all_lines = [result]
                all_lines.extend(self._i(l) if not l.startswith(" ") else l for l in param_lines[1:])
                if m.return_type is not None:
                    all_lines[-1] += f" -> {self._fmt_type_name(m.return_type)}"
                return all_lines

        if m.return_type is not None:
            result += f" -> {self._fmt_type_name(m.return_type)}"
        return [result]

    def _format_def_component_instance(self, m: cst.DefComponentInstance) -> List[str]:
        base = f"instance {m.name}: {m.component} base id {self._fmt_expr(m.base_id)}"

        continuations: List[str] = []
        if m.impl_type is not None:
            continuations.append(f'type "{m.impl_type}"')
        if m.file is not None:
            continuations.append(f'at "{m.file}"')
        if m.queue_size is not None:
            continuations.append(f"queue size {self._fmt_expr(m.queue_size)}")
        if m.stack_size is not None:
            continuations.append(f"stack size {self._fmt_expr(m.stack_size)}")
        if m.priority is not None:
            continuations.append(f"priority {self._fmt_expr(m.priority)}")
        if m.cpu is not None:
            continuations.append(f"cpu {self._fmt_expr(m.cpu)}")

        if not continuations and not m.init_specs:
            return [self._i(base)]

        lines = [self._i(base)]
        for cont in continuations:
            lines[-1] += " \\"
            lines.append(self._i(f"  {cont}"))

        if m.init_specs:
            lines[-1] += " \\"
            lines.append(self._i("  {"))
            self._enter()
            for spec in m.init_specs:
                for c in spec.leading_comments:
                    lines.append(self._i(f"  {c.text}"))
                for a in spec.annotations.pre:
                    lines.append(self._i(f"  @ {a.text}"))
                text = f"phase {self._fmt_expr(spec.phase)} \"{spec.code}\""
                if spec.annotations.post:
                    post = " ".join(f"@< {a.text}" for a in spec.annotations.post)
                    text += " " + post
                lines.append(self._i(f"  {text}"))
            self._leave()
            lines.append(self._i("  }"))

        return lines

    def _format_def_topology(self, m: cst.DefTopology) -> List[str]:
        if m.implements:
            lines = [self._i(f"topology {m.name} implements \\")]
            for qi in m.implements:
                lines.append(self._i(f"  {qi}"))
            lines.append(self._i("{"))
            lines.append("")
            self._enter()
            member_lines = self._format_members(m.members)
            lines.extend(member_lines)
            self._leave()
            lines.append("")
            lines.append(self._i("}"))
            return lines
        return self._format_braced_body(f"topology {m.name}", m.members)

    def _format_def_state_machine(self, m: cst.DefStateMachine) -> List[str]:
        if m.members is None:
            return [self._i(f"state machine {m.name}")]
        return self._format_braced_body(f"state machine {m.name}", m.members)

    def _format_def_state(self, m: cst.DefState) -> List[str]:
        if m.members is None:
            return [self._i(f"state {m.name}")]
        return self._format_braced_body(f"state {m.name}", m.members)

    def _format_def_action(self, m: cst.DefAction) -> List[str]:
        text = f"action {m.name}"
        if m.type_name is not None:
            text += f": {self._fmt_type_name(m.type_name)}"
        return [self._i(text)]

    def _format_def_guard(self, m: cst.DefGuard) -> List[str]:
        text = f"guard {m.name}"
        if m.type_name is not None:
            text += f": {self._fmt_type_name(m.type_name)}"
        return [self._i(text)]

    def _format_def_signal(self, m: cst.DefSignal) -> List[str]:
        text = f"signal {m.name}"
        if m.type_name is not None:
            text += f": {self._fmt_type_name(m.type_name)}"
        return [self._i(text)]

    def _format_def_choice(self, m: cst.DefChoice) -> List[str]:
        lines = [self._i(f"choice {m.name} {{")]
        self._enter()
        if_text = f"if {m.guard} {self._fmt_transition_expr(m.if_transition)}"
        lines.append(self._i(if_text))
        else_text = f"else {self._fmt_transition_expr(m.else_transition)}"
        lines.append(self._i(else_text))
        self._leave()
        lines.append(self._i("}"))
        return lines

    def _fmt_transition_expr(self, te: cst.TransitionExpr) -> str:
        parts: List[str] = []
        if te.actions:
            action_list = ", ".join(te.actions)
            parts.append(f"do {{ {action_list} }}")
        if te.target is not None:
            parts.append(f"enter {te.target}")
        return " ".join(parts)

    # --- Specifier formatters ---

    def _format_with_continuations(
        self, base: str, continuations: list
    ) -> List[str]:
        """Format a base line with continuation lines.

        Each continuation is either a string or a list of strings (for
        multi-line blocks like telemetry limits).
        """
        if not continuations:
            return [self._i(base)]
        lines = [self._i(base)]
        for cont in continuations:
            if isinstance(cont, list):
                # Multi-line block (e.g. telemetry limits)
                lines[-1] += " \\"
                # First line of block
                lines.append(self._i(f"  {cont[0]}"))
                # Inner lines
                for inner in cont[1:-1]:
                    lines.append(self._i(f"    {inner}"))
                # Closing brace
                lines.append(self._i(f"  {cont[-1]}"))
            else:
                lines[-1] += " \\"
                lines.append(self._i(f"  {cont}"))
        return lines

    def _format_spec_command(self, m: cst.SpecCommand) -> List[str]:
        prefix = f"{m.kind} command {m.name}"
        base_indent_len = len(INDENT * self._indent) + len(prefix)

        param_str = ""
        param_lines: List[str] = []
        if m.params:
            pl = self._fmt_params(m.params, base_indent_len)
            if len(pl) == 1:
                param_str = pl[0]
            else:
                param_lines = pl

        continuations: List[str] = []
        if m.opcode is not None:
            continuations.append(f"opcode {self._fmt_expr(m.opcode)}")
        if m.priority is not None:
            continuations.append(f"priority {self._fmt_expr(m.priority)}")
        if m.queue_full is not None:
            continuations.append(m.queue_full)

        if param_lines:
            # Multi-line params
            lines = [self._i(prefix) + param_lines[0]]
            for pl_line in param_lines[1:]:
                lines.append(pl_line)
            if continuations:
                lines[-1] += " \\"
                for i, cont in enumerate(continuations):
                    if i < len(continuations) - 1:
                        lines.append(self._i(f"  {cont} \\"))
                    else:
                        lines.append(self._i(f"  {cont}"))
            return lines
        else:
            base = prefix + param_str
            return self._format_with_continuations(base, continuations)

    def _format_spec_event(self, m: cst.SpecEvent) -> List[str]:
        prefix = f"event {m.name}"
        base_indent_len = len(INDENT * self._indent) + len(prefix)

        param_str = ""
        param_lines: List[str] = []
        if m.params:
            pl = self._fmt_params(m.params, base_indent_len)
            if len(pl) == 1:
                param_str = pl[0]
            else:
                param_lines = pl

        continuations: List[str] = []
        continuations.append(f"severity {m.severity}")
        if m.id is not None:
            continuations.append(f"id {self._fmt_expr(m.id)}")
        if m.format is not None:
            continuations.append(f'format "{m.format}"')
        if m.throttle is not None:
            throttle_str = f"throttle {self._fmt_expr(m.throttle)}"
            if m.throttle_every is not None:
                throttle_str += f" every {self._fmt_expr(m.throttle_every)}"
            continuations.append(throttle_str)

        if param_lines:
            lines = [self._i(prefix) + param_lines[0]]
            for pl_line in param_lines[1:]:
                lines.append(pl_line)
            if continuations:
                lines[-1] += " \\"
                for i, cont in enumerate(continuations):
                    if i < len(continuations) - 1:
                        lines.append(self._i(f"  {cont} \\"))
                    else:
                        lines.append(self._i(f"  {cont}"))
            return lines
        else:
            base = prefix + param_str
            return self._format_with_continuations(base, continuations)

    def _format_spec_tlm_channel(self, m: cst.SpecTlmChannel) -> List[str]:
        base = f"telemetry {m.name}: {self._fmt_type_name(m.type_name)}"

        if m.id is not None:
            base += f" id {self._fmt_expr(m.id)}"
        if m.update is not None:
            base += f" update {m.update}"

        continuations: list = []
        if m.format is not None:
            continuations.append(f'format "{m.format}"')
        if m.low is not None:
            limit_block = self._fmt_limits(m.low)
            limit_block[0] = "low " + limit_block[0]
            continuations.append(limit_block)
        if m.high is not None:
            limit_block = self._fmt_limits(m.high)
            limit_block[0] = "high " + limit_block[0]
            continuations.append(limit_block)

        return self._format_with_continuations(base, continuations)

    def _fmt_limits(self, limits: List[cst.TlmLimit]) -> List[str]:
        """Format telemetry limits as multi-line block.

        Returns a list of strings: ['{', 'red 0', 'orange 1', '}']
        No indentation included - the caller handles that.
        """
        result = ["{"]
        for lim in limits:
            result.append(f"{lim.color} {self._fmt_expr(lim.value)}")
        result.append("}")
        return result

    def _format_spec_param(self, m: cst.SpecParam) -> List[str]:
        ext = "external " if m.is_external else ""
        base = f"{ext}param {m.name}: {self._fmt_type_name(m.type_name)}"
        if m.default is not None:
            base += f" default {self._fmt_expr(m.default)}"
        if m.id is not None:
            base += f" id {self._fmt_expr(m.id)}"

        continuations: List[str] = []
        if m.set_opcode is not None:
            continuations.append(f"set opcode {self._fmt_expr(m.set_opcode)}")
        if m.save_opcode is not None:
            continuations.append(f"save opcode {self._fmt_expr(m.save_opcode)}")

        return self._format_with_continuations(base, continuations)

    def _format_spec_general_port(self, m: cst.SpecGeneralPortInstance) -> List[str]:
        base = f"{m.kind} port {m.name}:"
        if m.size is not None:
            base += f" [{self._fmt_expr(m.size)}]"
        if m.is_serial:
            base += " serial"
        elif m.port_type is not None:
            base += f" {m.port_type}"

        continuations: List[str] = []
        if m.priority is not None:
            continuations.append(f"priority {self._fmt_expr(m.priority)}")
        if m.queue_full is not None:
            continuations.append(m.queue_full)

        return self._format_with_continuations(base, continuations)

    def _format_spec_special_port(self, m: cst.SpecSpecialPortInstance) -> List[str]:
        prefix = ""
        if m.input_kind:
            prefix = f"{m.input_kind} "
        base = f"{prefix}{m.kind} port {m.name}"

        continuations: List[str] = []
        if m.priority is not None:
            continuations.append(f"priority {self._fmt_expr(m.priority)}")
        if m.queue_full is not None:
            continuations.append(m.queue_full)

        return self._format_with_continuations(base, continuations)

    def _format_spec_internal_port(self, m: cst.SpecInternalPort) -> List[str]:
        prefix = f"internal port {m.name}"
        base_indent_len = len(INDENT * self._indent) + len(prefix)

        param_str = ""
        param_lines: List[str] = []
        if m.params:
            pl = self._fmt_params(m.params, base_indent_len)
            if len(pl) == 1:
                param_str = pl[0]
            else:
                param_lines = pl

        continuations: List[str] = []
        if m.priority is not None:
            continuations.append(f"priority {self._fmt_expr(m.priority)}")
        if m.queue_full is not None:
            continuations.append(m.queue_full)

        if param_lines:
            lines = [self._i(prefix) + param_lines[0]]
            for pl_line in param_lines[1:]:
                lines.append(pl_line)
            if continuations:
                lines[-1] += " \\"
                for i, cont in enumerate(continuations):
                    if i < len(continuations) - 1:
                        lines.append(self._i(f"  {cont} \\"))
                    else:
                        lines.append(self._i(f"  {cont}"))
            return lines
        else:
            base = prefix + param_str
            return self._format_with_continuations(base, continuations)

    def _format_spec_loc(self, m: cst.SpecLoc) -> List[str]:
        prefix = "dictionary " if m.is_dictionary else ""
        return [self._i(f'{prefix}locate {m.kind} {m.symbol} at "{m.file}"')]

    def _format_spec_container(self, m: cst.SpecContainer) -> List[str]:
        text = f"product container {m.name}"
        if m.id is not None:
            text += f" id {self._fmt_expr(m.id)}"
        if m.default_priority is not None:
            text += f" default priority {self._fmt_expr(m.default_priority)}"
        return [self._i(text)]

    def _format_spec_record(self, m: cst.SpecRecord) -> List[str]:
        text = f"product record {m.name}: {self._fmt_type_name(m.record_type)}"
        if m.is_array:
            text += " array"
        if m.id is not None:
            text += f" id {self._fmt_expr(m.id)}"
        return [self._i(text)]

    def _format_spec_connection_graph(self, m: cst.SpecConnectionGraph) -> List[str]:
        if m.kind == "pattern":
            return self._format_pattern_graph(m)

        lines = [self._i(f"connections {m.name} {{")]
        self._enter()
        for conn in m.connections:
            text = ""
            if conn.is_unmatched:
                text = "unmatched "
            text += str(conn.from_port)
            if conn.from_index is not None:
                text += f"[{self._fmt_expr(conn.from_index)}]"
            text += " -> "
            text += str(conn.to_port)
            if conn.to_index is not None:
                text += f"[{self._fmt_expr(conn.to_index)}]"
            lines.append(self._i(text))
        self._leave()
        lines.append(self._i("}"))
        return lines

    def _format_pattern_graph(self, m: cst.SpecConnectionGraph) -> List[str]:
        if not m.targets:
            return [self._i(f"{m.pattern_kind} connections instance {m.name}")]
        lines = [self._i(f"{m.pattern_kind} connections instance {m.name} {{")]
        self._enter()
        for target in m.targets:
            lines.append(self._i(str(target)))
        self._leave()
        lines.append(self._i("}"))
        return lines

    def _format_spec_sm_instance(self, m: cst.SpecStateMachineInstance) -> List[str]:
        base = f"state machine instance {m.name}: {m.state_machine}"

        continuations: List[str] = []
        if m.priority is not None:
            continuations.append(f"priority {self._fmt_expr(m.priority)}")
        if m.queue_full is not None:
            continuations.append(m.queue_full)

        return self._format_with_continuations(base, continuations)

    def _format_tlm_packets(self, m: cst.SpecTlmPackets) -> List[str]:
        lines = self._format_braced_body(f"telemetry packets {m.name}", m.members)
        if m.omit:
            # Replace closing "}" with "} omit {"
            lines[-1] = lines[-1].rstrip() + " omit {"
            self._enter()
            for ch in m.omit:
                lines.append(self._i(str(ch)))
            self._leave()
            lines.append(self._i("}"))
        return lines

    def _format_tlm_packet(self, m: cst.TlmPacket) -> List[str]:
        header = f"packet {m.name}"
        if m.id is not None:
            header += f" id {self._fmt_expr(m.id)}"
        if m.group is not None:
            header += f" group {self._fmt_expr(m.group)}"

        lines = [self._i(header + " {")]
        self._enter()
        for mem in m.members:
            lines.append(self._i(str(mem.channel)))
        self._leave()
        lines.append(self._i("}"))
        return lines

    def _format_spec_transition(self, m: cst.SpecTransition) -> List[str]:
        base = f"on {m.signal}"
        if m.guard is not None:
            base += f" if {m.guard}"
        base += f" {self._fmt_transition_expr(m.target)}"
        return [self._i(base)]

    def _format_spec_initial_transition(self, m: cst.SpecInitialTransition) -> List[str]:
        return [self._i(f"initial {self._fmt_transition_expr(m.transition)}")]

    def _format_spec_entry(self, m: cst.SpecEntry) -> List[str]:
        if not m.actions:
            return [self._i("entry")]
        action_list = ", ".join(m.actions)
        return [self._i(f"entry do {{ {action_list} }}")]

    def _format_spec_exit(self, m: cst.SpecExit) -> List[str]:
        if not m.actions:
            return [self._i("exit")]
        action_list = ", ".join(m.actions)
        return [self._i(f"exit do {{ {action_list} }}")]


def format_source(source: str) -> str:
    from fpp_format.lexer import tokenize
    from fpp_format.parser import parse

    tokens = tokenize(source)
    tree = parse(tokens)
    formatter = Formatter()
    return formatter.format(tree)
