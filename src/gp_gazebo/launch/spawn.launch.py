
#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import TimerAction
from launch_ros.actions import Node


def generate_launch_description():

    gp_test_pkg = get_package_share_directory('gp_test')
    gp_gazebo_pkg = get_package_share_directory('gp_gazebo')

    urdf_path = os.path.join(
        gp_test_pkg,
        'urdf',
        'gp_test.urdf'
    )

    bridge_path = os.path.join(
        gp_gazebo_pkg,
        'config',
        'bridge.yaml'
    )

    # Spawn robot in the correct factory world
    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        name='spawn_inspection_robot',
        arguments=[
            '-world', 'inspection_factory_world',
            '-name', 'gp_test',
            '-file', urdf_path,
            '-x', '0.0',
            '-y', '0.0',
            '-z', '0.5'
        ],
        output='screen'
    )

    # Allow Gazebo time to initialize
    delayed_spawn = TimerAction(
        period=8.0,
        actions=[spawn_robot]
    )

    # ROS-Gazebo bridge
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='ros_gz_bridge',
        parameters=[{
            'config_file': bridge_path,
            'use_sim_time': True
        }],
        output='screen'
    )

    return LaunchDescription([
        delayed_spawn,
        bridge
    ])

