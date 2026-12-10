"""Every case in cases/*.yaml runs through conftest.test_case (one test per case x role)."""
from conftest import test_case  # noqa: F401  (re-export so pytest collects it here)
