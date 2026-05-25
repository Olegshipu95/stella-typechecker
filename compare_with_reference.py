from __future__ import annotations

import subprocess
import re
from dataclasses import dataclass


@dataclass
class RunResult:
    name: str
    cmd_name: str
    exit_code: int
    stdout: str
    stderr: str


TESTS: list[tuple[str, str]] = [
    (
        "ok_simple_nat",
        """language core;

fn main(n : Nat) -> Nat {
  return succ(n)
}
""",
    ),
    (
        "err_missing_main",
        """language core;

fn foo(n : Nat) -> Nat {
  return n
}
""",
    ),
    (
        "err_unexpected_type_if",
        """language core;

fn main(n : Nat) -> Nat {
  return if Nat::iszero(n) then false else true
}
""",
    ),
    (
        "ok_list",
        """language core;
extend with #lists;

fn main(n : Nat) -> [Nat] {
  return cons(n, [])
}
""",
    ),
    (
        "err_not_a_function",
        """language core;

fn main(n : Nat) -> Nat {
  return n(n)
}
""",
    ),
    (
        "ok_if_bool",
        """language core;

fn main(b : Bool) -> Bool {
  return if b then false else true
}
""",
    ),
    (
        "ok_natrec",
        """language core;

fn main(n : Nat) -> Nat {
  return Nat::rec(n, 0, fn(k : Nat) { return fn(acc : Nat) { return succ(acc) } })
}
""",
    ),
    (
        "err_undefined_var",
        """language core;

fn main(n : Nat) -> Nat {
  return x
}
""",
    ),
    (
        "ok_lambda_application",
        """language core;

fn main(n : Nat) -> Nat {
  return (fn(x : Nat) { return succ(x) })(n)
}
""",
    ),
    (
        "err_unexpected_lambda",
        """language core;
extend with #type-ascriptions;

fn main(n : Nat) -> Nat {
  return (fn(x : Nat) { return x }) as Nat
}
""",
    ),
    (
        "err_unexpected_param_type",
        """language core;
extend with #type-ascriptions;

fn main(n : Nat) -> Nat {
  return (fn(x : Bool) { return 0 }) as fn(Nat) -> Nat
}
""",
    ),
    (
        "ok_tuple_dot",
        """language core;
extend with #tuples;

fn main(n : Nat) -> Nat {
  return {n, true}.1
}
""",
    ),
    (
        "err_not_a_tuple",
        """language core;
extend with #tuples;

fn main(n : Nat) -> Nat {
  return n.1
}
""",
    ),
    (
        "err_tuple_index_oob",
        """language core;
extend with #tuples;

fn main(n : Nat) -> Nat {
  return {n}.2
}
""",
    ),
    (
        "ok_record_dot",
        """language core;
extend with #records;

fn main(n : Nat) -> Nat {
  return {a = n, b = true}.a
}
""",
    ),
    (
        "err_unexpected_field_access",
        """language core;
extend with #records;

fn main(n : Nat) -> Nat {
  return {a = n}.b
}
""",
    ),
    (
        "err_duplicate_record_fields",
        """language core;
extend with #records;

fn main(n : Nat) -> {a : Nat} {
  return {a = n, a = n}
}
""",
    ),
    (
        "ok_sum_match",
        """language core;
extend with #sum-types;
extend with #type-ascriptions;

fn main(n : Nat) -> Nat {
  return match (inl(n) as (Nat + Bool)) {
    inl(x) => x | inr(y) => 0
  }
}
""",
    ),
    (
        "err_ambiguous_sum_type",
        """language core;
extend with #sum-types;

fn main(n : Nat) -> Nat {
  return inl(n)
}
""",
    ),
    (
        "err_empty_match",
        """language core;
extend with #sum-types;
extend with #type-ascriptions;

fn main(n : Nat) -> Nat {
  return match (inl(n) as (Nat + Nat)) {}
}
""",
    ),
    (
        "err_nonexhaustive_match_sum",
        """language core;
extend with #sum-types;
extend with #type-ascriptions;

fn main(n : Nat) -> Nat {
  return match (inl(n) as (Nat + Nat)) { inl(x) => x }
}
""",
    ),
    (
        "ok_variant_match",
        """language core;
extend with #variants;
extend with #type-ascriptions;

fn main(n : Nat) -> Nat {
  return match (<| left = n |> as <| left : Nat, right : Nat |>) {
    <| left = x |> => x | <| right = y |> => y
  }
}
""",
    ),
    (
        "err_ambiguous_variant_type",
        """language core;
extend with #variants;

fn main(n : Nat) -> Nat {
  return <| left = n |>
}
""",
    ),
    (
        "ok_list_head",
        """language core;
extend with #lists;

fn main(n : Nat) -> Nat {
  return List::head(cons(n, []))
}
""",
    ),
    (
        "err_not_a_list",
        """language core;
extend with #lists;

fn main(n : Nat) -> Nat {
  return List::head(n)
}
""",
    ),
    (
        "err_ambiguous_empty_list",
        """language core;
extend with #lists;

fn main(n : Nat) -> Nat {
  return List::head([])
}
""",
    ),
    (
        "ok_fix",
        """language core;
extend with #fixpoint-combinator;

fn main(n : Nat) -> Nat {
  return fix(fn(x : Nat) { return x })
}
""",
    ),
    (
        "err_fix_not_function",
        """language core;
extend with #fixpoint-combinator;

fn main(n : Nat) -> Nat {
  return fix(n)
}
""",
    ),
    (
        "err_duplicate_function",
        """language core;

fn f(n : Nat) -> Nat {
  return n
}

fn f(n : Nat) -> Nat {
  return succ(n)
}

fn main(n : Nat) -> Nat {
  return n
}
""",
    ),
]

