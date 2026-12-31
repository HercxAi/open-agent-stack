from __future__ import annotations

from open_agent_stack.interfaces.cli import main


def test_cli_help(capsys) -> None:
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    captured = capsys.readouterr()
    assert "Open Agent Stack" in captured.out
