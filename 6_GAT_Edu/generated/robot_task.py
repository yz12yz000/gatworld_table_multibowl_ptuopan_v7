import signal
import sys
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node


class RobotTaskNode(Node):
    def __init__(self):
        super().__init__('robot_task')
        self.publisher_ = self.create_publisher(Twist, '/cmd_vel', 10)
        self.publish_hz = 10.0
        self.publish_period = 1.0 / self.publish_hz
        self.actions = [
            {
                'type': 'move_linear',
                'description': '向后退 1 米',
                'linear_x': -0.2,
                'angular_z': 0.0,
                'duration': 7.0,
                'compensation_s': 2.0,
            },
            {
                'type': 'rotate_in_place',
                'description': '原地左转 1 圈',
                'linear_x': 0.0,
                'angular_z': 1.0,
                'duration': 10.283185307179586,
                'compensation_s': 4.0,
            },
            {
                'type': 'rotate_in_place',
                'description': '原地右转 90 度',
                'linear_x': 0.0,
                'angular_z': -1.0,
                'duration': 2.6707963267948966,
                'compensation_s': 1.1,
            },
        ]

    def publish_twist(self, linear_x: float, angular_z: float) -> None:
        msg = Twist()
        msg.linear.x = float(linear_x)
        msg.angular.z = float(angular_z)
        self.publisher_.publish(msg)

    def stop_robot(self, repeat: int = 3) -> None:
        for _ in range(repeat):
            self.publish_twist(0.0, 0.0)
            rclpy.spin_once(self, timeout_sec=0.05)
            time.sleep(0.05)

    def execute_action(self, action: dict) -> None:
        self.get_logger().info(
            f"开始动作: {action['description']} | linear.x={action['linear_x']:.2f} m/s | "
            f"angular.z={action['angular_z']:.2f} rad/s | duration={action['duration']:.2f} s"
        )

        self.stop_robot()
        end_time = time.monotonic() + float(action['duration'])

        while rclpy.ok() and time.monotonic() < end_time:
            self.publish_twist(action['linear_x'], action['angular_z'])
            rclpy.spin_once(self, timeout_sec=0.0)
            time.sleep(self.publish_period)

        self.stop_robot()
        self.get_logger().info(f"完成动作: {action['description']}")

    def run_task(self) -> None:
        self.get_logger().info('RobotTask node started, publishing to /cmd_vel')
        self.stop_robot()

        for action in self.actions:
            self.execute_action(action)

        self.stop_robot()
        self.get_logger().info('All actions completed. Robot stopped safely.')


def main(args=None):
    rclpy.init(args=args)
    node = RobotTaskNode()

    def handle_signal(signum, frame):
        del frame
        node.get_logger().info(f'Received signal {signum}, stopping robot.')
        node.stop_robot()
        node.destroy_node()
        rclpy.shutdown()
        sys.exit(128 + signum)

    signal.signal(signal.SIGINT, handle_signal)
    if hasattr(signal, 'SIGTERM'):
        signal.signal(signal.SIGTERM, handle_signal)

    try:
        node.run_task()
    except KeyboardInterrupt:
        node.get_logger().info('KeyboardInterrupt detected, stopping robot.')
        node.stop_robot()
    except Exception as exc:
        node.get_logger().error(f'Unhandled exception: {exc}')
        node.stop_robot()
        raise
    finally:
        node.stop_robot()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
