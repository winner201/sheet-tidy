"""Tests for the CLI."""

import json

from sheettidy.cli import main


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


MESSY = """台账
部门,金额
华东,"1,000"
华南,200
合计,1200
"""


def test_cli_to_file(tmp_path, capsys):
    source = _write(tmp_path, "in.csv", MESSY)
    output = tmp_path / "out.csv"
    code = main([str(source), "-o", str(output)])
    assert code == 0
    lines = output.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "部门,金额"
    assert lines[1] == "华东,1000"
    assert len(lines) == 3
    assert "header row 2" in capsys.readouterr().err


def test_cli_stdout_json(tmp_path, capsys):
    source = _write(tmp_path, "in.csv", MESSY)
    code = main([str(source), "--format", "json", "-q"])
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0] == {"部门": "华东", "金额": 1000}


def test_cli_report(tmp_path):
    source = _write(tmp_path, "in.csv", MESSY)
    report = tmp_path / "report.json"
    main([str(source), "-o", str(tmp_path / "out.csv"), "--report", str(report), "-q"])
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data[str(source)]["in"]["totals_rows_dropped"] == 1


def test_cli_list_sheets_csv(tmp_path, capsys):
    source = _write(tmp_path, "in.csv", MESSY)
    assert main([str(source), "--list-sheets"]) == 0
    assert str(source) in capsys.readouterr().out
