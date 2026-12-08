"""Exercise the installed console script against Python projects."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
BIN = Path(sys.executable).with_name(
    name="no-tuple-returns.exe" if sys.platform == "win32" else "no-tuple-returns"
)


def run(project: Path, /, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args=[str(BIN), *args], cwd=project, capture_output=True, text=True, check=False
    )


def test_diagnostics_match_golden() -> None:
    result = run(FIXTURES, "returns.py", "allowed.py")
    assert result.returncode == 1, result.stderr
    assert result.stderr == ""
    assert result.stdout == (FIXTURES / "diagnostics.txt").read_text()


def test_imports_help_inference_without_reporting_unselected_files() -> None:
    result = run(FIXTURES, "returns.py", "--output-format", "json")
    assert result.returncode == 1, result.stderr
    diagnostics = json.loads(s=result.stdout)
    assert {item["path"] for item in diagnostics} == {"returns.py"}
    assert {
        "path": "returns.py",
        "line": 63,
        "column": 5,
        "code": "NTR001",
        "message": "`imported_call` returns a value containing a tuple",
    } in diagnostics


def test_stub_contract() -> None:
    result = run(FIXTURES, "reporting.pyi")
    assert result.returncode == 1, result.stderr
    assert result.stdout == (
        "reporting.pyi:6:1: NTR001 `imported_pairs`"
        " declares a return type containing a tuple\n"
    )


def test_discovery_and_suppression(*, tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text(data="ignored.py\n")
    (tmp_path / "ignored.py").write_text(data="def skip(): return 1, 2\n")
    (tmp_path / ".hidden.py").write_text(data="def skip(): return 1, 2\n")
    (tmp_path / "generated.py").write_text(
        data="# ruff: noqa: NTR001\ndef skip(): return 1, 2\n"
    )
    (tmp_path / "allowed.py").write_text(data="def clean(): return 1\n")

    assert run(tmp_path, "--output-format", "json").stdout == "[]\n"
    assert run(tmp_path, "ignored.py").returncode == 1


@pytest.mark.parametrize(
    argnames=("name", "source", "message"),
    argvalues=[
        ("other.txt", "a file", "is not a Python source file"),
        ("broken.py", "def unfinished(", "error:"),
    ],
)
def test_operational_errors(
    *, tmp_path: Path, name: str, source: str, message: str
) -> None:
    (tmp_path / name).write_text(data=source)
    result = run(tmp_path, name)
    assert result.returncode == 2
    assert result.stdout == ""
    assert message in result.stderr


def test_missing_path(*, tmp_path: Path) -> None:
    result = run(tmp_path, "missing.py")
    assert result.returncode == 2
    assert "missing.py does not exist" in result.stderr


def test_recursive_aliases_and_calls(*, tmp_path: Path) -> None:
    (tmp_path / "tree.py").write_text(
        data="from typing import TypeAlias\n"
        "Tree: TypeAlias = list['Tree'] | str\n"
        "WithPair: TypeAlias = list['WithPair'] | tuple[int, int]\n"
        "def clean() -> Tree: return []\n"
        "def bad() -> WithPair: return []\n"
        "def cycle(): return other()\n"
        "def other(): return cycle()\n"
    )
    result = run(tmp_path)
    assert result.returncode == 1, result.stderr
    assert result.stdout == (
        "tree.py:5:1: NTR001 `bad` declares a return type containing a tuple\n"
    )


def test_unrelated_typing_errors_do_not_mask_returns(*, tmp_path: Path) -> None:
    (tmp_path / "example.py").write_text(
        data="value: int = 'unrelated error'\n"
        "def broken_contract() -> int:\n"
        "    return (1, 2)  # noqa: OTHER001\n"
        "def blank_suppression():\n"
        "    return 3, 4  # noqa\n"
    )
    result = run(tmp_path)
    assert result.returncode == 1
    assert result.stderr == ""
    assert result.stdout == (
        "example.py:3:5: NTR001 `broken_contract` returns a value containing a tuple\n"
    )


def test_version_and_module_entry_point(*, tmp_path: Path) -> None:
    installed = run(tmp_path, "--version")
    as_module = subprocess.run(
        args=[sys.executable, "-m", "no_tuple_returns", "--version"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert installed.returncode == 0
    assert installed.stdout == as_module.stdout
    assert installed.stdout.strip()


def test_explicit_implementation_and_stub(*, tmp_path: Path) -> None:
    (tmp_path / "example.py").write_text(data="def run(): return 1, 2\n")
    (tmp_path / "example.pyi").write_text(data="def run() -> tuple[int, int]: ...\n")
    result = run(tmp_path, "example.py", "example.pyi")
    assert result.returncode == 1, result.stderr
    assert result.stdout.splitlines() == [
        "example.py:1:12: NTR001 `run` returns a value containing a tuple",
        "example.pyi:1:1: NTR001 `run` declares a return type containing a tuple",
    ]


def test_variable_length_tuples_are_allowed_and_items_are_checked(
    *,
    tmp_path: Path,
) -> None:
    (tmp_path / "sample_collections.py").write_text(
        data="from collections.abc import Sequence\n"
        "from dataclasses import dataclass\n"
        "from typing import TypeVarTuple, Unpack\n"
        "Items = TypeVarTuple('Items')\n"
        "def declared(items: list[str]) -> tuple[str, ...]:\n"
        "    return tuple(items)\n"
        "def spread(items: tuple[str, ...]):\n"
        "    return (*items,)\n"
        "def composed(left: list[str], right: list[str]):\n"
        "    return (*left, *right)\n"
        "def forwarded(items: tuple[Unpack[Items]]) -> tuple[Unpack[Items]]:\n"
        "    return items\n"
        "def nested_fixed() -> tuple[tuple[str, int], ...]:\n"
        "    raise NotImplementedError\n"
        "def from_pairs(items: list[tuple[str, int]]):\n"
        "    return (*items,)\n"
        "def headed(items: tuple[int, ...]) -> tuple[str, *tuple[int, ...]]:\n"
        "    return ('header', *items)\n"
        "@dataclass\n"
        "class Collection:\n"
        "    items: tuple[str, ...]\n"
        "def as_field(items: tuple[str, ...]) -> Collection:\n"
        "    return Collection(items)\n"
        "def finite_branch(value: bool) -> tuple[str, ...]:\n"
        "    if value:\n"
        "        return ('one',)\n"
        "    return ()\n"
        "def advertised_sequence() -> Sequence[str]:\n"
        "    return ('one', 'two')\n"
        "def nested_in_sequence() -> Sequence[object]:\n"
        "    return (('key', 1),)\n"
    )
    result = run(tmp_path, "sample_collections.py", "--output-format", "json")
    assert result.returncode == 1, result.stderr
    assert [item["message"] for item in json.loads(s=result.stdout)] == [
        "`nested_fixed` declares a return type containing a tuple",
        "`from_pairs` returns a value containing a tuple",
        "`headed` declares a return type containing a tuple",
        "`nested_in_sequence` returns a value containing a tuple",
    ]
