"""Conservative offline RGB-bbox to single-LaserScan association tool."""

import argparse
import json
import math
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def transform(matrix, point):
    x, y, z = point
    return (
        matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z + matrix[0][3],
        matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z + matrix[1][3],
        matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z + matrix[2][3],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scan", required=True)
    parser.add_argument("--bbox", required=True)
    parser.add_argument("--intrinsics", required=True)
    parser.add_argument("--lidar-to-camera", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    scan = load_json(args.scan)
    bbox_data = load_json(args.bbox)
    intrinsics = load_json(args.intrinsics)
    matrix = load_json(args.lidar_to_camera)
    result = {
        "status": "motion_blocked",
        "visual": bbox_data,
        "scan_frame": scan.get("frame_id"),
        "associated_points": [],
        "candidate_suction_point_camera_m": None,
        "limitations": [
            "LaserScan is a single 2D ring and cannot observe object top height.",
            "No position command is published by this tool.",
        ],
    }

    bbox = bbox_data.get("bbox_xyxy") or bbox_data.get("candidate_bbox_or_mask")
    if not isinstance(bbox, list) or len(bbox) != 4:
        result["failure"] = "target_uncertain"
    elif bbox_data.get("present") is not True:
        result["failure"] = "target_uncertain"
    elif bbox_data.get("needs_reobserve") is True:
        result["failure"] = "target_uncertain"
    elif matrix == "TODO_FILL_AFTER_CALIBRATION" or intrinsics.get("status") == "TODO_UNCALIBRATED":
        result["failure"] = "calibration_missing"
    else:
        fx, fy = float(intrinsics["fx"]), float(intrinsics["fy"])
        cx, cy = float(intrinsics["cx"]), float(intrinsics["cy"])
        angle = float(scan["angle_min_rad"])
        for index, range_value in enumerate(scan.get("ranges_m", [])):
            if range_value is None or not math.isfinite(float(range_value)):
                angle += float(scan["angle_increment_rad"])
                continue
            distance = float(range_value)
            if not (float(scan["range_min_m"]) <= distance <= float(scan["range_max_m"])):
                angle += float(scan["angle_increment_rad"])
                continue
            lidar_point = (distance * math.cos(angle), distance * math.sin(angle), 0.0)
            camera_point = transform(matrix, lidar_point)
            if camera_point[2] <= 0.0:
                angle += float(scan["angle_increment_rad"])
                continue
            pixel_x = fx * camera_point[0] / camera_point[2] + cx
            pixel_y = fy * camera_point[1] / camera_point[2] + cy
            if bbox[0] <= pixel_x <= bbox[2] and bbox[1] <= pixel_y <= bbox[3]:
                result["associated_points"].append({
                    "scan_index": index,
                    "range_m": distance,
                    "camera_point_m": list(camera_point),
                    "pixel_xy": [pixel_x, pixel_y],
                })
            angle += float(scan["angle_increment_rad"])
        if len(result["associated_points"]) < 2:
            result["failure"] = "insufficient_associated_points"
        else:
            points = result["associated_points"]
            result["candidate_suction_point_camera_m"] = [
                sum(point["camera_point_m"][axis] for point in points) / len(points)
                for axis in range(3)
            ]
            result["status"] = "candidate_only"
            result["failure"] = "height_unobservable"

    Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
