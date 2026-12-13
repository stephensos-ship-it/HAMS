# Running on a Mac

This setup runs the [TIAGo workspace](../tiago_jazzy_ws/README.md) in an Ubuntu 24.04
Docker container. Gazebo and RViz appear in a browser tab through noVNC.
The same launcher also works with Docker Engine on Linux.

## First setup

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and give
it about 8 GB of memory under Settings > Resources. From the repository root:

```bash
mac/tiago.sh image
mac/tiago.sh up
mac/tiago.sh setup
```

The first command builds the image, `up` starts the container and prints the desktop
link, and `setup` builds the workspace. The build runs one package at a time to keep
memory use down.

The container runs with `--privileged --cgroupns=private` so it can create writable
cgroup v2 CPU groups inside Docker's Linux VM. Privileged mode grants the container
broad access to that VM; the private cgroup namespace roots its cgroup view at the
container. Use this image for the local experiment. CPU-group setup happens before
the desktop starts, and a setup failure stops container startup.

Open the desktop link printed by `up`. Use the full link, which includes the
desktop password.

## Running trials

Open a container shell:

```bash
mac/tiago.sh shell
```

Then run a trial inside that shell:

```bash
ros2 launch contention_world trial.launch.py scenario:=obstacle hallway:=1
```

The default `cpu_policy:=hazard` raises a robot's CPU weight when an obstacle is
within 2 m; braking still starts at 1 m. Add `cpu_policy:=equal` for the comparison
with equal CPU weights. Keep the same CPU and workload between runs; see the
[comparison instructions](../tiago_jazzy_ws/src/contention_scheduler/README.md#cpu-weights-and-comparison).

The trial starts the world, both pipelines, and the CPU monitor. See the
[trial README](../tiago_jazzy_ws/src/contention_world/README.md) for all three scenarios.

To run and record the full 20-trial suite in the browser desktop:

```bash
# Inside mac/tiago.sh shell, after rebuilding the project packages:
cd /ws
ros2 run contention_world run_suite --gui --repeats 5
```

Start your host screen recorder on the browser window before starting the suite.
Gazebo closes and reopens between trials. The suite writes CSV files, charts and
logs under the checkout's `results/suite-<date>-<time>/` folder.

The browser header shows CPU usage, hazard results, and the latest reaction times.
The left side shows usage across the Linux VM; the right side shows usage on the
CPU shared by the pipelines. These readings appear while the monitor is running.

## Other commands

```bash
mac/tiago.sh up       # Start the container and print the desktop link
mac/tiago.sh shell    # Open a shell with ROS and the workspace sourced
mac/tiago.sh sim      # Run a single robot with navigation, Gazebo, and RViz
mac/tiago.sh down     # Stop and remove the container
```

`down` leaves the workspace build in the checkout, so it is still there the next
time you run `up`. Extra launch arguments can be passed to `sim`, for example:

```bash
mac/tiago.sh sim world_name:=empty
```

## After updating the code

For this CPU-weight update, rebuild and recreate the container once:

```bash
mac/tiago.sh image
mac/tiago.sh up
```

`up` replaces the old container if its image or cgroup settings differ. The workspace
build stays in the checkout. Then rebuild the packages below.

For pipeline or trial changes, open `mac/tiago.sh shell` and rebuild inside it:

```bash
colcon build --symlink-install --packages-select contention_scheduler contention_world
source install/setup.bash
```

Restart the trial or pipelines after rebuilding. If the desktop page changed,
run `mac/tiago.sh up` again and refresh the browser. If the source bundle or image
dependencies changed, rerun `image`, `up`, and `setup`.

## Timing on a Mac

Docker uses software rendering here, so Gazebo can run well below real time.
Keep that in mind when comparing simulated and real reaction times. Use a Linux
machine for the final timing experiments. The container's build files are specific
to that environment; build again when moving to another machine.
GUI recording adds rendering load, so compare policies within the same recording
session rather than directly comparing its timing to a previous headless suite.

## Black desktop while a GUI trial is running

A black desktop before launching Gazebo is normal. If GUI trials exit immediately,
check the trial log under `results/`. `Failed to connect to bus: No medium found`
from `systemd-run` means the container shell is missing the CPU-group configuration.

The launcher now prepares CPU delegation when `up` runs and supplies
`TIAGO_CGROUP_ROOT` to each new shell, including containers created from older images.
Stop the failed suite with Ctrl-C, then run these from the repository root:

```bash
mac/tiago.sh up
mac/tiago.sh shell
```

Use the newly opened shell to run the `--gui` suite. Existing shells retain their
old environment. Completed attempts remain in their existing results folder; a
new suite creates a fresh folder.

On Linux hosts with a GPU render device, the launcher lets Mesa select rendering
instead of forcing software rendering. This avoids a Gazebo startup crash in the
forced-software EGL path when `/dev/dri` is exposed. Docker Desktop keeps the
software default. You can explicitly override this from the host with
`LIBGL_ALWAYS_SOFTWARE=0 mac/tiago.sh shell` (or `1` to force software).

New shells also use `FASTDDS_BUILTIN_TRANSPORTS=UDPv4` for all ROS processes. This
avoids shared-memory startup stalls seen when creating nodes in a reused desktop
container. Both policies use the same transport. To override it, set
`FASTDDS_BUILTIN_TRANSPORTS` when opening the shell.
