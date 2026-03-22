from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener

from stellaLexer import stellaLexer
from stellaParser import stellaParser


class StellaTypeError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class ParseError(Exception):
    pass


class ThrowingErrorListener(ErrorListener):
    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        raise ParseError(f"Syntax error at {line}:{column}: {msg}")


@dataclass(frozen=True)
class Type:
    pass


@dataclass(frozen=True)
class BoolType(Type):
    pass


@dataclass(frozen=True)
class NatType(Type):
    pass


@dataclass(frozen=True)
class UnitType(Type):
    pass


@dataclass(frozen=True)
class FunType(Type):
    params: Tuple[Type, ...]
    result: Type


@dataclass(frozen=True)
class TupleType(Type):
    elements: Tuple[Type, ...]


@dataclass(frozen=True)
class RecordType(Type):
    fields: Tuple[Tuple[str, Type], ...]


@dataclass(frozen=True)
class SumType(Type):
    left: Type
    right: Type


@dataclass(frozen=True)
class ListType(Type):
    element: Type


@dataclass(frozen=True)
class VariantType(Type):
    fields: Tuple[Tuple[str, Type], ...]


def type_to_str(t: Type) -> str:
    if isinstance(t, BoolType):
        return "Bool"
    if isinstance(t, NatType):
        return "Nat"
    if isinstance(t, UnitType):
        return "Unit"
    if isinstance(t, FunType):
        return f"fn({', '.join(type_to_str(x) for x in t.params)}) -> {type_to_str(t.result)}"
    if isinstance(t, TupleType):
        return "{" + ", ".join(type_to_str(x) for x in t.elements) + "}"
    if isinstance(t, RecordType):
        return "{" + ", ".join(f"{k}: {type_to_str(v)}" for k, v in t.fields) + "}"
    if isinstance(t, SumType):
        return f"{type_to_str(t.left)} + {type_to_str(t.right)}"
    if isinstance(t, ListType):
        return f"[{type_to_str(t.element)}]"
    if isinstance(t, VariantType):
        return "<| " + ", ".join(f"{k}: {type_to_str(v)}" for k, v in t.fields) + " |>"
    return "<unknown>"


def fail(code: str, msg: str) -> None:
    raise StellaTypeError(code, msg)


