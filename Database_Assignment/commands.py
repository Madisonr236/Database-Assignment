import copy
import time

from Database_Assignment.index import Index

OK = "OK"
NIL = "(nil)"
WRONGTYPE = "ERR wrong type"


class Entry:
    def __init__(self, kind, data, expires_at=None):
        self.kind = kind
        self.data = data
        self.expires_at = expires_at  # absolute Unix time, or None


class Database:
    def __init__(self, log=None):
        self.index = Index()
        self.log = log
        self.tx = None
        self._snapshot = None

    def load(self):
        for tokens in self.log.replay():
            self.execute(tokens, replaying=True)

    def _entry(self, key):
        entry = self.index.get(key)
        if entry is not None and entry.expires_at is not None:
            if entry.expires_at <= time.time():
                self.index.delete(key)
                return None
        return entry

    def execute(self, tokens, replaying=False):
        if not tokens:
            return ""
        records = []
        out = self._dispatch(tokens[0].upper(), tokens[1:], records)
        if records and not replaying and self.log is not None:
            if self.tx is not None:
                self.tx.extend(records)  # hold until COMMIT
            else:
                self.log.append_many(records)  # write immediately
        return out

    def _dispatch(self, cmd, args, records):
        if cmd == "SET":
            if len(args) != 2:
                return "ERR usage: SET <key> <value>"
            self.index.set(args[0], Entry("string", args[1]))
            records.append(["SET", args[0], args[1]])
            return OK
        if cmd == "GET":
            if len(args) != 1:
                return "ERR usage: GET <key>"
            entry = self._entry(args[0])
            if entry is None:
                return NIL
            if entry.kind != "string":
                return WRONGTYPE
            return entry.data
        if cmd == "DEL":
            if len(args) != 1:
                return "ERR usage: DEL <key>"
            if self._entry(args[0]) is None:
                return "0"
            self.index.delete(args[0])
            records.append(["DEL", args[0]])
            return "1"
        if cmd == "EXISTS":
            if len(args) != 1:
                return "ERR usage: EXISTS <key>"
            return "1" if self._entry(args[0]) is not None else "0"
        if cmd == "MSET":
            if len(args) == 0 or len(args) % 2 != 0:
                return "ERR usage: MSET <k1> <v1> ..."
            for i in range(0, len(args), 2):
                self.index.set(args[i], Entry("string", args[i + 1]))
                records.append(["SET", args[i], args[i + 1]])
            return OK
        if cmd == "MGET":
            lines = []
            for k in args:
                e = self._entry(k)
                lines.append(e.data if e and e.kind == "string" else NIL)
            return "\n".join(lines)
        if cmd == "FLUSHDB":
            self.index.clear()
            records.append(["FLUSHDB"])
            return OK
        if cmd in ("INCR", "DECR"):
            if len(args) != 1:
                return f"ERR usage: {cmd} <key>"
            entry = self._entry(args[0])
            if entry is None:
                current = 0
            elif entry.kind != "string":
                return WRONGTYPE
            else:
                try:
                    current = int(entry.data)
                except ValueError:
                    return "ERR value is not an integer"
            new = current + (1 if cmd == "INCR" else -1)
            exp = entry.expires_at if entry else None
            self.index.set(args[0], Entry("string", str(new), exp))
            records.append(["SET", args[0], str(new)])
            if exp is not None:
                # Replaying SET clears expiry, so log the deadline again.
                records.append(["EXPIREAT", args[0], repr(exp)])
            return str(new)
        if cmd == "EXPIRE":
            if len(args) != 2:
                return "ERR usage: EXPIRE <key> <seconds>"
            entry = self._entry(args[0])
            if entry is None:
                return "0"
            try:
                at = time.time() + int(args[1])
            except ValueError:
                return "ERR seconds must be an integer"
            entry.expires_at = at
            records.append(["EXPIREAT", args[0], repr(at)])
            return "1"
        if cmd == "EXPIREAT":  # internal; used by log replay
            entry = self._entry(args[0])
            if entry is not None:
                entry.expires_at = float(args[1])
            return "1"
        if cmd == "TTL":
            if len(args) != 1:
                return "ERR usage: TTL <key>"
            entry = self._entry(args[0])
            if entry is None:
                return "-2"
            if entry.expires_at is None:
                return "-1"
            return str(max(0, int(entry.expires_at - time.time() + 0.999)))
        if cmd == "RANGE":
            if len(args) != 2:
                return "ERR usage: RANGE <start> <end>"
            found = []
            for k in sorted(self.index.keys()):
                if args[0] <= k <= args[1] and self._entry(k) is not None:
                    found.append(k)
            return "\n".join(found)
        if cmd == "HSET":
            if len(args) != 3:
                return "ERR usage: HSET <hash> <key> <value>"
            entry = self._entry(args[0])
            if entry is None:
                entry = Entry("hash", Index())
                self.index.set(args[0], entry)
            elif entry.kind != "hash":
                return WRONGTYPE
            is_new = entry.data.get(args[1]) is None
            entry.data.set(args[1], args[2])
            records.append(["HSET", args[0], args[1], args[2]])
            return "1" if is_new else "0"
        if cmd == "HGET":
            if len(args) != 2:
                return "ERR usage: HGET <hash> <key>"
            entry = self._entry(args[0])
            if entry is None:
                return NIL
            if entry.kind != "hash":
                return WRONGTYPE
            v = entry.data.get(args[1])
            return NIL if v is None else v
        if cmd == "HGETALL":
            if len(args) != 1:
                return "ERR usage: HGETALL <hash>"
            entry = self._entry(args[0])
            if entry is None:
                return ""
            if entry.kind != "hash":
                return WRONGTYPE
            fields = sorted(entry.data.keys())
            return "\n".join(f"{f} {entry.data.get(f)}" for f in fields)
        if cmd in ("LPUSH", "RPUSH"):
            if len(args) != 2:
                return f"ERR usage: {cmd} <key> <value>"
            entry = self._entry(args[0])
            if entry is None:
                entry = Entry("list", [])
                self.index.set(args[0], entry)
            elif entry.kind != "list":
                return WRONGTYPE
            if cmd == "LPUSH":
                entry.data.insert(0, args[1])
            else:
                entry.data.append(args[1])
            records.append([cmd, args[0], args[1]])
            return str(len(entry.data))
        if cmd == "LRANGE":
            if len(args) != 3:
                return "ERR usage: LRANGE <key> <start> <stop>"
            entry = self._entry(args[0])
            if entry is None:
                return ""
            if entry.kind != "list":
                return WRONGTYPE
            try:
                start, stop = int(args[1]), int(args[2])
            except ValueError:
                return "ERR indexes must be integers"
            n = len(entry.data)
            if start < 0:
                start += n
            if stop < 0:
                stop += n
            start = max(start, 0)
            if stop < 0:
                return ""
            return "\n".join(entry.data[start : stop + 1])
        if cmd == "BEGIN":
            if self.tx is not None:
                return "ERR already in transaction"
            self._snapshot = copy.deepcopy(self.index)
            self.tx = []
            return OK
        if cmd == "COMMIT":
            if self.tx is None:
                return "ERR no transaction"
            if self.tx and self.log is not None:
                self.log.append_many(self.tx)
            self.tx, self._snapshot = None, None
            return OK
        if cmd == "ABORT":
            if self.tx is None:
                return "ERR no transaction"
            self.index = self._snapshot
            self.tx, self._snapshot = None, None
            return OK
        return "ERR unknown command"