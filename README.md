# Swift-Monitoring

Tools for external monitoring of Swift.

## Usage-Reports

The subfolder [usage-reports](./usage-reports) contains a Python package to create a
one-page usage report of the cluster.

## Memory-watch

The subfolder [memory-watch](./memory-watch) contains a Python package to find jobs
that used a lot less memory than what they requested.

## zfs-watch

The subfolder [zfs-watch](./zfs-watch) contains a Python package to find who should
own the data (tracked by zfs) of past users (whose accounts expired).

## Current-load

The subfolder [current-load](./current-load) contains a Rust binary to print the cluster's current usage to the terminal. One line per node, grouped by partition.

## Resource usage

The subfolder [resource-usage](./resource-usage) contains a Rust binary to fetch the last few jobs from a user, and print how much resources were consumed by them, compared to what was requested.
