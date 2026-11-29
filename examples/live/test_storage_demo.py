def test_writes_file(tmp_path):
    path = tmp_path / "example"
    path.write_text("ready", encoding="utf-8")
    assert path.read_text(encoding="utf-8") == "ready"


def test_empty_file(tmp_path):
    path = tmp_path / "empty"
    path.touch()
    assert path.stat().st_size == 0
