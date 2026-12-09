"""بارگذاری موتور دکترین برای تست‌ها — از دایرکتوری والد پروژه"""
import importlib.util
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
_ENGINE_PATH = os.path.join(_ROOT, "doctrine_engine.py")


@pytest.fixture(scope="session")
def engine_cls():
    spec = importlib.util.spec_from_file_location("doctrine_engine", _ENGINE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.DoctrineEngine


@pytest.fixture(scope="session")
def engine(engine_cls):
    return engine_cls()


@pytest.fixture(scope="session")
def engine_mod():
    spec = importlib.util.spec_from_file_location("doctrine_engine", _ENGINE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
