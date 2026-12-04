use std::env;
use std::process::Command;
use users::get_current_username;

fn get_job_ids(username: Option<&str>) -> Vec<String> {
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

    let mut ids = Vec::new();
    let statuses_to_skip = ["PENDING", "RUNNING", "REQUEUED", "RESIZING", "SUSPENDED"];
    for line in output.lines() {
        let fields: Vec<&str> = line.split('|').collect();
        if !statuses_to_skip.contains(&fields[2]) {
            ids.push(fields[0].to_string());
        }
    }

    ids
}

fn main() {
    let ids = get_job_ids(env::args().nth(1).as_deref());
    for id in ids {
        println!("{}", id);
    }
}
