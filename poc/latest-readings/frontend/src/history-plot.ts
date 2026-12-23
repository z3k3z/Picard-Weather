/**
 * Picard Weather - Historical Scatter Plot
 *
 * Role
 * ----
 * Render historical measurement series as SVG
 * scatter plots within a common temporal domain.
 *
 * Responsibilities
 * ----------------
 * - Establish horizontal and vertical coordinate systems.
 * - Render axes, grid lines and axis labels.
 * - Map populated intervals to graphical points.
 * - Maintain consistent sensor identification.
 *
 * Semantics
 * ---------
 * Each graphical point represents an aggregated interval,
 * not an individual raw observation.
 *
 * Points are positioned at the temporal midpoint of
 * their associated intervals.
 *
 * Empty intervals retain their temporal position but
 * do not produce graphical points.
 *
 * Requirements
 * ------------
 * - Preserve chronological spacing.
 * - Support multiple sensors per measurement type.
 * - Use identical horizontal geometry across plots.
 * - Exclude missing values without interpolation.
 *
 * Scope Boundaries
 * ----------------
 * This module does not retrieve historical information,
 * aggregate observations or manage cursor interaction.
 *
 * POC Limitations
 * ---------------
 * The plotting geometry uses a fixed SVG coordinate
 * system that scales with the available display area.
 *
 * Temperature scaling is calculated from observed values.
 * Relative humidity uses its complete physical range.
 */

import type {
    HistoricalReadings,
    HistoricalSeries
} from "./history-models";


const SVG_NS = "http://www.w3.org/2000/svg";


export const PLOT_GEOMETRY = {

    width: 640,
    height: 260,

    left: 54,
    right: 20,
    top: 16,
    bottom: 36

} as const;


const SENSOR_PALETTE = [
    "#2563b8",
    "#16835d",
    "#b26916",
    "#8b5bb5",
    "#bf4545"
];


type PlotMeasurement =
    "temperature"
    | "humidity"
    | "rainfall_today";


interface VerticalDomain {
    minimum: number;
    maximum: number;
    step: number;
}


interface PlotDefinition {
    title: string;
    unit: string;
}


const DEFINITIONS: Record<
    PlotMeasurement,
    PlotDefinition
> = {

    temperature: {
        title: "Temperature (°F)",
        unit: "F"
    },

    humidity: {
        title: "Relative Humidity (%)",
        unit: "%"
    },

    rainfall_today: {
        title: "Rainfall Accumulation (in)",
        unit: "in"
    }
};


/**
 * Construct a consistent sensor color registry for
 * all plots belonging to the same snapshot.
 */

export function createSensorColors(
    snapshot: HistoricalReadings
): ReadonlyMap<string, string> {

    const identities = [
        ...new Set(
            snapshot.series.map(
                series => series.sensor_id
            )
        )
    ].sort();

    return new Map(
        identities.map((identity, index) => [

            identity,

            SENSOR_PALETTE[
                index % SENSOR_PALETTE.length
            ] ?? "#555"
        ])
    );
}


function svgElement<K extends keyof SVGElementTagNameMap>(
    name: K,
    attributes: Record<string, string | number> = {}
): SVGElementTagNameMap[K] {

    const element = document.createElementNS(
        SVG_NS,
        name
    );

    for (const [key, value] of Object.entries(attributes)) {

        element.setAttribute(key, String(value));
    }

    return element;
}


function appendLine(
    svg: SVGSVGElement,
    x1: number,
    y1: number,
    x2: number,
    y2: number,
    className: string
): void {

    svg.appendChild(
        svgElement("line", {
            x1,
            y1,
            x2,
            y2,
            class: className
        })
    );
}


function appendText(
    svg: SVGSVGElement,
    x: number,
    y: number,
    value: string,
    anchor: "start" | "middle" | "end"
): void {

    const text = svgElement("text", {
        x,
        y,
        "text-anchor": anchor,
        class: "history-axis-label"
    });

    text.textContent = value;

    svg.appendChild(text);
}


/**
 * Select an appropriate vertical measurement domain.
 */

function determineVerticalDomain(
    measurement: PlotMeasurement,
    series: readonly HistoricalSeries[]
): VerticalDomain {

    if (measurement === "humidity") {

        return {
            minimum: 0,
            maximum: 100,
            step: 25
        };
    }

    const values: number[] = [];

    for (const item of series) {

        for (const interval of item.intervals) {

            if (interval.value !== null) {

                values.push(interval.value);
            }
        }
    }

    if (measurement === "rainfall_today") {

        const observedMaximum = Math.max(
            0,
            ...values
        );

        const desiredStep = Math.max(
            observedMaximum / 5,
            0.01
        );

        const magnitude = 10 ** Math.floor(
            Math.log10(desiredStep)
        );

        const normalized = desiredStep / magnitude;

        const multiplier =
            normalized <= 1 ? 1 :
            normalized <= 2 ? 2 :
            normalized <= 5 ? 5 : 10;

        const step = multiplier * magnitude;

        return {
            minimum: 0,

            maximum: Math.max(
                step * 5,
                Math.ceil(observedMaximum / step) * step
            ),

            step
        };
    }

    if (values.length === 0) {

        return {
            minimum: 0,
            maximum: 100,
            step: 25
        };
    }

    const observedMinimum = Math.min(...values);
    const observedMaximum = Math.max(...values);

    const desiredStep = Math.max(
        (observedMaximum - observedMinimum) / 5,
        1
    );

    const magnitude = 10 ** Math.floor(
        Math.log10(desiredStep)
    );

    const normalized = desiredStep / magnitude;

    const multiplier =
        normalized <= 1 ? 1 :
        normalized <= 2 ? 2 :
        normalized <= 5 ? 5 : 10;

    const step = multiplier * magnitude;

    return {

        minimum:
            Math.floor(observedMinimum / step)
            * step - step,

        maximum:
            Math.ceil(observedMaximum / step)
            * step + step,

        step
    };
}


