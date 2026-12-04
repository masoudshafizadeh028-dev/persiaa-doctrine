# -*- coding: utf-8 -*-
"""اجرای فازی سنگین — پروفایل hypothesis با نمونه‌های زیاد
استفاده: python3 tests/fuzz.py   (یا: make fuzz)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hypothesis import settings  # noqa: E402

settings.register_profile("fuzz", max_examples=800, deadline=None,
                          suppress_health_check=list(settings.default.suppress_health_check))
settings.load_profile("fuzz")

import pytest  # noqa: E402

if __name__ == "__main__":
    sys.exit(pytest.main([
        "-q", "-p", "no:cacheprovider",
        os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "test_bugs_properties.py"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "test_invariants.py"),
    ]))
