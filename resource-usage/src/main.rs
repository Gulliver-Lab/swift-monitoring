use std::collections::HashMap;
use std::env;
use std::process::Command;
use users::get_current_username;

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

fn get_job_stats(job_ids: Vec<String>) -> HashMap<String, Job> {
    let mut sacct_args = vec![
        "-j".to_string(),
        job_ids.join(","),
        "-P".to_string(),
        "-o".to_string(),
        "JobID,JobName,Timelimit,Elapsed,ReqMem,AllocCPUS,NTasks,TRESUsageInAve,State".to_string(),
    ];

    let sacct_process = Command::new("sacct")
        .args(sacct_args)
        .output()
        .expect("Failed to run sinfo");
    let output = String::from_utf8(sacct_process.stdout).expect("Failed to decode sacct output");

    let mut job_dict = HashMap::<String, Job>::new();

    job_dict
}

fn main() {
    let job_ids = get_job_ids(env::args().nth(1).as_deref(), 20);
    let job_dict = get_job_stats(job_ids);
}