/**
 * Map an interval index to its temporal midpoint.
 *
 * Shared with future cursor implementation.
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


function valueToY(
    value: number,
    domain: VerticalDomain
): number {

    const { height, top, bottom } = PLOT_GEOMETRY;

    const plotHeight = height - top - bottom;

    return top + plotHeight * (
        1 - (
            (value - domain.minimum)
            / (domain.maximum - domain.minimum)
        )
    );
}


/**
 * Identify temporal reference points and construct
 * the horizontal axis in local display time.
 */

function renderTimeAxis(
    svg: SVGSVGElement,
    snapshot: HistoricalReadings
): void {

    const {
        width,
        height,
        left,
        right,
        top,
        bottom
    } = PLOT_GEOMETRY;

    const start = Date.parse(snapshot.window_start);

    const duration =
        Date.parse(snapshot.window_end) - start;

    const plotWidth = width - left - right;

    const baseline = height - bottom;

    const formatter = new Intl.DateTimeFormat(
        undefined,
        {
            hour: "numeric",
            minute: "2-digit"
        }
    );

    const divisions = 4;

    for (let i = 0; i <= divisions; i++) {

        const fraction = i / divisions;

        const x = left + fraction * plotWidth;

        const timestamp = new Date(
            start + fraction * duration
        );

        appendLine(
            svg,
            x,
            top,
            x,
            baseline,
            "history-grid"
        );

        appendText(
            svg,
            x,
            baseline + 22,
            formatter.format(timestamp),
            i === 0 ? "start"
                : i === divisions ? "end"
                : "middle"
        );
    }
}


function renderValueAxis(
    svg: SVGSVGElement,
    domain: VerticalDomain
): void {

    const {
        width,
        height,
        left,
        right,
        top,
        bottom
    } = PLOT_GEOMETRY;

    for (
        let value = domain.minimum;
        value <= domain.maximum + domain.step * 0.001;
        value += domain.step
    ) {

        const y = valueToY(value, domain);

        appendLine(
            svg,
            left,
            y,
            width - right,
            y,
            "history-grid"
        );

        appendText(
            svg,
            left - 9,
            y + 4,
            String(Number(value.toFixed(2))),
            "end"
        );
    }

    appendLine(
        svg,
        left,
        top,
        left,
        height - bottom,
        "history-axis"
    );

    appendLine(
        svg,
        left,
        height - bottom,
        width - right,
        height - bottom,
        "history-axis"
    );
}


/**
 * Construct a complete scatter plot for one
 * measurement type.
 */

export function createHistoryPlot(
    snapshot: HistoricalReadings,
    measurement: PlotMeasurement,
    colors: ReadonlyMap<string, string>
): HTMLElement {

    const definition = DEFINITIONS[measurement];

    const series = snapshot.series.filter(
        item => item.measurement_id === measurement
    );

    if (series.some(item => item.unit !== definition.unit)) {

        throw new Error(
            `Unsupported plotting unit for ${measurement}`
        );
    }

    const domain = determineVerticalDomain(
        measurement,
        series
    );

    const section = document.createElement("section");

    section.className = "history-plot";

    const heading = document.createElement("h3");

    heading.textContent = definition.title;

    const svg = svgElement("svg", {

        viewBox:
            `0 0 ${PLOT_GEOMETRY.width}`
            + ` ${PLOT_GEOMETRY.height}`,

        class: "history-plot-svg",

        role: "img",

        "aria-label": definition.title,

        "data-measurement-id": measurement
    });


    renderTimeAxis(svg, snapshot);

    renderValueAxis(svg, domain);


    let pointCount = 0;

    for (const item of series) {

        const group = svgElement("g", {

            fill: colors.get(item.sensor_id) ?? "#555",

            "data-sensor-id": item.sensor_id
        });

        item.intervals.forEach((interval, index) => {

            if (interval.value === null) {

                return;
            }

            const point = svgElement("circle", {

                cx: intervalToX(
                    index,
                    snapshot.interval_count
                ),

                cy: valueToY(interval.value, domain),

                r: 1.8,

                class: "history-plot-point",

                "data-interval-index": index
            });

            group.appendChild(point);

            pointCount++;
        });

        svg.appendChild(group);
    }


    if (pointCount === 0) {

        appendText(
            svg,
            PLOT_GEOMETRY.width / 2,
            PLOT_GEOMETRY.height / 2,
            "No observations in this window",
            "middle"
        );
    }

    section.append(heading, svg);

    return section;
}