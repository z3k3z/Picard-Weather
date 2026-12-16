/**
 * Picard Weather - Analytical Presentation Lookup
 *
 * Role
 * ----
 * Provide presentation-oriented access to backend
 * analytical results.
 *
 * Responsibilities
 * ----------------
 * - Define analytical presentation applicability.
 * - Identify requested analytical reporting windows.
 * - Locate trend results for environmental measurements.
 * - Locate rolling minimum and maximum results.
 * - Locate sensor reception statistics.
 * - Preserve backend analytical values and statuses.
 *
 * Scope Boundaries
 * ----------------
 * This module does not perform analytical calculations,
 * classify trends, retrieve snapshots, maintain state,
 * assess freshness, format values or construct DOM
 * elements.
 *
 * Requirements
 * ------------
 * - Distinguish non-applicable measurements from
 *   applicable measurements with unavailable results.
 * - Support multiple analytical reporting windows.
 * - Preserve analytical result identity and metadata.
 * - Support presentation before analytical retrieval
 *   has completed.
 * - Avoid modifying accepted analytical information.
 *
 * Semantics
 * ---------
 * Presentation applicability describes which analytical
 * results the current frontend expects to display.
 *
 * It does not establish that the backend has calculated
 * or successfully published those results.
 *
 * Undefined lookup results represent absent analytical
 * information.
 *
 * A returned analytical result retains its backend
 * status, including insufficient or invalid data.
 *
 * Reporting windows identify requested published
 * results rather than configure analytical algorithms.
 *
 * Design Decisions
 * ----------------
 * Presentation applicability is explicitly configured
 * for the current POC sensor and measurement inventory.
 *
 * Analytical lookups use the existing AnalysisIndex.
 *
 * A null index represents the absence of an accepted
 * analytical snapshot.
 *
 * Reporting window constants are centralized to avoid
 * duplicating lookup parameters throughout the UI.
 *
 * POC Limitations
 * ---------------
 * Presentation configuration is statically defined.
 *
 * New sensors or backend reporting windows may require
 * corresponding presentation configuration changes.
 *
 * Configuration mismatches appear as missing results.
 *
 * No automatic capability discovery is implemented.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering should consider backend-published
 * analytical capability metadata and configurable
 * presentation profiles.
 *
 * Presentation configuration may eventually be shared
 * across multiple Picard platform display clients.
 */

import type {
    AnalyticalResult
} from "./analysis-models";

import type {
    AnalysisIndex
} from "./analysis-index";


export const EXTREMA_WINDOW_SECONDS = 86400;

export const RECEPTION_WINDOWS_SECONDS =
    [600, 86400] as const;


export type ReceptionWindow =
    typeof RECEPTION_WINDOWS_SECONDS[number];


export type ReceptionAnalysisId =
    | "expected_transmission_count"
    | "received_transmission_count"
    | "reception_reliability"
    | "mean_reception_interval"
    | "maximum_reception_gap"
    | "expected_transmission_interval";


export const RECEPTION_ANALYSIS_IDS:
    ReadonlyArray<ReceptionAnalysisId> = [

    "expected_transmission_count",
    "received_transmission_count",
    "reception_reliability",
    "mean_reception_interval",
    "maximum_reception_gap",
    "expected_transmission_interval"
];


interface MeasurementPresentation {

    readonly trendWindowSeconds: number;
    readonly extremaWindowSeconds: number;
}


/**
 * Presentation applicability for the current sensor
 * inventory.
 *
 * These values select backend-published results.
 * They do not configure backend analytical execution.
 */

