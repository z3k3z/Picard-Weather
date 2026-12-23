import test from "node:test";

import assert from "node:assert/strict";

import {
    validateHistoricalReadings
} from "../src/history-api.ts";


function createResponse() {

    return {

        schema_version: "1.0",

        window_start: "2026-12-23T04:00:00Z",

        window_end: "2026-12-23T04:03:00Z",

        interval_seconds: 60,

        interval_count: 3,

        series: [
            {
                sensor_id: "WS02",
                sensor_name: "Outdoor Weather Station",
                measurement_id: "temperature",
                unit: "F",

                intervals: [
                    { value: 48.2, count: 2 },
                    { value: null, count: 0 },
                    { value: 48.5, count: 1 }
                ]
            }
        ]
    };
}


test("Accept valid historical response", () => {

    const response = createResponse();

    assert.deepEqual(
        validateHistoricalReadings(response),
        response
    );
});


test("Accept zero as a valid observation", () => {

    const response = createResponse();

    response.series[0].intervals[0].value = 0;

    assert.doesNotThrow(
        () => validateHistoricalReadings(response)
    );
});


test("Accept entirely empty series", () => {

    const response = createResponse();

    response.series[0].intervals = [
        { value: null, count: 0 },
        { value: null, count: 0 },
        { value: null, count: 0 }
    ];

    assert.doesNotThrow(
        () => validateHistoricalReadings(response)
    );
});


test("Reject unsupported schema", () => {

    const response = createResponse();

    response.schema_version = "2.0";

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject invalid temporal boundary", () => {

    const response = createResponse();

    response.window_start = "invalid";

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject inconsistent window duration", () => {

    const response = createResponse();

    response.window_end = "2026-12-23T04:04:00Z";

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject inconsistent series cardinality", () => {

    const response = createResponse();

    response.series[0].intervals.pop();

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject duplicate series identity", () => {

    const response = createResponse();

    response.series.push(
        structuredClone(response.series[0])
    );

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject populated interval without value", () => {

    const response = createResponse();

    response.series[0].intervals[0].value = null;

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject empty interval containing a value", () => {

    const response = createResponse();

    response.series[0].intervals[1].value = 48.3;

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject negative sample count", () => {

    const response = createResponse();

    response.series[0].intervals[0].count = -1;

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject fractional sample count", () => {

    const response = createResponse();

    response.series[0].intervals[0].count = 1.5;

    assert.throws(
        () => validateHistoricalReadings(response)
    );
});


test("Reject non-finite measurement values", () => {

    for (const value of [NaN, Infinity, -Infinity]) {

        const response = createResponse();

        response.series[0].intervals[0].value = value;

        assert.throws(
            () => validateHistoricalReadings(response)
        );
    }
});