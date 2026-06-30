import os

# Literal values (NOT via shell — avoids MSYS path expansion of leading '/')
os.environ["ACC_URL"] = "http://localhost:8080"
os.environ["ACC_API_KEY"] = "/zWgZdpBePIBiBbxVftRw6HjIyMFFb/u1tkpYqzxUiY="
os.environ["GOVERNANCE_API_KEY"] = "X250XS6RptUUdqcglRDh1OZ4woBm3qIFr2q42uUazi8="
os.environ["VG_URL"] = "http://localhost:4000"

import pytest

# Run the accumulator/ZKP/security suite with corrected env
sys_code = pytest.main([
    "test_accumulator.py",
    "-v",
    "--tb=short",
    "-p", "no:cacheprovider",
])
raise SystemExit(sys_code)
