# -*- coding: utf-8 -*-
"""交易日将 basic_rq 9 表 + rq_minute + rq_alpha101 同日数据同步到远端 MongoDB。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scheduled_jobs.config import mongo_trade_alias
from scheduled_jobs.jobs.base import JobResult

SCHEDULER_JOB_KEY = "rq_sync_basic_rq"


def _sync_target_alias() -> str:
    return (
        os.environ.get("BASIC_RQ_SYNC_TARGET_ALIAS", "wonderwz203_19_rw").strip()
        or "wonderwz203_19_rw"
    )


def _sync_source_alias() -> str:
    return (
        os.environ.get("BASIC_RQ_SYNC_SOURCE_ALIAS", mongo_trade_alias()).strip()
        or mongo_trade_alias()
    )


def _env_flag_false(name: str) -> bool:
    """环境变量为 1/true/yes 时表示关闭对应旁路。"""
    return os.environ.get(name, "").strip() in ("1", "true", "True", "yes", "YES")


def _sync_with_minute() -> bool:
    """默认同步分钟线；``BASIC_RQ_SYNC_SKIP_MINUTE=1`` 可跳过。"""
    return not _env_flag_false("BASIC_RQ_SYNC_SKIP_MINUTE")


def _env_flag_true(name: str) -> bool:
    """环境变量为 1/true/yes 时表示开启。"""
    return os.environ.get(name, "").strip() in ("1", "true", "True", "yes", "YES")


def _sync_with_alpha101() -> bool:
    """默认不同步 Alpha101（.env 未配置即跳过）；``BASIC_RQ_SYNC_WITH_ALPHA101=1`` 才同步。"""
    return _env_flag_true("BASIC_RQ_SYNC_WITH_ALPHA101")


def run() -> JobResult:
    from rq_paths import bootstrap
    from trade_date_utils import (
        now_shanghai,
        previous_trade_date,
        should_import_previous_trade_day,
        today_shanghai,
    )

    bootstrap(str(_ROOT / "rq_daily_update" / "sync_basic_rq_to_remote.py"), daily=True)
    from sync_basic_rq_to_remote import (
        BASIC_RQ_COLLECTIONS,
        sync_basic_rq_for_dates,
    )

    run_at = now_shanghai().strftime("%Y-%m-%d %H:%M:%S")
    today = today_shanghai().isoformat()
    source_alias = _sync_source_alias()
    target_alias = _sync_target_alias()
    trade_alias = mongo_trade_alias()
    with_minute = _sync_with_minute()
    with_alpha101 = _sync_with_alpha101()

    if not should_import_previous_trade_day(mongo_alias=trade_alias):
        return JobResult(
            job_id=SCHEDULER_JOB_KEY,
            ok=True,
            skipped=True,
            message=(
                f"今天 {today}：日历昨日非交易日，跳过导入 "
                f"（第一个非交易日已导入；第一个交易日不再导入）"
            ),
            detail={"run_at": run_at, "today": today},
        )

    target = previous_trade_date(mongo_alias=trade_alias, fmt="%Y-%m-%d")
    result = sync_basic_rq_for_dates(
        [target],
        source_alias=source_alias,
        target_alias=target_alias,
        with_minute=with_minute,
        with_alpha101=with_alpha101,
    )

    summary_lines = [f"同步交易日 {target}：源 {source_alias} -> 目标 {target_alias}"]
    for name in BASIC_RQ_COLLECTIONS:
        stats = result["per_date"][target][name]
        summary_lines.append(
            f"  {name}: 源 {stats['source']}，删 {stats['deleted']}，写 {stats['inserted']}"
        )

    minute_detail = result.get("minute") or {}
    if with_minute and minute_detail.get("per_date"):
        mstats = minute_detail["per_date"].get(target) or {}
        coll = mstats.get("collection", "rq_minute_none_YYYY")
        summary_lines.append(
            f"  rq_minute.{coll}: 源 {mstats.get('source', 0)}，"
            f"删 {mstats.get('deleted', 0)}，写 {mstats.get('inserted', 0)}"
        )

    alpha_detail = result.get("alpha101") or {}
    if with_alpha101 and alpha_detail.get("per_date"):
        astats = alpha_detail["per_date"].get(target) or {}
        summary_lines.append(
            f"  rq_alpha101: 源 {astats.get('source', 0)}，"
            f"删 {astats.get('deleted', 0)}，写 {astats.get('inserted', 0)}"
        )

    ok = bool(result["ok"])
    parts = [f"{len(BASIC_RQ_COLLECTIONS)} 张 basic_rq 表"]
    if with_minute:
        parts.append("rq_minute")
    if with_alpha101:
        parts.append("rq_alpha101")
    msg = (
        f"已同步上一交易日 {target}（{' + '.join(parts)}）"
        if ok
        else f"同步 {target} 完成但有异常，见 errors"
    )

    return JobResult(
        job_id=SCHEDULER_JOB_KEY,
        ok=ok,
        skipped=False,
        message=msg,
        detail={
            "run_at": run_at,
            "today": today,
            "target_date": target,
            "source_alias": source_alias,
            "target_alias": target_alias,
            "collections": list(BASIC_RQ_COLLECTIONS),
            "with_minute": with_minute,
            "minute": minute_detail,
            "with_alpha101": with_alpha101,
            "alpha101": alpha_detail,
            "errors": result["errors"],
            "summary": "\n".join(summary_lines),
        },
    )
