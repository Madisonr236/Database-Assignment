from Database_Assignment.storage import Log


def test_write_then_replay(tmp_path):
    path = str(tmp_path / "data.db")
    log = Log(path)
    log.open()
    log.append_many([["SET", "a", "hello world"]])
    log.close()
    assert list(Log(path).replay()) == [["SET", "a", "hello world"]]


def test_replay_missing_file(tmp_path):
    assert list(Log(str(tmp_path / "nope.db")).replay()) == []
