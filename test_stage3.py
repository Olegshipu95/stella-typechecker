from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass


@dataclass
class Case:
    name: str
    program: str
    expected_exit: int
    expected_error: str | None = None


CASES: list[Case] = [
    Case(
        name="ok_recon_identity",
        program="""language core;
extend with #type-reconstruction;

fn main(n : auto) -> auto {
  return n
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_recon_square",
        program="""language core;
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
        expected_exit=0,
    ),
    Case(
        name="err_auto_without_extension",
        program="""language core;

fn main(n : auto) -> auto {
  return n
}
""",
        expected_exit=1,
        expected_error="ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
    ),
    Case(
        name="err_recon_unify",
        program="""language core;
extend with #type-reconstruction, #tuples;

fn main(f : Nat) -> { Nat, auto } {
  return { f, f(0) }
}
""",
        expected_exit=1,
        expected_error="ERROR_NOT_A_FUNCTION",
    ),
    Case(
        name="err_recon_occurs",
        program="""language core;
extend with #type-reconstruction;

fn main(x : auto) -> auto {
  return fn(y : auto) { return y(y) }
}
""",
        expected_exit=1,
        expected_error="ERROR_OCCURS_CHECK_INFINITE_TYPE",
    ),
    Case(
        name="ok_identity",
        program="""language core;
extend with #universal-types;

generic fn identity[T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return identity[Nat](x)
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_const_poly",
        program="""language core;
extend with #universal-types;

generic fn const[X](x : X) -> forall Y. fn(Y) -> X {
  return generic [Y] fn(y : Y) { return x }
}

fn main(x : Nat) -> Nat {
  return const[Nat](x)[Bool](false)
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_const_two_params",
        program="""language core;
extend with #universal-types;

generic fn const[X, Y](x : X) -> fn(Y) -> X {
  return fn(y : Y) { return x }
}

fn main(x : Nat) -> Nat {
  return const[Nat, Bool](x)(false)
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_self_app_decl",
        program="""language core;
extend with #universal-types;

generic fn self_app[X](f : forall X. fn(X) -> X) -> forall X. fn(X) -> X {
  return f[forall X. fn(X) -> X](f)
}

fn main(n : Nat) -> Nat {
  return n
}
""",
        expected_exit=0,
    ),
    Case(
        name="err_self_app_main_lambda",
        program="""language core;
extend with #universal-types;

generic fn self_app[X](f : forall X. fn(X) -> X) -> forall X. fn(X) -> X {
  return f[forall X. fn(X) -> X](f)
}

fn main(n : Nat) -> Nat {
  return self_app[Nat](fn(x : Nat) { return x })(n)
}
""",
        expected_exit=1,
        expected_error="ERROR_UNEXPECTED_LAMBDA",
    ),
    Case(
        name="err_dup_type_param",
        program="""language core;
extend with #universal-types;

generic fn bad[T, T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return bad[Nat](x)
}
""",
        expected_exit=1,
        expected_error="ERROR_DUPLICATE_TYPE_PARAMETER",
    ),
    Case(
        name="gating_auto_without_recon",
        program="""language core;
extend with #universal-types;

fn main(n : auto) -> auto {
  return n
}
""",
        expected_exit=1,
        expected_error="ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
    ),
    Case(
        name="gating_generic_without_univ",
        program="""language core;
extend with #type-reconstruction;

generic fn id[T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return id[Nat](x)
}
""",
        expected_exit=1,
        expected_error="ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
    ),
    Case(
        name="err_not_generic",
        program="""language core;
extend with #universal-types;

fn id(x : Nat) -> Nat {
  return x
}

fn main(x : Nat) -> Nat {
  return id[Nat](x)
}
""",
        expected_exit=1,
        expected_error="ERROR_NOT_A_GENERIC_FUNCTION",
    ),
    Case(
        name="err_wrong_type_args",
        program="""language core;
extend with #universal-types;

generic fn id[T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return id[Nat, Bool](x)
}
""",
        expected_exit=1,
        expected_error="ERROR_INCORRECT_NUMBER_OF_TYPE_ARGUMENTS",
    ),
    Case(
        name="err_undefined_type_var",
        program="""language core;
extend with #universal-types;

fn f(x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return f(x)
}
""",
        expected_exit=1,
        expected_error="ERROR_UNDEFINED_TYPE_VARIABLE",
    ),
    Case(
        name="ok_recon_sum",
        program="""language core;
extend with #type-reconstruction, #sum-types;

fn main(n : auto) -> (Nat + Bool) {
  return inl(n)
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_recon_pairs",
        program="""language core;
extend with #type-reconstruction, #pairs;

fn main(n : auto) -> { auto, Nat } {
  return { n, 0 }
}
""",
        expected_exit=0,
    ),
    Case(
        name="err_generic_without_extension",
        program="""language core;

generic fn id[T](x : T) -> T {
  return x
}

fn main(x : Nat) -> Nat {
  return id[Nat](x)
}
""",
        expected_exit=1,
        expected_error="ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION",
    ),
]


def first_error_tag(stderr: str, stdout: str) -> str | None:
    text = stdout + "\n" + stderr
    m = re.search(r"ERROR_[A-Z_]+", text)
    return m.group(0) if m else None


def run_case(case: Case) -> tuple[bool, str]:
    p = subprocess.run(
        ["python", "typechecker.py"],
        input=case.program,
        text=True,
        capture_output=True,
        check=False,
    )
    ok_exit = p.returncode == case.expected_exit
    tag = first_error_tag(p.stderr, p.stdout)
    ok_tag = True
    if case.expected_error is not None:
        ok_tag = tag == case.expected_error
    elif case.expected_exit != 0:
        ok_tag = tag is not None
    if ok_exit and ok_tag:
        return True, ""
    return False, (
        f"exit={p.returncode} expected={case.expected_exit} tag={tag} expected_tag={case.expected_error}\n"
        f"stderr={p.stderr!r}\nstdout={p.stdout!r}"
    )


def main() -> int:
    failed = 0
    for case in CASES:
        ok, detail = run_case(case)
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {case.name}")
        if not ok:
            print(f"  {detail}")
            failed += 1
    print(f"\n{len(CASES) - failed}/{len(CASES)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