TESTS_STAGE2: list[tuple[str, str]] = [
    (
        "s2_ok_refs_sequence",
        """language core;
extend with #unit-type, #references, #let-bindings, #sequencing;

fn inc_ref(ref : &Nat) -> Unit {
  return ref := succ(*ref)
}

fn inc3(ref : &Nat) -> Nat {
  return inc_ref(ref); inc_ref(ref); inc_ref(ref); *ref
}

fn main(n : Nat) -> Nat {
  return let ref = new(n) in inc3(ref)
}
""",
    ),
    (
        "s2_err_unexpected_subtype",
        """language core;
extend with
  #structural-subtyping,
  #references,
  #top-type,
  #unit-type,
  #type-ascriptions;

fn main(x : &Nat) -> Unit {
  return x := (0 as Top)
}
""",
    ),
    (
        "s2_ok_exceptions",
        """language core;
extend with #exceptions, #exception-type-declaration;

exception type = Nat

fn fail(n : Nat) -> Bool {
  return throw(succ(0))
}

fn main(n : Nat) -> Bool {
  return try { fail(n) } catch { a => true }
}
""",
    ),
    (
        "s2_ok_type_cast",
        """language core;
extend with #type-cast, #pairs, #top-type, #structural-subtyping;

fn dup(x : Top) -> { Top, Top } {
  return { x, x }
}

fn main(n : Nat) -> Nat {
  return (dup(n) cast as {Nat, Nat}).1
}
""",
    ),
    (
        "s2_ok_ambiguous_bot",
        """language core;
extend with #ambiguous-type-as-bottom, #structural-subtyping, #sum-types;

fn main(n : Nat) -> Bool + Nat {
  return (fn (x : Nat) {
    return inr(x)
  })(n)
}
""",
    ),
    (
        "s2_err_exception_not_declared",
        """language core;
extend with #exceptions;

fn main(n : Nat) -> Nat {
  return throw(0)
}
""",
    ),
    (
        "s2_ok_try_with",
        """language core;
extend with #exceptions, #exception-type-declaration;

exception type = Nat

fn maybe(n : Nat) -> Nat {
  return try { throw(0) } with { n }
}

fn main(n : Nat) -> Nat {
  return maybe(n)
}
""",
    ),
]

