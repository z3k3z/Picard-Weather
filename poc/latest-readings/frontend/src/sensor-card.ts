/**
 * Picard Weather - Sensor Card Presentation
 *
 * Role
 * ----
 * Construct sensor-oriented environmental measurement
 * presentation using independently accepted latest
 * readings and backend analytical information.
 *
 * Responsibilities
 * ----------------
 * - Construct individual sensor cards.
 * - Present sensor identity and measurement labels.
 * - Render current measurement values and display units.
 * - Render backend-generated trend indicators.
 * - Present rolling observed extrema where applicable.
 * - Present individual measurement observation ages.
 * - Expose analytical metadata through descriptive
 *   presentation attributes.
 * - Present reported battery condition in sensor headings.
 * - Incorporate sensor reception reliability summaries.
 * - Incorporate expandable reception diagnostics.
 * - Restore caller-supplied diagnostic expansion state.
 *
 * Scope Boundaries
 * ----------------
 * This module does not retrieve information, schedule
 * polling, maintain application state, calculate trends
 * or extrema, or assess analytical snapshot freshness.
 *
 * Requirements
 * ------------
 * - Support presentation without an analytical snapshot.
 * - Preserve backend analytical result statuses.
 * - Distinguish unavailable and non-applicable analytics.
 * - Preserve measurement-specific display formatting.
 * - Preserve individual observation timestamps.
 * - Avoid modifying source measurements or analytics.
 * - Support responsive presentation without requiring
 *   a multi-column measurement table.
 *
 * Semantics
 * ---------
 * Current measurements and analytical results may
 * represent different temporal boundaries.
 *
 * Analytical applicability is determined independently
 * of analytical result availability.
 *
 * Extrema represent backend-calculated observed values
 * within the configured rolling reporting window.
 *
 * Observation ages are presentation values derived from
 * original measurement timestamps.
 *
 * Design Decisions
 * ----------------
 * The sensor card is the primary presentation unit.
 *
 * Measurement labels and observed extrema occupy the
 * left side of each measurement row.
 *
 * Current values, trend indicators and observation ages
 * occupy the right side of each measurement row.
 *
 * The analytical index is supplied explicitly rather
 * than accessed through global application state.
 *
 * Original observation timestamps are retained in DOM
 * data attributes to support independent age updates.
 *
 * POC Limitations
 * ---------------
 * Sensor cards are constructed using direct DOM APIs.
 *
 * Reception diagnostics and snapshot freshness are
 * introduced through subsequent presentation activities.
 *
 * Detailed analytical metadata uses native tooltips.
 *
 * Migration Considerations
 * ------------------------
 * Formal frontend engineering may introduce reusable
 * declarative components, incremental DOM updates,
 * configurable presentation profiles and shared
 * accessibility infrastructure.
 */

import type {
    SensorReadings,
    Measurement
} from "./models";

import type {
    AnalysisIndex
} from "./analysis-index";

import {
    formatLabel,
    formatMeasurement,
    formatObservationAge
} from "./formatters";

import {
    supportsTrend,
    getTrendResult,
    supportsExtrema,
    getExtremaResults
} from "./analysis-presentation";

import {
    createTrendIndicator
} from "./trend-indicators";

import {
    formatExtrema
} from "./extrema-formatters";

import {
    createBatteryIndicator
} from "./battery-indicator";

import {
    createReceptionSummary
} from "./reception-summary";

import {
    createReceptionDiagnostics
} from "./reception-diagnostics";

/**
 * Construct an observation age presentation element.
 *
 * The source timestamp remains available independently
 * of the initially formatted age.
 *
 * This permits future presentation updates without
 * requiring measurement retrieval or row reconstruction.
 */

function createObservationAge(
    timestamp: string | null
): HTMLElement {

    const element = document.createElement("span");

    element.className = "observation-age";

    element.textContent =
        formatObservationAge(timestamp);

    if (timestamp !== null) {

        element.dataset.observedAt = timestamp;

        const observedAt = new Date(timestamp);

        if (Number.isFinite(observedAt.getTime())) {

            element.title = observedAt.toLocaleString();
        }
    }

    return element;
}


/**
 * Construct a compact observed extrema presentation.
 *
 * Null indicates that extrema presentation is not
 * applicable to the measurement.
 *
 * Applicable but unavailable extrema remain visible
 * with their appropriate availability description.
 */

function createExtremaLine(
    sensorId: string,
    measurementId: string,
    index: AnalysisIndex | null
): HTMLElement | null {

    if (!supportsExtrema(sensorId, measurementId)) {

        return null;
    }

    const extrema = formatExtrema(
        getExtremaResults(
            index,
            sensorId,
            measurementId
        )
    );

    if (extrema === null) {

        return null;
    }

    const element = document.createElement("span");

    element.className = "measurement-extrema";

    element.textContent = extrema.text;

    element.title = extrema.description;

    element.dataset.minimumStatus =
        extrema.minimum.status;

    element.dataset.maximumStatus =
        extrema.maximum.status;

    return element;
}


