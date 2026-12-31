"""后台业务事件。只接收选过的字段，格式化和磁盘操作都在写线程完成。"""
import json
import logging
from logging.handlers import RotatingFileHandler
from queue import Full, Queue
from threading import Thread
from datetime import datetime, timezone


class EventLog:
    def __init__(self, path, max_bytes=5 * 1024 * 1024):
        self.output = RotatingFileHandler(path, maxBytes=max_bytes, backupCount=1,
                                          encoding="utf-8", delay=True)
        self.queue = Queue(maxsize=2048)
        self.thread = Thread(target=self.write, name="stt-log", daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.queue.put(None)
        self.thread.join()
        self.output.close()

    def emit(self, name, **fields):
        try:
            self.queue.put_nowait(dict(timestamp=datetime.now(timezone.utc).isoformat(), event=name, **fields))
        except Full:
            # 存储卡住时不能挡住后台状态锁或识别请求
            pass

    def write(self):
        while (event := self.queue.get()) is not None:
            line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
            self.output.handle(logging.LogRecord("stt", logging.INFO, "", 0, line, (), None))
