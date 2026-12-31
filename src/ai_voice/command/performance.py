"""采样请求的模型进程统计。只汇总计时、计数和内存，不记录输入和生成内容。"""
from contextlib import contextmanager
import resource
import sys
import time


def snapshot():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = dict(cpu_seconds=usage.ru_utime + usage.ru_stime, peak_rss_bytes=usage.ru_maxrss)
    mx = sys.modules.get("mlx.core")
    if mx is not None:
        try:
            result.update(mlx_active_bytes=mx.get_active_memory(), mlx_cache_bytes=mx.get_cache_memory())
        except (AttributeError, RuntimeError):
            pass
    return result


@contextmanager
def measure(request, response):
    if not request.get("verbose"):
        yield {}
        return
    stats = response["metrics"] = dict(before=snapshot())
    started = time.perf_counter()
    try:
        yield dict(metrics=stats)
    finally:
        stats.update(work_seconds=time.perf_counter() - started, after=snapshot())
