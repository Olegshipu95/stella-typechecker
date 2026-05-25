from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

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
class TopType(Type):
    pass


@dataclass(frozen=True)
class BottomType(Type):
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


@dataclass(frozen=True)
class RefType(Type):
    inner: Type


@dataclass(frozen=True)
class MetaVarType(Type):
    id: int


@dataclass(frozen=True)
class TypeParamType(Type):
    name: str


@dataclass(frozen=True)
class ForAllType(Type):
    params: Tuple[str, ...]
    body: Type


class UnifyError(Exception):
    pass


class OccursCheckError(Exception):
    def __init__(self, var_id: int, ty: Type):
        self.var_id = var_id
        self.ty = ty


def type_to_str(t: Type) -> str:
    if isinstance(t, BoolType):
        return "Bool"
    if isinstance(t, NatType):
        return "Nat"
    if isinstance(t, UnitType):
        return "Unit"
    if isinstance(t, TopType):
        return "Top"
    if isinstance(t, BottomType):
        return "Bot"
    if isinstance(t, FunType):
        return f"fn({', '.join(type_to_str(x) for x in t.params)}) -> {type_to_str(t.result)}"
    if isinstance(t, TupleType):
        return "{" + ", ".join(type_to_str(x) for x in t.elements) + "}"
    if isinstance(t, RecordType):
        return "{" + ", ".join(f"{k}: {type_to_str(v)}" for k, v in t.fields) + "}"
    if isinstance(t, SumType):
        return f"({type_to_str(t.left)} + {type_to_str(t.right)})"
    if isinstance(t, ListType):
        return f"[{type_to_str(t.element)}]"
    if isinstance(t, VariantType):
        return "<| " + ", ".join(f"{k}: {type_to_str(v)}" for k, v in t.fields) + " |>"
    if isinstance(t, RefType):
        return f"&{type_to_str(t.inner)}"
    if isinstance(t, MetaVarType):
        return f"?T{t.id}"
    if isinstance(t, TypeParamType):
        return t.name
    if isinstance(t, ForAllType):
        if len(t.params) == 0:
            return type_to_str(t.body)
        return "forall " + " ".join(t.params) + ". " + type_to_str(t.body)
    return "<unknown>"


def substitute_type(ty: Type, mapping: Dict[str, Type]) -> Type:
    if isinstance(ty, TypeParamType):
        return mapping.get(ty.name, ty)
    if isinstance(ty, MetaVarType):
        return ty
    if isinstance(ty, BoolType):
        return BoolType()
    if isinstance(ty, NatType):
        return NatType()
    if isinstance(ty, UnitType):
        return UnitType()
    if isinstance(ty, TopType):
        return TopType()
    if isinstance(ty, BottomType):
        return BottomType()
    if isinstance(ty, FunType):
        return FunType(
            tuple(substitute_type(x, mapping) for x in ty.params),
            substitute_type(ty.result, mapping),
        )
    if isinstance(ty, TupleType):
        return TupleType(tuple(substitute_type(x, mapping) for x in ty.elements))
    if isinstance(ty, RecordType):
        return RecordType(tuple((k, substitute_type(v, mapping)) for k, v in ty.fields))
    if isinstance(ty, SumType):
        return SumType(substitute_type(ty.left, mapping), substitute_type(ty.right, mapping))
    if isinstance(ty, ListType):
        return ListType(substitute_type(ty.element, mapping))
    if isinstance(ty, VariantType):
        return VariantType(tuple((k, substitute_type(v, mapping)) for k, v in ty.fields))
    if isinstance(ty, RefType):
        return RefType(substitute_type(ty.inner, mapping))
    if isinstance(ty, ForAllType):
        new_map = {k: v for k, v in mapping.items() if k not in ty.params}
        return ForAllType(ty.params, substitute_type(ty.body, new_map))
    return ty


