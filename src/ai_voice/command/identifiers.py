"""独立的短编号生成器。调用方负责串行分配，作用域仅限当前进程。"""
from collections import OrderedDict
import secrets
import string

ALPHABET = string.digits + string.ascii_lowercase


def random_id():
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


class Collision(RuntimeError):
    pass


class RecentIDs:
    def __init__(self, capacity=10_000):
        self.capacity = capacity
        self.recent = OrderedDict()

    def allocate(self):
        for _ in range(3):
            value = random_id()
            if value not in self.recent:
                self.recent[value] = None
                if len(self.recent) > self.capacity:
                    self.recent.popitem(last=False)
                return value
        raise Collision("任务编号连续 3 次冲突")
