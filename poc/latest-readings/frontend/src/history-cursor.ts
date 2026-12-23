/**
 * Picard Weather - Historical Plot Cursor
 *
 * Role
 * ----
 * Coordinate interactive temporal selection across
 * historical scatter plots.
 *
 * Responsibilities
 * ----------------
 * - Translate pointer coordinates into interval indices.
 * - Maintain a common selected interval.
 * - Synchronize graphical cursors across plots.
 * - Present measurements associated with that interval.
 * - Support mouse, touch and keyboard interaction.
 *
 * Semantics
 * ---------
 * Selection is based upon the horizontal temporal
 * domain, not proximity to a graphical data point.
 *
 * A selected interval represents the half-open range
 * [interval start, interval end).
 *
 * Missing measurements are explicitly reported.
 *
 * The cursor is positioned at the temporal midpoint
 * of the selected interval.
 *
 * Scope Boundaries
 * ----------------
 * This module does not retrieve historical information,
 * interpolate values or perform analytical calculations.
 *
 * Constraints
 * -----------
 * All associated plots must share the same temporal
 * domain and horizontal plotting geometry.
 *
 * Selection is transient presentation state and does
 * not modify the historical snapshot.
 *
 * Cursor interaction must not initiate HTTP requests.
 */

import type {
    HistoricalReadings,
    HistoricalSeries
} from "./history-models";

import {
    PLOT_GEOMETRY,
    intervalToX,
    xToInterval
} from "./history-geometry";


const SVG_NS = "http://www.w3.org/2000/svg";


interface SeriesReadout {

    readonly series: HistoricalSeries;

    readonly valueElement: HTMLElement;
}


interface CursorTarget {

    readonly svg: SVGSVGElement;

    readonly line: SVGLineElement;

    readonly timeElement: HTMLElement;

    readonly readouts: readonly SeriesReadout[];
}


/**
 * Convert browser viewport coordinates into the
 * SVG plotting coordinate system.
 *
 * This accounts for responsive scaling and SVG
 * coordinate transformations.
 */

function pointerToInterval(
    svg: SVGSVGElement,
    event: PointerEvent,
    intervalCount: number
): number | null {

    const matrix = svg.getScreenCTM();

    if (matrix === null) {

        return null;
    }

    const point = new DOMPoint(
        event.clientX,
        event.clientY
    ).matrixTransform(matrix.inverse());

    const { height, top, bottom } = PLOT_GEOMETRY;

    if (
        !Number.isFinite(point.y)
        || point.y < top
        || point.y > height - bottom
    ) {

        return null;
    }

    return xToInterval(
        point.x,
        intervalCount
    );
}


/**
 * Format the selected interval's temporal boundaries.
 */

function formatIntervalTime(
    snapshot: HistoricalReadings,
    index: number
): string {

    const start =
        Date.parse(snapshot.window_start)
        + index * snapshot.interval_seconds * 1000;

    const end =
        start + snapshot.interval_seconds * 1000;

    const formatter = new Intl.DateTimeFormat(
        undefined,
        {
            month: "short",
            day: "numeric",
            hour: "numeric",
            minute: "2-digit",
            timeZoneName: "short"
        }
    );

    return formatter.format(new Date(start))
        + " — "
        + formatter.format(new Date(end));
}


/**
 * Format a measurement without modifying the
 * underlying historical value.
 */

function formatIntervalValue(
    series: HistoricalSeries,
    index: number
): string {

    const interval = series.intervals[index];

    if (
        interval === undefined
        || interval.value === null
    ) {

        return "Unavailable";
    }

    let value: string;

    switch (series.measurement_id) {

        case "temperature":

            value =
                `${interval.value.toFixed(1)} °${series.unit}`;

            break;

        case "humidity":

            value =
                `${interval.value.toFixed(1)}%`;

            break;

        case "rainfall_today":

            value =
                `${interval.value.toFixed(2)} ${series.unit}`;

            break;

        default:

            value =
                `${interval.value} ${series.unit}`;
    }

    const sampleLabel =
        interval.count === 1 ? "sample" : "samples";

    return `${value} (${interval.count} ${sampleLabel})`;
}


/**
 * Establish cursor geometry and readout elements
 * for a single plot.
 */

