"""Template: run against a TEST environment with two test users. Fill in the env vars.
Rename to test_s4_*.py to have pytest collect it."""
import os

import pytest

from adapter_template import fetch_usage  # replace with the real adapter module

pytestmark = pytest.mark.skipif(not os.environ.get("S4_TOKEN_A"), reason="no test tokens")


async def test_response_shape_has_only_expected_keys():
    r = await fetch_usage(os.environ["S4_TOKEN_A"])
    assert set(r) == {"registered", "features_used"}


async def test_two_test_users_get_different_results():
    a = await fetch_usage(os.environ["S4_TOKEN_A"])
    b = await fetch_usage(os.environ["S4_TOKEN_B"])
    assert a != b, "test users should have different data; if equal, check that the token decides the subject"
