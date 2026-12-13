# contention_world

The two-hallway Gazebo world, trial runner, and evaluation scripts.
For setup, follow the [main README](../../../README.md#build-and-run).

## Repeatable trials

Run these from a built and sourced workspace. With Docker, first open
`docker/tiago.sh shell` from the repository root.

```bash
# Both hallways clear
ros2 launch contention_world trial.launch.py scenario:=clear

# Obstacle in hallway 1
ros2 launch contention_world trial.launch.py scenario:=obstacle hallway:=1

# Obstacle in hallway 2
ros2 launch contention_world trial.launch.py scenario:=obstacle hallway:=2
```

Each command starts Gazebo, both pipelines, and the CPU monitor. Run one trial
at a time. The trial prints PASS or FAIL and shuts down when finished.
Add `gzclient:=False` to hide the Gazebo window.

The robots start at x = 1 m and finish at x = 10 m. In an obstacle trial, the
selected robot reaching x = 4 m triggers placement of a box at x = 6 m.
That robot must stop while the other reaches the finish. Collisions and timeouts
fail the trial. The pipelines handle obstacle braking.

Use `cpu_policy:=equal` for the baseline or `cpu_policy:=hazard` for hazard
priority. See the [CPU settings](../contention_scheduler/README.md#cpu-contention)
to change the shared CPU or workload.

## Batches of trials

Compare both policies in both hallways, five times each (20 trials):

```bash
ros2 run contention_world run_suite
```

Use `--repeats 1` for four trials, `--gui` to show Gazebo, or `--bag` to record
ROS topics. The suite uses the same CPU across trials and alternates policy order.
Ctrl-C stops the current run and keeps completed results.

For all options:

```bash
ros2 run contention_world run_suite --help
```

Results go to `results/suite-<date>-<time>/` at the repository root, including
`trials.csv`, `summary.csv`, `charts.png`, settings, and logs. Docker writes them
to the host checkout too.

Reaction time runs from the first braking scan to the stop command. Stopping
travel uses Gazebo positions from that scan until rest. Lower values are better.
Laser clearance is the remaining gap at rest, where higher is better. Use pass
counts alongside the measurements, including all failed trials.

## Manual runs

Start the world, then launch the [pipelines](../contention_scheduler/README.md#running-the-pipelines)
in another sourced terminal:

```bash
ros2 launch contention_world two_tiagos.launch.py
```

From another sourced terminal, place or hide a box:

```bash
ros2 run contention_world place_box 6.0 --hallway 1
ros2 run contention_world place_box --hide --hallway 1
```

Use `--hallway 2` for the other robot. Manual runs need you to stop the robots.

## Tests

From the built and sourced workspace:

```bash
colcon test --packages-select contention_world
colcon test-result --verbose
```
