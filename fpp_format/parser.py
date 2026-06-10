"""Recursive descent parser for FPP that builds a CST preserving comments."""

from typing import List, Optional, Callable, TypeVar

from fpp_format.lexer import Token, TokenKind, NEWLINE_SUPPRESSORS
from fpp_format import cst

T = TypeVar("T")


class ParseError(Exception):
    def __init__(self, msg: str, token: Token):
        super().__init__(f"{token.line}:{token.col}: {msg}")
        self.token = token


class Parser:
    def __init__(self, tokens: List[Token]):
        self._tokens = tokens
        self._pos = 0
        self._pending_comments: List[cst.Comment] = []

    def _peek(self, offset: int = 0) -> Token:
        i = self._pos + offset
        if i >= len(self._tokens):
            return self._tokens[-1]  # EOF
        return self._tokens[i]

    def _advance(self) -> Token:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _at_end(self) -> bool:
        return self._peek().kind == TokenKind.EOF

    def _check(self, kind: TokenKind) -> bool:
        return self._peek().kind == kind

    def _match(self, *kinds: TokenKind) -> Optional[Token]:
        if self._peek().kind in kinds:
            return self._advance()
        return None

    def _expect(self, kind: TokenKind, msg: str = "") -> Token:
        tok = self._peek()
        if tok.kind != kind:
            if not msg:
                msg = f"Expected {kind.name}, got {tok.kind.name} ({tok.value!r})"
            raise ParseError(msg, tok)
        return self._advance()

    def _skip_eols(self):
        while self._check(TokenKind.EOL):
            self._advance()

    def _skip_eols_and_collect_comments(self) -> List[cst.Comment]:
        comments: List[cst.Comment] = []
        while self._peek().kind in (TokenKind.EOL, TokenKind.COMMENT):
            tok = self._advance()
            if tok.kind == TokenKind.COMMENT:
                comments.append(cst.Comment(text=tok.value, line=tok.line))
        return comments

    def _collect_annotations_and_comments(self) -> tuple:
        """Collect leading comments and pre-annotations before a definition."""
        comments: List[cst.Comment] = []
        pre_annotations: List[cst.Annotation] = []

        while True:
            kind = self._peek().kind
            if kind == TokenKind.EOL:
                self._advance()
                continue
            if kind == TokenKind.COMMENT:
                tok = self._advance()
                comments.append(cst.Comment(text=tok.value, line=tok.line))
                continue
            if kind == TokenKind.PRE_ANNOTATION:
                tok = self._advance()
                pre_annotations.append(cst.Annotation(text=tok.value, line=tok.line))
                continue
            break

        return comments, pre_annotations

    def _collect_post_annotations(self) -> List[cst.Annotation]:
        """Collect post-annotations after a definition.

        Post-annotations may appear on the same line or on subsequent lines.
        We skip EOLs to find them, but stop if we hit a non-annotation token.
        """
        post: List[cst.Annotation] = []
        while True:
            # Skip EOLs to look for post-annotations
            saved_pos = self._pos
            self._skip_eols()
            if self._check(TokenKind.POST_ANNOTATION):
                tok = self._advance()
                post.append(cst.Annotation(text=tok.value, line=tok.line))
            else:
                # No post-annotation found; restore position if we skipped EOLs
                # but only if we didn't find any post-annotations yet
                if not post:
                    self._pos = saved_pos
                break
        return post

    def _eat_eol_or_eof(self):
        """Consume the EOL (or EOF) that terminates a definition."""
        if self._check(TokenKind.EOL):
            self._advance()
        elif self._check(TokenKind.EOF):
            pass
        # Also skip additional blank lines
        while self._check(TokenKind.EOL):
            self._advance()

    # --- Expression parsing ---

    def _parse_expr(self) -> cst.Expr:
        return self._parse_add_expr()

    def _parse_add_expr(self) -> cst.Expr:
        left = self._parse_mul_expr()
        while self._peek().kind in (TokenKind.PLUS, TokenKind.MINUS):
            op_tok = self._advance()
            self._skip_eols()
            right = self._parse_mul_expr()
            left = cst.ExprBinop(left=left, op=op_tok.value, right=right)
        return left

    def _parse_mul_expr(self) -> cst.Expr:
        left = self._parse_unary_expr()
        while self._peek().kind in (TokenKind.STAR, TokenKind.SLASH):
            op_tok = self._advance()
            self._skip_eols()
            right = self._parse_unary_expr()
            left = cst.ExprBinop(left=left, op=op_tok.value, right=right)
        return left

    def _parse_unary_expr(self) -> cst.Expr:
        if self._check(TokenKind.MINUS):
            op = self._advance()
            self._skip_eols()
            operand = self._parse_postfix_expr()
            return cst.ExprUnop(op=op.value, operand=operand)
        return self._parse_postfix_expr()

    def _parse_postfix_expr(self) -> cst.Expr:
        """Parse a primary expression followed by optional postfix ops (.member, [index])."""
        result = self._parse_atom_expr()
        while True:
            if self._check(TokenKind.DOT):
                self._advance()
                next_tok = self._advance()
                result = cst.ExprDot(left=result, right=next_tok.value)
            elif self._check(TokenKind.LBRACKET):
                self._advance()
                self._skip_eols()
                index = self._parse_expr()
                self._skip_eols()
                self._expect(TokenKind.RBRACKET)
                result = cst.ExprIndex(base=result, index=index)
            else:
                break
        return result

    def _parse_atom_expr(self) -> cst.Expr:
        tok = self._peek()

        if tok.kind == TokenKind.LITERAL_INT:
            self._advance()
            return cst.ExprLiteral(text=tok.value)

        if tok.kind == TokenKind.LITERAL_FLOAT:
            self._advance()
            return cst.ExprLiteral(text=tok.value)

        if tok.kind == TokenKind.LITERAL_STRING:
            self._advance()
            return cst.ExprLiteral(text=f'"{tok.value}"')

        if tok.kind == TokenKind.KW_TRUE:
            self._advance()
            return cst.ExprLiteral(text="true")

        if tok.kind == TokenKind.KW_FALSE:
            self._advance()
            return cst.ExprLiteral(text="false")

        if tok.kind == TokenKind.KW_SIZEOF:
            self._advance()
            self._skip_eols()
            # sizeof may be followed by parenthesized type: sizeof(U32)
            # or bare type: sizeof U32
            if self._check(TokenKind.LPAREN):
                self._advance()  # (
                self._skip_eols()
                tn = self._parse_type_name()
                self._skip_eols()
                self._expect(TokenKind.RPAREN)
            else:
                tn = self._parse_type_name()
            return cst.ExprSizeof(type_name=tn)

        if tok.kind == TokenKind.LPAREN:
            self._advance()
            self._skip_eols()
            inner = self._parse_expr()
            self._skip_eols()
            self._expect(TokenKind.RPAREN)
            return cst.ExprParen(inner=inner)

        if tok.kind == TokenKind.LBRACKET:
            return self._parse_array_expr()

        if tok.kind == TokenKind.LBRACE:
            return self._parse_struct_expr()

        # Identifier
        if tok.kind == TokenKind.IDENTIFIER or tok.is_keyword():
            self._advance()
            return cst.ExprIdent(name=tok.value)

        raise ParseError(f"Expected expression, got {tok.kind.name} ({tok.value!r})", tok)

    def _parse_array_expr(self) -> cst.Expr:
        self._expect(TokenKind.LBRACKET)
        self._skip_eols()
        elements: List[cst.Expr] = []
        while not self._check(TokenKind.RBRACKET) and not self._at_end():
            elements.append(self._parse_expr())
            # Elements can be separated by commas or newlines
            self._match(TokenKind.COMMA)
            self._skip_eols()
        self._expect(TokenKind.RBRACKET)
        return cst.ExprArray(elements=elements)

    def _parse_struct_expr(self) -> cst.Expr:
        self._expect(TokenKind.LBRACE)
        self._skip_eols()
        members: List[cst.StructExprMember] = []
        while not self._check(TokenKind.RBRACE) and not self._at_end():
            name_tok = self._advance()
            name = name_tok.value
            self._skip_eols()
            self._expect(TokenKind.EQUALS)
            self._skip_eols()
            value = self._parse_expr()
            members.append(cst.StructExprMember(name=name, value=value))
            self._skip_eols()
            self._match(TokenKind.COMMA)
            self._skip_eols()
        self._expect(TokenKind.RBRACE)
        return cst.ExprStruct(members=members)

    # --- Type name parsing ---

    def _parse_type_name(self) -> cst.TypeName:
        tok = self._peek()

        # Primitive types
        primitive_kinds = {
            TokenKind.KW_U8, TokenKind.KW_U16, TokenKind.KW_U32, TokenKind.KW_U64,
            TokenKind.KW_I8, TokenKind.KW_I16, TokenKind.KW_I32, TokenKind.KW_I64,
            TokenKind.KW_F32, TokenKind.KW_F64,
            TokenKind.KW_BOOL,
        }

        if tok.kind in primitive_kinds:
            self._advance()
            return cst.TypeNamePrimitive(text=tok.value)

        if tok.kind == TokenKind.KW_STRING:
            self._advance()
            if self._check(TokenKind.KW_SIZE):
                self._advance()
                self._skip_eols()
                size = self._parse_expr()
                return cst.TypeNameString(size=size)
            return cst.TypeNameString()

        # Qualified identifier
        qi = self._parse_qual_ident()
        return cst.TypeNameQualIdent(name=qi)

    def _parse_qual_ident(self) -> cst.QualIdent:
        parts: List[str] = []
        tok = self._advance()
        parts.append(tok.value)
        while self._check(TokenKind.DOT):
            self._advance()
            self._skip_eols()
            tok = self._advance()
            parts.append(tok.value)
        return cst.QualIdent(parts=parts)

    def _parse_qual_ident_from_current(self) -> cst.QualIdent:
        """Parse a qualified ident without consuming the first token (already consumed)."""
        # Actually we need to start from the current position
        return self._parse_qual_ident()

    # --- Formal parameter list ---

    def _parse_formal_param_list(self) -> List[cst.FormalParam]:
        if not self._check(TokenKind.LPAREN):
            return []

        self._advance()  # (
        self._skip_eols()
        params: List[cst.FormalParam] = []

        while not self._check(TokenKind.RPAREN) and not self._at_end():
            # Collect annotations for this param
            comments, pre_ann = self._collect_annotations_and_comments()
            kind = None
            if self._check(TokenKind.KW_REF):
                self._advance()
                kind = "ref"

            name_tok = self._advance()
            name = name_tok.value
            self._skip_eols()
            self._expect(TokenKind.COLON)
            self._skip_eols()
            tn = self._parse_type_name()

            post_ann = self._collect_post_annotations()

            p = cst.FormalParam(
                kind=kind,
                name=name,
                type_name=tn,
                annotations=cst.Annotations(pre=pre_ann, post=post_ann),
            )
            params.append(p)
            self._skip_eols()
            self._match(TokenKind.COMMA)
            self._skip_eols()

        self._expect(TokenKind.RPAREN)
        return params

    # --- Member parsing (the core dispatch) ---

    def _parse_member(self) -> Optional[cst.Member]:
        """Parse a single member definition/specifier."""
        comments, pre_ann = self._collect_annotations_and_comments()
        if self._at_end():
            self._pending_comments = [cst.Comment(text=c.text, line=c.line) for c in comments]
            return None

        tok = self._peek()

        # Dictionary prefix
        is_dictionary = False
        if tok.kind == TokenKind.KW_DICTIONARY:
            is_dictionary = True
            self._advance()
            self._skip_eols()
            tok = self._peek()

        node = self._parse_member_body(is_dictionary)
        if node is None:
            return None

        node.leading_comments = comments
        node.annotations.pre = pre_ann

        # Collect post-annotations
        post = self._collect_post_annotations()
        node.annotations.post = post

        return node

    def _parse_member_body(self, is_dictionary: bool = False) -> Optional[cst.Node]:
        tok = self._peek()

        if tok.kind == TokenKind.KW_MODULE:
            return self._parse_def_module()
        if tok.kind in (TokenKind.KW_ACTIVE, TokenKind.KW_PASSIVE, TokenKind.KW_QUEUED):
            return self._parse_def_component()
        if tok.kind == TokenKind.KW_INTERFACE:
            return self._parse_def_interface()
        if tok.kind == TokenKind.KW_CONSTANT:
            return self._parse_def_constant(is_dictionary)
        if tok.kind == TokenKind.KW_TYPE:
            return self._parse_def_type(is_dictionary)
        if tok.kind == TokenKind.KW_ARRAY:
            return self._parse_def_array(is_dictionary)
        if tok.kind == TokenKind.KW_STRUCT:
            return self._parse_def_struct(is_dictionary)
        if tok.kind == TokenKind.KW_ENUM:
            return self._parse_def_enum(is_dictionary)
        if tok.kind == TokenKind.KW_PORT:
            # Peek ahead: port Name = QualIdent (topology port assignment)
            # vs port Name(...) (port definition)
            save = self._pos
            self._advance()  # port
            self._advance()  # name
            if self._check(TokenKind.EQUALS):
                self._pos = save
                return self._parse_topology_port_assign()
            self._pos = save
            return self._parse_def_port()
        if tok.kind == TokenKind.KW_INSTANCE:
            # Peek ahead to distinguish topology instance (instance Name)
            # from component instance definition (instance Name: Component ...)
            # Skip past 'instance' and the qualified ident to check for ':'
            save = self._pos
            self._advance()  # instance
            self._advance()  # name
            # Skip past qualified ident parts (name.name.name)
            while self._check(TokenKind.DOT):
                self._advance()  # .
                self._advance()  # next part
            has_colon = self._check(TokenKind.COLON)
            self._pos = save
            if has_colon:
                return self._parse_def_component_instance()
            else:
                return self._parse_topology_instance_bare()
        if tok.kind == TokenKind.KW_TOPOLOGY:
            return self._parse_def_topology()
        if tok.kind == TokenKind.KW_STATE:
            next_tok = self._peek(1)
            if next_tok.kind == TokenKind.KW_MACHINE:
                next2 = self._peek(2)
                if next2.kind == TokenKind.KW_INSTANCE:
                    return self._parse_spec_state_machine_instance()
                return self._parse_def_state_machine()
            return self._parse_def_state()
        if tok.kind == TokenKind.KW_ACTION:
            return self._parse_def_action()
        if tok.kind == TokenKind.KW_GUARD:
            return self._parse_def_guard()
        if tok.kind == TokenKind.KW_SIGNAL:
            return self._parse_def_signal()
        if tok.kind == TokenKind.KW_CHOICE:
            return self._parse_def_choice()

        # Specifiers
        if tok.kind == TokenKind.KW_ASYNC:
            return self._parse_async_spec()
        if tok.kind == TokenKind.KW_SYNC:
            return self._parse_sync_spec()
        if tok.kind == TokenKind.KW_GUARDED:
            return self._parse_guarded_spec()
        if tok.kind == TokenKind.KW_COMMAND:
            # command connections => patterned connection graph
            if self._peek(1).kind == TokenKind.KW_CONNECTIONS:
                return self._parse_pattern_connection("command")
            return self._parse_special_port()
        if tok.kind == TokenKind.KW_EVENT:
            # event connections => patterned connection graph
            if self._peek(1).kind == TokenKind.KW_CONNECTIONS:
                return self._parse_pattern_connection("event")
            # event port => special port; event Name(...) => event spec
            if self._peek(1).kind == TokenKind.KW_PORT:
                return self._parse_special_port()
            return self._parse_spec_event()
        if tok.kind == TokenKind.KW_TEXT:
            # text event connections => patterned connection graph
            if self._peek(1).kind == TokenKind.KW_EVENT and self._peek(2).kind == TokenKind.KW_CONNECTIONS:
                self._advance()  # text
                return self._parse_pattern_connection("text event")
            # text event port => special port
            return self._parse_special_port()
        if tok.kind == TokenKind.KW_TELEMETRY:
            if self._peek(1).kind == TokenKind.KW_CONNECTIONS:
                return self._parse_pattern_connection("telemetry")
            if self._peek(1).kind == TokenKind.KW_PORT:
                return self._parse_special_port()
            if self._peek(1).kind == TokenKind.KW_PACKETS:
                return self._parse_telemetry_packets()
            return self._parse_spec_tlm_channel()
        if tok.kind == TokenKind.KW_TIME:
            if self._peek(1).kind == TokenKind.KW_CONNECTIONS:
                return self._parse_pattern_connection("time")
            return self._parse_special_port()
        if tok.kind == TokenKind.KW_HEALTH:
            return self._parse_health_connection()
        if tok.kind in (TokenKind.KW_PARAM, TokenKind.KW_EXTERNAL):
            if tok.kind == TokenKind.KW_PARAM and self._peek(1).kind == TokenKind.KW_CONNECTIONS:
                return self._parse_pattern_connection("param")
            # param get port / param set port => special port
            # param Name: => param spec / external param Name: => param spec
            next1 = self._peek(1)
            if next1.kind in (TokenKind.KW_GET, TokenKind.KW_SET, TokenKind.KW_SAVE):
                # Check if this is param get/set port (special port) or param Name ... set opcode
                save = self._pos
                self._advance()  # param
                self._advance()  # get/set/save
                if self._check(TokenKind.KW_PORT):
                    self._pos = save
                    return self._parse_special_port()
                self._pos = save
            return self._parse_spec_param()
        if tok.kind == TokenKind.KW_OUTPUT:
            return self._parse_output_port()
        if tok.kind == TokenKind.KW_INTERNAL:
            return self._parse_spec_internal_port()
        if tok.kind == TokenKind.KW_INCLUDE:
            return self._parse_spec_include()
        if tok.kind == TokenKind.KW_LOCATE:
            return self._parse_spec_loc(is_dictionary)
        if tok.kind == TokenKind.KW_PRODUCT:
            return self._parse_product_spec()
        if tok.kind == TokenKind.KW_MATCH:
            return self._parse_spec_port_matching()
        if tok.kind == TokenKind.KW_CONNECTIONS:
            return self._parse_spec_connection_graph()
        if tok.kind == TokenKind.KW_IMPORT:
            return self._parse_spec_import_or_topology_import()
        if tok.kind == TokenKind.KW_HEALTH:
            return self._parse_health_connection()
        if tok.kind == TokenKind.KW_TEXT:
            return self._parse_special_port()
        if tok.kind == TokenKind.KW_TIME:
            return self._parse_special_port()
        if tok.kind == TokenKind.KW_INITIAL:
            return self._parse_spec_initial_transition()
        if tok.kind == TokenKind.KW_ENTRY:
            return self._parse_spec_entry()
        if tok.kind == TokenKind.KW_EXIT:
            return self._parse_spec_exit()
        if tok.kind == TokenKind.KW_ON:
            return self._parse_spec_transition()

        # Identifier-based members
        if tok.kind == TokenKind.IDENTIFIER and tok.value == "private":
            return self._parse_topology_instance("private")
        if tok.kind == TokenKind.KW_PACKET:
            return self._parse_tlm_packet()

        # Input port as general port spec
        if tok.kind == TokenKind.KW_INPUT:
            return self._parse_general_port("sync input")

        raise ParseError(
            f"Unexpected token at start of member: {tok.kind.name} ({tok.value!r})", tok
        )

    # --- Definition parsers ---

    def _parse_def_module(self) -> cst.DefModule:
        self._expect(TokenKind.KW_MODULE)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        members = self._parse_members_until_rbrace()
        return cst.DefModule(name=name_tok.value, members=members)

    def _parse_def_component(self) -> cst.DefComponent:
        kind_tok = self._advance()  # active/passive/queued
        self._expect(TokenKind.KW_COMPONENT)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        members = self._parse_members_until_rbrace()
        return cst.DefComponent(kind=kind_tok.value, name=name_tok.value, members=members)

    def _parse_def_interface(self) -> cst.DefInterface:
        self._expect(TokenKind.KW_INTERFACE)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        members = self._parse_members_until_rbrace()
        return cst.DefInterface(name=name_tok.value, members=members)

    def _parse_def_constant(self, is_dictionary: bool) -> cst.DefConstant:
        self._expect(TokenKind.KW_CONSTANT)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.EQUALS)
        self._skip_eols()
        value = self._parse_expr()
        return cst.DefConstant(name=name_tok.value, value=value, is_dictionary=is_dictionary)

    def _parse_def_type(self, is_dictionary: bool) -> cst.Node:
        self._expect(TokenKind.KW_TYPE)
        name_tok = self._advance()
        # Check if this is an alias (type X = Y) or abstract (type X)
        if self._match(TokenKind.EQUALS):
            self._skip_eols()
            tn = self._parse_type_name()
            return cst.DefAliasType(name=name_tok.value, type_name=tn, is_dictionary=is_dictionary)
        return cst.DefAbsType(name=name_tok.value)

    def _parse_def_array(self, is_dictionary: bool) -> cst.DefArray:
        self._expect(TokenKind.KW_ARRAY)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.EQUALS)
        self._skip_eols()
        self._expect(TokenKind.LBRACKET)
        self._skip_eols()
        size = self._parse_expr()
        self._skip_eols()
        self._expect(TokenKind.RBRACKET)
        self._skip_eols()
        elt_type = self._parse_type_name()

        default = None
        if self._match(TokenKind.KW_DEFAULT):
            self._skip_eols()
            default = self._parse_expr()

        fmt = None
        if self._match(TokenKind.KW_FORMAT):
            self._skip_eols()
            fmt_tok = self._expect(TokenKind.LITERAL_STRING)
            fmt = fmt_tok.value

        return cst.DefArray(
            name=name_tok.value, size=size, element_type=elt_type,
            default=default, format=fmt, is_dictionary=is_dictionary,
        )

    def _parse_def_struct(self, is_dictionary: bool) -> cst.DefStruct:
        self._expect(TokenKind.KW_STRUCT)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        self._skip_eols()

        members: List[cst.StructTypeMember] = []
        while not self._check(TokenKind.RBRACE) and not self._at_end():
            comments, pre_ann = self._collect_annotations_and_comments()
            if self._check(TokenKind.RBRACE):
                break
            m_name_tok = self._advance()
            m_name = m_name_tok.value
            self._skip_eols()
            self._expect(TokenKind.COLON)
            self._skip_eols()

            m_size = None
            if self._check(TokenKind.LBRACKET):
                self._advance()
                self._skip_eols()
                m_size = self._parse_expr()
                self._skip_eols()
                self._expect(TokenKind.RBRACKET)
                self._skip_eols()

            m_tn = self._parse_type_name()
            m_fmt = None
            if self._match(TokenKind.KW_FORMAT):
                self._skip_eols()
                fmt_tok = self._expect(TokenKind.LITERAL_STRING)
                m_fmt = fmt_tok.value

            post_ann = self._collect_post_annotations()

            members.append(cst.StructTypeMember(
                name=m_name, size=m_size, type_name=m_tn, format=m_fmt,
                annotations=cst.Annotations(pre=pre_ann, post=post_ann),
                leading_comments=comments,
            ))
            self._skip_eols()
            self._match(TokenKind.COMMA)
            self._skip_eols()

        self._expect(TokenKind.RBRACE)

        default = None
        if self._match(TokenKind.KW_DEFAULT):
            self._skip_eols()
            default = self._parse_expr()

        return cst.DefStruct(
            name=name_tok.value, members=members,
            default=default, is_dictionary=is_dictionary,
        )

    def _parse_def_enum(self, is_dictionary: bool) -> cst.DefEnum:
        self._expect(TokenKind.KW_ENUM)
        name_tok = self._advance()

        tn = None
        if self._match(TokenKind.COLON):
            self._skip_eols()
            tn = self._parse_type_name()

        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        self._skip_eols()

        constants: List[cst.DefEnumConstant] = []
        while not self._check(TokenKind.RBRACE) and not self._at_end():
            comments, pre_ann = self._collect_annotations_and_comments()
            if self._check(TokenKind.RBRACE):
                break
            c_name_tok = self._advance()
            c_value = None
            if self._match(TokenKind.EQUALS):
                self._skip_eols()
                c_value = self._parse_expr()

            post_ann = self._collect_post_annotations()

            constants.append(cst.DefEnumConstant(
                name=c_name_tok.value, value=c_value,
                annotations=cst.Annotations(pre=pre_ann, post=post_ann),
                leading_comments=comments,
            ))
            self._skip_eols()
            self._match(TokenKind.COMMA)
            self._skip_eols()

        self._expect(TokenKind.RBRACE)

        default = None
        if self._match(TokenKind.KW_DEFAULT):
            self._skip_eols()
            default = self._parse_expr()

        return cst.DefEnum(
            name=name_tok.value, type_name=tn, constants=constants,
            default=default, is_dictionary=is_dictionary,
        )

    def _parse_def_port(self) -> cst.DefPort:
        self._expect(TokenKind.KW_PORT)
        name_tok = self._advance()
        params = self._parse_formal_param_list()
        ret_type = None
        if self._match(TokenKind.RARROW):
            self._skip_eols()
            ret_type = self._parse_type_name()
        return cst.DefPort(name=name_tok.value, params=params, return_type=ret_type)

    def _parse_def_component_instance(self) -> cst.DefComponentInstance:
        self._expect(TokenKind.KW_INSTANCE)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.COLON)
        self._skip_eols()
        comp = self._parse_qual_ident()
        self._skip_eols()
        self._expect(TokenKind.KW_BASE)
        self._expect(TokenKind.KW_ID)
        self._skip_eols()
        base_id = self._parse_expr()

        impl_type = None
        file_path = None
        queue_size = None
        stack_size = None
        priority = None
        cpu = None
        init_specs: List[cst.SpecInit] = []

        # Parse optional trailing clauses
        while True:
            if self._match(TokenKind.KW_TYPE):
                self._skip_eols()
                t = self._expect(TokenKind.LITERAL_STRING)
                impl_type = t.value
            elif self._match(TokenKind.KW_AT):
                self._skip_eols()
                f = self._expect(TokenKind.LITERAL_STRING)
                file_path = f.value
            elif self._check(TokenKind.KW_QUEUE) and self._peek(1).kind == TokenKind.KW_SIZE:
                self._advance()  # queue
                self._advance()  # size
                self._skip_eols()
                queue_size = self._parse_expr()
            elif self._check(TokenKind.KW_STACK) and self._peek(1).kind == TokenKind.KW_SIZE:
                self._advance()
                self._advance()
                self._skip_eols()
                stack_size = self._parse_expr()
            elif self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._match(TokenKind.KW_CPU):
                self._skip_eols()
                cpu = self._parse_expr()
            elif self._check(TokenKind.LBRACE):
                self._advance()
                self._skip_eols()
                # Parse init specifiers
                while not self._check(TokenKind.RBRACE) and not self._at_end():
                    comments, pre_ann = self._collect_annotations_and_comments()
                    if self._check(TokenKind.RBRACE):
                        break
                    self._expect(TokenKind.KW_PHASE)
                    self._skip_eols()
                    phase = self._parse_expr()
                    self._skip_eols()
                    code_tok = self._expect(TokenKind.LITERAL_STRING)
                    post_ann = self._collect_post_annotations()
                    init_specs.append(cst.SpecInit(
                        phase=phase, code=code_tok.value,
                        annotations=cst.Annotations(pre=pre_ann, post=post_ann),
                        leading_comments=comments,
                    ))
                    self._skip_eols()
                self._expect(TokenKind.RBRACE)
                break
            else:
                break

        return cst.DefComponentInstance(
            name=name_tok.value, component=comp, base_id=base_id,
            impl_type=impl_type, file=file_path,
            queue_size=queue_size, stack_size=stack_size,
            priority=priority, cpu=cpu, init_specs=init_specs,
        )

    def _parse_def_topology(self) -> cst.DefTopology:
        self._expect(TokenKind.KW_TOPOLOGY)
        name_tok = self._advance()

        implements: List[cst.QualIdent] = []
        if self._match(TokenKind.KW_IMPLEMENTS):
            self._skip_eols()
            implements.append(self._parse_qual_ident())
            while True:
                self._match(TokenKind.COMMA)
                self._skip_eols()
                if self._check(TokenKind.LBRACE) or self._at_end():
                    break
                if self._check(TokenKind.IDENTIFIER):
                    implements.append(self._parse_qual_ident())
                else:
                    break

        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        members = self._parse_members_until_rbrace()
        return cst.DefTopology(name=name_tok.value, implements=implements, members=members)

    def _parse_def_state_machine(self) -> cst.DefStateMachine:
        self._expect(TokenKind.KW_STATE)
        self._expect(TokenKind.KW_MACHINE)
        name_tok = self._advance()
        if self._check(TokenKind.LBRACE) or (self._check(TokenKind.EOL) and self._peek_past_eols().kind == TokenKind.LBRACE):
            self._skip_eols()
            self._expect(TokenKind.LBRACE)
            members = self._parse_members_until_rbrace()
            return cst.DefStateMachine(name=name_tok.value, members=members)
        return cst.DefStateMachine(name=name_tok.value, members=None)

    def _parse_def_state(self) -> cst.DefState:
        self._expect(TokenKind.KW_STATE)
        name_tok = self._advance()
        if self._check(TokenKind.LBRACE) or (self._check(TokenKind.EOL) and self._peek_past_eols().kind == TokenKind.LBRACE):
            self._skip_eols()
            self._expect(TokenKind.LBRACE)
            members = self._parse_members_until_rbrace()
            return cst.DefState(name=name_tok.value, members=members)
        return cst.DefState(name=name_tok.value, members=None)

    def _parse_def_action(self) -> cst.DefAction:
        self._expect(TokenKind.KW_ACTION)
        name_tok = self._advance()
        tn = None
        if self._match(TokenKind.COLON):
            self._skip_eols()
            tn = self._parse_type_name()
        return cst.DefAction(name=name_tok.value, type_name=tn)

    def _parse_def_guard(self) -> cst.DefGuard:
        self._expect(TokenKind.KW_GUARD)
        name_tok = self._advance()
        tn = None
        if self._match(TokenKind.COLON):
            self._skip_eols()
            tn = self._parse_type_name()
        return cst.DefGuard(name=name_tok.value, type_name=tn)

    def _parse_def_signal(self) -> cst.DefSignal:
        self._expect(TokenKind.KW_SIGNAL)
        name_tok = self._advance()
        tn = None
        if self._match(TokenKind.COLON):
            self._skip_eols()
            tn = self._parse_type_name()
        return cst.DefSignal(name=name_tok.value, type_name=tn)

    def _parse_def_choice(self) -> cst.DefChoice:
        self._expect(TokenKind.KW_CHOICE)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        self._skip_eols()

        self._expect(TokenKind.KW_IF)
        guard_tok = self._advance()
        self._skip_eols()
        if_trans = self._parse_transition_expr()

        self._skip_eols()
        self._expect(TokenKind.KW_ELSE)
        self._skip_eols()
        else_trans = self._parse_transition_expr()

        self._skip_eols()
        self._expect(TokenKind.RBRACE)

        return cst.DefChoice(
            name=name_tok.value, guard=guard_tok.value,
            if_transition=if_trans, else_transition=else_trans,
        )

    def _parse_transition_expr(self) -> cst.TransitionExpr:
        actions: List[str] = []
        if self._match(TokenKind.KW_DO):
            self._skip_eols()
            self._expect(TokenKind.LBRACE)
            self._skip_eols()
            while not self._check(TokenKind.RBRACE) and not self._at_end():
                a_tok = self._advance()
                actions.append(a_tok.value)
                self._skip_eols()
            self._expect(TokenKind.RBRACE)

        self._skip_eols()
        target: Optional[cst.QualIdent] = None
        if self._match(TokenKind.KW_ENTER):
            self._skip_eols()
            target = self._parse_qual_ident()
        return cst.TransitionExpr(actions=actions, target=target)

    def _parse_spec_transition(self) -> cst.SpecTransition:
        """Parse: on <signal> [if <guard>] [do { actions }] enter <target>"""
        self._expect(TokenKind.KW_ON)
        signal_tok = self._advance()
        self._skip_eols()

        guard = None
        if self._match(TokenKind.KW_IF):
            guard_tok = self._advance()
            guard = guard_tok.value
            self._skip_eols()

        transition = self._parse_transition_expr()

        return cst.SpecTransition(
            signal=signal_tok.value,
            guard=guard,
            actions=transition.actions,
            target=transition,
        )

    # --- Specifier parsers ---

    def _parse_async_spec(self) -> cst.Node:
        self._expect(TokenKind.KW_ASYNC)
        if self._check(TokenKind.KW_COMMAND):
            return self._parse_command_spec("async")
        if self._check(TokenKind.KW_INPUT):
            return self._parse_general_port("async input")
        if self._check(TokenKind.KW_PRODUCT):
            self._advance()  # product
            if self._check(TokenKind.KW_RECV):
                return self._parse_special_port_with_prefix("async")
            # product recv port with async
            self._expect(TokenKind.KW_RECV)
            self._expect(TokenKind.KW_PORT)
            return self._parse_special_port_rest("async", "product recv")
        raise ParseError(f"Expected command/input/product after async", self._peek())

    def _parse_sync_spec(self) -> cst.Node:
        self._expect(TokenKind.KW_SYNC)
        if self._check(TokenKind.KW_COMMAND):
            return self._parse_command_spec("sync")
        if self._check(TokenKind.KW_INPUT):
            return self._parse_general_port("sync input")
        if self._check(TokenKind.KW_PRODUCT):
            # sync product recv port => special port with input_kind "sync"
            return self._parse_special_port_with_prefix("sync")
        raise ParseError(f"Expected command/input/product after sync", self._peek())

    def _parse_guarded_spec(self) -> cst.Node:
        self._expect(TokenKind.KW_GUARDED)
        if self._check(TokenKind.KW_COMMAND):
            return self._parse_command_spec("guarded")
        if self._check(TokenKind.KW_INPUT):
            return self._parse_general_port("guarded input")
        raise ParseError(f"Expected command/input after guarded", self._peek())

    def _parse_command_spec(self, kind: str) -> cst.SpecCommand:
        self._expect(TokenKind.KW_COMMAND)
        name_tok = self._advance()
        params = self._parse_formal_param_list()

        opcode = None
        priority = None
        queue_full = None

        while True:
            if self._match(TokenKind.KW_OPCODE):
                self._skip_eols()
                opcode = self._parse_expr()
            elif self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._peek().kind in (TokenKind.KW_ASSERT, TokenKind.KW_DROP, TokenKind.KW_BLOCK, TokenKind.KW_HOOK):
                queue_full = self._advance().value
            else:
                break

        return cst.SpecCommand(
            kind=kind, name=name_tok.value, params=params,
            opcode=opcode, priority=priority, queue_full=queue_full,
        )

    def _parse_spec_event(self) -> cst.SpecEvent:
        self._expect(TokenKind.KW_EVENT)
        name_tok = self._advance()
        params = self._parse_formal_param_list()

        self._expect(TokenKind.KW_SEVERITY)
        severity_parts = []
        # severity can be multi-word: "activity low", "activity high", "warning low", "warning high", "fatal", "diagnostic"
        while self._peek().kind in (
            TokenKind.KW_ACTIVITY, TokenKind.KW_WARNING,
            TokenKind.KW_FATAL, TokenKind.KW_DIAGNOSTIC,
            TokenKind.KW_LOW, TokenKind.KW_HIGH,
            TokenKind.KW_COMMAND,
        ):
            severity_parts.append(self._advance().value)
        severity = " ".join(severity_parts)

        id_val = None
        fmt = None
        throttle = None
        throttle_every = None

        while True:
            if self._match(TokenKind.KW_ID):
                self._skip_eols()
                id_val = self._parse_expr()
            elif self._match(TokenKind.KW_FORMAT):
                self._skip_eols()
                fmt_tok = self._expect(TokenKind.LITERAL_STRING)
                fmt = fmt_tok.value
            elif self._match(TokenKind.KW_THROTTLE):
                self._skip_eols()
                throttle = self._parse_expr()
                if self._match(TokenKind.KW_EVERY):
                    self._skip_eols()
                    throttle_every = self._parse_struct_expr()
            else:
                break

        return cst.SpecEvent(
            name=name_tok.value, params=params, severity=severity,
            id=id_val, format=fmt, throttle=throttle, throttle_every=throttle_every,
        )

    def _parse_spec_tlm_channel(self) -> cst.SpecTlmChannel:
        self._expect(TokenKind.KW_TELEMETRY)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.COLON)
        self._skip_eols()
        tn = self._parse_type_name()

        id_val = None
        update = None
        fmt = None
        low = None
        high = None

        while True:
            if self._match(TokenKind.KW_ID):
                self._skip_eols()
                id_val = self._parse_expr()
            elif self._match(TokenKind.KW_UPDATE):
                self._skip_eols()
                if self._match(TokenKind.KW_ALWAYS):
                    update = "always"
                elif self._match(TokenKind.KW_ON):
                    self._expect(TokenKind.KW_CHANGE)
                    update = "on change"
            elif self._match(TokenKind.KW_FORMAT):
                self._skip_eols()
                fmt_tok = self._expect(TokenKind.LITERAL_STRING)
                fmt = fmt_tok.value
            elif self._match(TokenKind.KW_LOW):
                self._skip_eols()
                low = self._parse_tlm_limits()
            elif self._match(TokenKind.KW_HIGH):
                self._skip_eols()
                high = self._parse_tlm_limits()
            else:
                break

        return cst.SpecTlmChannel(
            name=name_tok.value, type_name=tn, id=id_val,
            update=update, format=fmt, low=low, high=high,
        )

    def _parse_tlm_limits(self) -> List[cst.TlmLimit]:
        self._expect(TokenKind.LBRACE)
        self._skip_eols()
        limits: List[cst.TlmLimit] = []
        while not self._check(TokenKind.RBRACE) and not self._at_end():
            color_tok = self._advance()
            self._skip_eols()
            value = self._parse_expr()
            limits.append(cst.TlmLimit(color=color_tok.value, value=value))
            self._skip_eols()
            self._match(TokenKind.COMMA)
            self._skip_eols()
        self._expect(TokenKind.RBRACE)
        return limits

    def _parse_spec_param(self) -> cst.SpecParam:
        is_external = False
        if self._match(TokenKind.KW_EXTERNAL):
            is_external = True

        self._expect(TokenKind.KW_PARAM)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.COLON)
        self._skip_eols()
        tn = self._parse_type_name()

        default = None
        id_val = None
        set_opcode = None
        save_opcode = None

        while True:
            if self._match(TokenKind.KW_DEFAULT):
                self._skip_eols()
                default = self._parse_expr()
            elif self._match(TokenKind.KW_ID):
                self._skip_eols()
                id_val = self._parse_expr()
            elif self._match(TokenKind.KW_SET):
                self._expect(TokenKind.KW_OPCODE)
                self._skip_eols()
                set_opcode = self._parse_expr()
            elif self._match(TokenKind.KW_SAVE):
                self._expect(TokenKind.KW_OPCODE)
                self._skip_eols()
                save_opcode = self._parse_expr()
            else:
                break

        return cst.SpecParam(
            is_external=is_external, name=name_tok.value, type_name=tn,
            default=default, id=id_val, set_opcode=set_opcode, save_opcode=save_opcode,
        )

    def _parse_general_port(self, kind: str) -> cst.SpecGeneralPortInstance:
        if "input" in kind and not kind.startswith("output"):
            self._expect(TokenKind.KW_INPUT)
        self._expect(TokenKind.KW_PORT)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.COLON)
        self._skip_eols()

        size = None
        if self._check(TokenKind.LBRACKET):
            self._advance()
            self._skip_eols()
            size = self._parse_expr()
            self._skip_eols()
            self._expect(TokenKind.RBRACKET)
            self._skip_eols()

        is_serial = False
        port_type = None
        if self._check(TokenKind.KW_SERIAL):
            self._advance()
            is_serial = True
        else:
            port_type = self._parse_qual_ident()

        priority = None
        queue_full = None

        while True:
            if self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._peek().kind in (TokenKind.KW_ASSERT, TokenKind.KW_DROP, TokenKind.KW_BLOCK, TokenKind.KW_HOOK):
                queue_full = self._advance().value
            else:
                break

        return cst.SpecGeneralPortInstance(
            kind=kind, name=name_tok.value, size=size,
            port_type=port_type, is_serial=is_serial,
            priority=priority, queue_full=queue_full,
        )

    def _parse_output_port(self) -> cst.SpecGeneralPortInstance:
        self._expect(TokenKind.KW_OUTPUT)
        self._expect(TokenKind.KW_PORT)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.COLON)
        self._skip_eols()

        size = None
        if self._check(TokenKind.LBRACKET):
            self._advance()
            self._skip_eols()
            size = self._parse_expr()
            self._skip_eols()
            self._expect(TokenKind.RBRACKET)
            self._skip_eols()

        is_serial = False
        port_type = None
        if self._check(TokenKind.KW_SERIAL):
            self._advance()
            is_serial = True
        else:
            port_type = self._parse_qual_ident()

        return cst.SpecGeneralPortInstance(
            kind="output", name=name_tok.value, size=size,
            port_type=port_type, is_serial=is_serial,
        )

    def _parse_special_port(self) -> cst.SpecSpecialPortInstance:
        kind_parts = []
        # Collect the special port kind: "command recv", "command reg", "command resp",
        # "event", "telemetry", "text event", "time get", "product request",
        # "product send", "product get"
        while self._peek().kind in (
            TokenKind.KW_COMMAND, TokenKind.KW_EVENT, TokenKind.KW_TELEMETRY,
            TokenKind.KW_TEXT, TokenKind.KW_TIME,
            TokenKind.KW_PRODUCT, TokenKind.KW_RECV, TokenKind.KW_REG,
            TokenKind.KW_RESP, TokenKind.KW_GET, TokenKind.KW_REQUEST,
            TokenKind.KW_SEND, TokenKind.KW_PARAM, TokenKind.KW_SET,
            TokenKind.KW_SAVE,
        ):
            kind_parts.append(self._advance().value)

        self._expect(TokenKind.KW_PORT)
        name_tok = self._advance()

        priority = None
        queue_full = None

        while True:
            if self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._peek().kind in (TokenKind.KW_ASSERT, TokenKind.KW_DROP, TokenKind.KW_BLOCK, TokenKind.KW_HOOK):
                queue_full = self._advance().value
            else:
                break

        return cst.SpecSpecialPortInstance(
            kind=" ".join(kind_parts), name=name_tok.value,
            priority=priority, queue_full=queue_full,
        )

    def _parse_special_port_with_prefix(self, input_kind: str) -> cst.SpecSpecialPortInstance:
        kind_parts = []
        while self._peek().kind in (
            TokenKind.KW_PRODUCT, TokenKind.KW_RECV, TokenKind.KW_GET,
            TokenKind.KW_REQUEST, TokenKind.KW_SEND,
        ):
            kind_parts.append(self._advance().value)

        self._expect(TokenKind.KW_PORT)
        name_tok = self._advance()

        priority = None
        queue_full = None

        while True:
            if self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._peek().kind in (TokenKind.KW_ASSERT, TokenKind.KW_DROP, TokenKind.KW_BLOCK, TokenKind.KW_HOOK):
                queue_full = self._advance().value
            else:
                break

        return cst.SpecSpecialPortInstance(
            input_kind=input_kind, kind=" ".join(kind_parts), name=name_tok.value,
            priority=priority, queue_full=queue_full,
        )

    def _parse_special_port_rest(self, input_kind: str, kind: str) -> cst.SpecSpecialPortInstance:
        name_tok = self._advance()
        priority = None
        queue_full = None

        while True:
            if self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._peek().kind in (TokenKind.KW_ASSERT, TokenKind.KW_DROP, TokenKind.KW_BLOCK, TokenKind.KW_HOOK):
                queue_full = self._advance().value
            else:
                break

        return cst.SpecSpecialPortInstance(
            input_kind=input_kind, kind=kind, name=name_tok.value,
            priority=priority, queue_full=queue_full,
        )

    def _parse_spec_internal_port(self) -> cst.SpecInternalPort:
        self._expect(TokenKind.KW_INTERNAL)
        self._expect(TokenKind.KW_PORT)
        name_tok = self._advance()
        params = self._parse_formal_param_list()

        priority = None
        queue_full = None

        while True:
            if self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._peek().kind in (TokenKind.KW_ASSERT, TokenKind.KW_DROP, TokenKind.KW_BLOCK, TokenKind.KW_HOOK):
                queue_full = self._advance().value
            else:
                break

        return cst.SpecInternalPort(
            name=name_tok.value, params=params,
            priority=priority, queue_full=queue_full,
        )

    def _parse_spec_include(self) -> cst.SpecInclude:
        self._expect(TokenKind.KW_INCLUDE)
        self._skip_eols()
        f = self._expect(TokenKind.LITERAL_STRING)
        return cst.SpecInclude(file=f.value)

    def _parse_spec_loc(self, is_dictionary: bool) -> cst.SpecLoc:
        self._expect(TokenKind.KW_LOCATE)
        # Handle optional 'dictionary' prefix
        if self._match(TokenKind.KW_DICTIONARY):
            is_dictionary = True
        kind_tok = self._advance()
        kind = kind_tok.value
        self._skip_eols()
        sym = self._parse_qual_ident()
        self._skip_eols()
        self._expect(TokenKind.KW_AT)
        self._skip_eols()
        f = self._expect(TokenKind.LITERAL_STRING)
        return cst.SpecLoc(
            kind=kind, symbol=sym, file=f.value,
            is_dictionary=is_dictionary,
        )

    def _parse_product_spec(self) -> cst.Node:
        self._expect(TokenKind.KW_PRODUCT)
        if self._check(TokenKind.KW_CONTAINER):
            return self._parse_spec_container()
        if self._check(TokenKind.KW_RECORD):
            return self._parse_spec_record()
        if self._check(TokenKind.KW_RECV):
            return self._parse_special_port()
        if self._check(TokenKind.KW_REQUEST):
            return self._parse_special_port()
        if self._check(TokenKind.KW_SEND):
            return self._parse_special_port()
        if self._check(TokenKind.KW_GET):
            return self._parse_special_port()
        raise ParseError(f"Expected container/record/recv/request/send/get after product", self._peek())

    def _parse_spec_container(self) -> cst.SpecContainer:
        self._expect(TokenKind.KW_CONTAINER)
        name_tok = self._advance()

        id_val = None
        default_priority = None

        while True:
            if self._match(TokenKind.KW_ID):
                self._skip_eols()
                id_val = self._parse_expr()
            elif self._match(TokenKind.KW_DEFAULT):
                self._expect(TokenKind.KW_PRIORITY)
                self._skip_eols()
                default_priority = self._parse_expr()
            else:
                break

        return cst.SpecContainer(name=name_tok.value, id=id_val, default_priority=default_priority)

    def _parse_spec_record(self) -> cst.SpecRecord:
        self._expect(TokenKind.KW_RECORD)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.COLON)
        self._skip_eols()
        tn = self._parse_type_name()

        is_array = False
        if self._match(TokenKind.KW_ARRAY):
            is_array = True

        id_val = None
        if self._match(TokenKind.KW_ID):
            self._skip_eols()
            id_val = self._parse_expr()

        return cst.SpecRecord(
            name=name_tok.value, record_type=tn, is_array=is_array, id=id_val,
        )

    def _parse_spec_port_matching(self) -> cst.SpecPortMatching:
        self._expect(TokenKind.KW_MATCH)
        p1 = self._advance()
        self._expect(TokenKind.KW_WITH)
        p2 = self._advance()
        return cst.SpecPortMatching(port1=p1.value, port2=p2.value)

    def _parse_spec_connection_graph(self) -> cst.SpecConnectionGraph:
        self._expect(TokenKind.KW_CONNECTIONS)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        self._skip_eols()

        connections: List[cst.Connection] = []
        while not self._check(TokenKind.RBRACE) and not self._at_end():
            self._skip_eols_and_collect_comments()
            if self._check(TokenKind.RBRACE):
                break

            is_unmatched = False
            if self._match(TokenKind.KW_UNMATCHED):
                is_unmatched = True

            from_port = self._parse_qual_ident()
            from_index = None
            if self._check(TokenKind.LBRACKET):
                self._advance()
                self._skip_eols()
                from_index = self._parse_expr()
                self._skip_eols()
                self._expect(TokenKind.RBRACKET)

            self._skip_eols()
            self._expect(TokenKind.RARROW)
            self._skip_eols()

            to_port = self._parse_qual_ident()
            to_index = None
            if self._check(TokenKind.LBRACKET):
                self._advance()
                self._skip_eols()
                to_index = self._parse_expr()
                self._skip_eols()
                self._expect(TokenKind.RBRACKET)

            connections.append(cst.Connection(
                from_port=from_port, from_index=from_index,
                to_port=to_port, to_index=to_index,
                is_unmatched=is_unmatched,
            ))
            self._skip_eols()

        self._expect(TokenKind.RBRACE)
        return cst.SpecConnectionGraph(
            kind="direct", name=name_tok.value, connections=connections,
        )

    def _parse_spec_import_or_topology_import(self) -> cst.Node:
        self._expect(TokenKind.KW_IMPORT)
        self._skip_eols()
        qi = self._parse_qual_ident()
        # In component context: import interface
        # In topology context: import topology
        # We can't distinguish easily, so use SpecImport for both
        return cst.SpecImport(interface=qi)

    def _parse_telemetry_packets(self) -> cst.SpecTlmPackets:
        """Parse: telemetry packets <name> { <packet-defs> }"""
        self._expect(TokenKind.KW_TELEMETRY)
        self._expect(TokenKind.KW_PACKETS)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.LBRACE)
        self._skip_eols()

        members = self._parse_members_until_rbrace()

        omit: List[cst.QualIdent] = []
        if self._match(TokenKind.KW_OMIT):
            self._skip_eols()
            self._expect(TokenKind.LBRACE)
            self._skip_eols()
            while not self._check(TokenKind.RBRACE) and not self._at_end():
                self._skip_eols_and_collect_comments()
                if self._check(TokenKind.RBRACE):
                    break
                omit.append(self._parse_qual_ident())
                self._skip_eols()
            self._expect(TokenKind.RBRACE)

        return cst.SpecTlmPackets(name=name_tok.value, members=members, omit=omit)

    def _parse_tlm_packet(self) -> cst.TlmPacket:
        """Parse: packet <name> id <expr> group <expr> { <channels> }"""
        self._expect(TokenKind.KW_PACKET)
        name_tok = self._advance()
        self._skip_eols()

        pkt_id = None
        group = None

        if self._match(TokenKind.KW_ID):
            self._skip_eols()
            pkt_id = self._parse_expr()
            self._skip_eols()
        if self._match(TokenKind.KW_GROUP):
            self._skip_eols()
            group = self._parse_expr()
            self._skip_eols()

        self._expect(TokenKind.LBRACE)
        self._skip_eols()

        members: List[cst.TlmPacketMember] = []
        while not self._check(TokenKind.RBRACE) and not self._at_end():
            self._skip_eols_and_collect_comments()
            if self._check(TokenKind.RBRACE):
                break
            qi = self._parse_qual_ident()
            members.append(cst.TlmPacketMember(channel=qi))
            self._skip_eols()

        self._expect(TokenKind.RBRACE)
        return cst.TlmPacket(name=name_tok.value, id=pkt_id, group=group, members=members)

    def _parse_pattern_connection(self, pattern_kind: str) -> cst.SpecConnectionGraph:
        """Parse: <kind> connections instance <name> [{ <targets> }]"""
        self._advance()  # command/event/telemetry/param/time
        self._expect(TokenKind.KW_CONNECTIONS)
        self._skip_eols()
        self._expect(TokenKind.KW_INSTANCE)
        self._skip_eols()
        name_tok = self._advance()

        targets: List[cst.QualIdent] = []
        self._skip_eols()
        if self._check(TokenKind.LBRACE):
            self._advance()
            self._skip_eols()
            while not self._check(TokenKind.RBRACE) and not self._at_end():
                self._skip_eols_and_collect_comments()
                if self._check(TokenKind.RBRACE):
                    break
                targets.append(self._parse_qual_ident())
                self._skip_eols()
            self._expect(TokenKind.RBRACE)

        return cst.SpecConnectionGraph(
            kind="pattern", name=name_tok.value, pattern_kind=pattern_kind,
            targets=targets,
        )

    def _parse_health_connection(self) -> cst.SpecConnectionGraph:
        """Parse health connections - either pattern or direct form."""
        return self._parse_pattern_connection("health")

    def _parse_topology_port_assign(self) -> cst.SpecTopologyPortAssign:
        """Parse: port <name> = <qual-ident>"""
        self._expect(TokenKind.KW_PORT)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.EQUALS)
        self._skip_eols()
        qi = self._parse_qual_ident()
        return cst.SpecTopologyPortAssign(port_name=name_tok.value, endpoint=qi)

    def _parse_topology_instance_bare(self) -> cst.SpecTopologyInstance:
        """Parse topology instance: 'instance <qual-ident>'"""
        self._expect(TokenKind.KW_INSTANCE)
        self._skip_eols()
        qi = self._parse_qual_ident()
        return cst.SpecTopologyInstance(visibility="", instance=qi)

    def _parse_topology_instance(self, visibility: str = "") -> cst.SpecTopologyInstance:
        if visibility == "private":
            self._advance()  # consume private keyword
        self._expect(TokenKind.KW_INSTANCE)
        self._skip_eols()
        qi = self._parse_qual_ident()
        return cst.SpecTopologyInstance(visibility=visibility, instance=qi)

    def _parse_spec_state_machine_instance(self) -> cst.SpecStateMachineInstance:
        self._expect(TokenKind.KW_STATE)
        self._expect(TokenKind.KW_MACHINE)
        self._expect(TokenKind.KW_INSTANCE)
        name_tok = self._advance()
        self._skip_eols()
        self._expect(TokenKind.COLON)
        self._skip_eols()
        sm = self._parse_qual_ident()

        priority = None
        queue_full = None

        while True:
            if self._match(TokenKind.KW_PRIORITY):
                self._skip_eols()
                priority = self._parse_expr()
            elif self._peek().kind in (TokenKind.KW_ASSERT, TokenKind.KW_DROP, TokenKind.KW_BLOCK, TokenKind.KW_HOOK):
                queue_full = self._advance().value
            else:
                break

        return cst.SpecStateMachineInstance(
            name=name_tok.value, state_machine=sm,
            priority=priority, queue_full=queue_full,
        )

    def _parse_spec_initial_transition(self) -> cst.SpecInitialTransition:
        self._expect(TokenKind.KW_INITIAL)
        self._skip_eols()
        trans = self._parse_transition_expr()
        return cst.SpecInitialTransition(transition=trans)

    def _parse_spec_entry(self) -> cst.SpecEntry:
        self._expect(TokenKind.KW_ENTRY)
        self._skip_eols()
        actions: List[str] = []
        if self._match(TokenKind.KW_DO):
            self._skip_eols()
            self._expect(TokenKind.LBRACE)
            self._skip_eols()
            while not self._check(TokenKind.RBRACE) and not self._at_end():
                actions.append(self._advance().value)
                self._skip_eols()
            self._expect(TokenKind.RBRACE)
        return cst.SpecEntry(actions=actions)

    def _parse_spec_exit(self) -> cst.SpecExit:
        self._expect(TokenKind.KW_EXIT)
        self._skip_eols()
        actions: List[str] = []
        if self._match(TokenKind.KW_DO):
            self._skip_eols()
            self._expect(TokenKind.LBRACE)
            self._skip_eols()
            while not self._check(TokenKind.RBRACE) and not self._at_end():
                actions.append(self._advance().value)
                self._skip_eols()
            self._expect(TokenKind.RBRACE)
        return cst.SpecExit(actions=actions)

    # --- Helpers ---

    def _parse_members_until_rbrace(self) -> List[cst.Member]:
        self._skip_eols()
        members: List[cst.Member] = []
        while not self._check(TokenKind.RBRACE) and not self._at_end():
            m = self._parse_member()
            if m is None:
                break
            members.append(m)
            self._eat_eol_or_eof()
        self._expect(TokenKind.RBRACE)
        return members

    def _peek_past_eols(self) -> Token:
        i = self._pos
        while i < len(self._tokens) and self._tokens[i].kind == TokenKind.EOL:
            i += 1
        if i >= len(self._tokens):
            return self._tokens[-1]
        return self._tokens[i]

    # --- Public interface ---

    def parse(self) -> cst.TransUnit:
        members: List[cst.Member] = []
        while not self._at_end():
            m = self._parse_member()
            if m is None:
                break
            members.append(m)
            self._eat_eol_or_eof()

        # Any remaining comments
        trailing = self._skip_eols_and_collect_comments()
        trailing = self._pending_comments + trailing

        return cst.TransUnit(members=members, trailing_comments=trailing)


def parse(tokens: List[Token]) -> cst.TransUnit:
    return Parser(tokens).parse()
