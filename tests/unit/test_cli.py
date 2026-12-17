import subprocess
import sys

import pytest

from oulab import __version__
from oulab.cli import COMMANDS, build_parser, main
from oulab.exitcodes import ExitCode

IMPLEMENTED = {"collect"}  # grows phase by phase
DEFERRED = {"doctor", "schema"}  # deferred by decision F-8 (docs/decisions.md)


def test_help_lists_every_command():
    text = build_parser().format_help()
    for name in COMMANDS:
        assert name in text
    for name in DEFERRED:
        assert f"  {name} " not in text


def test_console_script_help_lists_all_commands():
    result = subprocess.run(["oulab", "--help"], capture_output=True, text=True, check=False)
    assert result.returncode == 0
    for name in COMMANDS:
        assert name in result.stdout


def test_module_entrypoint_help():
    result = subprocess.run(
        [sys.executable, "-m", "oulab.cli", "--help"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0


def test_version(capsys):
    assert main(["--version"]) == 0
    assert __version__ in capsys.readouterr().out


@pytest.mark.parametrize("name", sorted(set(COMMANDS) - IMPLEMENTED))
def test_every_stage_is_an_honest_stub(name, capsys):
    code = main([name])
    err = capsys.readouterr().err
    assert code != int(ExitCode.OK), "a stub must never report success"
    assert "not implemented yet" in err
    assert COMMANDS[name][1].split(",")[0].strip() in err


def test_unknown_command_is_a_usage_error():
    assert main(["bogus"]) == int(ExitCode.USAGE_OR_CONFIG)


def test_out_inside_git_worktree_is_refused(tmp_path, capsys):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    code = main(["--out", str(tmp_path / "out"), "collect"])
    assert code == int(ExitCode.USAGE_OR_CONFIG)
    assert "inside the Git working tree" in capsys.readouterr().err


def test_out_outside_worktree_reaches_the_stub(tmp_path, capsys):
    code = main(["--out", str(tmp_path / "out"), "verify"])
    assert code == int(ExitCode.USAGE_OR_CONFIG)
    assert "not implemented yet" in capsys.readouterr().err


def test_invalid_config_is_reported(tmp_path, capsys):
    bad = tmp_path / "bad.yml"
    bad.write_text("transition: {from: '19.0', to: '21.0'}\n")
    assert main(["--config", str(bad), "collect"]) == int(ExitCode.USAGE_OR_CONFIG)
    assert "consecutive" in capsys.readouterr().err
