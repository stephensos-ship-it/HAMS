"""Create cgroup v2 CPU groups for the robot pipeline processes.

Linux exposes cgroups as directories. Writing to the files inside a directory
changes that group's settings or moves processes into it.
"""

import os
from pathlib import Path

# Higher weights receive a larger CPU share when groups compete for the same CPU.
NORMAL_WEIGHT = 100
HAZARD_WEIGHT = 1000


def create_groups(names):
    """Create one empty group per robot and return a mapping of names to paths.

    All robot groups share a parent directory for this run, so their CPU weights
    are compared against each other. The caller starts each pipeline in its group.
    """
    configured_root = os.environ.get('TIAGO_CGROUP_ROOT')
    if configured_root:
        # The container prepares this directory before starting the monitor.
        cgroup_root = Path(configured_root)
    else:
        # A cgroup v2 entry looks like: 0::/user.slice/.../run-example.scope
        # The part after "0::" identifies this process's group in the hierarchy.
        membership_file = Path('/proc/self/cgroup')
        membership_lines = membership_file.read_text().splitlines()
        cgroup_path = None
        for line in membership_lines:
            if line.startswith('0::'):
                cgroup_path = line.removeprefix('0::')
                break

        if cgroup_path is None:
            raise RuntimeError('cgroup v2 is required')

        # The membership path starts with '/', but it is relative to the cgroup
        # filesystem. Remove that slash before joining it to the mount directory.
        relative_cgroup_path = cgroup_path.lstrip('/')
        cgroup_root = Path('/sys/fs/cgroup') / relative_cgroup_path

        # The launch file gives this monitor its own systemd scope, with permission
        # to create and manage child cgroups.
        # Before that scope can distribute CPU to child groups, it must be empty.
        # Writing our PID to cgroup.procs moves the monitor and all its threads
        # into a separate child group, leaving the scope itself empty.
        manager_group = cgroup_root / 'manager'
        manager_group.mkdir(exist_ok=True)
        process_file = manager_group / 'cgroup.procs'
        process_file.write_text(str(os.getpid()))

    controllers_file = cgroup_root / 'cgroup.controllers'
    available_controllers = controllers_file.read_text().split()
    if 'cpu' not in available_controllers:
        raise RuntimeError(f'CPU controller is not delegated to {cgroup_root}')

    # Enable CPU control for children, then create a parent for this run's robots.
    subtree_control_file = cgroup_root / 'cgroup.subtree_control'
    subtree_control_file.write_text('+cpu')
    run_group = cgroup_root / f'pipelines-{os.getpid()}'
    run_group.mkdir()

    robot_groups = {}
    try:
        # Enable CPU weights on the robot groups inside this run's directory.
        run_subtree_control_file = run_group / 'cgroup.subtree_control'
        run_subtree_control_file.write_text('+cpu')
        for index, name in enumerate(names):
            robot_group = run_group / f'robot-{index + 1}'
            robot_group.mkdir()
            robot_groups[name] = robot_group
            weight_file = robot_group / 'cpu.weight'
            weight_file.write_text(str(NORMAL_WEIGHT))
    except OSError:
        # Setup failed before any pipelines started. Remove the empty groups we
        # created, then their parent, and let the caller report the original error.
        for robot_group in robot_groups.values():
            robot_group.rmdir()
        run_group.rmdir()
        raise
    return robot_groups


def remove_groups(groups):
    """Remove the robot groups and their shared parent after all pipelines exit."""
    if not groups:
        return

    run_group = None
    for robot_group in groups.values():
        # Every robot group belongs to the same run directory. Remove the children
        # first, because Linux only allows empty cgroup directories to be removed.
        run_group = robot_group.parent
        robot_group.rmdir()

    if run_group is not None:
        run_group.rmdir()
