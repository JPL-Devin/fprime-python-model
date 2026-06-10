"""Concrete syntax tree nodes for FPP.

Each node preserves leading comments and annotations so the formatter
can reproduce them in the output.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Union


@dataclass
class Comment:
    text: str      # including the leading #
    line: int


@dataclass
class Annotation:
    text: str
    line: int


@dataclass
class Annotations:
    pre: List[Annotation] = field(default_factory=list)
    post: List[Annotation] = field(default_factory=list)


@dataclass
class QualIdent:
    parts: List[str]   # e.g. ["Fw", "Cmd"]

    def __str__(self) -> str:
        return ".".join(self.parts)


@dataclass
class Expr:
    """Wraps an expression. We preserve the original text for literals and
    do minimal structural parsing for compound expressions."""
    pass


@dataclass
class ExprLiteral(Expr):
    text: str


@dataclass
class ExprIdent(Expr):
    name: str


@dataclass
class ExprDot(Expr):
    left: Expr
    right: str


@dataclass
class ExprBinop(Expr):
    left: Expr
    op: str
    right: Expr


@dataclass
class ExprUnop(Expr):
    op: str
    operand: Expr


@dataclass
class ExprParen(Expr):
    inner: Expr


@dataclass
class ExprIndex(Expr):
    """Array subscript: expr[index]"""
    base: Expr
    index: Expr


@dataclass
class ExprArray(Expr):
    elements: List[Expr]


@dataclass
class ExprStruct(Expr):
    """Struct expression: { x = 1, y = 2 }"""
    members: List["StructExprMember"]


@dataclass
class StructExprMember:
    name: str
    value: Expr


@dataclass
class ExprSizeof(Expr):
    type_name: "TypeName"


@dataclass
class TypeName:
    """A type name, possibly qualified, possibly with a size."""
    pass


@dataclass
class TypeNameQualIdent(TypeName):
    name: QualIdent


@dataclass
class TypeNamePrimitive(TypeName):
    text: str   # U32, I8, F64, bool, string, etc.


@dataclass
class TypeNameString(TypeName):
    size: Optional[Expr] = None


@dataclass
class FormalParam:
    kind: Optional[str]   # None or "ref"
    name: str
    type_name: TypeName
    annotations: Annotations = field(default_factory=Annotations)


# --- Top-level definitions and specifiers ---

@dataclass
class Node:
    """Base for all CST member/definition nodes."""
    leading_comments: List[Comment] = field(default_factory=list)
    annotations: Annotations = field(default_factory=Annotations)


@dataclass
class DefAbsType(Node):
    name: str = ""


@dataclass
class DefAliasType(Node):
    name: str = ""
    type_name: Optional[TypeName] = None
    is_dictionary: bool = False


@dataclass
class DefArray(Node):
    name: str = ""
    size: Optional[Expr] = None
    element_type: Optional[TypeName] = None
    default: Optional[Expr] = None
    format: Optional[str] = None
    is_dictionary: bool = False


@dataclass
class DefConstant(Node):
    name: str = ""
    value: Optional[Expr] = None
    is_dictionary: bool = False


@dataclass
class DefEnumConstant:
    name: str = ""
    value: Optional[Expr] = None
    annotations: Annotations = field(default_factory=Annotations)
    leading_comments: List[Comment] = field(default_factory=list)


@dataclass
class DefEnum(Node):
    name: str = ""
    type_name: Optional[TypeName] = None
    constants: List[DefEnumConstant] = field(default_factory=list)
    default: Optional[Expr] = None
    is_dictionary: bool = False


@dataclass
class StructTypeMember:
    name: str = ""
    size: Optional[Expr] = None
    type_name: Optional[TypeName] = None
    format: Optional[str] = None
    annotations: Annotations = field(default_factory=Annotations)
    leading_comments: List[Comment] = field(default_factory=list)


@dataclass
class DefStruct(Node):
    name: str = ""
    members: List[StructTypeMember] = field(default_factory=list)
    default: Optional[Expr] = None
    is_dictionary: bool = False


@dataclass
class DefPort(Node):
    name: str = ""
    params: List[FormalParam] = field(default_factory=list)
    return_type: Optional[TypeName] = None


@dataclass
class DefModule(Node):
    name: str = ""
    members: List["Member"] = field(default_factory=list)


@dataclass
class DefComponent(Node):
    kind: str = ""  # active, passive, queued
    name: str = ""
    members: List["Member"] = field(default_factory=list)


@dataclass
class DefInterface(Node):
    name: str = ""
    members: List["Member"] = field(default_factory=list)


@dataclass
class SpecInit:
    phase: Optional[Expr] = None
    code: str = ""
    annotations: Annotations = field(default_factory=Annotations)
    leading_comments: List[Comment] = field(default_factory=list)


@dataclass
class DefComponentInstance(Node):
    name: str = ""
    component: Optional[QualIdent] = None
    base_id: Optional[Expr] = None
    impl_type: Optional[str] = None
    file: Optional[str] = None
    queue_size: Optional[Expr] = None
    stack_size: Optional[Expr] = None
    priority: Optional[Expr] = None
    cpu: Optional[Expr] = None
    init_specs: List[SpecInit] = field(default_factory=list)


@dataclass
class DefTopology(Node):
    name: str = ""
    implements: List[QualIdent] = field(default_factory=list)
    members: List["Member"] = field(default_factory=list)


@dataclass
class DefStateMachine(Node):
    name: str = ""
    members: Optional[List["Member"]] = None


@dataclass
class DefState(Node):
    name: str = ""
    members: Optional[List["Member"]] = None


@dataclass
class DefAction(Node):
    name: str = ""
    type_name: Optional[TypeName] = None


@dataclass
class DefGuard(Node):
    name: str = ""
    type_name: Optional[TypeName] = None


@dataclass
class DefSignal(Node):
    name: str = ""
    type_name: Optional[TypeName] = None


@dataclass
class DefChoice(Node):
    name: str = ""
    guard: str = ""
    if_transition: Optional["TransitionExpr"] = None
    else_transition: Optional["TransitionExpr"] = None


@dataclass
class TransitionExpr:
    actions: List[str] = field(default_factory=list)
    target: Optional[QualIdent] = None


# --- Specifiers ---

@dataclass
class SpecCommand(Node):
    kind: str = ""  # async, sync, guarded
    name: str = ""
    params: List[FormalParam] = field(default_factory=list)
    opcode: Optional[Expr] = None
    priority: Optional[Expr] = None
    queue_full: Optional[str] = None  # assert, drop, block, hook


@dataclass
class SpecEvent(Node):
    name: str = ""
    params: List[FormalParam] = field(default_factory=list)
    severity: str = ""
    id: Optional[Expr] = None
    format: Optional[str] = None
    throttle: Optional[Expr] = None
    throttle_every: Optional[Expr] = None


@dataclass
class SpecTlmChannel(Node):
    name: str = ""
    type_name: Optional[TypeName] = None
    id: Optional[Expr] = None
    update: Optional[str] = None  # "always", "on change"
    format: Optional[str] = None
    low: Optional[List["TlmLimit"]] = None
    high: Optional[List["TlmLimit"]] = None


@dataclass
class TlmLimit:
    color: str = ""  # red, orange, yellow
    value: Optional[Expr] = None


@dataclass
class SpecParam(Node):
    is_external: bool = False
    name: str = ""
    type_name: Optional[TypeName] = None
    default: Optional[Expr] = None
    id: Optional[Expr] = None
    set_opcode: Optional[Expr] = None
    save_opcode: Optional[Expr] = None


@dataclass
class SpecPortInstance(Node):
    pass


@dataclass
class SpecGeneralPortInstance(SpecPortInstance):
    kind: str = ""  # sync input, async input, guarded input, output
    name: str = ""
    size: Optional[Expr] = None
    port_type: Optional[QualIdent] = None
    is_serial: bool = False
    priority: Optional[Expr] = None
    queue_full: Optional[str] = None


@dataclass
class SpecSpecialPortInstance(SpecPortInstance):
    input_kind: Optional[str] = None  # async, sync, guarded (for product recv)
    kind: str = ""  # command recv, command reg, command resp, ...
    name: str = ""
    priority: Optional[Expr] = None
    queue_full: Optional[str] = None


@dataclass
class SpecInternalPort(Node):
    name: str = ""
    params: List[FormalParam] = field(default_factory=list)
    priority: Optional[Expr] = None
    queue_full: Optional[str] = None


@dataclass
class SpecInclude(Node):
    file: str = ""


@dataclass
class SpecLoc(Node):
    kind: str = ""
    symbol: Optional[QualIdent] = None
    file: str = ""
    is_dictionary: bool = False


@dataclass
class SpecContainer(Node):
    name: str = ""
    id: Optional[Expr] = None
    default_priority: Optional[Expr] = None


@dataclass
class SpecRecord(Node):
    name: str = ""
    record_type: Optional[TypeName] = None
    is_array: bool = False
    id: Optional[Expr] = None


@dataclass
class SpecPortMatching(Node):
    port1: str = ""
    port2: str = ""


@dataclass
class SpecConnectionGraph(Node):
    kind: str = ""  # "direct" or "pattern"
    name: str = ""
    connections: List["Connection"] = field(default_factory=list)
    # For pattern graphs
    pattern_kind: str = ""
    source: Optional[QualIdent] = None
    targets: List[QualIdent] = field(default_factory=list)


@dataclass
class Connection:
    from_port: Optional[QualIdent] = None
    from_index: Optional[Expr] = None
    to_port: Optional[QualIdent] = None
    to_index: Optional[Expr] = None
    is_unmatched: bool = False


@dataclass
class SpecTopologyImport(Node):
    topology: Optional[QualIdent] = None


@dataclass
class SpecTopologyInstance(Node):
    visibility: str = ""  # "private" or "" (public)
    instance: Optional[QualIdent] = None


@dataclass
class SpecTopologyPortAssign(Node):
    port_name: str = ""
    endpoint: Optional[QualIdent] = None


@dataclass
class SpecStateMachineInstance(Node):
    name: str = ""
    state_machine: Optional[QualIdent] = None
    priority: Optional[Expr] = None
    queue_full: Optional[str] = None


@dataclass
class SpecImport(Node):
    interface: Optional[QualIdent] = None


@dataclass
class SpecInitialTransition(Node):
    transition: Optional[TransitionExpr] = None


@dataclass
class SpecTransition(Node):
    """on <signal> [if <guard>] [do { <actions> }] enter <target>"""
    signal: str = ""
    guard: Optional[str] = None
    actions: List[str] = field(default_factory=list)
    target: Optional[TransitionExpr] = None


@dataclass
class TlmPacketMember:
    channel: Optional[QualIdent] = None


@dataclass
class TlmPacket(Node):
    name: str = ""
    id: Optional[Expr] = None
    group: Optional[Expr] = None
    members: List[TlmPacketMember] = field(default_factory=list)


@dataclass
class SpecTlmPackets(Node):
    name: str = ""
    members: List["Member"] = field(default_factory=list)
    omit: List[QualIdent] = field(default_factory=list)


@dataclass
class SpecEntry(Node):
    actions: List[str] = field(default_factory=list)


@dataclass
class SpecExit(Node):
    actions: List[str] = field(default_factory=list)


@dataclass
class SpecTopologyPortAssign(Node):
    port_name: str = ""
    endpoint: Optional[QualIdent] = None


@dataclass
class SpecTlmPacketSet(Node):
    name: str = ""
    members: List["Member"] = field(default_factory=list)


@dataclass
class SpecTlmPacket(Node):
    name: str = ""
    group: Optional[str] = None
    id: Optional[Expr] = None
    channels: List[QualIdent] = field(default_factory=list)
    omit_channels: List[QualIdent] = field(default_factory=list)


Member = Union[
    DefAbsType, DefAliasType, DefArray, DefConstant, DefEnum, DefStruct,
    DefPort, DefModule, DefComponent, DefInterface, DefComponentInstance,
    DefTopology, DefStateMachine, DefState, DefAction, DefGuard, DefSignal, DefChoice,
    SpecCommand, SpecEvent, SpecTlmChannel, SpecParam, SpecPortInstance,
    SpecGeneralPortInstance, SpecSpecialPortInstance,
    SpecInternalPort, SpecInclude, SpecLoc,
    SpecContainer, SpecRecord, SpecPortMatching, SpecConnectionGraph,
    SpecTopologyImport, SpecTopologyInstance, SpecStateMachineInstance,
    SpecImport, SpecInitialTransition, SpecEntry, SpecExit,
    SpecTopologyPortAssign, SpecTlmPacketSet, SpecTlmPacket,
]


@dataclass
class TransUnit:
    members: List[Member] = field(default_factory=list)
    trailing_comments: List[Comment] = field(default_factory=list)