/**
 * Construct an individual environmental measurement row.
 *
 * Measurement identity is retained in a DOM data
 * attribute for future targeted presentation updates
 * and automated verification.
 */

function createMeasurementRow(
    sensorId: string,
    measurement: Measurement,
    index: AnalysisIndex | null
): HTMLElement {

    const row = document.createElement("div");

    row.className = "measurement-row";

    row.dataset.measurementId =
        measurement.measurement_id;


    // Left side: measurement identity and extrema.

    const description = document.createElement("div");

    description.className = "measurement-description";

    const label = document.createElement("span");

    label.className = "measurement-label";

    label.textContent =
        formatLabel(measurement.measurement_id);

    description.appendChild(label);

    const extrema = createExtremaLine(
        sensorId,
        measurement.measurement_id,
        index
    );

    if (extrema !== null) {

        description.appendChild(extrema);
    }


    // Right side: current value, trend and observation age.

    const reading = document.createElement("div");

    reading.className = "measurement-reading";

    const valueContainer =
        document.createElement("div");

    valueContainer.className = "measurement-value";

    const formatted = formatMeasurement(measurement);

    const value = document.createElement("span");

    value.className = "measurement-number";

    value.textContent = formatted.value;

    valueContainer.appendChild(value);

    if (formatted.unit !== "") {

        const unit = document.createElement("span");

        unit.className = "measurement-unit";

        unit.textContent = formatted.unit;

        valueContainer.appendChild(unit);
    }


    // Trend information is supplied exclusively by
    // the backend analytical snapshot.

    if (
        supportsTrend(
            sensorId,
            measurement.measurement_id
        )
    ) {

        const indicator = createTrendIndicator(
            getTrendResult(
                index,
                sensorId,
                measurement.measurement_id
            )
        );

        if (indicator !== null) {

            valueContainer.appendChild(indicator);
        }
    }

    reading.append(
        valueContainer,
        createObservationAge(
            measurement.observed_at
        )
    );

    row.append(description, reading);

    return row;
}


/**
 * Construct a complete sensor presentation card.
 *
 * The card uses the latest accepted sensor readings
 * and an optional independently accepted analytical
 * index.
 *
 * The caller owns insertion into the document and
 * subsequent presentation replacement.
 *
 * The caller supplies the desired diagnostic expansion
 * state. The card renderer does not own presentation
 * preference persistence.
 */

export function createSensorCard(
    sensor: SensorReadings,
    index: AnalysisIndex | null,
    diagnosticsExpanded = false
): HTMLElement {

    const card = document.createElement("section");

    card.className = "sensor-card";

    card.dataset.sensorId = sensor.sensor_id;

    const header = document.createElement("header");

    header.className = "sensor-card-header";

    const identity = document.createElement("div");

    identity.className = "sensor-identity";

    const heading = document.createElement("h3");

    heading.className = "sensor-card-title";

    heading.textContent = sensor.sensor_name;

    const sensorId = document.createElement("span");

    sensorId.className = "sensor-id";

    sensorId.textContent = sensor.sensor_id;

    identity.append(heading, sensorId);

    // Battery condition is presented in the sensor heading
    // rather than as an environmental measurement row.

    const battery = sensor.measurements.find(
        measurement =>
            measurement.measurement_id === "battery_ok"
    );

    header.append(
        identity,
        createBatteryIndicator(battery)
    );

    card.appendChild(header);

    const measurements = document.createElement("div");

    measurements.className = "sensor-measurements";

    for (const measurement of sensor.measurements) {

        // Battery status is already represented in
        // the sensor card heading.

        if (measurement.measurement_id === "battery_ok") {

            continue;
        }

        measurements.appendChild(
            createMeasurementRow(
                sensor.sensor_id,
                measurement,
                index
            )
        );
    }

    card.appendChild(measurements);


    // Reception reliability provides the primary
    // graphical summary of backend reception analytics.

    const receptionSummary = createReceptionSummary(
        sensor.sensor_id,
        index
    );

    if (receptionSummary !== null) {

        card.appendChild(receptionSummary);
    }


    // Detailed reception statistics are independently
    // expandable. The caller supplies the previously
    // established presentation preference.

    const receptionDiagnostics =
        createReceptionDiagnostics(
            sensor.sensor_id,
            index,
            diagnosticsExpanded
        );

    if (receptionDiagnostics !== null) {

        card.appendChild(receptionDiagnostics);
    }

    return card;
}
