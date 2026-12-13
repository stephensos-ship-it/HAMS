"""Start a separate pipeline process per robot and print actual CPU usage."""

import os
from pathlib import Path
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration


def monitor_exited(event, context):
    if not context.is_shutdown:
        raise RuntimeError(f'CPU monitor exited unexpectedly ({event.returncode}); run invalid.')
    return []


def generate_launch_description():
    settings = Path(get_package_share_directory('contention_scheduler')) / 'config' / 'demo.yaml'
    # Delegate just the monitor's scope. The container prepares its root at startup.
    scope = (
        []
        if os.environ.get('TIAGO_CGROUP_ROOT')
        else [
            'systemd-run',
            '--user',
            '--scope',
            '--quiet',
            '--property=Delegate=cpu',
        ]
    )
    monitor = ExecuteProcess(
        cmd=scope
        + [
            sys.executable,
            '-m',
            'contention_scheduler.cpu_monitor',
            '--robots',
            LaunchConfiguration('robots'),
            '--cpu',
            LaunchConfiguration('cpu'),
            '--cpu-policy',
            LaunchConfiguration('cpu_policy'),
            '--params-file',
            LaunchConfiguration('params_file'),
        ],
        output='screen',
    )
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'cpu_policy',
                default_value='hazard',
                choices=['equal', 'hazard'],
                description='Equal CPU weights, or boost the robot in a hazard',
            ),
            DeclareLaunchArgument(
                'robots',
                default_value='tiago1 tiago2',
                description='Robots to control and monitor, separated by spaces',
            ),
            DeclareLaunchArgument(
                'cpu',
                default_value='auto',
                description='Shared pipeline CPU: auto (least busy), none, or a CPU number',
            ),
            DeclareLaunchArgument(
                'params_file',
                default_value=str(settings),
                description='ROS parameter file for both pipelines, including synthetic_load_ms',
            ),
            RegisterEventHandler(OnProcessExit(target_action=monitor, on_exit=monitor_exited)),
            monitor,
        ]
    )