class Unifier:
    def __init__(self) -> None:
        self.subst: Dict[int, Type] = {}
        self.type_subst: Dict[str, Type] = {}

    def apply(self, ty: Type) -> Type:
        if isinstance(ty, MetaVarType):
            if ty.id in self.subst:
                return self.apply(self.subst[ty.id])
            return ty
        if isinstance(ty, TypeParamType):
            if ty.name in self.type_subst:
                return self.apply(self.type_subst[ty.name])
            return ty
        if isinstance(ty, BoolType):
            return BoolType()
        if isinstance(ty, NatType):
            return NatType()
        if isinstance(ty, UnitType):
            return UnitType()
        if isinstance(ty, TopType):
            return TopType()
        if isinstance(ty, BottomType):
            return BottomType()
        if isinstance(ty, TypeParamType):
            return ty
        if isinstance(ty, ForAllType):
            return ForAllType(ty.params, self.apply(ty.body))
        if isinstance(ty, FunType):
            return FunType(
                tuple(self.apply(x) for x in ty.params),
                self.apply(ty.result),
            )
        if isinstance(ty, TupleType):
            return TupleType(tuple(self.apply(x) for x in ty.elements))
        if isinstance(ty, RecordType):
            return RecordType(tuple((k, self.apply(v)) for k, v in ty.fields))
        if isinstance(ty, SumType):
            return SumType(self.apply(ty.left), self.apply(ty.right))
        if isinstance(ty, ListType):
            return ListType(self.apply(ty.element))
        if isinstance(ty, VariantType):
            return VariantType(tuple((k, self.apply(v)) for k, v in ty.fields))
        if isinstance(ty, RefType):
            return RefType(self.apply(ty.inner))
        return ty

    def occurs(self, var_id: int, ty: Type) -> bool:
        ty = self.apply(ty)
        if isinstance(ty, MetaVarType):
            return ty.id == var_id
        if isinstance(ty, (BoolType, NatType, UnitType, TopType, BottomType, TypeParamType)):
            return False
        if isinstance(ty, ForAllType):
            return self.occurs(var_id, ty.body)
        if isinstance(ty, FunType):
            return any(self.occurs(var_id, x) for x in ty.params) or self.occurs(var_id, ty.result)
        if isinstance(ty, TupleType):
            return any(self.occurs(var_id, x) for x in ty.elements)
        if isinstance(ty, RecordType):
            return any(self.occurs(var_id, v) for _, v in ty.fields)
        if isinstance(ty, SumType):
            return self.occurs(var_id, ty.left) or self.occurs(var_id, ty.right)
        if isinstance(ty, ListType):
            return self.occurs(var_id, ty.element)
        if isinstance(ty, VariantType):
            return any(self.occurs(var_id, v) for _, v in ty.fields)
        if isinstance(ty, RefType):
            return self.occurs(var_id, ty.inner)
        return False

    def bind(self, var_id: int, ty: Type) -> None:
        ty = self.apply(ty)
        if isinstance(ty, MetaVarType) and ty.id == var_id:
            return
        if self.occurs(var_id, ty):
            raise OccursCheckError(var_id, ty)
        self.subst[var_id] = ty

    def bind_type_param(self, name: str, ty: Type) -> None:
        ty = self.apply(ty)
        if isinstance(ty, TypeParamType) and ty.name == name:
            return
        if self.occurs_type_param(name, ty):
            raise OccursCheckError(-1, ty)
        self.type_subst[name] = ty

    def occurs_type_param(self, name: str, ty: Type) -> bool:
        ty = self.apply(ty)
        if isinstance(ty, TypeParamType):
            return ty.name == name
        if isinstance(ty, MetaVarType):
            return False
        if isinstance(ty, (BoolType, NatType, UnitType, TopType, BottomType)):
            return False
        if isinstance(ty, ForAllType):
            return self.occurs_type_param(name, ty.body)
        if isinstance(ty, FunType):
            return any(self.occurs_type_param(name, x) for x in ty.params) or self.occurs_type_param(
                name, ty.result
            )
        if isinstance(ty, TupleType):
            return any(self.occurs_type_param(name, x) for x in ty.elements)
        if isinstance(ty, RecordType):
            return any(self.occurs_type_param(name, v) for _, v in ty.fields)
        if isinstance(ty, SumType):
            return self.occurs_type_param(name, ty.left) or self.occurs_type_param(name, ty.right)
        if isinstance(ty, ListType):
            return self.occurs_type_param(name, ty.element)
        if isinstance(ty, VariantType):
            return any(self.occurs_type_param(name, v) for _, v in ty.fields)
        if isinstance(ty, RefType):
            return self.occurs_type_param(name, ty.inner)
        return False

    def unify(self, t1: Type, t2: Type) -> None:
        t1 = self.apply(t1)
        t2 = self.apply(t2)
        if isinstance(t1, MetaVarType):
            self.bind(t1.id, t2)
            return
        if isinstance(t2, MetaVarType):
            self.bind(t2.id, t1)
            return
        if isinstance(t1, TypeParamType):
            if isinstance(t2, TypeParamType) and t1.name == t2.name:
                return
            self.bind_type_param(t1.name, t2)
            return
        if isinstance(t2, TypeParamType):
            self.bind_type_param(t2.name, t1)
            return
        if type(t1) is not type(t2):
            raise UnifyError()
        if isinstance(t1, BoolType):
            return
        if isinstance(t1, NatType):
            return
        if isinstance(t1, UnitType):
            return
        if isinstance(t1, TopType):
            return
        if isinstance(t1, BottomType):
            return
        if isinstance(t1, TypeParamType):
            if t1.name != t2.name:
                raise UnifyError()
            return
        if isinstance(t1, ForAllType):
            if t1.params != t2.params:
                raise UnifyError()
            self.unify(t1.body, t2.body)
            return
        if isinstance(t1, FunType):
            if len(t1.params) != len(t2.params):
                raise UnifyError()
            for a, b in zip(t1.params, t2.params):
                self.unify(a, b)
            self.unify(t1.result, t2.result)
            return
        if isinstance(t1, TupleType):
            if len(t1.elements) != len(t2.elements):
                raise UnifyError()
            for a, b in zip(t1.elements, t2.elements):
                self.unify(a, b)
            return
        if isinstance(t1, RecordType):
            if dict(t1.fields) != dict(t2.fields):
                raise UnifyError()
            for k in dict(t1.fields):
                self.unify(dict(t1.fields)[k], dict(t2.fields)[k])
            return
        if isinstance(t1, SumType):
            self.unify(t1.left, t2.left)
            self.unify(t1.right, t2.right)
            return
        if isinstance(t1, ListType):
            self.unify(t1.element, t2.element)
            return
        if isinstance(t1, VariantType):
            if dict(t1.fields) != dict(t2.fields):
                raise UnifyError()
            for k in dict(t1.fields):
                self.unify(dict(t1.fields)[k], dict(t2.fields)[k])
            return
        if isinstance(t1, RefType):
            self.unify(t1.inner, t2.inner)
            return
        raise UnifyError()


