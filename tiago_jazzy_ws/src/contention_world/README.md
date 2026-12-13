# contention_world

This package contains the two-hallway Gazebo scene and the repeatable trials.
Each hallway is 12 m long and 2 m wide, with a box parked outside it until needed.
Both robots start at x = 1 m, and the finish line is at x = 10 m.

## Repeatable trials

Start with a built and sourced workspace. When using Docker, open
`docker/tiago.sh shell` from the repository root. After updating the project packages, follow the
[rebuild instructions](../../README.md#updating-the-project-packages).

Run one of these three trials:

```bash
# Both hallways clear
ros2 launch contention_world trial.launch.py scenario:=clear

# Obstacle in hallway 1
ros2 launch contention_world trial.launch.py scenario:=obstacle hallway:=1

# Obstacle in hallway 2
ros2 launch contention_world trial.launch.py scenario:=obstacle hallway:=2
```

Each command starts a fresh world, both pipelines, and the CPU monitor. Run one
trial at a time, with no other simulation or pipelines already running. Add
`gzclient:=False` to run without the Gazebo window.

By default, both pipelines share one logical CPU and generate synthetic load.
Use `cpu:=2` to choose an available CPU, `cpu:=none` to leave affinity unrestricted,
or `params_file:=/path/to/load.yaml` to change the load. See the
[CPU settings](../contention_scheduler/README.md#cpu-contention) for the file format.
When using Docker, the parameter file must be accessible inside the container.

## What each trial does

The runner holds both robots at the start until scans, odometry, and pipeline
commands are available. It then waits one simulated second before releasing them.
In a clear trial, both robots continue to the finish.

In an obstacle trial, the selected robot reaching x = 4 m triggers placement of
its box at x = 6 m. That robot must stop for the box while the other continues to
the finish. A stop requires a zero forward command and speeds below 0.01 m/s and
0.01 rad/s for at least 0.5 simulated seconds. The runner confirms finish stops
from the robots' measured velocities too.

Contact with a wall or box fails the trial. The running phase has a 45-second
simulated timeout, with real-time limits for startup or a stalled simulation.
The runner prints PASS or FAIL and ends the launch after stopping both robots.
A failed trial returns a nonzero exit status. Rerun the command for a fresh trial.

The runner uses `key_vel` to hold the robots at the start, finish, and end of a
trial. The pipelines handle obstacle braking. `/trial/status` publishes progress,
while each pipeline records its own
[reaction times](../contention_scheduler/README.md#cpu-readings-and-reaction-times).
`BOX_PLACED` means Gazebo acknowledged the placement request; it is not an exact
timestamp of when the box appeared.

## Batches of trials

`run_suite` runs many trials in a row and saves the results. By default it compares
the two CPU policies with the box in each hallway, five times each (20 trials):

```bash
ros2 run contention_world run_suite                 # equal vs hazard, both hallways, 5 repeats
ros2 run contention_world run_suite --repeats 1     # a quick check: 4 trials
ros2 run contention_world run_suite --loads 0 8 16 19  # also vary the synthetic work (ms per 20 ms)
ros2 run contention_world run_suite --load-period-ms 60 --loads 48 --speeds 0.4 --stop-distance 0.5 --box-ahead 2.8  # optional experimental scenario
```

The demo retains the original defaults: **0.3 m/s**, a **1 m braking zone**, a
**2 m priority zone**, and **16 ms CPU work every 20 ms** per robot. `--box-ahead`
defaults to **1.55 m**, measured from the laser to the box's near face at the
placement trigger. Placement is asynchronous, so the box appears closer than the trigger distance. `brake_scan_true_gap_m` records the actual
clearance at the first braking scan, rather than assuming identical scan phases.

Use `--speeds`, `--stop-distance`, `--hazard-distance`, `--loads` and `--load-period-ms`
to change these. The work budget must be smaller than its period. The faster, longer-burst
scenario above is available for experiments; it has not established a stronger
relative benefit than the original settings. The priority boost ends after
confirmed rest; `--no-release-priority-at-rest` restores continuous boost
for comparison. Every setting applies equally to both policies. Robot physics,
including wheel torque and braking limits, is unchanged. These are simulation demo
settings, not a calibrated hardware stopping envelope.

Other options: `--policies`, `--hallways`, `--scenarios obstacle clear`, `--cpu`, `--gui`
to show Gazebo, and `--bag` to also record each trial's scans, commands, true positions
and status. Run `ros2 run contention_world run_suite --help` for the full list.
Policy order reverses across hallways and repeats, so either policy can run first.
Every trial pins the pipelines to the same CPU: the lowest-numbered one available,
unless `--cpu` names another.

Results go to `results/suite-<date>-<time>/` at the repository root (Git ignores it;
when using Docker it appears in the checkout on the host):

- `trials.csv`: settings, PASS/FAIL, pipeline reaction timing and independent observer
  timing (`observer_reaction_*`). `reaction_distance_m` now uses actual ground-truth
  displacement between the braking scan and stop command. `stopping_travel_m` is
  actual displacement from that same scan to confirmed rest (lower is better).
  `observer_rest_gap_m` is laser-to-box clearance at rest (higher is better), distinct
  from bumper clearance. `actual_speed_mps` and `brake_scan_true_gap_m` expose speed
  saturation and differences in scan phase. Missing measurements stay blank.
- The observer runs outside the contended pipelines. It starts at the first external
  scan meeting the controller's braking-grid test. Real timing uses middleware source
  timestamps. Scan positions are interpolated from 100 Hz ground truth; stop-command
  simulation time uses the observer's latest ground-truth timestamp (about 10 ms
  resolution), since the command has no simulation header. A rest requires forward
  speed below 0.01 m/s for 0.5 simulated seconds. Contacts remain independent failures.
- `summary.csv`: per-condition pass counts and measurement averages. Reaction averages
  include failures that reacted. Distance measurements include any confirmed rest;
  use the pass counts alongside them. A collision is never a successful stop.
- `charts.png`: reaction time, travel to rest, laser clearance (successful missions),
  complete mission passes with **all failures** in the denominator, and the other
  robot's share of the shared core. Bars show means and dots show individual trials.
  Different periods, braking settings and priority-release modes get separate rows.
- Trial logs, `run.json` with settings and source/physics hashes, and a parameter
  file per load/speed. `--bag` also saves contacts, clock, mux/controller commands,
  scans, pipeline commands, ground truth and trial status for independent auditing.

Use at least two repeats (eight trials) for a demo check and five repeats for a fuller
comparison. Do not infer a guaranteed per-trial gain from a small sample. Priority
can delay the other robot while the hazard robot is approaching or braking.

To redraw the charts, or pool several runs into one set, use
`ros2 run contention_world plot_suite results/suite-A [results/suite-B ...]`; it writes
into the first folder. Runs with differing source/physics fingerprints cannot be pooled.
Plotting expects the current `run_suite` CSV format.

Sometimes, especially on a loaded Mac, the simulation fails to start a robot's
controllers (`Failed to activate controller` in the log), so that robot never moves.
That says nothing about the CPU policy, so the suite runs such a trial again, up to
`--retries` times (default 2), keeping every attempt's log; `attempts` in `trials.csv`
shows how many it took. Any other failure is a result and is not retried.

Ctrl-C stops the current trial and keeps the ones that finished. Each trial still takes
a few minutes on a Mac; run the final batches on a Linux machine.

## Manual runs

To open the two-robot world without the trial runner:

```bash
ros2 launch contention_world two_tiagos.launch.py
```

Start the [pipelines](../contention_scheduler/README.md#running-the-pipelines) in a
second sourced terminal to drive the robots. From another terminal, move or hide
a box with:

```bash
ros2 run contention_world place_box 6.0 --hallway 1
ros2 run contention_world place_box 6.0 --hallway 2
ros2 run contention_world place_box --hide --hallway 1
```

For a single robot in hallway 1, use:

```bash
ros2 launch contention_world hallway.launch.py
```

The two-robot world uses topics such as `/tiago1/scan_raw`, `/tiago1/cmd_vel`, and
`/tiago1/ground_truth_odom`. The single-robot world uses `/scan_raw` and `/cmd_vel`
without a robot namespace. Manual runs do not include automatic finish stops.

## Tests

From a built and sourced workspace:

```bash
colcon test --packages-select contention_world
colcon test-result --verbose
```

These check the world layout, box placement settings, trial behavior, and the suite's
run order, results rows and summary.
