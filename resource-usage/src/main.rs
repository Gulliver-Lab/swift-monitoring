use clap::Parser;
use std::collections::HashMap;
use std::process::Command;
use users::get_current_username;

#[derive(Debug, Parser)]
#[command(about = "Display Slurm job resource usage")]
struct Cli {
    /// User whose recent jobs should be queried.
    #[arg(short = 'u', long, hide = true)]
    user: Option<String>,

    /// Number of recent jobs to display.
    #[arg(short = 'n', long = "number", default_value_t = 20)]
    number_of_jobs: usize,

    /// Display a specific job instead of querying recent jobs.
    #[arg(short = 'j', long)]
    job_id: Option<String>,
}

struct Job {
    name: String,
    state: String,
    allocated_time_second: u64,
    elapsed_time_second: u64,
    used_cpu_time_second: u64,
    number_cpu_allocated: u64,
    allocated_ram_byte: u64,
    used_ram_byte: u64,
    gpu_utilisation: Option<f64>,
}

fn get_job_ids(username: Option<&str>, number_of_records_to_keep: usize) -> Vec<String> {
    let user = match username {
        Some(username) => username.to_string(),
        None => get_current_username().unwrap().into_string().unwrap(),
    };

    let sacct_process = Command::new("sacct")
        .args([
            "-u",
            &user,
            "-X",
            "-n",
            "-P",
            "-S",
            "now-10days",
            "-o",
            "JobID,Submit,State",
        ])
        .output()
        .expect("Failed to run sinfo");
    let output = String::from_utf8(sacct_process.stdout).expect("Failed to decode sacct output");

    let statuses_to_skip = ["PENDING", "RUNNING", "REQUEUED", "RESIZING", "SUSPENDED"];
    // we have: job_id|date in iso 8601|status
    let mut entries: Vec<(&str, &str)> = output
        .lines()
        .filter_map(|line| {
            let mut parts = line.split('|');
            let id = parts.next()?;
            let date = parts.next()?;
            let status = parts.next()?;
            if statuses_to_skip.contains(&status) {
                return None;
            }
            Some((id, date))
        })
        .collect();

    // most recent first (ISO dates sort correctly as strings)
    entries.sort_by(|a, b| b.1.cmp(a.1));

    let ids: Vec<String> = entries
        .iter()
        .take(number_of_records_to_keep)
        .map(|(id, _)| (*id).to_string())
        .collect();
    ids
}

fn parse_duration(value: &str) -> u64 {
    let value = value.trim();
    if value.is_empty() || value == "Unknown" || value == "UNLIMITED" {
        return 0;
    }

    let (days, time) = value.split_once('-').map_or((0, value), |(days, time)| {
        (days.parse::<u64>().unwrap_or(0), time)
    });
    let parts: Vec<u64> = time
        .split(':')
        .map(|part| part.parse::<u64>().unwrap_or(0))
        .collect();
    let seconds = match parts.as_slice() {
        [hours, minutes, seconds] => hours * 3600 + minutes * 60 + seconds,
        [minutes, seconds] => minutes * 60 + seconds,
        [seconds] => *seconds,
        _ => 0,
    };
    days * 86_400 + seconds
}

fn parse_memory(value: &str) -> u64 {
    let value = value.trim().trim_end_matches(['c', 'n']);
    let (number, unit) = value.split_at(
        value
            .find(|character: char| !character.is_ascii_digit() && character != '.')
            .unwrap_or(value.len()),
    );
    let number = number.parse::<f64>().unwrap_or(0.0);
    let multiplier = match unit.to_ascii_uppercase().as_str() {
        "K" => 1024.0,
        "M" => 1024.0 * 1024.0,
        "G" => 1024.0 * 1024.0 * 1024.0,
        "T" => 1024.0 * 1024.0 * 1024.0 * 1024.0,
        _ => 1.0,
    };
    (number * multiplier) as u64
}

fn tres_value<'a>(tres: &'a str, name: &str) -> Option<&'a str> {
    tres.split(',').find_map(|value| {
        let (key, value) = value.split_once('=')?;
        (key == name).then_some(value)
    })
}

fn parse_sacct_output(output: &str) -> HashMap<String, Job> {
    let mut jobs = HashMap::<String, Job>::new();

    for line in output.lines() {
        let columns: Vec<&str> = line.split('|').collect();
        if columns.len() != 9 {
            continue;
        }

        let job_id = columns[0];
        let root_id = job_id.split('.').next().unwrap_or(job_id).to_string();
        let is_step = job_id.contains('.');

        if !is_step {
            jobs.insert(
                root_id,
                Job {
                    name: columns[1].to_string(),
                    state: columns[8].to_string(),
                    allocated_time_second: parse_duration(columns[2]),
                    elapsed_time_second: parse_duration(columns[3]),
                    used_cpu_time_second: 0,
                    number_cpu_allocated: columns[5].parse().unwrap_or(0),
                    allocated_ram_byte: parse_memory(columns[4]),
                    used_ram_byte: 0,
                    gpu_utilisation: tres_value(columns[7], "gres/gpuutil")
                        .and_then(|value| value.parse().ok()),
                },
            );
            continue;
        }

        let Some(job) = jobs.get_mut(&root_id) else {
            continue;
        };
        let number_of_tasks = columns[6].parse::<u64>().unwrap_or(1).max(1);
        if let Some(cpu) = tres_value(columns[7], "cpu") {
            job.used_cpu_time_second = job
                .used_cpu_time_second
                .saturating_add(parse_duration(cpu).saturating_mul(number_of_tasks));
        }
        if let Some(memory) = tres_value(columns[7], "mem") {
            job.used_ram_byte = job.used_ram_byte.max(parse_memory(memory));
        }
        if let Some(gpu_utilisation) =
            tres_value(columns[7], "gres/gpuutil").and_then(|value| value.parse::<f64>().ok())
        {
            job.gpu_utilisation = Some(job.gpu_utilisation.unwrap_or(0.0).max(gpu_utilisation));
        }
    }

    jobs
}

