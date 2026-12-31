"""无需启动后台的状态、信息和日志查询"""
from __future__ import annotations

import sys

from ai_voice import catalog

from .runtime import Failure, bundled, config, install, models, paths, probe, shared


def info():
    root, run, tmp = paths()
    settings = config()
    return dict(schema_version=1, version=settings.get('version', '0.1.0'), build=settings['build'],
        packaging='pyinstaller' if bundled() else 'zipapp', default_model=catalog.DEFAULT, models=models(),
        capabilities=dict(verbose=True, context_stdin=dict(schema_version=1, local_only=True, models=['qwen']),
                          system_prompt=dict(local_only=True, models=['qwen']),
                          screen_fix=dict(local_only=True, requires=['tidy', 'context_stdin'],
                                          available=bool((config().get('postprocess') or {}).get('screen')))),
        paths=dict(cache=str(root), runtime=str(run), temp=str(tmp), socket=str(run / 'daemon.sock'),
                   log=str(run / 'daemon.log'), python=sys.executable if bundled() else settings['python'],
                   workers={} if bundled() else settings.get('workers', {}), ffmpeg=settings.get('ffmpeg'),
                   model_caches=catalog.caches()))


def status():
    try:
        result = probe()
        if result:
            try:
                shared(result)
                usable, reason = True, None
            except Failure as error:
                usable, reason = False, str(error)
            result.update(schema_version=1, ok=True, running=True,
                          client_build=config()['build'], build_matches=result['build'] == config()['build'],
                          client_install=install(), same_install=result.get('install') == install(),
                          usable=usable, unusable_reason=reason)
            return result
        return dict(schema_version=1, ok=True, running=False, state='not_running',
                    message='后台未运行', busy=False, models=[], task=None, last_task=None,
                    stop_after_task=False, pending_idle_timeout_seconds=None,
                    log_path=str(paths()[1] / 'daemon.log'))
    except (OSError, ValueError, Failure) as error:
        return dict(schema_version=1, ok=False, running=None, state='unreachable',
                    message=f'无法确认后台状态：{error}', log_path=str(paths()[1] / 'daemon.log'))


def logs(count=100):
    path = paths()[1] / 'daemon.log'
    try:
        # A bounded tail keeps logs safe to consume even after a noisy backend.
        with path.open('rb') as file:
            size = file.seek(0, 2)
            offset = max(0, size - 256 * 1024)
            file.seek(offset)
            data = file.read(256 * 1024)
        if offset:
            data = data.partition(b'\n')[2]
        lines = data.decode('utf-8', errors='replace').splitlines()
        return dict(schema_version=1, ok=True, exists=True, path=str(path), message='日志读取完成',
                    lines=lines[-count:], truncated=offset > 0 or len(lines) > count)
    except FileNotFoundError:
        return dict(schema_version=1, ok=True, exists=False, path=str(path), message='尚无后台日志',
                    lines=[], truncated=False)
    except OSError as error:
        return dict(schema_version=1, ok=False, exists=None, path=str(path), message=str(error),
                    lines=[], truncated=False)
