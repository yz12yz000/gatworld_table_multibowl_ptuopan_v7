import json
import math
import signal
import sys
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, LaserScan


class YellowBlockObservationNode(Node):
    """Capture one synchronized-enough RGB/lidar observation without moving."""

    def __init__(self):
        super().__init__('mm_yellow_block_observation')
        self.image_subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10,
        )
        self.scan_subscription = self.create_subscription(
            LaserScan,
            '/scan',
            self.scan_callback,
            10,
        )
        self.image = None
        self.scan = None
        self.image_received_at = None
        self.scan_received_at = None
        self.output_path = Path('mm_yellow_block_observation.json')
        self.image_path = Path('mm_yellow_block_rgb.ppm')
        self.scan_path = Path('mm_yellow_block_scan.json')

    def image_callback(self, message: Image) -> None:
        self.image = message
        self.image_received_at = time.time()

    def scan_callback(self, message: LaserScan) -> None:
        self.scan = message
        self.scan_received_at = time.time()

    def build_observation(self) -> dict:
        image = self.image
        scan = self.scan
        observation = {
            'task': '判断机器人前方是否存在黄色物块',
            'status': 'observation_captured',
            'movement_performed': False,
            'model_required': 'qwen-local/Qwen3-VL-32B-Instruct',
            'model_status': 'not_invoked_by_robot_node',
            'visual_decision': 'needs_local_qwen3_vl_review',
            'yellow_block': {
                'present': None,
                'confidence': None,
                'candidate_bbox_or_mask': None,
                'reason': 'RGB frame is captured for local Qwen3-VL review; no color-threshold guess is made.',
            },
            'rgb': None,
            'lidar': None,
        }

        if image is not None:
            self.write_rgb_ppm(image)
            observation['rgb'] = {
                'topic': '/camera/image_raw',
                'encoding': image.encoding,
                'width': image.width,
                'height': image.height,
                'step': image.step,
                'received_unix_s': self.image_received_at,
                'raw_bytes': len(image.data),
                'artifact': str(self.image_path),
            }

        if scan is not None:
            finite_ranges = [
                float(value)
                for value in scan.ranges
                if math.isfinite(value) and scan.range_min <= value <= scan.range_max
            ]
            observation['lidar'] = {
                'topic': '/scan',
                'frame_id': scan.header.frame_id,
                'angle_min_rad': float(scan.angle_min),
                'angle_max_rad': float(scan.angle_max),
                'angle_increment_rad': float(scan.angle_increment),
                'range_min_m': float(scan.range_min),
                'range_max_m': float(scan.range_max),
                'point_count': len(scan.ranges),
                'finite_point_count': len(finite_ranges),
                'nearest_valid_range_m': min(finite_ranges) if finite_ranges else None,
                'received_unix_s': self.scan_received_at,
                'artifact': str(self.scan_path),
            }
            self.scan_path.write_text(
                json.dumps(
                    {
                        'topic': '/scan',
                        'frame_id': scan.header.frame_id,
                        'angle_min_rad': float(scan.angle_min),
                        'angle_max_rad': float(scan.angle_max),
                        'angle_increment_rad': float(scan.angle_increment),
                        'range_min_m': float(scan.range_min),
                        'range_max_m': float(scan.range_max),
                        'ranges_m': [
                            float(value) if math.isfinite(value) else None
                            for value in scan.ranges
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding='utf-8',
            )

        return observation

    def write_rgb_ppm(self, image: Image) -> None:
        channel_count = {
            'rgb8': 3,
            'bgr8': 3,
            'rgba8': 4,
            'bgra8': 4,
            'mono8': 1,
        }.get(image.encoding)
        if image.encoding == 'yuv422_yuy2':
            self.write_yuyv_ppm(image)
            return
        if channel_count is None or image.step < image.width * channel_count:
            raise RuntimeError(
                'Unsupported image encoding for PPM export: %s (step=%s)'
                % (image.encoding, image.step)
            )
        rows = []
        for row_index in range(image.height):
            start = row_index * image.step
            source = bytes(image.data[start:start + image.width * channel_count])
            rgb_row = bytearray()
            for index in range(0, len(source), channel_count):
                pixel = source[index:index + channel_count]
                if image.encoding in ('bgr8', 'bgra8'):
                    rgb_row.extend((pixel[2], pixel[1], pixel[0]))
                elif image.encoding == 'mono8':
                    rgb_row.extend((pixel[0], pixel[0], pixel[0]))
                else:
                    rgb_row.extend((pixel[0], pixel[1], pixel[2]))
            rows.append(bytes(rgb_row))
        self.image_path.write_bytes(
            ('P6\n%d %d\n255\n' % (image.width, image.height)).encode('ascii')
            + b''.join(rows)
        )

    def write_yuyv_ppm(self, image: Image) -> None:
        if image.width % 2 != 0 or image.step < image.width * 2:
            raise RuntimeError(
                'Invalid yuv422_yuy2 layout: width=%s step=%s'
                % (image.width, image.step)
            )
        rows = []
        for row_index in range(image.height):
            start = row_index * image.step
            source = bytes(image.data[start:start + image.width * 2])
            rgb_row = bytearray()
            for index in range(0, len(source), 4):
                y0, u, y1, v = source[index:index + 4]
                rgb_row.extend(self.yuv_to_rgb(y0, u, v))
                rgb_row.extend(self.yuv_to_rgb(y1, u, v))
            rows.append(bytes(rgb_row))
        self.image_path.write_bytes(
            ('P6\n%d %d\n255\n' % (image.width, image.height)).encode('ascii')
            + b''.join(rows)
        )

    @staticmethod
    def yuv_to_rgb(y: int, u: int, v: int) -> tuple:
        c = max(0, y - 16)
        d = u - 128
        e = v - 128
        red = max(0, min(255, (298 * c + 409 * e + 128) // 256))
        green = max(0, min(255, (298 * c - 100 * d - 208 * e + 128) // 256))
        blue = max(0, min(255, (298 * c + 516 * d + 128) // 256))
        return red, green, blue

    def run_observation(self, timeout_s: float = 10.0) -> None:
        self.get_logger().info('等待 RGB 和单线雷达观测；不会移动机器人。')
        deadline = time.monotonic() + timeout_s
        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.1)
            if self.image is not None and self.scan is not None:
                break

        observation = self.build_observation()
        self.output_path.write_text(
            json.dumps(observation, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )
        self.get_logger().info(
            '观察已保存: %s | rgb=%s | scan=%s | visual_decision=%s'
            % (
                self.output_path,
                observation['rgb'] is not None,
                observation['lidar'] is not None,
                observation['visual_decision'],
            )
        )


def main(args=None):
    rclpy.init(args=args)
    node = YellowBlockObservationNode()
    shutting_down = False

    def handle_signal(signum, frame):
        nonlocal shutting_down
        shutting_down = True
        node.get_logger().info('收到退出信号 %s；本任务无运动输出。' % signum)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGINT, handle_signal)
    if hasattr(signal, 'SIGTERM'):
        signal.signal(signal.SIGTERM, handle_signal)

    try:
        node.run_observation()
    except KeyboardInterrupt:
        node.get_logger().info('KeyboardInterrupt；本任务无运动输出。')
    except Exception as exc:
        node.get_logger().error('观察失败: %s' % exc)
        raise
    finally:
        if not shutting_down:
            node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == '__main__':
    main()
