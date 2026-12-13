# contention_scheduler

Runs one pipeline per robot and manages their CPU sharing. Each pipeline reads
LiDAR scans, builds a local map, and sends drive or stop commands.

## Running the pipelines

For the full experiment, use the [trial launch](../contention_world/README.md#repeatable-trials).
For a manual run, start the world in a built and sourced workspace:

```bash
ros2 launch contention_world two_tiagos.launch.py
```

In a second sourced terminal:

```bash
ros2 launch contention_scheduler pipelines.launch.py
```

With Docker, open each terminal using `docker/tiago.sh shell` from the repository
root. Run one pipeline launch at a time.

## CPU contention

Both pipelines and their threads share one logical CPU. The monitor chooses an
available CPU based on recent usage. Add `cpu:=2` to choose an available CPU
number yourself, or `cpu:=none` to leave affinity unrestricted.

Defaults are in [demo.yaml](config/demo.yaml). Each pipeline adds 16 ms of CPU
work every 20 ms of real time. Driving speed is 0.3 m/s, with a 2 m hazard zone
and a 1 m braking zone.

To change settings, copy `src/contention_scheduler/config/demo.yaml` from the
workspace to `/tmp/load.yaml`, edit the copy, and launch with it:

```bash
ros2 launch contention_scheduler pipelines.launch.py params_file:=/tmp/load.yaml
```

The load must be at least zero and smaller than its period. Distances must satisfy
`0 < stop_distance < hazard_distance <= 3`. Restart the launch after changes.
The same `cpu` and `params_file` arguments work with `trial.launch.py`.

## CPU weights and comparison

`cpu_policy:=equal` keeps both cgroup weights at 100. The default,
`cpu_policy:=hazard`, raises a pipeline's weight to 1000 when an obstacle enters
its hazard zone. The boost ends when the path clears or the robot comes to rest.
Both policies use the same braking logic and workload.

Native Linux needs cgroup v2 with CPU delegation available through user systemd.
The launch file creates a delegated scope. Docker prepares its cgroups at startup.
See the [evaluation commands](../../../README.md#evaluation) to compare policies.

## Hazard service

With the pipelines running, call this from another sourced terminal:

```bash
ros2 service call /tiago1/check_hazard std_srvs/srv/Trigger '{}'
```

Use `/tiago2/check_hazard` for the other robot. The reply reports `Hazard detected`
or `Path clear`. Map updates also check hazards and apply the CPU policy.

## Tests

From the built and sourced workspace:

```bash
colcon test --packages-select contention_scheduler
colcon test-result --verbose
```

To also check CPU sharing with real cgroups on native Linux:

```bash
systemd-run --user --scope --property=Delegate=cpu env TIAGO_TEST_CGROUPS=1 \
  python3 -m pytest src/contention_scheduler/test/test_cpu_groups.py
```
