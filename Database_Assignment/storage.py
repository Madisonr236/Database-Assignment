import json
import os


class Log:
    def __init__(self, path="data.db"):
        self.path = path
        self._file = None

    def replay(self):
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    return

    def open(self):
        self._file = open(self.path, "a", encoding="utf-8", newline="\n")

    def append_many(self, records):
        data = "".join(json.dumps(r) + "\n" for r in records)
        self._file.write(data)
        self._file.flush()
        os.fsync(self._file.fileno())

    def close(self):
        if self._file is not None:
            self._file.close()
            self._file = None