"""Shared identifiers for recovery policies and benchmark comparisons."""
from enum import StrEnum


class RecoveryMethod(StrEnum):
    PRESERVE_ALL = "preserve_all"
    REGENERATE_ALL = "regenerate_all"
    REACHABILITY_ROLLBACK = "reachability_rollback"
    INDEPENDENT_VALIDITY = "independent_validity"
    EXPECTED_LOSS = "expected_loss"
    RACE = "race"
    CONDITIONED_RACE = "conditioned_race"
