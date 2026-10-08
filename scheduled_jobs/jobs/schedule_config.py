# -*- coding: utf-8 -*-
"""
定时任务时间表（增删任务只改本文件）。

格式与外部调度配置一致：
    (时刻 "HH:MM", 任务名, {"scheduler_job_key": "..."})

执行日规则（全体日更，与 rq_etf_daily_price 一致）：
  - only_on_trade_day=False：非交易日也会触发 cron
  - 业务门控 should_import_previous_trade_day：
      日历昨日是交易日 → 导入 previous_trade_date
      （第一个非交易日如周六→周五；周二～周五→T-1）
      日历昨日非交易日 → 跳过
      （周日；第一个交易日如周一不再重复导入）
"""
from __future__ import annotations

from typing import Any

# 全体日更共用：非交易日也调度，具体是否导入由各 job 内门控决定
_DAILY: dict[str, Any] = {"only_on_trade_day": False}

# (触发时刻, 任务显示名, 参数)
SCHEDULE_ENTRIES: list[tuple[str, str, dict[str, Any]]] = [
    ("07:03", "update_rq_base_info", {**_DAILY, "scheduler_job_key": "rq_base_info"}),
    ("07:05", "update_rq_basic_financial", {**_DAILY, "scheduler_job_key": "rq_basic_financial"}),
    ("07:07", "update_rq_in_index", {**_DAILY, "scheduler_job_key": "rq_in_index"}),
    ("07:10", "update_rq_SWL2", {**_DAILY, "scheduler_job_key": "rq_swl2"}),
    ("07:13", "update_rq_SWL2_price", {**_DAILY, "scheduler_job_key": "rq_swl2_price"}),
    ("07:15", "update_rq_bench", {**_DAILY, "scheduler_job_key": "rq_bench"}),
    ("07:18", "update_rqDailyPrice", {**_DAILY, "scheduler_job_key": "rq_daily_price"}),
    ("07:20", "update_etf_daily_price", {**_DAILY, "scheduler_job_key": "rq_etf_daily_price"}),
    ("07:23", "update_rq_quarterly", {**_DAILY, "scheduler_job_key": "rq_quarterly"}),
    ("07:27", "update_rq_yearly", {**_DAILY, "scheduler_job_key": "rq_yearly"}),
    # 暂停：Alpha101 下载（恢复时取消注释；同步需另设 BASIC_RQ_SYNC_WITH_ALPHA101=1）
    # ("07:30", "update_rq_alpha101", {**_DAILY, "scheduler_job_key": "rq_alpha101"}),
    ("07:35", "update_rqMinPrice", {**_DAILY, "scheduler_job_key": "rq_minute"}),
    # 9 表 + rq_minute → wonderwz203_19_rw（rq_alpha101 默认不同步）
    ("07:45", "sync_basic_rq_to_remote", {**_DAILY, "scheduler_job_key": "rq_sync_basic_rq"}),
    # ("07:45", "check_historical_data", {**_DAILY, "scheduler_job_key": "rq_data_quality_check"}),
    # (
    #     "10:00",
    #     "backfill_rqMinPrice",
    #     {
    #         "scheduler_job_key": "rq_minute_backfill",
    #         "only_on_trade_day": False,
    #     },
    # ),
]


def parse_hhmm(hhmm: str) -> tuple[int, int]:
    """解析 "09:05" -> (9, 5)。"""
    parts = str(hhmm).strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"无效时刻格式: {hhmm!r}，应为 HH:MM")
    return int(parts[0]), int(parts[1])
