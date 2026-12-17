/**
 * Smooth geographic curve interpolation for Migration corridors and Language arcs.
 */

export type LngLat = [number, number];

/**
 * Catmull-Rom spline interpolation through an ordered list of [lng, lat] waypoints.
 */
export function interpolateSpline(
  waypoints: LngLat[],
  segmentsPerSpan = 16
): LngLat[] {
  if (waypoints.length < 2) return waypoints;
  if (waypoints.length === 2) {
    return interpolateArc(waypoints[0], waypoints[1], segmentsPerSpan);
  }

  const result: LngLat[] = [];
  const n = waypoints.length;

  for (let i = 0; i < n - 1; i++) {
    const p0 = waypoints[Math.max(0, i - 1)];
    const p1 = waypoints[i];
    const p2 = waypoints[i + 1];
    const p3 = waypoints[Math.min(n - 1, i + 2)];

    for (let s = 0; s < segmentsPerSpan; s++) {
      const t = s / segmentsPerSpan;
      const t2 = t * t;
      const t3 = t2 * t;

      const lng =
        0.5 *
        (2 * p1[0] +
          (-p0[0] + p2[0]) * t +
          (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
          (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3);

      const lat =
        0.5 *
        (2 * p1[1] +
          (-p0[1] + p2[1]) * t +
          (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
          (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3);

      result.push([lng, Math.max(-85, Math.min(85, lat))]);
    }
  }

  result.push(waypoints[n - 1]);
  return result;
}

/**
 * Smooth quadratic Bezier arc between two [lng, lat] points (ideal for language lineage edges).
 */
export function interpolateArc(
  from: LngLat,
  to: LngLat,
  steps = 24,
  curvature = 0.22
): LngLat[] {
  const dx = to[0] - from[0];
  const dy = to[1] - from[1];
  const dist = Math.hypot(dx, dy);
  if (dist < 0.01) return [from, to];

  const midX = (from[0] + to[0]) / 2;
  const midY = (from[1] + to[1]) / 2;
  // Perpendicular offset biased slightly northward for cartographic legibility
  const nx = -dy / dist;
  const ny = dx / dist;
  const offset = Math.min(18, dist * curvature);
  const ctrl: LngLat = [
    midX + nx * offset * 0.6,
    Math.max(-82, Math.min(82, midY + Math.abs(ny) * offset * 0.7 + offset * 0.25)),
  ];

  const points: LngLat[] = [];
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    const inv = 1 - t;
    const lng = inv * inv * from[0] + 2 * inv * t * ctrl[0] + t * t * to[0];
    const lat = inv * inv * from[1] + 2 * inv * t * ctrl[1] + t * t * to[1];
    points.push([lng, lat]);
  }
  return points;
}

/**
 * Compute compass bearing in degrees [0..360) from point a to point b (clockwise from north).
 */
export function computeBearing(a: LngLat, b: LngLat): number {
  const rad = Math.PI / 180;
  const lat1 = a[1] * rad;
  const lat2 = b[1] * rad;
  const dLng = (b[0] - a[0]) * rad;

  const y = Math.sin(dLng) * Math.cos(lat2);
  const x =
    Math.cos(lat1) * Math.sin(lat2) -
    Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLng);
  const brng = (Math.atan2(y, x) * 180) / Math.PI;
  return (brng + 360) % 360;
}

/**
 * Sample directional arrow points along an interpolated polyline.
 */
export function sampleDirectionArrows(
  coords: LngLat[],
  arrowCount = 3
): { coord: LngLat; bearing: number }[] {
  if (coords.length < 4) return [];
  const arrows: { coord: LngLat; bearing: number }[] = [];
  for (let i = 1; i <= arrowCount; i++) {
    const frac = i / (arrowCount + 1);
    const idx = Math.min(
      coords.length - 2,
      Math.max(1, Math.floor(frac * (coords.length - 1)))
    );
    const prev = coords[idx - 1];
    const curr = coords[idx];
    const next = coords[idx + 1];
    arrows.push({
      coord: curr,
      bearing: computeBearing(prev, next),
    });
  }
  return arrows;
}