TESTS_STAGE3: list[tuple[str, str]] = [
    (
        "s3_ok_recon_main",
        """language core;
extend with #type-reconstruction;

fn main(n : auto) -> auto {
  return n
}
""",
    ),
    (
        "s3_ok_recon_square",
        """language core;
extend with #type-reconstruction;

fn Nat::add(n : auto) -> fn(auto) -> auto {
  return fn(m : auto) {
    return Nat::rec(n, m, fn(i : auto) {
      return fn(r : auto) {
        return if Nat::iszero(r) then r else succ(r)
      }
    })
  }
}

fn square(n : auto) -> auto {
  return Nat::rec(n, 0, fn(i : auto) {
    return fn(r : auto) {
      return Nat::add(i)(Nat::add(i)(succ(r)))
    }
  })
}

fn main(n : auto) -> auto {
  return square(n)
}
""",
    ),
    (
        "s3_err_auto_no_ext",
        """language core;

fn main(n : auto) -> auto {
  return n
}
""",
    ),
    (
        "s3_err_recon_unify",
        """language core;
extend with #type-reconstruction, #tuples;

fn main(f : Nat) -> { Nat, auto } {
  return { f, f(0) }
}
""",
    ),
    (
        "s3_err_recon_occurs",
        """language core;
extend with #type-reconstruction;

fn main(x : auto) -> auto {
  return fn(y : auto) { return y(y) }
}
""",
    ),
    (
        "s3_ok_identity",
        """language core;
extend with #universal-types;

generic fn identity[T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return identity[Nat](x)
}
""",
    ),
    (
        "s3_ok_const_poly",
        """language core;
extend with #universal-types;

generic fn const[X](x : X) -> forall Y. fn(Y) -> X {
  return generic [Y] fn(y : Y) { return x }
}

fn main(x : Nat) -> Nat {
  return const[Nat](x)[Bool](false)
}
""",
    ),
    (
        "s3_err_not_generic",
        """language core;
extend with #universal-types;

fn id(x : Nat) -> Nat {
  return x
}

fn main(x : Nat) -> Nat {
  return id[Nat](x)
}
""",
    ),
    (
        "s3_err_wrong_type_args",
        """language core;
extend with #universal-types;

generic fn id[T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return id[Nat, Bool](x)
}
""",
    ),
    (
        "s3_err_undefined_type_var",
        """language core;
extend with #universal-types;

fn f(x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return f(x)
}
""",
    ),
    (
        "s3_ok_const_xy",
        """language core;
extend with #universal-types;

generic fn const[X, Y](x : X) -> fn(Y) -> X {
  return fn(y : Y) { return x }
}

fn main(x : Nat) -> Nat {
  return const[Nat, Bool](x)(false)
}
""",
    ),
    (
        "s3_ok_self_app_decl",
        """language core;
extend with #universal-types;

generic fn self_app[X](f : forall X. fn(X) -> X) -> forall X. fn(X) -> X {
  return f[forall X. fn(X) -> X](f)
}

fn main(n : Nat) -> Nat {
  return n
}
""",
    ),
    (
        "s3_err_self_app_lambda",
        """language core;
extend with #universal-types;

generic fn self_app[X](f : forall X. fn(X) -> X) -> forall X. fn(X) -> X {
  return f[forall X. fn(X) -> X](f)
}

fn main(n : Nat) -> Nat {
  return self_app[Nat](fn(x : Nat) { return x })(n)
}
""",
    ),
    (
        "s3_err_dup_type_param",
        """language core;
extend with #universal-types;

generic fn bad[T, T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return bad[Nat](x)
}
""",
    ),
    (
        "s3_gating_auto_no_recon",
        """language core;
extend with #universal-types;

fn main(n : auto) -> auto {
  return n
}
""",
    ),
    (
        "s3_gating_generic_no_univ",
        """language core;
extend with #type-reconstruction;

generic fn id[T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return id[Nat](x)
}
""",
    ),
    (
        "s3_ok_recon_sum",
        """language core;
extend with #type-reconstruction, #sum-types;

fn main(n : auto) -> (Nat + Bool) {
  return inl(n)
}
""",
    ),
    (
        "s3_ok_recon_pairs",
        """language core;
extend with #type-reconstruction, #pairs;

fn main(n : auto) -> { auto, Nat } {
  return { n, 0 }
}
""",
    ),
]


def run_one(cmd: list[str], input_text: str, test_name: str, cmd_name: str) -> RunResult:
    p = subprocess.run(
        cmd,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    return RunResult(
        name=test_name,
        cmd_name=cmd_name,
        exit_code=p.returncode,
        stdout=(p.stdout or "").strip(),
        stderr=(p.stderr or "").strip(),
    )


def pretty(r: RunResult) -> str:
    return (
        f"[{r.name}] {r.cmd_name}\n"
        f"  exit: {r.exit_code}\n"
        f"  stdout: {r.stdout!r}\n"
        f"  stderr: {r.stderr!r}\n"
    )


def first_error_tag(r: RunResult) -> str | None:
    text = "\n".join([r.stdout, r.stderr])
    m = re.search(r"\[?(ERROR_[A-Z_]+)\]?", text)
    return m.group(1) if m else None


def run_suite(title: str, tests: list[tuple[str, str]]) -> tuple[int, int]:
    print(f"\n{'=' * 72}\n{title}\n{'=' * 72}\n")
    match_exit_count = 0
    match_tag_count = 0
    for name, program in tests:
        my_res = run_one(["python", "typechecker.py"], program, name, "my_typechecker")
        ref_res = run_one(
            ["docker", "run", "-i", "--rm", "fizruk/stella", "typecheck"],
            program,
            name,
            "reference_docker",
        )

        print(pretty(my_res))
        print(pretty(ref_res))

        same_exit = my_res.exit_code == ref_res.exit_code
        my_tag = first_error_tag(my_res)
        ref_tag = first_error_tag(ref_res)
        same_tag = my_tag == ref_tag
        if same_exit:
            print("  => exit status: MATCH")
            match_exit_count += 1
        else:
            print("  => exit status: DIFF")
        print(f"  => error tag: my={my_tag} ref={ref_tag} {'MATCH' if same_tag else 'DIFF'}")
        if same_tag:
            match_tag_count += 1
        print("-" * 72)

    print(f"SUMMARY ({title})")
    print(f"  total tests: {len(tests)}")
    print(f"  exit match: {match_exit_count}/{len(tests)}")
    print(f"  error tag match: {match_tag_count}/{len(tests)}")
    return match_exit_count, match_tag_count


def main() -> int:
    print("Running tests one-by-one (no subprocess timeout).\n")
    run_suite("Stage 1 (core)", TESTS)
    run_suite("Stage 2", TESTS_STAGE2)
    run_suite("Stage 3", TESTS_STAGE3)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
