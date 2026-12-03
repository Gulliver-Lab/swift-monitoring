from __future__ import annotations

import argparse
from datetime import datetime, time, timedelta
from typing import Sequence

from memory_watch.db import load_jobs_for_period
from memory_watch.formatting import format_jobs_table
from memory_watch.memory import (
    enrich_with_memory_columns,
    filter_underused_jobs,
    remove_duplicates,
)
from memory_watch.notification import send_notification_to_slack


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
    jobs = enrich_with_memory_columns(jobs)
    jobs = filter_underused_jobs(jobs)
    jobs = remove_duplicates(jobs)

    if jobs.empty:
        return

    formatted_result = format_jobs_table(jobs)
    print("URL:", args.slack_url)
    if args.slack_url:
        send_notification_to_slack(
            formatted_result, start.strftime("%Y-%m-%d"), args.slack_url
        )
    else:
        print(formatted_result)
