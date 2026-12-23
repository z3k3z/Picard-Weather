import test from "node:test";

import assert from "node:assert/strict";

import {
    formatLabel,
    formatMeasurement,
    formatValue
} from "../src/formatters.ts";


test("Daily rainfall label", () => {

    assert.equal(
        formatLabel("rainfall_today"),
        "Rainfall Today"
    );
});


test("Daily rainfall precision", () => {

    assert.deepEqual(
        formatMeasurement({
            measurement_id: "rainfall_today",
            value: 1.1,
            unit: "in"
        }),
        {
            value: "1.10",
            unit: "in"
        }
    );
});


test("Zero daily rainfall", () => {

    assert.equal(
        formatValue({
            measurement_id: "rainfall_today",
            value: 0,
            unit: "in"
        }),
        "0.00 in"
    );
});


test("Unavailable daily rainfall", () => {

    assert.deepEqual(
        formatMeasurement({
            measurement_id: "rainfall_today",
            value: null,
            unit: "in"
        }),
        {
            value: "Unavailable",
            unit: ""
        }
    );
});


test("Original counter formatting remains supported", () => {

    assert.equal(
        formatValue({
            measurement_id: "rain_counter",
            value: 13.9,
            unit: "in"
        }),
        "13.90 in"
    );
});