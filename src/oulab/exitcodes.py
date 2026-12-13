"""CLI exit codes (design 13.3). Code 5 is the authoritative signal of an invalid run."""

from enum import IntEnum


class ExitCode(IntEnum):
    OK = 0
    USAGE_OR_CONFIG = 1
    INCOMPLETE_INPUT = 2
    INTEGRATION_CONFLICT = 3
    INTEGRATION_INVALID = 4
    VALIDATION_INVALID = 5
    VALIDATION_FAILED = 6
    EXPORT_FAILED = 7
    INTERRUPTED = 8
    INTERNAL_ERROR = 10
