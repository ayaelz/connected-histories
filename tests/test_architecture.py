"""Architecture test: keeps the hexagonal layout from eroding, whoever writes the code, person or agent.

    domain/    pure rules and data. Standard library only, and only modules that do no I/O.
    ports.py   interfaces. May use the domain, nothing else from the package.
    services/  use cases. May use the domain and the ports. Never an adapter, the CLI or an I/O module.
    adapters/  the outside world (files, HTTP, models). May use the domain and the ports, never a service.
    cli.py     the only module that wires adapters to services.

Imports are read from the source with ast, so a violation fails here before it reaches a review.
"""
from __future__ import annotations

import ast
import pathlib

import pytest

PKG = pathlib.Path(__file__).resolve().parents[1] / "src" / "connected_histories"

# Standard library modules that touch the outside world: files, network, processes, the environment.
IO_MODULES = {"io", "os", "pathlib", "shutil", "glob", "tempfile", "sqlite3", "socket", "ssl", "http", "urllib.request",
              "subprocess", "requests", "httpx", "json"}
# What the domain may import from the standard library.
DOMAIN_STDLIB = {"__future__", "re", "math", "dataclasses", "enum", "typing", "collections", "itertools", "functools",
                 "statistics", "bisect", "datetime"}


def _imports(path: pathlib.Path) -> list[tuple[int, str]]:
    """Every import in a module as (line, absolute dotted name); relative imports resolved within the package."""
    rel = path.relative_to(PKG.parent).with_suffix("")
    package = list(rel.parts[:-1])
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out += [(node.lineno, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - node.level + 1]
                name = ".".join(base + ([node.module] if node.module else []))
                if not node.module:  # "from . import x" names modules
                    out += [(node.lineno, f"{name}.{a.name}") for a in node.names]
                    continue
            else:
                name = node.module or ""
            out.append((node.lineno, name))
    return out


def _layer(name: str) -> str | None:
    parts = name.split(".")
    if parts[0] != "connected_histories" or len(parts) < 2:
        return None
    return {"domain": "domain", "services": "services", "adapters": "adapters", "ports": "ports", "cli": "cli",
            "__main__": "cli"}.get(parts[1])


def _modules(sub: str) -> list[pathlib.Path]:
    target = PKG / sub
    return sorted(target.glob("*.py")) if target.is_dir() else [target.with_suffix(".py")]


def _is(name: str, modules: set[str]) -> bool:
    return any(name == m or name.startswith(m + ".") for m in modules)


ALLOWED_LAYERS = {
    "domain": {"domain"},
    "ports": {"domain", "ports"},
    "services": {"domain", "ports", "services"},
    "adapters": {"domain", "ports", "adapters"},
}


@pytest.mark.parametrize("layer", sorted(ALLOWED_LAYERS))
def test_layers_only_depend_inward(layer):
    bad = []
    for path in _modules(layer):
        for line, name in _imports(path):
            used = _layer(name)
            if used and used not in ALLOWED_LAYERS[layer]:
                bad.append(f"{path.relative_to(PKG)}:{line} imports {name} ({layer} may not use {used})")
    assert not bad, "\n".join(bad)


def test_domain_uses_only_pure_standard_library():
    bad = [f"{p.relative_to(PKG)}:{line} imports {name}"
           for p in _modules("domain") for line, name in _imports(p)
           if not _layer(name) and not _is(name, DOMAIN_STDLIB)]
    assert not bad, "the domain must stay free of I/O and third-party code:\n" + "\n".join(bad)


def test_services_do_no_io():
    bad = []
    for p in _modules("services"):
        bad += [f"{p.relative_to(PKG)}:{line} imports {name}" for line, name in _imports(p) if _is(name, IO_MODULES)]
        tree = ast.parse(p.read_text(encoding="utf-8"))
        bad += [f"{p.relative_to(PKG)}:{n.lineno} calls open()" for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open"]
    assert not bad, "services reach the outside world only through ports:\n" + "\n".join(bad)


def test_only_cli_wires_adapters_to_services():
    wiring = []
    for p in PKG.rglob("*.py"):
        layers = {_layer(n) for _, n in _imports(p)}
        if {"adapters", "services"} <= layers:
            wiring.append(str(p.relative_to(PKG)))
    assert sorted(wiring) == ["cli.py"], f"modules that import both adapters and services: {sorted(wiring)}"


def test_the_checker_catches_a_violation(tmp_path, monkeypatch):
    """The rules above would pass vacuously if import reading were broken; plant one violation and expect it found."""
    fake = tmp_path / "connected_histories" / "services"
    fake.mkdir(parents=True)
    (fake / "leaky.py").write_text("from ..adapters.llm import chat\nimport urllib.request\n")
    monkeypatch.setattr(__import__(__name__), "PKG", tmp_path / "connected_histories")
    names = [n for _, n in _imports(fake / "leaky.py")]
    assert "connected_histories.adapters.llm" in names and _layer(names[0]) == "adapters"
    assert _is("urllib.request", IO_MODULES)
