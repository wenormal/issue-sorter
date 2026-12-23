"""No module of the package imports a network library."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MODULES = sorted((ROOT / "issue_sorter").rglob("*.py"))
NETWORK = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "asyncio",
           "xmlrpc"}


def network_imports(source):
    """The network libraries that the source imports, at any depth."""
    names = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.append(node.module)
    return sorted({name.split(".")[0] for name in names} & NETWORK)


def test_there_are_modules_to_check():
    assert {"cli.py", "providers.py", "sort.py"} <= {p.name for p in MODULES}


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.name)
def test_module_imports_no_network_library(path):
    assert network_imports(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("source, found", [
    ("import socket", ["socket"]),
    ("import os, http.client", ["http"]),
    ("from urllib.request import urlopen", ["urllib"]),
    ("def f():\n    import asyncio as a", ["asyncio"]),
    ("from xmlrpc import client", ["xmlrpc"]),
    ("from .http import x\nimport json", []),
])
def test_checker_finds_network_imports(source, found):
    assert network_imports(source) == found
