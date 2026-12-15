# Docker

Runs the Jazzy workspace and browser desktop on Linux or macOS.
You'll need Docker, Git, Bash, and OpenSSL. **Windows/WSL2 is untested.**
For first-time setup, follow the [Docker quick start](../README.md#docker-quick-start).

## Daily use

From the repository root on your computer:

```bash
docker/tiago.sh up
docker/tiago.sh shell
```

Open the full desktop link printed by `up`. Run ROS commands in the container
shell. The browser header shows CPU usage, hazard status, and reaction times.

After leaving the shell with `exit`, stop the container:

```bash
docker/tiago.sh down
```

Build files and results stay in your checkout.

## After updating the code

For pipeline or trial changes, rebuild inside the container shell:

```bash
colcon build --symlink-install --packages-select contention_scheduler contention_world myrobot_perception
source install/setup.bash
```

Restart any running trials after rebuilding. For image dependencies or startup
script changes, run these on your computer from the repository root:

```bash
docker/tiago.sh image
docker/tiago.sh up
```

If the source bundle or dependencies changed, also run `docker/tiago.sh setup`
before opening a new container shell.

## Troubleshooting

A black desktop before starting Gazebo is normal. For startup errors, check the
trial log under `results/`. If an error mentions CPU delegation or
`systemd-run`, rerun `docker/tiago.sh up` and open a new container shell.

The container uses privileged mode for writable CPU cgroups. Docker Desktop uses
software rendering, which can slow Gazebo down. Use Linux for the final timing runs.
