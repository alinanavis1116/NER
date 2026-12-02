"""Dependency-free test runner: python run_tests.py   (pytest also works: pytest tests/)"""
import importlib
import inspect
import pkgutil
import sys
import traceback

sys.path.insert(0, ".")
import tests  # noqa: E402

failures = 0
total = 0
for info in sorted(pkgutil.iter_modules(tests.__path__), key=lambda i: i.name):
    if not info.name.startswith("test_"):
        continue
    module = importlib.import_module(f"tests.{info.name}")
    for name, fn in sorted(inspect.getmembers(module, inspect.isfunction)):
        if not name.startswith("test_") or fn.__module__ != module.__name__:
            continue
        total += 1
        try:
            fn()
            print(f"PASS {info.name}.{name}")
        except Exception:
            failures += 1
            print(f"FAIL {info.name}.{name}")
            traceback.print_exc()
print(f"\n{total - failures}/{total} tests passed")
sys.exit(1 if failures else 0)