const MEASUREMENT_PRESENTATION:
    ReadonlyMap<
        string,
        ReadonlyMap<string, MeasurementPresentation>
    > = new Map([

    [
        "WS02",

        new Map([
            [
                "temperature",
                {
                    trendWindowSeconds: 600,
                    extremaWindowSeconds:
                        EXTREMA_WINDOW_SECONDS
                }
            ],
            [
                "humidity",
                {
                    trendWindowSeconds: 600,
                    extremaWindowSeconds:
                        EXTREMA_WINDOW_SECONDS
                }
            ],
            [
                "wind_speed",
                {
                    trendWindowSeconds: 300,
                    extremaWindowSeconds:
                        EXTREMA_WINDOW_SECONDS
                }
            ]
        ])
    ],

    [
        "WS04",

        new Map([
            [
                "temperature",
                {
                    trendWindowSeconds: 600,
                    extremaWindowSeconds:
                        EXTREMA_WINDOW_SECONDS
                }
            ],
            [
                "humidity",
                {
                    trendWindowSeconds: 600,
                    extremaWindowSeconds:
                        EXTREMA_WINDOW_SECONDS
                }
            ]
        ])
    ]
]);


const RECEPTION_SENSORS: ReadonlySet<string> =
    new Set(["WS02", "WS04"]);


export interface ExtremaResults {

    readonly minimum:
        Readonly<AnalyticalResult> | undefined;

    readonly maximum:
        Readonly<AnalyticalResult> | undefined;
}


/**
 * Retrieve presentation configuration for a measurement.
 *
 * Undefined indicates that the current frontend does
 * not expect analytical presentation for the measurement.
 */

function getMeasurementPresentation(
    sensorId: string,
    measurementId: string
): MeasurementPresentation | undefined {

    return MEASUREMENT_PRESENTATION
        .get(sensorId)
        ?.get(measurementId);
}


/**
 * Determine whether trend presentation is applicable.
 *
 * Applicability is independent of snapshot availability
 * and individual analytical result status.
 */

export function supportsTrend(
    sensorId: string,
    measurementId: string
): boolean {

    return getMeasurementPresentation(
        sensorId,
        measurementId
    ) !== undefined;
}


/**
 * Locate the configured trend result.
 */

export function getTrendResult(
    index: AnalysisIndex | null,
    sensorId: string,
    measurementId: string
): Readonly<AnalyticalResult> | undefined {

    const configuration = getMeasurementPresentation(
        sensorId,
        measurementId
    );

    if (configuration === undefined) {

        return undefined;
    }

    return index?.get(
        sensorId,
        measurementId,
        "trend",
        configuration.trendWindowSeconds
    );
}


/**
 * Determine whether rolling extrema presentation
 * is applicable.
 */

export function supportsExtrema(
    sensorId: string,
    measurementId: string
): boolean {

    return getMeasurementPresentation(
        sensorId,
        measurementId
    ) !== undefined;
}


/**
 * Locate the configured rolling minimum and maximum.
 *
 * Each result is independently available or unavailable.
 */

export function getExtremaResults(
    index: AnalysisIndex | null,
    sensorId: string,
    measurementId: string
): ExtremaResults {

    const configuration = getMeasurementPresentation(
        sensorId,
        measurementId
    );

    if (configuration === undefined) {

        return {
            minimum: undefined,
            maximum: undefined
        };
    }

    const windowSeconds =
        configuration.extremaWindowSeconds;

    return {
        minimum: index?.get(
            sensorId,
            measurementId,
            "minimum",
            windowSeconds
        ),

        maximum: index?.get(
            sensorId,
            measurementId,
            "maximum",
            windowSeconds
        )
    };
}


/**
 * Determine whether reception statistics presentation
 * is applicable to the sensor.
 */

export function supportsReception(
    sensorId: string
): boolean {

    return RECEPTION_SENSORS.has(sensorId);
}


/**
 * Locate an individual reception analytical result
 * for the requested reporting window.
 */

export function getReceptionResult(
    index: AnalysisIndex | null,
    sensorId: string,
    analysisId: ReceptionAnalysisId,
    windowSeconds: ReceptionWindow
): Readonly<AnalyticalResult> | undefined {

    if (!supportsReception(sensorId)) {

        return undefined;
    }

    return index?.get(
        sensorId,
        "reception",
        analysisId,
        windowSeconds
    );
}
