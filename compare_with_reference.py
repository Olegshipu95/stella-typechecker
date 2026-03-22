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
    m = re.search(r"ERROR_[A-Z_]+", text)
    return m.group(0) if m else None


def main() -> int:
    print("Running tests one-by-one (no subprocess timeout).\n")
    match_exit_count = 0
    match_tag_count = 0
    for name, program in TESTS:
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

    print("SUMMARY")
    print(f"  total tests: {len(TESTS)}")
    print(f"  exit match: {match_exit_count}/{len(TESTS)}")
    print(f"  error tag match: {match_tag_count}/{len(TESTS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
