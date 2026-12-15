# TIAGo workspace

ROS 2 Jazzy and Gazebo Harmonic on Ubuntu 24.04.
For Docker, follow the [quick start](../README.md#docker-quick-start).

## Ubuntu setup

Install the tools listed in the [native setup](../README.md#native-ubuntu-2404).
Then, from this workspace directory:

```bash
./setup.sh --cmake-args -DCMAKE_BUILD_TYPE=Release
source install/setup.bash
```

The script prepares the pinned simulator sources, installs dependencies, and
builds the workspace. Build on each machine and source `install/setup.bash` in
new ROS terminals. For the experiment, see the [trial instructions](src/contention_world/README.md).

## Updating the project packages

From this workspace directory, with Jazzy sourced:

```bash
colcon build --symlink-install --packages-select contention_scheduler contention_world myrobot_perception
source install/setup.bash
```

Restart any running trials after rebuilding.

## Source bundle

`source_bundle/` holds the pinned revisions, patches, and local simulator packages.
Keep it in the repository so another machine can rebuild the workspace.

To prepare sources without building:

```bash
./setup.sh --sources-only
```

After changing imported simulator sources, update the bundle from this directory:

```bash
python3 tools/source_bundle.py export
```

Changes to `contention_scheduler` and `contention_world` are tracked directly in Git.

## Credits and licenses

The simulator uses PAL Robotics' TIAGo packages and the Tiago-Harmonic Jazzy port,
with contributions from Juan Carlos Manzanares Serrano, Francisco Martín Rico,
and Juan Sebastián Cely Gutiérrez. It also uses ROS 2, Gazebo, Nav2, MoveIt, and
ros2_control. Port integration code uses [Apache-2.0](LICENSE). Upstream packages
and assets retain their original licenses and notices.
