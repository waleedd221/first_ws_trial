#!/usr/bin/env python3

import os
from launch.actions import ExecuteProcess
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, SetEnvironmentVariable
from launch_ros.actions import Node
from launch.launch_description_sources import PythonLaunchDescriptionSource

def generate_launch_description():

    gp_test_pkg = get_package_share_directory('gp_test')
    gp_gazebo_pkg = get_package_share_directory('gp_gazebo')

    # Lets Gazebo resolve model://simple_building
    set_resource_path = SetEnvironmentVariable(
        name='GZ_SIM_RESOURCE_PATH',
        value=os.path.join(gp_gazebo_pkg, 'models') + ':' +
              os.environ.get('GZ_SIM_RESOURCE_PATH', '')
    )

    robot_description = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gp_test_pkg, 'launch', 'robot_description.launch.py')
        )
    )

    robot_world = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gp_gazebo_pkg, 'launch', 'gp_home.launch.py')
        )
    )

    robot_spawner = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gp_gazebo_pkg, 'launch', 'spawn.launch.py')
        )
    )
    scan_filter = Node(
        package='laser_filters',
        executable='scan_to_scan_filter_chain',
        name='scan_filter',
        parameters=[os.path.join(gp_gazebo_pkg, 'config', 'scan_filter.yaml'),
                    {'use_sim_time': True}],
        output='screen')

    ekf = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[os.path.join(gp_gazebo_pkg, 'config', 'ekf.yaml'),
                 {'use_sim_time': True}])

    sensor_noise = ExecuteProcess(
        cmd=['python3', os.path.join(gp_gazebo_pkg, 'scripts', 'sensor_noise.py'),
             '--ros-args', '-p', 'use_sim_time:=true'],
        output='screen')


    ld = LaunchDescription()

    ld.add_action(set_resource_path)   
    ld.add_action(robot_description)
    ld.add_action(robot_world)
    ld.add_action(robot_spawner)
    ld.add_action(scan_filter)
    ld.add_action(sensor_noise)
    ld.add_action(ekf)

    return ld
