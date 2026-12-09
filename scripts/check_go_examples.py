#!/usr/bin/env python3
"""Compile and run the verified Go examples embedded in the theory.

The theory in ``projects/*/PROJECT.md`` is the canonical source for the site.
Code examples that claim to be verified are marked with a comment on the first
line inside the fence:

    ```go
    // verified: go build
    package main
    ...
    ```

Supported markers:

- ``// verified: go build`` — a complete ``package main`` file. The script runs
  ``go build`` and ``go vet`` in an isolated module (stdlib only).
- ``// verified: go test`` — a complete ``package main`` test file (usually a
  benchmark). The script runs ``go test -run . -bench . -benchtime=1x``.

Examples without a marker are illustrative fragments and are skipped on
purpose: they reference types and variables from the surrounding project.

Usage:
    python3 scripts/check_go_examples.py
    python3 scripts/check_go_examples.py --list
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = sorted(ROOT.glob("projects/*/PROJECT.md"))
TEMP_ROOT = Path("/tmp/opencode")
GO_MOD = "module example.local/theorycheck\n\ngo 1.27\n"

FENCE_RE = re.compile(r"^```go[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)
MARKER_RE = re.compile(r"^\s*//\s*verified:\s*(go build|go test)\s*$")


@dataclass(frozen=True)
class Example:
    path: Path
    line: int
    mode: str
    code: str

    @property
    def label(self) -> str:
        rel = self.path.relative_to(ROOT)
        return f"{rel}:{self.line} ({self.mode})"


def find_examples() -> list[Example]:
    examples: list[Example] = []
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        for match in FENCE_RE.finditer(text):
            code = match.group(1)
            first_lines = code.splitlines()[:3]
            marker = None
            for line in first_lines:
                found = MARKER_RE.match(line)
                if found:
                    marker = found.group(1)
                    break
            if marker is None:
                continue
            line = text.count("\n", 0, match.start()) + 1
            if "package main" not in code:
                raise ValueError(
                    f"{path.relative_to(ROOT)}:{line}: verified example must be "
                    "a complete `package main` file"
                )
            examples.append(Example(path=path, line=line, mode=marker, code=code))
    return examples


def go_env() -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "GO111MODULE": "on",
            "GOWORK": "off",
            "GOPROXY": "off",  # examples must use the standard library only
            "CGO_ENABLED": "0",
        }
    )
    return env


def run_example(example: Example, verbose: bool) -> tuple[bool, str]:
    parent = str(TEMP_ROOT) if TEMP_ROOT.is_dir() else None
    workdir = Path(tempfile.mkdtemp(prefix="theorycheck-", dir=parent))
    try:
        (workdir / "go.mod").write_text(GO_MOD, encoding="utf-8")
        if example.mode == "go build":
            (workdir / "main.go").write_text(example.code, encoding="utf-8")
        else:
            (workdir / "example_test.go").write_text(example.code, encoding="utf-8")

        commands = (
            [["go", "build", "./..."], ["go", "vet", "./..."]]
            if example.mode == "go build"
            else [["go", "test", "-run", ".", "-bench", ".", "-benchtime=1x", "./..."]]
        )
        output_parts: list[str] = []
        for command in commands:
            result = subprocess.run(
                command,
                cwd=workdir,
                env=go_env(),
                capture_output=True,
                text=True,
                timeout=120,
            )
            output = (result.stdout + result.stderr).strip()
            output_parts.append(output)
            if verbose or result.returncode != 0:
                print(f"  $ {' '.join(command)}")
                if output:
                    print("\n".join("    " + line for line in output.splitlines()))
            if result.returncode != 0:
                return False, "\n".join(part for part in output_parts if part)
        return True, "\n".join(part for part in output_parts if part)
    except subprocess.TimeoutExpired:
        return False, "timed out after 120s"
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="only list verified examples")
    parser.add_argument("--verbose", action="store_true", help="print every go command")
    args = parser.parse_args()

    if shutil.which("go") is None:
        print("error: go is not installed or not in PATH", file=sys.stderr)
        return 2

    try:
        examples = find_examples()
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.list:
        for example in examples:
            print(example.label)
        return 0

    if not examples:
        print("error: no verified Go examples found", file=sys.stderr)
        return 1

    print(f"Checking {len(examples)} verified Go examples")
    failures = 0
    for example in examples:
        print(f"- {example.label}")
        ok, output = run_example(example, args.verbose)
        if ok:
            print("  ok")
            continue
        failures += 1
        print("  FAIL")
        if not output:
            print("    no output")

    if failures:
        print(f"\n{failures} of {len(examples)} examples failed", file=sys.stderr)
        return 1
    print(f"\nAll {len(examples)} examples passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
