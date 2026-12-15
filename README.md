# HAMS: Hazard-Aware CPU Scheduling for Multi-Robot Systems

![HAMS banner](docs/assets/Banner.png)

[![Two TIAGo robots in the hallway simulation](docs/assets/Demo.gif)](docs/assets/Demo.mp4)

Demo preview at 72× speed. [Watch the full demo at 18× speed](docs/assets/Demo.mp4).

HAMS uses two TIAGo robots in Gazebo to test CPU scheduling during obstacle stops.
Each robot runs its own perception and control pipeline. Both pipelines share one
logical CPU, with added work to create CPU contention. The baseline gives both
pipelines equal CPU weights. Our method raises a pipeline's weight when its robot
detects a nearby obstacle. The research question is: **Does giving more CPU time
to the robot approaching an obstacle reduce its reaction time and stopping travel
compared with equal CPU sharing?**

Our simulation builds on PAL Robotics’ TIAGo simulator through the
[Tiago-Harmonic Jazzy port](https://github.com/Tiago-Harmonic/tiago_harmonic).

[Start with Docker](#docker-quick-start)

## System diagram

[![Two robot pipelines compete for one CPU using Linux cgroup weights](docs/assets/system-diagram.svg)](docs/assets/system-diagram.svg)

The CPU monitor starts both pipelines and assigns each to its own cgroup. With
hazard priority, the pipeline facing an obstacle raises its own CPU weight while
both pipelines keep sharing the same CPU. The boost starts in the 2 m hazard
zone and ends when the hazard clears or the robot comes to rest. Both policies
use the same 1 m braking zone.

[![The trial suite runs both policies and records timing, stopping travel, and CPU usage](docs/assets/trial-evaluation.svg)](docs/assets/trial-evaluation.svg)

The observer measures reaction time from the first braking scan to the stop
command. It uses Gazebo positions to measure how far the robot travels from
that scan until it comes to rest.

## Requirements

The workspace uses Ubuntu 24.04, ROS 2 Jazzy, and Gazebo Harmonic (Gazebo Sim 8).
Allow 8 GB of RAM for the build.

Choose one setup:

- **Native Ubuntu:** Install ROS 2 Jazzy using the
  [ROS installation instructions](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html).
  CPU scheduling requires cgroup v2 and a user systemd manager that can delegate
  the CPU controller. Run from a graphical login session.
- **Docker on Linux or macOS:** Install Docker Engine on Linux or Docker Desktop
  on macOS. The host needs Git, Bash, and OpenSSL. Give Docker Desktop about 8 GB
  of memory. The launcher starts a privileged container with writable CPU cgroups.
  ROS and Gazebo run inside the container.

**Windows/WSL2 is untested.** The Docker launcher does not run directly in
PowerShell or Command Prompt. See the [Docker setup](docker/README.md) for details.

Extra packages include `ros-jazzy-ros-gz`, `ros-jazzy-gz-ros2-control`, colcon,
rosdep, and the build tools listed below. The setup script fetches the pinned
simulator sources and installs the remaining dependencies with rosdep, including
PyYAML, Matplotlib, and ROS bag recording support.

## Build and run

### Docker quick start

Use Docker Engine on Linux or Docker Desktop on macOS. Start Docker and make
sure your user can run `docker` commands. You'll also need Git, Bash, and OpenSSL.
Give Docker Desktop about 8 GB of memory. **Windows/WSL2 is untested.**

#### 1. Clone and build

Run these commands in a Bash terminal on your computer:

```bash
git clone https://github.com/stephensos-ship-it/HAMS.git
cd HAMS
docker/tiago.sh image
docker/tiago.sh up
docker/tiago.sh setup
```

`image` builds the Docker image. `up` starts the container, and `setup` downloads
the pinned sources, installs dependencies, and builds the ROS workspace.
Let the build finish before continuing.

#### 2. Open the desktop and a container shell

Open the full desktop link printed by `up` in your browser. Keep that tab open
to watch the simulation and CPU readings.

In the same host terminal, run:

```bash
docker/tiago.sh shell
```

You're now inside the container, with ROS and the workspace already sourced.
Run the remaining ROS commands in this shell.

#### 3. Run the whole pipeline once

```bash
ros2 launch contention_world trial.launch.py \
  scenario:=obstacle hallway:=1 cpu_policy:=hazard
```

This starts Gazebo, both robot pipelines, the CPU monitor, and the trial runner.
A box appears in robot 1's hallway. That robot should stop while the other
continues to the finish. CPU usage, hazard status, and reaction times appear
above the browser desktop.

The terminal prints PASS or FAIL, then the trial shuts down. Wait for it to
finish before starting another run. Ctrl-C stops a running trial.

#### 4. Run the full comparison

In the same container shell:

```bash
ros2 run contention_world run_suite --gui --repeats 5
```

This runs 20 trials comparing equal sharing and hazard priority, with an obstacle
in each hallway. The suite keeps both pipelines on the same CPU across trials.
Gazebo closes and reopens between runs.

For a shorter first check, use `--repeats 1` to run four trials. Results are saved
in your host checkout under `results/suite-<date>-<time>/`. Open `charts.png` for
the comparison, or `trials.csv` and `summary.csv` for the measurements.

#### 5. Stop the container

Once the trial or suite has finished, leave the container shell:

```bash
exit
```

Then stop the container from your host terminal:

```bash
docker/tiago.sh down
```

Your build and results stay in the checkout. For later sessions, run these from
the `HAMS` directory on your computer, then repeat step 3 or 4:

```bash
docker/tiago.sh up
docker/tiago.sh shell
```

See the [Docker README](docker/README.md#after-updating-the-code) for rebuild
instructions after code changes.

### Native Ubuntu 24.04

After installing ROS 2 Jazzy and configuring its package repository, install the
tools and build the workspace:

```bash
sudo apt update
sudo apt install -y ros-jazzy-desktop ros-jazzy-ros-gz ros-jazzy-gz-ros2-control \
  python3-colcon-common-extensions python3-rosdep git build-essential
git clone https://github.com/stephensos-ship-it/HAMS.git
cd HAMS
source /opt/ros/jazzy/setup.bash
if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then
  sudo rosdep init
fi
cd tiago_jazzy_ws
./setup.sh --cmake-args -DCMAKE_BUILD_TYPE=Release
source install/setup.bash
```

The setup script prepares the sources, installs dependencies, and runs
`colcon build`. Build on each machine rather than copying `build/` or `install/`
from another machine.

For later sessions, open a terminal at the repository root and source the workspace:

```bash
cd tiago_jazzy_ws
source /opt/ros/jazzy/setup.bash
source install/setup.bash
```

See the [workspace README](tiago_jazzy_ws/README.md#updating-the-project-packages)
for rebuild instructions.

### Run one trial on native Ubuntu

In the sourced native terminal:

```bash
ros2 launch contention_world trial.launch.py scenario:=obstacle hallway:=1
```

This starts the world, both robot pipelines, and the CPU monitor using hazard
priority. The trial reports PASS or FAIL and shuts down when finished. Run one
trial at a time, with no other simulation or pipelines running.

## Evaluation

Run these commands in the same container shell or sourced native terminal used
above. Both policies use the same detection, braking, and synthetic CPU work:

| Policy | CPU scheduling |
| --- | --- |
| Baseline: `equal` | Both pipelines keep a CPU weight of 100. |
| Our method: `hazard` | A pipeline's weight rises from 100 to 1000 when its robot detects an obstacle within 2 m. The boost ends after the robot stops. |

The default settings are 0.3 m/s, a 1 m braking zone, a 2 m hazard zone, and 16 ms
of synthetic CPU work every 20 ms per robot. These are defined in
[`demo.yaml`](tiago_jazzy_ws/src/contention_scheduler/config/demo.yaml).

### Compare one trial per policy

Choose one available CPU for both runs:

```bash
PIPELINE_CPU=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
```

Run the baseline first:

```bash
ros2 launch contention_world trial.launch.py \
  scenario:=obstacle hallway:=1 \
  cpu:="$PIPELINE_CPU" cpu_policy:=equal
```

Once it finishes, run our method:

```bash
ros2 launch contention_world trial.launch.py \
  scenario:=obstacle hallway:=1 \
  cpu:="$PIPELINE_CPU" cpu_policy:=hazard
```

### Run the repeated comparison

In the same terminal, run both policies with an obstacle in each hallway, five
times each (20 trials):

```bash
PIPELINE_CPU=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
ros2 run contention_world run_suite \
  --cpu "$PIPELINE_CPU" --policies equal hazard --hallways 1 2 --repeats 5
```

Use `--repeats 1` for a four-trial setup check. The suite runs without a Gazebo
window by default; add `--gui` to show it or `--bag` to record ROS topics.
The suite changes policy order across hallways and repeats. Keep the CPU,
workload, and scenario settings the same when comparing policies.

Results go to `results/suite-<date>-<time>/` at the repository root. With Docker,
they appear in the host checkout too:

- `trials.csv`: each trial's settings, PASS/FAIL, reaction times, and stopping travel.
- `summary.csv`: pass counts and measurement averages for each condition.
- `charts.png`: charts comparing the policies.
- `run.json` and trial logs: settings, source hashes, and run details.

Compare real reaction time, travel to rest, and mission pass counts. Lower reaction
time and stopping travel are better. Remaining laser clearance is a separate
measurement, where higher is better. Include failed trials when reporting pass
counts. Use repeated runs on a Linux machine for the final timing comparison;
simulator speed and host load can affect the results.

See the [trial README](tiago_jazzy_ws/src/contention_world/README.md#batches-of-trials)
for more evaluation options and measurement details, and the
[scheduler README](tiago_jazzy_ws/src/contention_scheduler/README.md)
for CPU settings and monitoring.

## Team members and contributions

| Team member | Contributions | Folder or files |
| --- | --- | --- |
| Andrew (`A-M-D-R-3-W`) | Set up the Jazzy and Harmonic workspace. Split the robot pipelines into separate processes and added CPU monitoring, the hazard service, CPU pinning, synthetic load, and cgroup weights. Built the repeatable trial runner and added independent reaction and stopping measurements to the evaluation suite. Added the browser CPU display and updated the Docker setup for Linux and macOS. | [`setup.sh`](tiago_jazzy_ws/setup.sh), [`source_bundle/`](tiago_jazzy_ws/source_bundle/), [`contention_scheduler/`](tiago_jazzy_ws/src/contention_scheduler/), [`run_trial`](tiago_jazzy_ws/src/contention_world/scripts/run_trial), [`suite_observer.py`](tiago_jazzy_ws/src/contention_world/scripts/suite_observer.py), [`docker/`](docker/) |
| Stone (`stephensos-ship-it`) | Built the hallway world and two-robot launch, and wrote the original scan, map, and braking pipeline. Added reaction logging inside the pipelines and built the batch runner, CSV output, and comparison charts. Created the original Docker setup and integrated the perception package into the workspace. | [`contention_world/`](tiago_jazzy_ws/src/contention_world/), [`pipelines.py`](tiago_jazzy_ws/src/contention_scheduler/contention_scheduler/pipelines.py), [`reaction.py`](tiago_jazzy_ws/src/contention_scheduler/contention_scheduler/reaction.py), [`run_suite`](tiago_jazzy_ws/src/contention_world/scripts/run_suite), [`plot_suite`](tiago_jazzy_ws/src/contention_world/scripts/plot_suite), [`docker/`](docker/) |
| Joshua (`joshua-vd`) | Created the ROS 2 perception package and wrote its standalone LiDAR obstacle detector. Added timestamps for obstacle detection and clearance, plus sensor QoS settings for the LiDAR subscription. | [`myrobot_perception/`](tiago_jazzy_ws/src/myrobot_perception/), [`obstacle_detector.py`](tiago_jazzy_ws/src/myrobot_perception/myrobot_perception/obstacle_detector.py) |
