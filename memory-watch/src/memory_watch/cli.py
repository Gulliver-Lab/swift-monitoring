from __future__ import annotations

import argparse
from datetime import datetime, time, timedelta
from typing import Sequence

from memory_watch.db import load_jobs_for_period
from memory_watch.formatting import (
    format_jobs_table_for_cpu,
    format_jobs_table_for_gpu,
    format_jobs_table_for_memory,
)
from memory_watch.notification import send_notification_to_slack
from memory_watch.resources import (
    enrich_with_resources_columns,
    filter_underused_cpu_jobs,
    filter_underused_gpu_jobs,
    filter_underused_memory_jobs,
    remove_duplicates,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Find Slurm jobs that used much less memory than requested"
    )

    yesterday = datetime.today().date() - timedelta(days=1)
    parser.add_argument(
        "--start",
        required=False,
        help="Start date in YYYY-MM-DD - Default is yesterday",
        default=yesterday.strftime("%Y-%m-%d"),
    )
    parser.add_argument(
        "--end",
        required=False,
        help="End date in YYYY-MM-DD - Default is yesterday",
        default=yesterday.strftime("%Y-%m-%d"),
    )
    parser.add_argument(
        "--slack-url", help="Slack Webhook URL to use as endpoint", default=None
    )
    return parser


def _parse_date(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d")


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    start = datetime.combine(_parse_date(args.start).date(), time.min)
    end = datetime.combine(_parse_date(args.end).date(), time.max)

    jobs = load_jobs_for_period(start, end)
    print(f"found {len(jobs)} jobs")
    jobs = enrich_with_resources_columns(jobs)
    jobs = remove_duplicates(jobs)

    date = start.strftime("%Y-%m-%d")
    # MEMORY
    memory_jobs = filter_underused_memory_jobs(jobs)
    if not memory_jobs.empty:
        formatted_memory_result = format_jobs_table_for_memory(memory_jobs)
        if args.slack_url:
            title = f"*Over-requested RAM - {date}*"
            send_notification_to_slack(title, formatted_memory_result, args.slack_url)
        else:
            print("Memory under usage:")
            print(formatted_memory_result)
            print()

    # CPU
    cpu_jobs = filter_underused_cpu_jobs(jobs)
    if not cpu_jobs.empty:
        formatted_cpu_result = format_jobs_table_for_cpu(cpu_jobs)
        if args.slack_url:
            title = f"*CPU under utilization - {date}*"
            send_notification_to_slack(title, formatted_cpu_result, args.slack_url)
        else:
            print("CPU under usage:")
            print(formatted_cpu_result)
            print()

    # GPU
    gpu_jobs = filter_underused_gpu_jobs(jobs)
    if not gpu_jobs.empty:
        formatted_gpu_result = format_jobs_table_for_gpu(gpu_jobs)
        if args.slack_url:
            title = f"*GPU under utilization - {date}*"
            send_notification_to_slack(title, formatted_gpu_result, args.slack_url)
        else:
            print("GPU under usage:")
            print(formatted_gpu_result)
            print()
