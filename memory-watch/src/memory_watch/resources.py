from __future__ import annotations

import re

import pandas as pd

MIN_OVER_PROVISION_BYTES = 1 * 1024**3  # 1G
MIN_OVER_PROVISION_BYTES_PER_CPU = 1 * 1024**3  # 1G
MEM_PER_CPU_THRESHOLD = 2 * 1024**3  # Don't care if person asked for less than 2GB/CPU
USAGE_RATIO_THRESHOLD = 0.75
MIN_DURATION_SECONDS = 600
CPU_EFFICENCY_THRESHOLD = 0.7
GPU_UTILIZATION_THRESHOLD = 80

# Tres strings are like "1=29,2=5873664,3=0,6=273814,7=0,8=0"
# Meanings: (from sacctmgr show tres format=type,name%20,id)
#    Type                 Name     ID
# -------- -------------------- ------
#     cpu                           1
#     mem                           2
#  energy                           3
#    node                           4
# billing                           5
#      fs                 disk      6
#    vmem                           7
#   pages                           8
#    gres                  gpu   1001
#    gres               gpumem   1002
#    gres              gpuutil   1003
#    gres      gpu:nividia_l4s   1004
#    gres        gpu:nvidia_l4   1005
#    gres     gpu:nividia_l40s   1006
#    gres      gpu:nvidia_l40s   1007


def _get_value(key: str, text: str) -> str | None:
    m = re.search(rf"(?:^|,){re.escape(key)}=([^,]+)", text)
    return m.group(1) if m else None


def _parse_memory_cell(value: object) -> int | None:
    if value is None or value is pd.NA:
        return None

    text = str(value)
    value = _get_value("2", text)
    if value:
        return int(value)
    return None


def _parse_cpu_cell(value: object) -> float | None:
    if value is None or value is pd.NA:
        return None

    text = str(value)
    value = _get_value("1", text)
    if value:
        return int(value) / 1000  # ms -> s
    return None


def _parse_gpu_cell(value: object) -> float | None:
    if value is None or value is pd.NA:
        return None

    text = str(value)
    value = _get_value("1003", text)
    if value:
        return int(value)
    return None


def enrich_with_resources_columns(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()

    # MEMORY
    result["requested_bytes"] = result["mem_req"] * 1024**2
    result["used_bytes_per_step"] = result["tres_usage_in_max"].map(_parse_memory_cell)

    # CPU
    result["cpu_time_used_per_step"] = (
        result["tres_usage_in_ave"].map(_parse_cpu_cell) * result["task_cnt"]
    )

    # GPU
    result["gpu_util"] = result["tres_usage_in_ave"].map(_parse_gpu_cell)

    # Now merge all steps of a job

    # Sanity check
    columns_that_should_be_unique = ["user", "job_name", "mem_req", "duration"]
    bad = df.groupby("id_job")[columns_that_should_be_unique].nunique()
    if any((bad > 1).any()):
        raise ValueError("Uniqueness issue")

    result = result.merge(
        result.groupby("id_job", as_index=False).agg(
            used_bytes=("used_bytes_per_step", "max"),
            cpu_time_second=("cpu_time_used_per_step", "sum"),
        )
    )

    # Summaries
    result["over_provision_memory"] = result["requested_bytes"] - result["used_bytes"]
    result["cpu_efficiency"] = (
        result["cpu_time_second"] / result["duration"] / result["cpus_req"]
    )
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


def filter_underused_cpu_jobs(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    result = result.dropna(subset=["cpus_req", "cpu_efficiency"])

    result = result[result["duration"] > MIN_DURATION_SECONDS]
    result = result[result["cpu_efficiency"] < CPU_EFFICENCY_THRESHOLD]

    # Exclude jobs that have a GPU
    result = result[result["gpu_util"].isna()]

    return result.sort_values("cpu_efficiency", ascending=False).reset_index(drop=True)


def filter_underused_gpu_jobs(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    result.dropna(subset=["gpu_util"])
    if result.empty:
        return result
    return (
        result[result["gpu_util"] < GPU_UTILIZATION_THRESHOLD]
        .sort_values(by="gpu_util")
        .reset_index(drop=True)
    )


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
