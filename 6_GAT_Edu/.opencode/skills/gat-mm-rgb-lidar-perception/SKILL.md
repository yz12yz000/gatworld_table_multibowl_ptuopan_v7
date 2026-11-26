---
name: gat-mm-rgb-lidar-perception
description: Use for GAT-MM RGB plus single-line LaserScan observations, bbox association, and conservative suction-point estimation after visual detection.
---

# GAT-MM RGB/LaserScan Perception

Use this skill for observation and grasp-planning tasks on the fixed GAT-MM robot. The skill combines a Qwen visual result with the complete RGB and `/scan` observation package. It does not control `/cmd_vel`, `/position`, or `/suction_cup`.

## Required observation package

Return these artifacts together for every observation round:

- RGB image attachment, with image dimensions and encoding.
- Full `/scan` snapshot, not only the nearest range. Include `frame_id`, angle limits, angle increment, range limits, ranges, and acquisition timestamp.
- Observation metadata with the RGB and scan timestamps and their time delta.
- Qwen visual result: target identity, `present`, confidence, bbox or mask, center point, and `needs_reobserve`.
- Calibration status and the exact transform source used, if any.

Do not call the local Qwen HTTP endpoint from robot-side code or helper scripts by default. The active GAT-MM agent performs visual reasoning with its configured model. A direct local Qwen API call is allowed only when the user explicitly requests it.

## Association and suction-point workflow

1. Ask the active agent to identify the target in RGB and return pixel coordinates. Treat bbox/center/mask as visual estimates, not measurement truth.
2. Load the complete `LaserScan` snapshot. Convert each valid polar sample to a point in the lidar frame using the scan angle convention.
3. Require an explicitly supplied `T_lidar_camera` and camera intrinsics before projecting lidar points into image pixels. A provisional matrix may be used for offline projection experiments when its status is `PROVISIONAL_ESTIMATE_NOT_FOR_MOTION`; it must never enable motion. The `0.65 m` vertical offset and approximately 15 degree camera downward pitch are unverified physical observations. Under the ROS camera optical frame, verify the rotation direction and sign before using the result for any robot action.
4. Keep only projected lidar samples inside the visual bbox or mask, and report the number, pixel residuals, range statistics, and whether the association is geometrically consistent.
5. Estimate a candidate surface/approach point only when enough associated points exist and calibration, units, frames, and timestamp consistency are verified. A single scan cannot provide object top height or suction contact truth.
6. Convert the candidate through the explicit camera/robot/arm transform chain into `/position` coordinates only after those transforms and units are confirmed.
7. Output `candidate_only`, `motion_blocked`, or `ready_for_review`. Never publish a position command from this tool. A real grasp still requires a new visual observation, small bounded compensation, suction verification, and post-lift observation.

## Tool

Use `tools/mm_lidar_bbox_estimator.py` for deterministic offline association. It accepts a scan JSON, a visual bbox JSON, camera intrinsics, and a 4x4 lidar-to-camera matrix. It produces a JSON report containing the projected in-bbox points and a conservative candidate status. It must fail closed when calibration is marked TODO or when inputs are incomplete.

## Failure states

Use explicit states such as `rgb_missing`, `scan_missing`, `target_uncertain`, `calibration_missing`, `timestamp_mismatch`, `no_lidar_points_in_bbox`, `insufficient_associated_points`, `height_unobservable`, and `grasp_uncertain`. These states stop motion planning rather than triggering exploratory movement.
