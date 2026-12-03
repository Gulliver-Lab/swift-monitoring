from __future__ import annotations

import pandas as pd


def format_bytes(value: int | float | None) -> str:
    if value is None or pd.isna(value):
        return "-"
    size = float(value)
    if size >= 1024**3:
        return f"{size / 1024**3:.1f} GiB"
    return f"{size / 1024**2:.1f} MiB"


def format_duration(value: int | float | None) -> str:
    if value is None or pd.isna(value):
        return "-"

    total_seconds = int(value)
    if total_seconds < 0:
        return "-"

    days, remainder = divmod(total_seconds, 24 * 3600)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours or parts:
        parts.append(f"{hours}h")
    if minutes or parts:
        parts.append(f"{minutes}m")
    parts.append(f"{seconds}s")
    return " ".join(parts)


def _to_datetime(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_datetime(series, unit="s", errors="coerce")
    return pd.to_datetime(series, errors="coerce")


def format_jobs_table_for_memory(df: pd.DataFrame) -> str:
    if df.empty:
        return ""

    output = df.sort_values(by="over_provision_memory").reset_index(drop=True)

    output = output.rename(
        columns={
            "requested_bytes": "requested_memory",
            "used_bytes": "used_memory",
            "cpus_req": "N_CPU",
            "count": "N_similar_jobs",
        }
    )
    output["requested_memory"] = output["requested_memory"].map(format_bytes)
    output["used_memory"] = output["used_memory"].map(format_bytes)
    output["duration"] = output["duration"].map(format_duration)

    columns = [
        "user",
        "duration",
        "job_name",
        "requested_memory",
        "used_memory",
        "N_CPU",
        "N_similar_jobs",
    ]
    return output[columns].to_string(index=False)


def format_jobs_table_for_cpu(df: pd.DataFrame) -> str:
    if df.empty:
        return ""

    output = df.sort_values(by="cpu_efficiency").reset_index(drop=True)
    output = output.rename(
        columns={
            "cpus_req": "N_CPU",
            "count": "N_similar_jobs",
        }
    )
    output["duration"] = output["duration"].map(format_duration)
    output["cpu_efficiency"] = output["cpu_efficiency"].map(lambda x: f"{x * 100:.2f}%")

    columns = [
        "user",
        "duration",
        "job_name",
        "N_CPU",
        "cpu_efficiency",
        "N_similar_jobs",
    ]
    return output[columns].to_string(index=False)


def format_jobs_table_for_gpu(df: pd.DataFrame) -> str:
    if df.empty:
        return ""

    output = df.sort_values(by="gpu_util").reset_index(drop=True)
    output = output.rename(
        columns={
            "gpu_util": "GPU Utilization",
            "count": "N_similar_jobs",
        }
    )
    output["duration"] = output["duration"].map(format_duration)
    output["GPU Utilization"] = output["GPU Utilization"].map(lambda x: f"{x:.2f}%")

    columns = [
        "user",
        "duration",
        "job_name",
        "GPU Utilization",
        "N_similar_jobs",
    ]
    return output[columns].to_string(index=False)
