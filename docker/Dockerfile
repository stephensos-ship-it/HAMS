# Ubuntu 24.04, ROS 2 Jazzy and Gazebo Harmonic for Linux and macOS Docker hosts.
# Windows/WSL2 is untested. The browser desktop uses noVNC on port 6080.
# Rendering defaults to software (Mesa llvmpipe).
# Build from the repository root; see docker/README.md.
FROM ros:jazzy

ARG DEBIAN_FRONTEND=noninteractive

# Workspace dependencies, plus a virtual display and a browser VNC viewer.
RUN apt-get update && apt-get install -y --no-install-recommends \
      ros-jazzy-desktop ros-jazzy-ros-gz ros-jazzy-gz-ros2-control \
      python3-colcon-common-extensions python3-rosdep git build-essential \
      xvfb x11vnc novnc websockify openbox xterm mesa-utils \
    && rm -rf /var/lib/apt/lists/*

# Install the workspace's rosdep dependencies into the image, so a container can be
# recreated without reinstalling them. The pinned sources are fetched only to resolve
# dependencies and are then discarded; the real workspace is the mounted checkout.
COPY tiago_jazzy_ws/tools /tmp/tiago/tools
COPY tiago_jazzy_ws/source_bundle /tmp/tiago/source_bundle
COPY tiago_jazzy_ws/src/contention_scheduler /tmp/tiago/src/contention_scheduler
COPY tiago_jazzy_ws/src/contention_world /tmp/tiago/src/contention_world
COPY tiago_jazzy_ws/src/myrobot_perception /tmp/tiago/src/myrobot_perception
RUN cd /tmp/tiago \
    && python3 -B tools/source_bundle.py prepare \
    && apt-get update \
    && rosdep update --rosdistro jazzy \
    && rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y \
    && rm -rf /tmp/tiago /var/lib/apt/lists/*

ENV DISPLAY=:1 \
    TIAGO_CGROUP_ROOT=/sys/fs/cgroup \
    FASTDDS_BUILTIN_TRANSPORTS=UDPv4 \
    LIBGL_ALWAYS_SOFTWARE=1 \
    QT_X11_NO_MITSHM=1

RUN printf '%s\n' \
      'source /opt/ros/jazzy/setup.bash' \
      'if [ -f /ws/tiago_jazzy_ws/install/setup.bash ]; then source /ws/tiago_jazzy_ws/install/setup.bash; fi' \
      >> /root/.bashrc

COPY docker/entrypoint.sh /usr/local/bin/tiago-entrypoint
ENTRYPOINT ["/usr/local/bin/tiago-entrypoint"]
CMD ["sleep", "infinity"]
WORKDIR /ws/tiago_jazzy_ws
