from Database_Assignment.index import Index


def test_set_get():
    idx = Index()
    idx.set("a", "1")
    assert idx.get("a") == "1"
    assert idx.get("missing") is None


def test_overwrite_last_write_wins():
    idx = Index()
    idx.set("a", "1")
    idx.set("a", "2")
    assert idx.get("a") == "2"
    assert len(idx) == 1


def test_delete():
    idx = Index()
    idx.set("a", "1")
    assert idx.delete("a") is True
    assert idx.delete("a") is False
    assert idx.get("a") is None


def test_many_keys_survive_resize():
    idx = Index()
    for i in range(1000):
        idx.set(f"k{i}", i)
    assert len(idx) == 1000
    assert all(idx.get(f"k{i}") == i for i in range(1000))
    assert len(idx.keys()) == 1000
