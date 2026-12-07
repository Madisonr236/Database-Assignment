class _Node:
    def __init__(self, key, value, nxt=None):
        self.key = key
        self.value = value
        self.next = nxt


class Index:
    def __init__(self, size=64):
        self._buckets = [None] * size
        self._count = 0

    def _slot(self, key, size):
        # djb2 hash, kept to 32 bits
        h = 5381
        for ch in key:
            h = (h * 33 + ord(ch)) & 0xFFFFFFFF
        return h % size

    def get(self, key, default=None):
        node = self._buckets[self._slot(key, len(self._buckets))]
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        return default

    def set(self, key, value):
        i = self._slot(key, len(self._buckets))
        node = self._buckets[i]
        while node is not None:
            if node.key == key:
                node.value = value
                return
            node = node.next
        self._buckets[i] = _Node(key, value, self._buckets[i])
        self._count += 1
        if self._count > len(self._buckets) * 2:
            self._resize()

    def delete(self, key):
        i = self._slot(key, len(self._buckets))
        prev, node = None, self._buckets[i]
        while node is not None:
            if node.key == key:
                if prev is None:
                    self._buckets[i] = node.next
                else:
                    prev.next = node.next
                self._count -= 1
                return True
            prev, node = node, node.next
        return False

    def keys(self):
        out = []
        for node in self._buckets:
            while node is not None:
                out.append(node.key)
                node = node.next
        return out

    def clear(self):
        self._buckets = [None] * 64
        self._count = 0

    def __len__(self):
        return self._count

    def _resize(self):
        old = self._buckets
        new_size = len(old) * 2
        self._buckets = [None] * new_size
        for node in old:
            while node is not None:
                nxt = node.next
                i = self._slot(node.key, new_size)
                node.next = self._buckets[i]
                self._buckets[i] = node
                node = nxt