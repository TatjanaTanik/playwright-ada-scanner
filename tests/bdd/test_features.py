# Runs every scenario in tests/bdd/features (new .feature files are picked up automatically)
from pytest_bdd import scenarios

scenarios("features")