def fail(code: str, msg: str) -> None:
    raise StellaTypeError(code, msg)


class TypeChecker:
    def __init__(self):
        self.functions: Dict[str, Type] = {}
        self.extensions: Set[str] = set()
        self.structural_subtyping: bool = False
        self.ambiguous_as_bot: bool = False
        self.type_reconstruction: bool = False
        self.universal_types: bool = False
        self.exception_type: Optional[Type] = None
        self.type_params: Dict[str, Type] = {}
        self.meta_counter: int = 0
        self.constraints: List[Tuple[Type, Type, str]] = []

    def collect_extensions(self, prg) -> None:
        p = stellaParser
        names: Set[str] = set()
        for ext in prg.extension():
            if isinstance(ext, p.AnExtensionContext):
                for tok in ext.extensionNames:
                    names.add(tok.text)
        self.extensions = names
        self.structural_subtyping = "#structural-subtyping" in names
        self.ambiguous_as_bot = "#ambiguous-type-as-bottom" in names
        self.type_reconstruction = "#type-reconstruction" in names
        self.universal_types = "#universal-types" in names

    def fresh_meta(self) -> MetaVarType:
        self.meta_counter += 1
        return MetaVarType(self.meta_counter)

    def constrain(self, expected: Type, actual: Type, expr_text: str) -> None:
        if self.type_reconstruction:
            self.constraints.append((expected, actual, expr_text))
        else:
            self._ensure_eq_direct(actual, expected, expr_text)

    def solve_constraints(self) -> None:
        u = Unifier()
        for expected, actual, ctx in self.constraints:
            try:
                u.unify(expected, actual)
            except OccursCheckError as e:
                fail(
                    "ERROR_OCCURS_CHECK_INFINITE_TYPE",
                    "variable type\n"
                    + type_to_str(MetaVarType(e.var_id))
                    + "\noccurs in\n"
                    + type_to_str(e.ty)
                    + "\nwhen checking\n"
                    + ctx,
                )
            except UnifyError:
                fail(
                    "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                    "при попытке унифицировать ожидаемый тип\n"
                    + type_to_str(expected)
                    + "\nс полученным типом\n"
                    + type_to_str(actual)
                    + "\nпри проверке выражения\n"
                    + ctx,
                )

    def is_instance_of_forall(self, actual: Type, scheme: ForAllType) -> bool:
        saved = dict(self.type_params)
        try:
            for name in scheme.params:
                self.type_params[name] = TypeParamType(name)
            mapping = {n: TypeParamType(n) for n in scheme.params}
            expected_body = substitute_type(scheme.body, mapping)
            if isinstance(actual, ForAllType) and actual.params == scheme.params:
                actual_body = substitute_type(actual.body, mapping)
            else:
                actual_body = actual
            u = Unifier()
            u.unify(actual_body, expected_body)
            return True
        except (UnifyError, OccursCheckError):
            return False
        finally:
            self.type_params = saved

    def instantiate_forall_from_value_use(
        self, scheme: ForAllType, arg_types: Tuple[Type, ...]
    ) -> Type:
        saved = dict(self.type_params)
        try:
            for name in scheme.params:
                self.type_params[name] = TypeParamType(name)
            mapping = {n: TypeParamType(n) for n in scheme.params}
            mono = substitute_type(scheme.body, mapping)
            if not isinstance(mono, FunType):
                fail("ERROR_NOT_A_FUNCTION", "Cannot apply a non-function polymorphic value")
            u = Unifier()
            for i, at in enumerate(arg_types):
                if i >= len(mono.params):
                    break
                pt = mono.params[i]
                if isinstance(pt, ForAllType):
                    if not self.is_instance_of_forall(at, pt):
                        fail(
                            "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                            f"argument type {type_to_str(at)} does not match {type_to_str(pt)}",
                        )
                else:
                    u.unify(pt, at)
            final_map = dict(mapping)
            final_map.update(u.type_subst)
            return substitute_type(scheme.body, final_map)
        finally:
            self.type_params = saved

    def instantiate_forall(self, scheme: ForAllType, args: Tuple[Type, ...]) -> Type:
        if len(args) != len(scheme.params):
            fail(
                "ERROR_INCORRECT_NUMBER_OF_TYPE_ARGUMENTS",
                f"Expected {len(scheme.params)} type arguments, got {len(args)}",
            )
        mapping = dict(zip(scheme.params, args))
        return substitute_type(scheme.body, mapping)

    def wrap_forall(self, names: Tuple[str, ...], ty: Type) -> Type:
        if not names:
            return ty
        return ForAllType(names, ty)

    def peel_forall_expected(self, names: Tuple[str, ...], expected: Optional[Type]) -> Optional[Type]:
        if expected is None or not isinstance(expected, ForAllType):
            return expected
        if len(names) > len(expected.params):
            return expected
        if expected.params[: len(names)] != names:
            return expected
        return expected.body

    def parse_type(self, tctx) -> Type:
        p = stellaParser
        if isinstance(tctx, p.TypeBoolContext):
            return BoolType()
        if isinstance(tctx, p.TypeNatContext):
            return NatType()
        if isinstance(tctx, p.TypeUnitContext):
            return UnitType()
        if isinstance(tctx, p.TypeTopContext):
            return TopType()
        if isinstance(tctx, p.TypeBottomContext):
            return BottomType()
        if isinstance(tctx, p.TypeRefContext):
            return RefType(self.parse_type(tctx.type_))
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
                    fail(
                        "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                        "Nullary variant labels are optional extension and not supported",
                    )
                seen.add(label)
                out.append((label, self.parse_type(f.type_)))
            return VariantType(tuple(out))
        if isinstance(tctx, p.TypeAutoContext):
            if not self.type_reconstruction:
                fail(
                    "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                    "type auto requires extension #type-reconstruction",
                )
            return self.fresh_meta()
        if isinstance(tctx, p.TypeForAllContext):
            if not self.universal_types:
                fail(
                    "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                    "forall types require extension #universal-types",
                )
            names = tuple(x.text for x in tctx.types)
            if len(names) != len(set(names)):
                fail("ERROR_DUPLICATE_TYPE_PARAMETER", "Duplicate type parameter in forall")
            saved = dict(self.type_params)
            for n in names:
                self.type_params[n] = TypeParamType(n)
            body = self.parse_type(tctx.type_)
            self.type_params = saved
            return self.wrap_forall(names, body)
        if isinstance(tctx, p.TypeVarContext):
            name = tctx.name.text
            if not self.universal_types:
                fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Unsupported type variable: {name}")
            if name not in self.type_params:
                fail("ERROR_UNDEFINED_TYPE_VARIABLE", f"Undefined type variable: {name}")
            return self.type_params[name]
        fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Unsupported type: {tctx.getText()}")

    def is_subtype(self, sub: Type, sup: Type) -> bool:
        # Bottom / Top (Pierce): Bot <: S and S <: Top always, independent of #structural-subtyping.
        if isinstance(sub, BottomType):
            return True
        if isinstance(sup, TopType):
            return True
        if not self.structural_subtyping:
            return sub == sup
        if isinstance(sub, RefType) and isinstance(sup, RefType):
            return self.is_subtype(sub.inner, sup.inner) and self.is_subtype(sup.inner, sub.inner)
        if isinstance(sub, FunType) and isinstance(sup, FunType):
            if len(sub.params) != len(sup.params):
                return False
            for sp, pp in zip(sup.params, sub.params):
                if not self.is_subtype(pp, sp):
                    return False
            return self.is_subtype(sub.result, sup.result)
        if isinstance(sub, TupleType) and isinstance(sup, TupleType):
            if len(sub.elements) != len(sup.elements):
                return False
            return all(self.is_subtype(a, b) for a, b in zip(sub.elements, sup.elements))
        if isinstance(sub, RecordType) and isinstance(sup, RecordType):
            sm = dict(sub.fields)
            pm = dict(sup.fields)
            for lbl, t_ty in pm.items():
                if lbl not in sm:
                    return False
                if not self.is_subtype(sm[lbl], t_ty):
                    return False
            return True
        if isinstance(sub, ListType) and isinstance(sup, ListType):
            return self.is_subtype(sub.element, sup.element)
        if isinstance(sub, SumType) and isinstance(sup, SumType):
            return self.is_subtype(sub.left, sup.left) and self.is_subtype(sub.right, sup.right)
        if isinstance(sub, VariantType) and isinstance(sup, VariantType):
            sm = dict(sub.fields)
            pm = dict(sup.fields)
            for lbl, t_ty in pm.items():
                if lbl not in sm:
                    return False
                if not self.is_subtype(sm[lbl], t_ty):
                    return False
            return True
        return sub == sup

    def ensure_subtype(self, actual: Type, expected: Type, expr_text: str) -> None:
        if self.type_reconstruction and not self.structural_subtyping:
            self.constrain(expected, actual, expr_text)
            return
        if self.is_subtype(actual, expected):
            return
        if self.structural_subtyping:
            fail(
                "ERROR_UNEXPECTED_SUBTYPE",
                "expected supertype\n"
                + type_to_str(expected)
                + "\nbut got type\n"
                + type_to_str(actual)
                + "\nfor expression\n"
                + expr_text,
            )
        fail(
            "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
            "expected type\n"
            + type_to_str(expected)
            + "\nbut got\n"
            + type_to_str(actual)
            + "\nfor expression\n"
            + expr_text,
        )

    def _ensure_eq_direct(self, actual: Type, expected: Type, expr_text: str) -> None:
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

    def ensure_eq(self, actual: Type, expected: Type, expr_text: str) -> None:
        if self.type_reconstruction:
            self.constrain(expected, actual, expr_text)
        else:
            self._ensure_eq_direct(actual, expected, expr_text)

    def cast_compatible(self, src: Type, dst: Type) -> bool:
        if not self.structural_subtyping:
            return src == dst
        return self.is_subtype(src, dst) or self.is_subtype(dst, src)

    def _register_function_type(self, name: str, param_t: Tuple[Type, ...], ret_t: Type) -> Type:
        return FunType(param_t, ret_t)

    def check_program(self, prg) -> None:
        p = stellaParser
        self.collect_extensions(prg)

        exc_decls = [d for d in prg.decl() if isinstance(d, p.DeclExceptionTypeContext)]
        if len(exc_decls) > 1:
            fail("ERROR_DUPLICATE_EXCEPTION_TYPE", "More than one exception type declaration")
        if len(exc_decls) == 1:
            self.exception_type = self.parse_type(exc_decls[0].stellatype())

        main_exists = False
        for d in prg.decl():
            if isinstance(d, p.DeclFunGenericContext):
                if not self.universal_types:
                    fail(
                        "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                        "generic functions require extension #universal-types",
                    )
                name = d.name.text
                if name in self.functions:
                    fail("ERROR_DUPLICATE_FUNCTION_DECLARATION", f"Duplicate function declaration: {name}")
                if d.returnType is None:
                    fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Function {name} must have explicit return type")
                generic_names = tuple(g.text for g in d.generics)
                if len(generic_names) != len(set(generic_names)):
                    fail("ERROR_DUPLICATE_TYPE_PARAMETER", "Duplicate type parameter in generic declaration")
                saved = dict(self.type_params)
                for gn in generic_names:
                    self.type_params[gn] = TypeParamType(gn)
                param_t = tuple(self.parse_type(x.paramType) for x in d.paramDecls)
                ret_t = self.parse_type(d.returnType)
                self.type_params = saved
                ft = self._register_function_type(name, param_t, ret_t)
                self.functions[name] = self.wrap_forall(generic_names, ft)
                if name == "main":
                    main_exists = True
                    if len(d.paramDecls) != 1:
                        fail(
                            "ERROR_INCORRECT_ARITY_OF_MAIN",
                            f"main must have exactly one parameter, got {len(d.paramDecls)}",
                        )
                continue
            if not isinstance(d, p.DeclFunContext):
                continue
            name = d.name.text
            if name in self.functions:
                fail("ERROR_DUPLICATE_FUNCTION_DECLARATION", f"Duplicate function declaration: {name}")
            if d.returnType is None:
                fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Function {name} must have explicit return type")
            param_t = tuple(self.parse_type(x.paramType) for x in d.paramDecls)
            ret_t = self.parse_type(d.returnType)
            self.functions[name] = self._register_function_type(name, param_t, ret_t)
            if name == "main":
                main_exists = True
                if len(d.paramDecls) != 1:
                    fail(
                        "ERROR_INCORRECT_ARITY_OF_MAIN",
                        f"main must have exactly one parameter, got {len(d.paramDecls)}",
                    )
        if not main_exists:
            fail("ERROR_MISSING_MAIN", "Function main is missing")

        for d in prg.decl():
            if isinstance(d, p.DeclFunGenericContext):
                self.check_function_generic(d, dict(self.functions))
            elif isinstance(d, p.DeclFunContext):
                self.check_function(d, dict(self.functions))

        if self.type_reconstruction:
            self.solve_constraints()

    def check_function_generic(self, d, global_env: Dict[str, Type]) -> None:
        generic_names = tuple(g.text for g in d.generics)
        saved = dict(self.type_params)
        for gn in generic_names:
            self.type_params[gn] = TypeParamType(gn)
        try:
            self.check_function(d, global_env)
        finally:
            self.type_params = saved

    def check_function(self, d, global_env: Dict[str, Type]) -> None:
        param_types = [self.parse_type(x.paramType) for x in d.paramDecls]
        ret_t = self.parse_type(d.returnType)
        env = dict(global_env)
        for i, param in enumerate(d.paramDecls):
            env[param.name.text] = param_types[i]

        local_funcs: Dict[str, Type] = {}
        for local_decl in d.localDecls:
            if isinstance(local_decl, stellaParser.DeclFunGenericContext):
                if not self.universal_types:
                    fail(
                        "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                        "generic functions require extension #universal-types",
                    )
                lname = local_decl.name.text
                if lname in local_funcs or lname in self.functions:
                    fail("ERROR_DUPLICATE_FUNCTION_DECLARATION", f"Duplicate function declaration: {lname}")
                if local_decl.returnType is None:
                    fail("ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION", f"Function {lname} must have explicit return type")
                gnames = tuple(g.text for g in local_decl.generics)
                saved = dict(self.type_params)
                for gn in gnames:
                    self.type_params[gn] = TypeParamType(gn)
                lparams = tuple(self.parse_type(x.paramType) for x in local_decl.paramDecls)
                lret = self.parse_type(local_decl.returnType)
                self.type_params = saved
                local_funcs[lname] = self.wrap_forall(gnames, FunType(lparams, lret))
                continue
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
            if isinstance(local_decl, stellaParser.DeclFunGenericContext):
                self.check_function_generic(local_decl, env)
            elif isinstance(local_decl, stellaParser.DeclFunContext):
                self.check_function(local_decl, env)
        body_t = self.infer_expr(d.returnExpr, env, ret_t)
        self.ensure_subtype(body_t, ret_t, d.returnExpr.getText())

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
        if isinstance(e, p.SequenceContext):
            ch = e.expr()
            e1, e2 = ch[0], ch[1]
            t1 = self.infer_expr(e1, env, None)
            self.ensure_subtype(t1, UnitType(), e1.getText())
            return self.infer_expr(e2, env, expected)
        if isinstance(e, p.RefContext):
            inner_hint = expected.inner if isinstance(expected, RefType) else None
            inner_t = self.infer_expr(e.expr_, env, inner_hint)
            rt = RefType(inner_t)
            if expected is not None:
                if not isinstance(expected, RefType):
                    fail(
                        "ERROR_UNEXPECTED_REFERENCE",
                        f"expected a non-reference type {type_to_str(expected)} but got new(...) of reference type {type_to_str(rt)}",
                    )
                self.ensure_subtype(inner_t, expected.inner, e.expr_.getText())
            return rt
        if isinstance(e, p.DerefContext):
            t = self.infer_expr(e.expr_, env)
            if not isinstance(t, RefType):
                fail("ERROR_NOT_A_REFERENCE", f"Not a reference: {e.expr_.getText()}")
            return t.inner
        if isinstance(e, p.AssignContext):
            lhs_e = e.expr(0)
            rhs_e = e.expr(1)
            tl = self.infer_expr(lhs_e, env)
            if not isinstance(tl, RefType):
                fail("ERROR_NOT_A_REFERENCE", f"Assignment target is not a reference: {lhs_e.getText()}")
            tr = self.infer_expr(rhs_e, env, tl.inner)
            self.ensure_subtype(tr, tl.inner, rhs_e.getText())
            return UnitType()
        if isinstance(e, p.ConstMemoryContext):
            if isinstance(expected, RefType):
                return expected
            if expected is not None:
                fail(
                    "ERROR_UNEXPECTED_MEMORY_ADDRESS",
                    f"memory address where non-reference type {type_to_str(expected)} is expected",
                )
            if self.ambiguous_as_bot:
                return RefType(BottomType())
            fail("ERROR_AMBIGUOUS_REFERENCE_TYPE", "Ambiguous reference type for memory address")
        if isinstance(e, p.PanicContext):
            if expected is None:
                if self.ambiguous_as_bot:
                    return BottomType()
                fail("ERROR_AMBIGUOUS_PANIC_TYPE", "Ambiguous type for panic!")
            self.ensure_subtype(BottomType(), expected, "panic!")
            return BottomType()
        if isinstance(e, p.ThrowContext):
            if self.exception_type is None:
                fail("ERROR_EXCEPTION_TYPE_NOT_DECLARED", "exception type is not declared")
            te = self.infer_expr(e.expr_, env, self.exception_type)
            self.ensure_subtype(te, self.exception_type, e.expr_.getText())
            if expected is None:
                if self.ambiguous_as_bot:
                    return BottomType()
                fail("ERROR_AMBIGUOUS_THROW_TYPE", "Ambiguous type for throw")
            self.ensure_subtype(BottomType(), expected, e.getText())
            return BottomType()
        if isinstance(e, p.TryWithContext):
            if self.exception_type is None:
                fail("ERROR_EXCEPTION_TYPE_NOT_DECLARED", "exception type is not declared")
            t1 = self.infer_expr(e.tryExpr, env, expected)
            t2 = self.infer_expr(e.fallbackExpr, env, expected)
            if expected is not None:
                self.ensure_subtype(t1, expected, e.tryExpr.getText())
                self.ensure_subtype(t2, expected, e.fallbackExpr.getText())
                return expected
            if isinstance(t1, BottomType):
                return t2
            if isinstance(t2, BottomType):
                return t1
            self.ensure_subtype(t1, t2, e.tryExpr.getText())
            self.ensure_subtype(t2, t1, e.fallbackExpr.getText())
            return t1
        if isinstance(e, p.TryCatchContext):
            if self.exception_type is None:
                fail("ERROR_EXCEPTION_TYPE_NOT_DECLARED", "exception type is not declared")
            t_try = self.infer_expr(e.tryExpr, env, expected)
            cenv = dict(env)
            self.bind_pattern(e.pat, self.exception_type, cenv)
            t_catch = self.infer_expr(e.fallbackExpr, cenv, expected)
            if expected is not None:
                self.ensure_subtype(t_try, expected, e.tryExpr.getText())
                self.ensure_subtype(t_catch, expected, e.fallbackExpr.getText())
                return expected
            if isinstance(t_try, BottomType):
                return t_catch
            if isinstance(t_catch, BottomType):
                return t_try
            self.ensure_subtype(t_try, t_catch, e.tryExpr.getText())
            self.ensure_subtype(t_catch, t_try, e.fallbackExpr.getText())
            return t_try
        if isinstance(e, p.TryCastAsContext):
            tgt = self.parse_type(e.stellatype())
            s = self.infer_expr(e.tryExpr, env)
            if not self.cast_compatible(s, tgt):
                fail(
                    "ERROR_UNEXPECTED_SUBTYPE",
                    f"cast not compatible\nsource {type_to_str(s)}\ntarget {type_to_str(tgt)}\n{e.getText()}",
                )
            cenv = dict(env)
            self.bind_pattern(e.pattern(), tgt, cenv)
            t_ok = self.infer_expr(e.expr_, cenv, expected)
            t_fail = self.infer_expr(e.fallbackExpr, env, expected)
            self.ensure_subtype(t_ok, t_fail, e.expr_.getText())
            self.ensure_subtype(t_fail, t_ok, e.fallbackExpr.getText())
            return t_ok
        if isinstance(e, p.TypeCastContext):
            tgt = self.parse_type(e.type_)
            src = self.infer_expr(e.expr_, env)
            if not self.cast_compatible(src, tgt):
                fail(
                    "ERROR_UNEXPECTED_SUBTYPE",
                    f"cast not compatible\nsource {type_to_str(src)}\ntarget {type_to_str(tgt)}\n{e.getText()}",
                )
            return tgt
        if isinstance(e, p.IfContext):
            self.ensure_eq(self.infer_expr(e.condition, env), BoolType(), e.condition.getText())
            t_then = self.infer_expr(e.thenExpr, env, expected)
            t_else = self.infer_expr(e.elseExpr, env, expected)
            self.ensure_subtype(t_then, t_else, e.thenExpr.getText())
            self.ensure_subtype(t_else, t_then, e.elseExpr.getText())
            return t_then
        if isinstance(e, p.SuccContext):
            self.ensure_subtype(self.infer_expr(e.n, env), NatType(), e.n.getText())
            return NatType()
        if isinstance(e, p.IsZeroContext):
            self.ensure_subtype(self.infer_expr(e.n, env), NatType(), e.n.getText())
            return BoolType()
        if isinstance(e, p.NatRecContext):
            self.ensure_subtype(self.infer_expr(e.n, env), NatType(), e.n.getText())
            t0 = self.infer_expr(e.initial, env)
            step_t = self.infer_expr(e.step, env)
            expected_step = FunType((NatType(),), FunType((t0,), t0))
            self.ensure_subtype(step_t, expected_step, e.step.getText())
            return t0
        if isinstance(e, p.TypeApplicationContext):
            if not self.universal_types:
                fail(
                    "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                    "type application requires extension #universal-types",
                )
            tfun = self.infer_expr(e.fun, env)
            if not isinstance(tfun, ForAllType):
                fail(
                    "ERROR_NOT_A_GENERIC_FUNCTION",
                    f"Expression is not a generic function: {e.fun.getText()} (type {type_to_str(tfun)})",
                )
            type_args = tuple(self.parse_type(x) for x in e.types)
            return self.instantiate_forall(tfun, type_args)
        if isinstance(e, p.TypeAbstractionContext):
            if not self.universal_types:
                fail(
                    "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                    "type abstraction requires extension #universal-types",
                )
            names = tuple(g.text for g in e.generics)
            if len(names) != len(set(names)):
                fail("ERROR_DUPLICATE_TYPE_PARAMETER", "Duplicate type parameter in type abstraction")
            saved = dict(self.type_params)
            for n in names:
                self.type_params[n] = TypeParamType(n)
            inner_expected = self.peel_forall_expected(names, expected)
            inner_t = self.infer_expr(e.expr_, env, inner_expected)
            self.type_params = saved
            return self.wrap_forall(names, inner_t)
        if isinstance(e, p.AbstractionContext):
            if expected is not None and not isinstance(expected, FunType):
                if self.type_reconstruction:
                    res_meta = self.fresh_meta()
                    fun_meta = FunType(
                        tuple(self.parse_type(x.paramType) for x in e.paramDecls),
                        res_meta,
                    )
                    self.constrain(expected, fun_meta, e.getText())
                    expected = fun_meta
                else:
                    fail("ERROR_UNEXPECTED_LAMBDA", f"Lambda has non-function expected type: {type_to_str(expected)}")
            anns = [self.parse_type(x.paramType) for x in e.paramDecls]
            if isinstance(expected, FunType) and len(anns) != len(expected.params):
                fail(
                    "ERROR_UNEXPECTED_NUMBER_OF_PARAMETERS_IN_LAMBDA",
                    f"Lambda arity mismatch: expected {len(expected.params)}, got {len(anns)}",
                )
            if isinstance(expected, FunType):
                for i, ann in enumerate(anns):
                    if self.type_reconstruction:
                        self.constrain(expected.params[i], ann, e.paramDecls[i].getText())
                    elif ann != expected.params[i]:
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
                self.ensure_subtype(body_t, expected.result, e.returnExpr.getText())
            return FunType(tuple(anns), body_t)
        if isinstance(e, p.ApplicationContext):
            tfun = self.infer_expr(e.fun, env)
            arg_types: List[Type] = [self.infer_expr(arg, env) for arg in e.args] if e.args else []
            if isinstance(tfun, ForAllType) and arg_types:
                tfun = self.instantiate_forall_from_value_use(tfun, tuple(arg_types))
            elif isinstance(tfun, ForAllType):
                fail("ERROR_NOT_A_FUNCTION", f"Expression is not a function: {e.fun.getText()}")
            if not isinstance(tfun, FunType):
                if self.type_reconstruction and e.args and isinstance(tfun, MetaVarType):
                    res = self.fresh_meta()
                    self.constrain(tfun, FunType(tuple(arg_types), res), e.fun.getText())
                    return res
                fail("ERROR_NOT_A_FUNCTION", f"Expression is not a function: {e.fun.getText()}")
            if len(e.args) != len(tfun.params):
                fail(
                    "ERROR_INCORRECT_NUMBER_OF_ARGUMENTS",
                    f"Function expects {len(tfun.params)} args, got {len(e.args)}",
                )
            for i, arg in enumerate(e.args):
                param_t = tfun.params[i]
                targ = arg_types[i]
                if isinstance(param_t, ForAllType):
                    if isinstance(targ, FunType):
                        fail(
                            "ERROR_UNEXPECTED_LAMBDA",
                            "expected an expression of a non-function type\n"
                            + type_to_str(param_t)
                            + "\nbut got an anonymous function\n"
                            + arg.getText(),
                        )
                    if not self.is_instance_of_forall(targ, param_t):
                        fail(
                            "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                            "expected type\n"
                            + type_to_str(param_t)
                            + "\nbut got\n"
                            + type_to_str(targ)
                            + "\nfor expression\n"
                            + arg.getText(),
                        )
                else:
                    self.ensure_subtype(targ, param_t, arg.getText())
            return tfun.result
        if isinstance(e, p.TypeAscContext):
            t = self.parse_type(e.type_)
            actual = self.infer_expr(e.expr_, env, t)
            self.ensure_subtype(actual, t, e.expr_.getText())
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
                    fail(
                        "ERROR_MISSING_RECORD_FIELDS",
                        f"Missing record fields: {', '.join(sorted(exp_keys - got_keys))}",
                    )
                if got_keys - exp_keys:
                    fail(
                        "ERROR_UNEXPECTED_RECORD_FIELDS",
                        f"Unexpected record fields: {', '.join(sorted(got_keys - exp_keys))}",
                    )
                out = []
                for k, rhs in fields:
                    t = self.infer_expr(rhs, env, exp_map[k])
                    self.ensure_subtype(t, exp_map[k], rhs.getText())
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
                if self.type_reconstruction:
                    lt = self.infer_expr(e.expr_, env, None)
                    rt = self.fresh_meta()
                    return SumType(lt, rt)
                if self.ambiguous_as_bot:
                    lt = self.infer_expr(e.expr_, env, None)
                    return SumType(lt, BottomType())
                fail("ERROR_AMBIGUOUS_SUM_TYPE", "Cannot infer sum type for inl without expected type")
            if not isinstance(expected, SumType):
                fail("ERROR_UNEXPECTED_INJECTION", f"Expected non-sum type: {type_to_str(expected)}")
            t = self.infer_expr(e.expr_, env, expected.left)
            self.ensure_subtype(t, expected.left, e.expr_.getText())
            return expected
        if isinstance(e, p.InrContext):
            if expected is None:
                if self.type_reconstruction:
                    rt = self.infer_expr(e.expr_, env, None)
                    lt = self.fresh_meta()
                    return SumType(lt, rt)
                if self.ambiguous_as_bot:
                    rt = self.infer_expr(e.expr_, env, None)
                    return SumType(BottomType(), rt)
                fail("ERROR_AMBIGUOUS_SUM_TYPE", "Cannot infer sum type for inr without expected type")
            if not isinstance(expected, SumType):
                fail("ERROR_UNEXPECTED_INJECTION", f"Expected non-sum type: {type_to_str(expected)}")
            t = self.infer_expr(e.expr_, env, expected.right)
            self.ensure_subtype(t, expected.right, e.expr_.getText())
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
                        self.ensure_subtype(t_case, res_t, c.expr_.getText())
                        self.ensure_subtype(res_t, t_case, c.expr_.getText())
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
                        self.ensure_subtype(t_case, res_t, c.expr_.getText())
                        self.ensure_subtype(res_t, t_case, c.expr_.getText())
                if expected_labels != seen_labels:
                    fail("ERROR_NONEXHAUSTIVE_MATCH_PATTERNS", "Match over variant type is not exhaustive")
                return res_t if res_t is not None else UnitType()
            fail("ERROR_UNEXPECTED_PATTERN_FOR_TYPE", "Match is only supported for sum and variant types")
        if isinstance(e, p.ListContext):
            if expected is None:
                if len(e.exprs) == 0:
                    if self.type_reconstruction:
                        return ListType(self.fresh_meta())
                    if self.ambiguous_as_bot:
                        return ListType(BottomType())
                    fail("ERROR_AMBIGUOUS_LIST", "Cannot infer type of empty list")
                first_t = self.infer_expr(e.exprs[0], env)
                for x in e.exprs[1:]:
                    self.ensure_subtype(self.infer_expr(x, env, first_t), first_t, x.getText())
                return ListType(first_t)
            if not isinstance(expected, ListType):
                fail("ERROR_UNEXPECTED_LIST", f"Expected non-list type: {type_to_str(expected)}")
            for x in e.exprs:
                tx = self.infer_expr(x, env, expected.element)
                self.ensure_subtype(tx, expected.element, x.getText())
            return expected
        if isinstance(e, p.ConsListContext):
            if expected is not None and not isinstance(expected, ListType):
                fail("ERROR_UNEXPECTED_LIST", f"Expected non-list type: {type_to_str(expected)}")
            if isinstance(expected, ListType):
                ht = self.infer_expr(e.head, env, expected.element)
                self.ensure_subtype(ht, expected.element, e.head.getText())
                tt = self.infer_expr(e.tail, env, expected)
                self.ensure_subtype(tt, expected, e.tail.getText())
                return expected
            head_t = self.infer_expr(e.head, env)
            inferred_expected_tail = ListType(head_t)
            tail_t = self.infer_expr(e.tail, env, inferred_expected_tail)
            if not isinstance(tail_t, ListType):
                fail("ERROR_NOT_A_LIST", f"Tail of cons is not a list: {e.tail.getText()}")
            self.ensure_subtype(head_t, tail_t.element, e.head.getText())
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
                fail(
                    "ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
                    "Nullary variant labels are optional extension and not supported",
                )
            rt = self.infer_expr(e.rhs, env, fmap[label])
            self.ensure_subtype(rt, fmap[label], e.rhs.getText())
            return expected
        if isinstance(e, p.FixContext):
            t = self.infer_expr(e.expr_, env)
            if not isinstance(t, FunType):
                fail("ERROR_NOT_A_FUNCTION", "fix expects a function argument")
            if len(t.params) != 1:
                fail("ERROR_NOT_A_FUNCTION", "fix expects a one-argument function")
            self.ensure_subtype(t.params[0], t.result, e.expr_.getText())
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
        if isinstance(pat, p.PatternCastAsContext):
            inner = pat.pattern()
            cast_t = self.parse_type(pat.stellatype())
            if not self.cast_compatible(expected_t, cast_t):
                fail(
                    "ERROR_UNEXPECTED_SUBTYPE",
                    f"pattern cast incompatible\n{pat.getText()}",
                )
            self.bind_pattern(inner, cast_t, env)
            return None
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
