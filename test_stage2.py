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
        name="ok_refs_sequence",
        program="""language core;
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
        expected_exit=0,
    ),
    Case(
        name="err_unexpected_subtype_assign",
        program="""language core;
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
        expected_exit=1,
        expected_error="ERROR_UNEXPECTED_SUBTYPE",
    ),
    Case(
        name="ok_exceptions",
        program="""language core;
extend with #exceptions, #exception-type-declaration;

exception type = Nat

fn fail(n : Nat) -> Bool {
  return throw(succ(0))
}

fn main(n : Nat) -> Bool {
  return try { fail(n) } catch { a => true }
}
""",
        expected_exit=0,
    ),
    Case(
        name="err_exception_not_declared",
        program="""language core;
extend with #exceptions;

fn main(n : Nat) -> Nat {
  return throw(0)
}
""",
        expected_exit=1,
        expected_error="ERROR_EXCEPTION_TYPE_NOT_DECLARED",
    ),
    Case(
        name="ok_type_cast_dup",
        program="""language core;
extend with #type-cast, #pairs, #top-type, #structural-subtyping;

fn dup(x : Top) -> { Top, Top } {
  return { x, x }
}

fn main(n : Nat) -> Nat {
  return (dup(n) cast as {Nat, Nat}).1
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_ambiguous_bot_sum",
        program="""language core;
extend with #ambiguous-type-as-bottom, #structural-subtyping, #sum-types;

fn main(n : Nat) -> Bool + Nat {
  return (fn (x : Nat) {
    return inr(x)
  })(n)
}
""",
        expected_exit=0,
    ),
    Case(
        name="ok_try_with",
        program="""language core;
extend with #exceptions, #exception-type-declaration;

exception type = Nat

fn maybe(n : Nat) -> Nat {
  return try { throw(0) } with { n }
}

fn main(n : Nat) -> Nat {
  return maybe(n)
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
    tag = extract_error_tag(out)
    ok = proc.returncode == case.expected_exit
    if case.expected_error is not None:
        ok = ok and (tag == case.expected_error)
    print(f"[{case.name}] exit={proc.returncode} tag={tag}")
    if not ok:
        print(case.program)
        print(out.strip())
    return ok


def main() -> int:
    passed = sum(1 for c in CASES if run_case(c))
    print(f"Passed {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