fn get_job_stats(job_ids: Vec<String>) -> HashMap<String, Job> {
    let sacct_args = vec![
        "-j".to_string(),
        job_ids.join(","),
        "-P".to_string(),
        "-n".to_string(),
        "-o".to_string(),
        "JobID,JobName,Timelimit,Elapsed,ReqMem,AllocCPUS,NTasks,TRESUsageInAve,State".to_string(),
    ];

    let sacct_process = Command::new("sacct")
        .args(sacct_args)
        .output()
        .expect("Failed to run sacct");
    let output = String::from_utf8(sacct_process.stdout).expect("Failed to decode sacct output");

    parse_sacct_output(&output)
}

fn format_bytes(bytes: u64) -> String {
    const UNITS: [&str; 5] = ["B", "KiB", "MiB", "GiB", "TiB"];
    let mut value = bytes as f64;
    let mut unit = 0;
    while value >= 1024.0 && unit < UNITS.len() - 1 {
        value /= 1024.0;
        unit += 1;
    }
    format!("{value:.1} {}", UNITS[unit])
}

fn trim_to_width(value: &str, width: usize) -> String {
    value.chars().take(width).collect()
}

fn format_duration(seconds: u64) -> String {
    let units = [(86_400, "d"), (3_600, "h"), (60, "m"), (1, "s")];
    let mut remaining = seconds;
    let mut formatted = String::new();

    for (unit_seconds, suffix) in units {
        let value = remaining / unit_seconds;
        if value > 0 {
            formatted.push_str(&format!("{value}{suffix}"));
            remaining %= unit_seconds;
        }
    }

    if formatted.is_empty() {
        "0s".to_string()
    } else {
        formatted
    }
}

fn print_job_stats(jobs: &HashMap<String, Job>) {
    println!(
        "{:<12} {:<20} {:<11}| {:>10} {:>10} {:>7} | {:>10} {:>10} {:>7} | {:>6} {:>7} | {:>8}",
        "Job Id",
        "Name",
        "Status",
        "Requested",
        "Elapsed",
        "Time %",
        "Requested",
        "Used",
        "RAM %",
        "CPUs",
        "CPU %",
        "GPU %"
    );
    println!("{}", "-".repeat(137));

    let mut job_ids: Vec<&String> = jobs.keys().collect();
    job_ids.sort();
    for job_id in job_ids {
        let job = &jobs[job_id];
        let cpu_capacity = job
            .elapsed_time_second
            .saturating_mul(job.number_cpu_allocated);
        let ram_efficiency = if job.allocated_ram_byte == 0 {
            0.0
        } else {
            100.0 * job.used_ram_byte as f64 / job.allocated_ram_byte as f64
        };
        let cpu_efficiency = if cpu_capacity == 0 {
            0.0
        } else {
            100.0 * job.used_cpu_time_second as f64 / cpu_capacity as f64
        };
        let time_ratio = if job.allocated_time_second == 0 {
            0.0
        } else {
            100.0 * job.elapsed_time_second as f64 / job.allocated_time_second as f64
        };
        let gpu_utilisation = job
            .gpu_utilisation
            .map_or_else(String::new, |value| format!("{value:.1}%"));
        let name = trim_to_width(&job.name, 20);
        let status = trim_to_width(&job.state, 11);
        println!(
            "{:<12} {:<20} {:<11}| {:>10} {:>10} {:>6.1}% | {:>10} {:>10} {:>6.1}% | {:>6} {:>6.1}% | {:>8}",
            job_id,
            name,
            status,
            format_duration(job.allocated_time_second),
            format_duration(job.elapsed_time_second),
            time_ratio,
            format_bytes(job.allocated_ram_byte),
            format_bytes(job.used_ram_byte),
            ram_efficiency,
            job.number_cpu_allocated,
            cpu_efficiency,
            gpu_utilisation,
        );
    }
}

fn main() {
    let cli = Cli::parse();
    let job_ids = cli.job_id.map_or_else(
        || get_job_ids(cli.user.as_deref(), cli.number_of_jobs),
        |job_id| vec![job_id],
    );
    let job_dict = get_job_stats(job_ids);
    print_job_stats(&job_dict);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn combines_steps_and_accounts_for_tasks() {
        let jobs = parse_sacct_output(concat!(
            "42|job|01:00:00|00:10:00|2G|4|1||COMPLETED\n",
            "42.batch|batch||| |4|1|cpu=00:01:00,mem=100M|COMPLETED\n",
            "42.0|step||| |4|2|cpu=00:02:00,mem=512M|COMPLETED\n",
            "42.1|step||| |4|2|cpu=00:01:00,mem=256M|COMPLETED\n",
        ));
        let job = &jobs["42"];
        assert_eq!(job.used_cpu_time_second, 60 + 2 * 120 + 2 * 60);
        assert_eq!(job.used_ram_byte, 512 * 1024 * 1024);
        assert_eq!(job.allocated_ram_byte, 2 * 1024 * 1024 * 1024);
    }

    #[test]
    fn formats_durations_compactly() {
        assert_eq!(format_duration(4_200), "1h10m");
        assert_eq!(format_duration(150), "2m30s");
        assert_eq!(format_duration(129_912), "1d12h5m12s");
        assert_eq!(format_duration(0), "0s");
    }
}
