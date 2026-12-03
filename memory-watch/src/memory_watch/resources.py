from __future__ import annotations

import pandas as pd

MIN_OVER_PROVISION_BYTES = 1 * 1024**3  # 1G
MIN_OVER_PROVISION_BYTES_PER_CPU = 1 * 1024**3  # 1G
MEM_PER_CPU_THRESHOLD = 2 * 1024**3  # Don't care if person asked for less than 2GB/CPU
USAGE_RATIO_THRESHOLD = 0.75
MIN_DURATION_SECONDS = 600


def _parse_memory_cell(value: object) -> int | None:
    if value is None or value is pd.NA:
        return None
    text = str(value)
    if text == "":
        return None
    return int(text.split(",")[1].split("=")[1])


def enrich_with_resources_columns(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()

    # MEMORY
    result["requested_bytes"] = result["mem_req"] * 1024**2
    result["used_bytes"] = result["tres_usage_in_max"].map(_parse_memory_cell)
    result["over_provision_memory"] = result["requested_bytes"] - result["used_bytes"]
    return result


def filter_underused_memory_jobs(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    result = result.dropna(subset=["requested_bytes", "used_bytes"])

    result["requested_bytes_per_cpu"] = result["requested_bytes"] / result["cpus_req"]
    result = result[result["requested_bytes_per_cpu"] >= MEM_PER_CPU_THRESHOLD]

    result["over_provision_per_cpu"] = (
        result["over_provision_memory"] / result["cpus_req"]
    )
    result = result[
        result["over_provision_per_cpu"] >= MIN_OVER_PROVISION_BYTES_PER_CPU
    ]
    result = result[result["over_provision_memory"] >= MIN_OVER_PROVISION_BYTES]

    result = result[
        result["used_bytes"] <= USAGE_RATIO_THRESHOLD * result["requested_bytes"]
    ]

    result = result[result["duration"] > MIN_DURATION_SECONDS]

    result = result.assign(usage_ratio=result["used_bytes"] / result["requested_bytes"])
    return result.sort_values("usage_ratio", ascending=True).reset_index(drop=True)


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    columns_for_uniqueness = ["user", "job_name", "requested_bytes", "cpus_req"]
    return df.drop_duplicates(subset=columns_for_uniqueness).merge(
        df.groupby(columns_for_uniqueness, dropna=False)
        .size()
        .rename("count")
        .reset_index(),
        on=columns_for_uniqueness,
        how="left",
    )
