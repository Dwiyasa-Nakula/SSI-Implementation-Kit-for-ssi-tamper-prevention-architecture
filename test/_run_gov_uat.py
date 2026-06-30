"""Wrapper to run test_governance_uat.py with correct env values.

The Git Bash (MSYS) shell mangles env values that start with '/' (path
expansion), so we set them here in-process with the literal values taken
from the Kubernetes secret `ssi-secrets`.
"""
import os
import sys
import runpy

# Literal secret values from kubectl -n ssi-network get secret ssi-secrets
os.environ["GOV_JWT_SECRET"] = "3/xmjGN/Xsrxq74xagCOA+fq6TSQenYodEYhhiGzHMc="
os.environ["ACC_API_KEY"] = "/zWgZdpBePIBiBbxVftRw6HjIyMFFb/u1tkpYqzxUiY="
os.environ["GOVERNANCE_API_KEY"] = "X250XS6RptUUdqcglRDh1OZ4woBm3qIFr2q42uUazi8="

# Run the real test as __main__
runpy.run_path("test_governance_uat.py", run_name="__main__")
