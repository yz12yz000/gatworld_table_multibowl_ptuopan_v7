"""Visual occupancy geometry only; the original rim grasp is unchanged."""
from dataclasses import replace
import numpy as np

from rim_locator.config import RimConfig
from rim_locator.rim_detection import locate_rim
from rim_locator.circle_fit import fit_rim_circle


def _body_supported_footprint(world, base, config):
    """Recover a reflective rim's occupancy from concentric measured sections.

    This estimates an enclosing footprint, never a grasp contact or a nominal
    bowl size. Two broad body arcs must agree before their centre can anchor
    the measured upper-wall extent.
    """
    upper = locate_rim(world, replace(base, top_percentile=95.))
    sections = []
    for percentile in (85., 80., 75., 70.):
        try:
            band = locate_rim(world, replace(base, top_percentile=percentile))
            if not .006 <= upper.z_top-band.z_top <= .030:
                continue
            center, fit = fit_rim_circle(band.candidates, base)
            if (fit['circle_coverage_deg'] < 180 or fit['circle_sector_count'] < 6
                    or fit['circle_inlier_count'] < 100):
                continue
            sections.append((center, fit, band.z_top))
        except ValueError:
            continue
    if len(sections) < 2 or max(s[2] for s in sections)-min(s[2] for s in sections) < .003:
        raise ValueError('visual_rim_no_supported_circle')
    center = np.mean([s[0] for s in sections], axis=0)
    if any(np.linalg.norm(s[0]-center) > .004 for s in sections):
        raise ValueError('visual_body_inconsistent_centers')
    radial = np.linalg.norm(upper.candidates[:, :2]-center, axis=1)
    rim_radius = float(np.median(radial))
    rim_support = np.abs(radial-rim_radius) <= base.circle_inlier_distance
    if int(rim_support.sum()) < 30 or float(rim_support.mean()) < .55:
        raise ValueError('visual_body_unsupported_upper_radius')
    outer = float(np.percentile(radial, 95))
    body_radius = max(s[1]['circle_radius'] for s in sections)
    if not body_radius <= outer <= body_radius+.025:
        raise ValueError('visual_body_inconsistent_upper_extent')
    physical = outer + config['rim_outer_margin']
    uncertainty = max(.006, max(float(np.linalg.norm(s[0]-center)) for s in sections)
                      + 2*max(s[1]['circle_residual'] for s in sections))
    if physical > .17 or uncertainty > .008:
        raise ValueError('visual_body_uncertain_size')
    return dict(center_xy=center.tolist(), center_z=float(upper.z_top),
                estimated_radius=physical, estimated_diameter=2*physical,
                observed_rim_radius=rim_radius,
                size_uncertainty=uncertainty, radius=physical+uncertainty,
                footprint_method='concentric_body_sections_and_observed_upper_extent',
                body_section_count=len(sections), body_center_spread=max(
                    float(np.linalg.norm(s[0]-center)) for s in sections),
                body_sections=[dict(z=z, **fit) for _, fit, z in sections])


def estimate_visual_rim(world, config):
    # Reuse the supported circle fit. Search another overlapping height band
    # when reflection leaves only a short arc in the upper bands. Every band
    # must pass the SAME support/error gates; no known-size fallback is used.
    base = replace(RimConfig(), circle_min_radius=config.get('visual_rim_min_radius', .04),
                   circle_max_radius=config.get('visual_rim_max_radius', .15),
                   circle_min_inlier_ratio=.40)
    fits = []
    upper_band_z = None
    for percentile in (98., 95., 92.):
        if percentile == 92. and fits:
            break  # Preserve successful upper-band estimates.
        try:
            rim = locate_rim(world, replace(base, top_percentile=percentile))
            if percentile == 95.:
                upper_band_z = rim.z_top
            if percentile == 92. and (upper_band_z is None or
                    upper_band_z - rim.z_top > base.max_height_band):
                continue  # Do not substitute a lower bowl/body surface.
            center, fit = fit_rim_circle(rim.candidates, base)
            if (fit['circle_inlier_ratio'] < .55 and not
                    (fit['circle_inlier_count'] >= 100 and fit['circle_coverage_deg'] >= 180
                     and fit['circle_sector_count'] >= 5)):
                continue
            fits.append((center, fit, rim.z_top, rim.candidates))
        except ValueError:
            continue
    if not fits:
        return _body_supported_footprint(world, base, config)
    center, fit, z_top, rim_points = max(fits, key=lambda item: item[1]['circle_coverage_deg'])
    if any(np.linalg.norm(other - center) > .008 or
           abs(meta['circle_radius'] - fit['circle_radius']) > .008
           for other, meta, _, _ in fits):
        raise ValueError("visual_rim_inconsistent_height_bands")
    # The circle can follow the inner lip. Include the observed outer body and
    # a configurable lip allowance, never replace it with a known bowl size.
    # Only the supported rim-height band contributes outer extent. Table
    # pixels leaked into a mask lie lower and must not inflate the bowl.
    radial = np.linalg.norm(rim_points[:, :2] - center, axis=1)
    outer = float(np.percentile(radial, 90))
    if outer > fit['circle_radius'] + .025:
        raise ValueError("visual_rim_inconsistent_footprint")
    physical = max(outer, fit['circle_radius']) + config['rim_outer_margin']
    uncertainty = max(.003, 2 * fit['circle_residual'])
    if physical > .17 or uncertainty > .006:
        raise ValueError("visual_rim_uncertain_size")
    # Current occupancy needs measurement allowance. Future placement error
    # is added by the grid search, not to bowls already observed in the tray.
    return dict(center_xy=center.tolist(), center_z=float(z_top),
                estimated_radius=physical, estimated_diameter=2 * physical,
                observed_rim_radius=fit['circle_radius'], size_uncertainty=uncertainty,
                radius=physical + uncertainty, rim_fit_residual=fit['circle_residual'],
                rim_fit_coverage_deg=fit['circle_coverage_deg'],
                rim_fit_inlier_ratio=fit['circle_inlier_ratio'])