class TypeChecker:
    def __init__(self):
        self.functions: Dict[str, FunType] = {}

    def parse_type(self, tctx) -> Type:
        p = stellaParser
        if isinstance(tctx, p.TypeBoolContext):
            return BoolType()
        if isinstance(tctx, p.TypeNatContext):
            return NatType()
        if isinstance(tctx, p.TypeUnitContext):
            return UnitType()
        if isinstance(tctx, p.TypeParensContext):
            return self.parse_type(tctx.type_)
        if isinstance(tctx, p.TypeListContext):
            return ListType(self.parse_type(tctx.type_))
        if isinstance(tctx, p.TypeSumContext):
            return SumType(self.parse_type(tctx.left), self.parse_type(tctx.right))
        if isinstance(tctx, p.TypeTupleContext):
            return TupleType(tuple(self.parse_type(x) for x in tctx.types))
        if isinstance(tctx, p.TypeFunContext):
            return FunType(tuple(self.parse_type(x) for x in tctx.paramTypes), self.parse_type(tctx.returnType))
        if isinstance(tctx, p.TypeRecordContext):
            out = []
            seen = set()
            for f in tctx.fieldTypes:
                label = f.label.text
                if label in seen:
                    fail("ERROR_DUPLICATE_RECORD_TYPE_FIELDS", f"Duplicate record type field: {label}")
                seen.add(label)
                out.append((label, self.parse_type(f.type_)))
            return RecordType(tuple(out))
        if isinstance(tctx, p.TypeVariantContext):
            out = []
            seen = set()
            for f in tctx.fieldTypes:
                label = f.label.text
                if label in seen:
                    fail("ERROR_DUPLICATE_VARIANT_TYPE_FIELDS", f"Duplicate variant type field: {label}")
                if f.type_ is None:
                    fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", "Nullary variant labels are optional extension and not supported")
                seen.add(label)
                out.append((label, self.parse_type(f.type_)))
            return VariantType(tuple(out))
        fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Unsupported type: {tctx.getText()}")

    def ensure(self, actual: Type, expected: Type, expr_text: str) -> None:
        if actual != expected:
            fail(
                "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                "expected type\n"
                + type_to_str(expected)
                + "\nbut got\n"
                + type_to_str(actual)
                + "\nfor expression\n"
                + expr_text,
            )

    def check_program(self, prg) -> None:
        p = stellaParser
        main_exists = False
        for d in prg.decls:
            if not isinstance(d, p.DeclFunContext):
                continue
            name = d.name.text
            if name in self.functions:
                fail("ERROR_DUPLICATE_FUNCTION_DECLARATION", f"Duplicate function declaration: {name}")
            if d.returnType is None:
                fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Function {name} must have explicit return type")
            param_t = tuple(self.parse_type(x.paramType) for x in d.paramDecls)
            ret_t = self.parse_type(d.returnType)
            self.functions[name] = FunType(param_t, ret_t)
            if name == "main":
                main_exists = True
                if len(d.paramDecls) != 1:
                    fail(
                        "ERROR_INCORRECT_ARITY_OF_MAIN",
                        f"main must have exactly one parameter, got {len(d.paramDecls)}",
                    )
        if not main_exists:
            fail("ERROR_MISSING_MAIN", "Function main is missing")

        for d in prg.decls:
            if isinstance(d, p.DeclFunContext):
                self.check_function(d, dict(self.functions))

    def check_function(self, d, global_env: Dict[str, Type]) -> None:
        name = d.name.text
        param_types = [self.parse_type(x.paramType) for x in d.paramDecls]
        ret_t = self.parse_type(d.returnType)
        env = dict(global_env)
        for i, param in enumerate(d.paramDecls):
            env[param.name.text] = param_types[i]

        local_funcs: Dict[str, FunType] = {}
        for local_decl in d.localDecls:
            if not isinstance(local_decl, stellaParser.DeclFunContext):
                continue
            lname = local_decl.name.text
            if lname in local_funcs or lname in self.functions:
                fail("ERROR_DUPLICATE_FUNCTION_DECLARATION", f"Duplicate function declaration: {lname}")
            if local_decl.returnType is None:
                fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Function {lname} must have explicit return type")
            lparams = tuple(self.parse_type(x.paramType) for x in local_decl.paramDecls)
            lret = self.parse_type(local_decl.returnType)
            local_funcs[lname] = FunType(lparams, lret)

        env.update(local_funcs)
        for local_decl in d.localDecls:
            if isinstance(local_decl, stellaParser.DeclFunContext):
                self.check_function(local_decl, env)
        body_t = self.infer_expr(d.returnExpr, env, ret_t)
        self.ensure(body_t, ret_t, d.returnExpr.getText())

    def infer_expr(self, e, env: Dict[str, Type], expected: Optional[Type] = None) -> Type:
        p = stellaParser
        if isinstance(e, p.ParenthesisedExprContext):
            return self.infer_expr(e.expr_, env, expected)
        if isinstance(e, p.ConstTrueContext) or isinstance(e, p.ConstFalseContext):
            return BoolType()
        if isinstance(e, p.ConstIntContext):
            return NatType()
        if isinstance(e, p.ConstUnitContext):
            return UnitType()
        if isinstance(e, p.VarContext):
            n = e.name.text
            if n not in env:
                fail("ERROR_UNDEFINED_VARIABLE", f"Undefined variable: {n}")
            return env[n]
        if isinstance(e, p.IfContext):
            self.ensure(self.infer_expr(e.condition, env), BoolType(), e.condition.getText())
            t_then = self.infer_expr(e.thenExpr, env, expected)
            t_else = self.infer_expr(e.elseExpr, env, expected)
            self.ensure(t_then, t_else, e.getText())
            return t_then
        if isinstance(e, p.SuccContext):
            self.ensure(self.infer_expr(e.n, env), NatType(), e.n.getText())
            return NatType()
        if isinstance(e, p.IsZeroContext):
            self.ensure(self.infer_expr(e.n, env), NatType(), e.n.getText())
            return BoolType()
        if isinstance(e, p.NatRecContext):
            self.ensure(self.infer_expr(e.n, env), NatType(), e.n.getText())
            t0 = self.infer_expr(e.initial, env)
            step_t = self.infer_expr(e.step, env)
            expected_step = FunType((NatType(),), FunType((t0,), t0))
            self.ensure(step_t, expected_step, e.step.getText())
            return t0
        if isinstance(e, p.AbstractionContext):
            if expected is not None and not isinstance(expected, FunType):
                fail("ERROR_UNEXPECTED_LAMBDA", f"Lambda has non-function expected type: {type_to_str(expected)}")
            anns = [self.parse_type(x.paramType) for x in e.paramDecls]
            if isinstance(expected, FunType) and len(anns) != len(expected.params):
                fail(
                    "ERROR_UNEXPECTED_NUMBER_OF_PARAMETERS_IN_LAMBDA",
                    f"Lambda arity mismatch: expected {len(expected.params)}, got {len(anns)}",
                )
            if isinstance(expected, FunType):
                for i, ann in enumerate(anns):
                    if ann != expected.params[i]:
                        fail(
                            "ERROR_UNEXPECTED_TYPE_FOR_PARAMETER",
                            f"Unexpected parameter type: expected {type_to_str(expected.params[i])}, got {type_to_str(ann)}",
                        )
            local = dict(env)
            for i, param_ctx in enumerate(e.paramDecls):
                local[param_ctx.name.text] = anns[i]
            body_expected = expected.result if isinstance(expected, FunType) else None
            body_t = self.infer_expr(e.returnExpr, local, body_expected)
            if isinstance(expected, FunType):
                self.ensure(body_t, expected.result, e.returnExpr.getText())
            return FunType(tuple(anns), body_t)
        if isinstance(e, p.ApplicationContext):
            tfun = self.infer_expr(e.fun, env)
            if not isinstance(tfun, FunType):
                fail("ERROR_NOT_A_FUNCTION", f"Expression is not a function: {e.fun.getText()}")
            if len(e.args) != len(tfun.params):
                fail(
                    "ERROR_INCORRECT_NUMBER_OF_ARGUMENTS",
                    f"Function expects {len(tfun.params)} args, got {len(e.args)}",
                )
            for i, arg in enumerate(e.args):
                targ = self.infer_expr(arg, env, tfun.params[i])
                self.ensure(targ, tfun.params[i], arg.getText())
            return tfun.result
        if isinstance(e, p.TypeAscContext):
            t = self.parse_type(e.type_)
            actual = self.infer_expr(e.expr_, env, t)
            self.ensure(actual, t, e.expr_.getText())
            return t
        if isinstance(e, p.LetContext):
            local = dict(env)
            for pb in e.patternBindings:
                rhs_t = self.infer_expr(pb.rhs, local)
                self.bind_pattern(pb.pat, rhs_t, local)
            return self.infer_expr(e.body, local, expected)
        if isinstance(e, p.TupleContext):
            if expected is not None and not isinstance(expected, TupleType):
                fail("ERROR_UNEXPECTED_TUPLE", f"Expected non-tuple type: {type_to_str(expected)}")
            if expected is not None and len(e.exprs) != len(expected.elements):
                fail("ERROR_UNEXPECTED_TUPLE_LENGTH", "Tuple length does not match expected length")
            out = []
            for i, x in enumerate(e.exprs):
                ex = expected.elements[i] if isinstance(expected, TupleType) else None
                out.append(self.infer_expr(x, env, ex))
            return TupleType(tuple(out))
        if isinstance(e, p.DotTupleContext):
            t = self.infer_expr(e.expr_, env)
            if not isinstance(t, TupleType):
                fail("ERROR_NOT_A_TUPLE", f"Not a tuple: {e.expr_.getText()}")
            idx = int(e.index.text) - 1
            if idx < 0 or idx >= len(t.elements):
                fail("ERROR_TUPLE_INDEX_OUT_OF_BOUNDS", f"Tuple index out of bounds: {e.index.text}")
            return t.elements[idx]
        if isinstance(e, p.RecordContext):
            if expected is not None and not isinstance(expected, RecordType):
                fail("ERROR_UNEXPECTED_RECORD", f"Expected non-record type: {type_to_str(expected)}")
            seen = set()
            fields = []
            for b in e.bindings:
                k = b.name.text
                if k in seen:
                    fail("ERROR_DUPLICATE_RECORD_FIELDS", f"Duplicate record field: {k}")
                seen.add(k)
                fields.append((k, b.rhs))
            if isinstance(expected, RecordType):
                exp_map = dict(expected.fields)
                got_keys = {k for k, _ in fields}
                exp_keys = set(exp_map.keys())
                if exp_keys - got_keys:
                    fail("ERROR_MISSING_RECORD_FIELDS", f"Missing record fields: {', '.join(sorted(exp_keys - got_keys))}")
                if got_keys - exp_keys:
                    fail("ERROR_UNEXPECTED_RECORD_FIELDS", f"Unexpected record fields: {', '.join(sorted(got_keys - exp_keys))}")
                out = []
                for k, rhs in fields:
                    t = self.infer_expr(rhs, env, exp_map[k])
                    self.ensure(t, exp_map[k], rhs.getText())
                    out.append((k, exp_map[k]))
                return RecordType(tuple(out))
            out2 = []
            for k, rhs in fields:
                out2.append((k, self.infer_expr(rhs, env)))
            return RecordType(tuple(out2))
        if isinstance(e, p.DotRecordContext):
            t = self.infer_expr(e.expr_, env)
            if not isinstance(t, RecordType):
                fail("ERROR_NOT_A_RECORD", f"Not a record: {e.expr_.getText()}")
            fmap = dict(t.fields)
            lbl = e.label.text
            if lbl not in fmap:
                fail("ERROR_UNEXPECTED_FIELD_ACCESS", f"Record has no field: {lbl}")
            return fmap[lbl]
        if isinstance(e, p.InlContext):
            if expected is None:
                fail("ERROR_AMBIGUOUS_SUM_TYPE", "Cannot infer sum type for inl without expected type")
            if not isinstance(expected, SumType):
                fail("ERROR_UNEXPECTED_INJECTION", f"Expected non-sum type: {type_to_str(expected)}")
            t = self.infer_expr(e.expr_, env, expected.left)
            self.ensure(t, expected.left, e.expr_.getText())
            return expected
        if isinstance(e, p.InrContext):
            if expected is None:
                fail("ERROR_AMBIGUOUS_SUM_TYPE", "Cannot infer sum type for inr without expected type")
            if not isinstance(expected, SumType):
                fail("ERROR_UNEXPECTED_INJECTION", f"Expected non-sum type: {type_to_str(expected)}")
            t = self.infer_expr(e.expr_, env, expected.right)
            self.ensure(t, expected.right, e.expr_.getText())
            return expected
        if isinstance(e, p.MatchContext):
            if len(e.cases) == 0:
                fail("ERROR_ILLEGAL_EMPTY_MATCHING", "Empty match is not allowed")
            t_scrutinee = self.infer_expr(e.expr_, env)
            res_t: Optional[Type] = None
            if isinstance(t_scrutinee, SumType):
                seen = set()
                for c in e.cases:
                    cenv = dict(env)
                    pat_kind = self.bind_pattern(c.pattern_, t_scrutinee, cenv, track_case=True)
                    seen.add(pat_kind)
                    t_case = self.infer_expr(c.expr_, cenv, expected)
                    if res_t is None:
                        res_t = t_case
                    else:
                        self.ensure(t_case, res_t, c.expr_.getText())
                if not {"inl", "inr"}.issubset(seen):
                    fail("ERROR_NONEXHAUSTIVE_MATCH_PATTERNS", "Match over sum type is not exhaustive")
                return res_t if res_t is not None else UnitType()
            if isinstance(t_scrutinee, VariantType):
                expected_labels = {k for k, _ in t_scrutinee.fields}
                seen_labels = set()
                for c in e.cases:
                    cenv = dict(env)
                    lbl = self.bind_variant_case(c.pattern_, t_scrutinee, cenv)
                    seen_labels.add(lbl)
                    t_case = self.infer_expr(c.expr_, cenv, expected)
                    if res_t is None:
                        res_t = t_case
                    else:
                        self.ensure(t_case, res_t, c.expr_.getText())
                if expected_labels != seen_labels:
                    fail("ERROR_NONEXHAUSTIVE_MATCH_PATTERNS", "Match over variant type is not exhaustive")
                return res_t if res_t is not None else UnitType()
            fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", "Match is only supported for sum and variant types")
        if isinstance(e, p.ListContext):
            if expected is None:
                if len(e.exprs) == 0:
                    fail("ERROR_AMBIGUOUS_LIST", "Cannot infer type of empty list")
                first_t = self.infer_expr(e.exprs[0], env)
                for x in e.exprs[1:]:
                    self.ensure(self.infer_expr(x, env, first_t), first_t, x.getText())
                return ListType(first_t)
            if not isinstance(expected, ListType):
                fail("ERROR_UNEXPECTED_LIST", f"Expected non-list type: {type_to_str(expected)}")
            for x in e.exprs:
                tx = self.infer_expr(x, env, expected.element)
                self.ensure(tx, expected.element, x.getText())
            return expected
        if isinstance(e, p.ConsListContext):
            if expected is not None and not isinstance(expected, ListType):
                fail("ERROR_UNEXPECTED_LIST", f"Expected non-list type: {type_to_str(expected)}")
            if isinstance(expected, ListType):
                ht = self.infer_expr(e.head, env, expected.element)
                self.ensure(ht, expected.element, e.head.getText())
                tt = self.infer_expr(e.tail, env, expected)
                self.ensure(tt, expected, e.tail.getText())
                return expected
            head_t = self.infer_expr(e.head, env)
            inferred_expected_tail = ListType(head_t)
            tail_t = self.infer_expr(e.tail, env, inferred_expected_tail)
            if not isinstance(tail_t, ListType):
                fail("ERROR_NOT_A_LIST", f"Tail of cons is not a list: {e.tail.getText()}")
            self.ensure(head_t, tail_t.element, e.head.getText())
            return tail_t
        if isinstance(e, p.HeadContext):
            try:
                t = self.infer_expr(e.list_, env)
            except StellaTypeError as err:
                if err.code == "ERROR_AMBIGUOUS_LIST" and expected is not None:
                    t = self.infer_expr(e.list_, env, ListType(expected))
                else:
                    raise
            if not isinstance(t, ListType):
                fail("ERROR_NOT_A_LIST", f"Not a list: {e.list_.getText()}")
            return t.element
        if isinstance(e, p.TailContext):
            try:
                t = self.infer_expr(e.list_, env)
            except StellaTypeError as err:
                if err.code == "ERROR_AMBIGUOUS_LIST" and isinstance(expected, ListType):
                    t = self.infer_expr(e.list_, env, expected)
                else:
                    raise
            if not isinstance(t, ListType):
                fail("ERROR_NOT_A_LIST", f"Not a list: {e.list_.getText()}")
            return t
        if isinstance(e, p.IsEmptyContext):
            t = self.infer_expr(e.list_, env)
            if not isinstance(t, ListType):
                fail("ERROR_NOT_A_LIST", f"Not a list: {e.list_.getText()}")
            return BoolType()
        if isinstance(e, p.VariantContext):
            if expected is None:
                fail("ERROR_AMBIGUOUS_VARIANT_TYPE", "Cannot infer variant type without expected type")
            if not isinstance(expected, VariantType):
                fail("ERROR_UNEXPECTED_VARIANT", f"Expected non-variant type: {type_to_str(expected)}")
            label = e.label.text
            fmap = dict(expected.fields)
            if label not in fmap:
                fail("ERROR_UNEXPECTED_VARIANT_LABEL", f"Unexpected variant label: {label}")
            if e.rhs is None:
                fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", "Nullary variant labels are optional extension and not supported")
            rt = self.infer_expr(e.rhs, env, fmap[label])
            self.ensure(rt, fmap[label], e.rhs.getText())
            return expected
        if isinstance(e, p.FixContext):
            t = self.infer_expr(e.expr_, env)
            if not isinstance(t, FunType):
                fail("ERROR_NOT_A_FUNCTION", "fix expects a function argument")
            if len(t.params) != 1:
                fail("ERROR_NOT_A_FUNCTION", "fix expects a one-argument function")
            self.ensure(t.params[0], t.result, e.expr_.getText())
            return t.result

        fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Unsupported expression: {e.getText()}")

    def bind_variant_case(self, pat, variant_t: VariantType, env: Dict[str, Type]) -> str:
        p = stellaParser
        if not isinstance(pat, p.PatternVariantContext):
            fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", f"Unexpected pattern for variant match: {pat.getText()}")
        lbl = pat.label.text
        fmap = dict(variant_t.fields)
        if lbl not in fmap:
            fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", f"Unknown variant label in pattern: {lbl}")
        if pat.pattern_ is None:
            fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", "Nullary variant patterns are optional extension and not supported")
        self.bind_pattern(pat.pattern_, fmap[lbl], env)
        return lbl

    def bind_pattern(
        self, pat, expected_t: Type, env: Dict[str, Type], track_case: bool = False
    ) -> Optional[str]:
        p = stellaParser
        if isinstance(pat, p.PatternVarContext):
            env[pat.name.text] = expected_t
            return None
        if isinstance(pat, p.PatternInlContext):
            if not isinstance(expected_t, SumType):
                fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", f"inl pattern used for non-sum type: {type_to_str(expected_t)}")
            self.bind_pattern(pat.pattern_, expected_t.left, env)
            return "inl" if track_case else None
        if isinstance(pat, p.PatternInrContext):
            if not isinstance(expected_t, SumType):
                fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", f"inr pattern used for non-sum type: {type_to_str(expected_t)}")
            self.bind_pattern(pat.pattern_, expected_t.right, env)
            return "inr" if track_case else None
        fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", f"Unsupported pattern: {pat.getText()}")


def main() -> int:
    source = sys.stdin.read()
    lexer = stellaLexer(InputStream(source))
    lexer.removeErrorListeners()
    lexer.addErrorListener(ThrowingErrorListener())
    stream = CommonTokenStream(lexer)
    parser = stellaParser(stream)
    parser.removeErrorListeners()
    parser.addErrorListener(ThrowingErrorListener())

    try:
        tree = parser.start_Program()
        checker = TypeChecker()
        checker.check_program(tree.x)
        print("OK")
        return 0
    except ParseError as e:
        print(str(e), file=sys.stderr)
        return 1
    except StellaTypeError as e:
        print(f"{e.code}:\n{e.message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
