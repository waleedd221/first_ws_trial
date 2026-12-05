#!/usr/bin/env python3

import math
import csv
from collections import deque

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry


class OdomEvaluation(Node):

    def __init__(self):

        super().__init__(
            'odom_evaluation',
            parameter_overrides=[
                rclpy.parameter.Parameter(
                    'use_sim_time',
                    rclpy.Parameter.Type.BOOL,
                    True
                )
            ]
        )

        # --------------------------------------------------
        # PARAMETERS
        # --------------------------------------------------

        self.sync_slop = 0.05  # Maximum timestamp difference (seconds)

        self.topics = {
            'ground_truth': '/ground_truth',
            'clean': '/odom_clean',
            'noisy': '/odom',
            'filtered': '/odometry/filtered'
        }

        # Store incoming messages
        self.buffers = {
            name: deque(maxlen=100)
            for name in self.topics
        }

        # --------------------------------------------------
        # SUBSCRIBERS
        # --------------------------------------------------

        self.create_subscription(
            Odometry,
            self.topics['ground_truth'],
            lambda msg: self.callback('ground_truth', msg),
            10
        )

        self.create_subscription(
            Odometry,
            self.topics['clean'],
            lambda msg: self.callback('clean', msg),
            10
        )

        self.create_subscription(
            Odometry,
            self.topics['noisy'],
            lambda msg: self.callback('noisy', msg),
            10
        )

        self.create_subscription(
            Odometry,
            self.topics['filtered'],
            lambda msg: self.callback('filtered', msg),
            10
        )

        # --------------------------------------------------
        # RESULTS
        # --------------------------------------------------

        self.results = []

        self.sample_count = 0

        self.csv_file = open(
            'odom_evaluation.csv',
            'w',
            newline=''
        )

        self.csv_writer = csv.writer(self.csv_file)

        self.csv_writer.writerow([
            'time',

            'gt_x', 'gt_y', 'gt_yaw',

            'clean_x', 'clean_y', 'clean_yaw',

            'noisy_x', 'noisy_y', 'noisy_yaw',

            'filtered_x', 'filtered_y', 'filtered_yaw',

            'clean_error_x', 'clean_error_y', 'clean_error_yaw',

            'noisy_error_x', 'noisy_error_y', 'noisy_error_yaw',

            'filtered_error_x', 'filtered_error_y', 'filtered_error_yaw'
        ])

        self.get_logger().info(
            'Odometry evaluation node started.'
        )

        self.get_logger().info(
            'Waiting for all four topics...'
        )

    # ======================================================
    # EXTRACT POSE AND TIMESTAMP
    # ======================================================

    @staticmethod
    def extract_pose(msg):

        p = msg.pose.pose

        stamp = (
            msg.header.stamp.sec +
            msg.header.stamp.nanosec * 1e-9
        )

        yaw = math.atan2(
            2.0 * (
                p.orientation.w * p.orientation.z +
                p.orientation.x * p.orientation.y
            ),
            1.0 - 2.0 * (
                p.orientation.y ** 2 +
                p.orientation.z ** 2
            )
        )

        return {
            'time': stamp,
            'x': p.position.x,
            'y': p.position.y,
            'yaw': yaw
        }

    # ======================================================
    # ANGLE DIFFERENCE
    # ======================================================

    @staticmethod
    def angle_error(a, b):

        return math.atan2(
            math.sin(a - b),
            math.cos(a - b)
        )

    # ======================================================
    # SUBSCRIBER CALLBACK
    # ======================================================

    def callback(self, name, msg):

        pose = self.extract_pose(msg)

        self.buffers[name].append(pose)

        self.try_synchronize()

    # ======================================================
    # APPROXIMATE TIME SYNCHRONIZATION
    # ======================================================

    def try_synchronize(self):

        if not all(self.buffers[name] for name in self.topics):
            return

        # Find the newest timestamp currently buffered
        anchor = max(
            buffer[-1]['time']
            for buffer in self.buffers.values()
        )

        selected = {}
        selected_indices = {}

        # Find the closest message to the anchor
        for name, buffer in self.buffers.items():

            index = min(
                range(len(buffer)),
                key=lambda i: abs(buffer[i]['time'] - anchor)
            )

            selected[name] = buffer[index]
            selected_indices[name] = index

        timestamps = [
            selected[name]['time']
            for name in self.topics
        ]

        time_difference = max(timestamps) - min(timestamps)

        # If timestamps are too far apart, wait for new messages
        if time_difference > self.sync_slop:

            oldest_allowed = anchor - self.sync_slop

            for buffer in self.buffers.values():

                while (
                    buffer and
                    buffer[0]['time'] < oldest_allowed
                ):
                    buffer.popleft()

            return

        # We have a synchronized set
        self.process_sample(selected)

        # Remove used messages to avoid reusing samples
        for name, index in selected_indices.items():

            for _ in range(index + 1):
                self.buffers[name].popleft()

    # ======================================================
    # PROCESS SYNCHRONIZED MEASUREMENTS
    # ======================================================

    def process_sample(self, data):

        gt = data['ground_truth']
        clean = data['clean']
        noisy = data['noisy']
        filtered = data['filtered']

        # --------------------------------------------------
        # ERRORS RELATIVE TO GROUND TRUTH
        # --------------------------------------------------

        errors = {}

        for name in ['clean', 'noisy', 'filtered']:

            errors[name] = {

                'x': data[name]['x'] - gt['x'],

                'y': data[name]['y'] - gt['y'],

                'yaw': self.angle_error(
                    data[name]['yaw'],
                    gt['yaw']
                )
            }

        # --------------------------------------------------
        # STORE RESULTS
        # --------------------------------------------------

        sample = {
            'time': gt['time'],
            'errors': errors
        }

        self.results.append(sample)

        self.sample_count += 1

        # --------------------------------------------------
        # SAVE CSV
        # --------------------------------------------------

        row = [gt['time']]

        for name in ['ground_truth', 'clean', 'noisy', 'filtered']:

            row.extend([
                data[name]['x'],
                data[name]['y'],
                math.degrees(data[name]['yaw'])
            ])

        for name in ['clean', 'noisy', 'filtered']:

            row.extend([
                errors[name]['x'],
                errors[name]['y'],
                math.degrees(errors[name]['yaw'])
            ])

        self.csv_writer.writerow(row)
        self.csv_file.flush()

        # --------------------------------------------------
        # PRINT RESULTS
        # --------------------------------------------------

        if self.sample_count % 10 == 0:

            self.print_latest(data, errors)

    # ======================================================
    # PRINT LATEST MEASUREMENTS
    # ======================================================

    def print_latest(self, data, errors):

        print('\n' + '=' * 75)

        print(f"SIM TIME: {data['ground_truth']['time']:.3f} s")

        print('-' * 75)

        for name in ['ground_truth', 'clean', 'noisy', 'filtered']:

            p = data[name]

            print(
                f"{name.upper():12s}"
                f" X={p['x']:8.3f}"
                f" Y={p['y']:8.3f}"
                f" YAW={math.degrees(p['yaw']):8.2f} deg"
            )

        print('-' * 75)

        for name in ['clean', 'noisy', 'filtered']:

            e = errors[name]

            print(
                f"{name.upper():12s}"
                f" EX={e['x']:8.3f}"
                f" EY={e['y']:8.3f}"
                f" EYAW={math.degrees(e['yaw']):8.2f} deg"
            )

        print('=' * 75)

    # ======================================================
    # CALCULATE RMSE
    # ======================================================

    def calculate_rmse(self):

        if not self.results:
            print('No synchronized samples were collected.')
            return

        print('\n\n========== FINAL RMSE RESULTS ==========')

        print(f'Total synchronized samples: {len(self.results)}')

        for name in ['clean', 'noisy', 'filtered']:

            sum_x = 0.0
            sum_y = 0.0
            sum_yaw = 0.0

            for sample in self.results:

                e = sample['errors'][name]

                sum_x += e['x'] ** 2
                sum_y += e['y'] ** 2
                sum_yaw += e['yaw'] ** 2

            n = len(self.results)

            rmse_x = math.sqrt(sum_x / n)
            rmse_y = math.sqrt(sum_y / n)
            rmse_yaw = math.degrees(
                math.sqrt(sum_yaw / n)
            )

            print(f'\n{name.upper()}:')

            print(f'RMSE X   = {rmse_x:.4f} m')
            print(f'RMSE Y   = {rmse_y:.4f} m')
            print(f'RMSE YAW = {rmse_yaw:.4f} deg')

        print('\n========================================')

        print('CSV saved: odom_evaluation.csv')

    # ======================================================
    # CLEANUP
    # ======================================================

    def destroy_node(self):

        self.calculate_rmse()

        self.csv_file.close()

        super().destroy_node()


# ==========================================================
# MAIN
# ==========================================================

def main():

    rclpy.init()

    node = OdomEvaluation()

    try:

        rclpy.spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()