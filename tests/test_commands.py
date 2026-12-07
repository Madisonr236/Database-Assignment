import time

from Database_Assignment.commands import Database
from Database_Assignment.storage import Log


def make_db(tmp_path):
    log = Log(str(tmp_path / "data.db"))
    db = Database(log)
    db.load()
    log.open()
    return db, log


def run(db, line):
    return db.execute(line.split())


def test_set_get(tmp_path):
    db, _ = make_db(tmp_path)
    assert run(db, "SET a 1") == "OK"
    assert run(db, "GET a") == "1"
    assert run(db, "GET nope") == "(nil)"


def test_persists_across_restart(tmp_path):
    db, log = make_db(tmp_path)
    run(db, "SET a 1")
    run(db, "SET a 2")
    log.close()
    db2, _ = make_db(tmp_path)
    assert run(db2, "GET a") == "2"


def test_del_exists(tmp_path):
    db, _ = make_db(tmp_path)
    run(db, "SET a 1")
    assert run(db, "EXISTS a") == "1"
    assert run(db, "DEL a") == "1"
    assert run(db, "EXISTS a") == "0"
    assert run(db, "DEL a") == "0"


def test_mset_mget(tmp_path):
    db, _ = make_db(tmp_path)
    run(db, "MSET a 1 b 2")
    assert run(db, "MGET a b zzz") == "1\n2\n(nil)"


def test_flushdb_survives_restart(tmp_path):
    db, log = make_db(tmp_path)
    run(db, "SET a 1")
    run(db, "FLUSHDB")
    log.close()
    db2, _ = make_db(tmp_path)
    assert run(db2, "GET a") == "(nil)"


def test_incr_decr(tmp_path):
    db, _ = make_db(tmp_path)
    assert run(db, "INCR n") == "1"
    assert run(db, "INCR n") == "2"
    assert run(db, "DECR n") == "1"
    run(db, "SET s abc")
    assert run(db, "INCR s").startswith("ERR")


def test_expire_and_ttl(tmp_path):
    db, _ = make_db(tmp_path)
    run(db, "SET a 1")
    assert run(db, "TTL a") == "-1"
    assert run(db, "EXPIRE a 1") == "1"
    assert int(run(db, "TTL a")) in (0, 1)
    time.sleep(1.2)
    assert run(db, "GET a") == "(nil)"
    assert run(db, "TTL a") == "-2"


def test_expiry_survives_restart(tmp_path):
    db, log = make_db(tmp_path)
    run(db, "SET a 1")
    run(db, "EXPIRE a 100")
    log.close()
    db2, _ = make_db(tmp_path)
    assert 98 <= int(run(db2, "TTL a")) <= 100


def test_range(tmp_path):
    db, _ = make_db(tmp_path)
    run(db, "MSET apple 1 banana 2 cherry 3 date 4")
    assert run(db, "RANGE banana cherry") == "banana\ncherry"


def test_hash(tmp_path):
    db, log = make_db(tmp_path)
    assert run(db, "HSET h f v") == "1"
    assert run(db, "HSET h f v2") == "0"
    assert run(db, "HGET h f") == "v2"
    run(db, "HSET h g w")
    assert run(db, "HGETALL h") == "f v2\ng w"
    assert run(db, "GET h") == "ERR wrong type"
    log.close()
    db2, _ = make_db(tmp_path)
    assert run(db2, "HGET h g") == "w"


def test_list(tmp_path):
    db, _ = make_db(tmp_path)
    run(db, "RPUSH l b")
    run(db, "RPUSH l c")
    run(db, "LPUSH l a")
    assert run(db, "LRANGE l 0 -1") == "a\nb\nc"
    assert run(db, "LRANGE l 1 1") == "b"


def test_commit_persists(tmp_path):
    db, log = make_db(tmp_path)
    run(db, "BEGIN")
    run(db, "SET a 1")
    assert run(db, "GET a") == "1"
    run(db, "COMMIT")
    log.close()
    db2, _ = make_db(tmp_path)
    assert run(db2, "GET a") == "1"


def test_abort_rolls_back(tmp_path):
    db, _ = make_db(tmp_path)
    run(db, "SET a 1")
    run(db, "BEGIN")
    run(db, "SET a 2")
    run(db, "ABORT")
    assert run(db, "GET a") == "1"


def test_uncommitted_lost_on_restart(tmp_path):
    db, log = make_db(tmp_path)
    run(db, "BEGIN")
    run(db, "SET a 1")
    log.close()  # simulates dying before COMMIT
    db2, _ = make_db(tmp_path)
    assert run(db2, "GET a") == "(nil)"
