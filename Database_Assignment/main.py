import sys

from Database_Assignment.commands import Database
from Database_Assignment.storage import Log


def main():
    log = Log("data.db")
    db = Database(log)
    db.load()
    log.open()
    for line in sys.stdin:
        tokens = line.split()
        if not tokens:
            continue
        if tokens[0].upper() == "EXIT":
            break
        print(db.execute(tokens), flush=True)
    log.close()


if __name__ == "__main__":
    main()