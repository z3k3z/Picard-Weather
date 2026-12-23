/**
 * Picard Weather - Historical Plot Geometry
 *
 * Role
 * ----
 * Define the common plotting coordinate system and
 * bidirectional temporal coordinate transformations.
 *
 * Requirements
 * ------------
 * - Maintain consistent geometry across historical plots.
 * - Map interval indices to graphical coordinates.
 * - Map graphical coordinates to interval indices.
 * - Preserve temporal positioning of empty intervals.
 *
 * Semantics
 * ---------
 * Intervals are represented by zero-based indices.
 *
 * Graphical points are positioned at interval midpoints.
 *
 * Horizontal selection uses half-open intervals,
 * except that the rightmost graphical boundary selects
 * the final interval.
 *
 * Constraints
 * -----------
 * This module is independent of the DOM, browser
 * environment, API transport and measurement values.
 */

export const PLOT_GEOMETRY = {

    width: 640,
    height: 260,

    left: 54,
    right: 20,
    top: 16,
    bottom: 36

} as const;


/**
 * Map an interval index to its graphical midpoint.
 *
 * The caller must supply a valid interval index
 * and positive interval count.
 */

export function intervalToX(
    index: number,
    intervalCount: number
): number {

    const { width, left, right } = PLOT_GEOMETRY;

    const plotWidth = width - left - right;

    return left
        + ((index + 0.5) / intervalCount) * plotWidth;
}


/**
 * Map a graphical coordinate to a temporal interval.
 *
 * Return null when the coordinate is outside the
 * plotting domain or the interval count is invalid.
 */

export function xToInterval(
    x: number,
    intervalCount: number
): number | null {

    const { width, left, right } = PLOT_GEOMETRY;

    const maximumX = width - right;

    if (
        !Number.isFinite(x)
        || !Number.isSafeInteger(intervalCount)
        || intervalCount <= 0
        || x < left
        || x > maximumX
    ) {

        return null;
    }

    const fraction =
        (x - left) / (maximumX - left);

    return Math.min(
        intervalCount - 1,
        Math.floor(fraction * intervalCount)
    );
}