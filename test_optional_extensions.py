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
        name="ok_natural_literals",
        program="""language core;
extend with #natural-literals;

fn main(n : Nat) -> Nat {
  return succ(41)
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_nullary_function",
        program="""language core;
extend with #nullary-functions;

fn zero() -> Nat {
  return 0
}

fn main(n : Nat) -> Nat {
  return zero()
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_multiparam_function",
        program="""language core;
extend with #multiparameter-functions;

fn first(x : Nat, y : Nat) -> Nat {
  return x
}

fn main(n : Nat) -> Nat {
  return first(n, n)
}
""",
        expected_exit=0,
    ),
    Case(
        name="err_incorrect_arity_of_main",
        program="""language core;
extend with #nullary-functions, #multiparameter-functions;

fn main() -> Nat {
  return 0
}
""",
        expected_exit=1,
        expected_error="ERROR_INCORRECT_ARITY_OF_MAIN",
    ),
    Case(
        name="err_incorrect_number_of_arguments",
        program="""language core;
extend with #multiparameter-functions;

fn plus_like(x : Nat, y : Nat) -> Nat {
  return x
}

fn main(n : Nat) -> Nat {
  return plus_like(n)
}
""",
        expected_exit=1,
        expected_error="ERROR_INCORRECT_NUMBER_OF_ARGUMENTS",
    ),
    Case(
        name="err_unexpected_lambda_param_count",
        program="""language core;
extend with #type-ascriptions, #multiparameter-functions;

fn main(n : Nat) -> Nat {
  return (fn(x : Nat) { return x }) as fn(Nat, Nat) -> Nat
}
""",
        expected_exit=1,
        expected_error="ERROR_UNEXPECTED_NUMBER_OF_PARAMETERS_IN_LAMBDA",
    ),
    Case(
        name="ok_nested_function_declaration",
        program="""language core;
extend with #nested-function-declarations;

fn main(n : Nat) -> Nat {
  fn inc(x : Nat) -> Nat {
    return succ(x)
  }
  return inc(n)
}
""",
        expected_exit=0,
    ),
]


def extract_error_tag(text: str) -> str | None:
    m = re.search(r"ERROR_[A-Z_]+", text)
    return m.group(0) if m else None


def run_case(case: Case) -> bool:
    proc = subprocess.run(
        ["python", "typechecker.py"],
        input=case.program,
        text=True,
        capture_output=True,
        check=False,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    actual_tag = extract_error_tag(out)
    ok = proc.returncode == case.expected_exit
    if case.expected_error is not None:
        ok = ok and (actual_tag == case.expected_error)
    print(f"[{case.name}] exit={proc.returncode} expected={case.expected_exit} tag={actual_tag}")
    if not ok:
        print("---- program ----")
        print(case.program)
        print("---- output ----")
        print(out.strip())
    return ok


def main() -> int:
    passed = 0
    for case in CASES:
        if run_case(case):
            passed += 1
    total = len(CASES)
    print(f"Passed {passed}/{total}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