function createCursorTarget(
    plot: HTMLElement,
    snapshot: HistoricalReadings,
    colors: ReadonlyMap<string, string>
): CursorTarget {

    const svg = plot.querySelector<SVGSVGElement>(
        ".history-plot-svg"
    );

    if (svg === null) {

        throw new Error("Missing historical plot SVG");
    }

    const measurementId = svg.dataset.measurementId;

    const series = snapshot.series.filter(
        item => item.measurement_id === measurementId
    );

    const { height, top, bottom } = PLOT_GEOMETRY;


    const line = document.createElementNS(
        SVG_NS,
        "line"
    );

    line.setAttribute("class", "history-cursor");

    line.setAttribute("y1", String(top));

    line.setAttribute(
        "y2",
        String(height - bottom)
    );

    line.setAttribute("visibility", "hidden");

    line.setAttribute("aria-hidden", "true");

    svg.appendChild(line);


    svg.setAttribute("tabindex", "0");

    svg.setAttribute(
        "aria-label",
        `${svg.getAttribute("aria-label") ?? "History plot"}`
        + ". Use arrow keys to select a time interval."
    );


    const readout = document.createElement("div");

    readout.className = "history-cursor-readout";

    const timeElement = document.createElement("div");

    timeElement.className = "history-cursor-time";

    timeElement.textContent =
        "Move across the plot to inspect readings";

    readout.appendChild(timeElement);


    const readouts: SeriesReadout[] = [];

    for (const item of series) {

        const row = document.createElement("div");

        row.className = "history-cursor-reading";

        const label = document.createElement("span");

        label.textContent = item.sensor_name;

        label.style.color =
            colors.get(item.sensor_id) ?? "#555";

        const valueElement = document.createElement("span");

        valueElement.className =
            "history-cursor-value";

        valueElement.textContent = "—";

        row.append(label, valueElement);

        readout.appendChild(row);

        readouts.push({
            series: item,
            valueElement
        });
    }

    plot.appendChild(readout);

    return {
        svg,
        line,
        timeElement,
        readouts
    };
}


/**
 * Attach one synchronized temporal cursor to a
 * collection of historical plots.
 */

export function attachHistoryCursor(
    snapshot: HistoricalReadings,
    plots: readonly HTMLElement[],
    colors: ReadonlyMap<string, string>
): void {

    const targets = plots.map(
        plot => createCursorTarget(
            plot,
            snapshot,
            colors
        )
    );

    let selectedIndex: number | null = null;


    function selectInterval(
        index: number | null
    ): void {

        if (index === selectedIndex) {

            return;
        }

        selectedIndex = index;

        for (const target of targets) {

            if (index === null) {

                target.line.setAttribute(
                    "visibility",
                    "hidden"
                );

                target.timeElement.textContent =
                    "Move across the plot to inspect readings";

                for (const readout of target.readouts) {

                    readout.valueElement.textContent = "—";
                }

                continue;
            }

            const x = intervalToX(
                index,
                snapshot.interval_count
            );

            target.line.setAttribute("x1", String(x));

            target.line.setAttribute("x2", String(x));

            target.line.setAttribute(
                "visibility",
                "visible"
            );

            target.timeElement.textContent =
                formatIntervalTime(snapshot, index);

            for (const readout of target.readouts) {

                readout.valueElement.textContent =
                    formatIntervalValue(
                        readout.series,
                        index
                    );
            }
        }
    }


    for (const target of targets) {

        const svg = target.svg;

        const handlePointer = (
            event: PointerEvent
        ): void => {

            selectInterval(
                pointerToInterval(
                    svg,
                    event,
                    snapshot.interval_count
                )
            );
        };


        svg.addEventListener(
            "pointermove",
            handlePointer
        );

        svg.addEventListener(
            "pointerdown",
            handlePointer
        );

        svg.addEventListener(
            "pointerleave",
            event => {

                if (event.pointerType !== "touch") {

                    selectInterval(null);
                }
            }
        );

        svg.addEventListener(
            "pointercancel",
            () => selectInterval(null)
        );


        svg.addEventListener(
            "keydown",
            event => {

                const lastIndex =
                    snapshot.interval_count - 1;

                switch (event.key) {

                    case "ArrowLeft":

                        event.preventDefault();

                        selectInterval(
                            Math.max(
                                0,
                                (selectedIndex ?? 1) - 1
                            )
                        );

                        break;

                    case "ArrowRight":

                        event.preventDefault();

                        selectInterval(
                            Math.min(
                                lastIndex,
                                (selectedIndex ?? -1) + 1
                            )
                        );

                        break;

                    case "Home":

                        event.preventDefault();

                        selectInterval(0);

                        break;

                    case "End":

                        event.preventDefault();

                        selectInterval(lastIndex);

                        break;

                    case "Escape":

                        selectInterval(null);

                        break;
                }
            }
        );
    }
}