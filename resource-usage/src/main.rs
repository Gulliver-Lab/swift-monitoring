use std::process::Command;
use users::get_current_username;

fn get_job_ids() -> Vec<String> {
    let whoami = get_current_username().unwrap().into_string().unwrap();

    let sacct_process = Command::new("sacct")
        .args([
            "-u",
            &whoami,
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

    let mut ids = Vec::new();
    ids.push(output);
    ids
}

fn main() {
    let ids = get_job_ids();
}
