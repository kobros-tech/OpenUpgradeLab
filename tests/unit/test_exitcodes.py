from oulab.exitcodes import ExitCode


def test_exit_codes_match_the_design_table():
    assert {c.name: int(c) for c in ExitCode} == {
        "OK": 0,
        "USAGE_OR_CONFIG": 1,
        "INCOMPLETE_INPUT": 2,
        "INTEGRATION_CONFLICT": 3,
        "INTEGRATION_INVALID": 4,
        "VALIDATION_INVALID": 5,
        "VALIDATION_FAILED": 6,
        "EXPORT_FAILED": 7,
        "INTERRUPTED": 8,
        "INTERNAL_ERROR": 10,
    }


def test_zero_test_exit_code_is_five():
    assert int(ExitCode.VALIDATION_INVALID) == 5
