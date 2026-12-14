import assert from "node:assert/strict";
import { test } from "node:test";

import { classifyTrend } from "../src/trends.ts";
import type { Observation } from "../src/history.ts";

const NOW = Date.parse("2026-12-14T17:00:00Z");

function makeHistory(
    values: number[],
    intervalSeconds: number = 60,
    ageSeconds: number = 0
): Observation[] {

    return values.map((value, index) => ({
        value,
        timestamp:
            NOW
            - ageSeconds * 1000
            - (values.length - 1 - index)
                * intervalSeconds * 1000
    }));
}

const cases = [
    {
        name: "Stable",
        values: [70, 70.1, 70.2, 70.1, 70.3, 70.2, 70.1],
        expected: "stable"
    },
    {
        name: "Plateauing upward",
        values: [70, 71, 71.8, 72.2, 72.4, 72.5, 72.6],
        expected: "plateauing_up"
    },
    {
        name: "Plateauing downward",
        values: [73, 72, 71.2, 70.8, 70.6, 70.5, 70.4],
        expected: "plateauing_down"
    },
    {
        name: "Transitioning upward",
        values: [70, 70.5, 71, 71.5, 72, 72.5, 73],
        expected: "transitioning_up"
    },
    {
        name: "Transitioning downward",
        values: [73, 72.5, 72, 71.5, 71, 70.5, 70],
        expected: "transitioning_down"
    },
    {
        name: "Variable",
        values: [70, 72, 70, 73, 71, 72, 70],
        expected: "variable"
    },
    {
        name: "Insufficient observations",
        values: [70, 71, 72],
        expected: "insufficient_data"
    }
] as const;

for (const entry of cases) {

    test(entry.name, () => {

        assert.equal(
            classifyTrend(
                "temperature",
                "F",
                makeHistory([...entry.values]),
                NOW
            ),
            entry.expected
        );
    });
}

test("Insufficient observation span", () => {

    assert.equal(
        classifyTrend(
            "temperature",
            "F",
            makeHistory([70, 71, 72, 73, 74, 75], 15),
            NOW
        ),
        "insufficient_data"
    );
});

test("Stale observations", () => {

    assert.equal(
        classifyTrend(
            "temperature",
            "F",
            makeHistory(
                [70, 70, 70, 70, 70, 70, 70],
                60,
                240
            ),
            NOW
        ),
        "insufficient_data"
    );
});

test("Unsupported measurement", () => {

    assert.equal(
        classifyTrend(
            "rain_counter",
            "in",
            makeHistory([1, 1, 1, 2, 2, 3, 3]),
            NOW
        ),
        "not_applicable"
    );
});

test("Unsupported unit", () => {

    assert.equal(
        classifyTrend(
            "temperature",
            "C",
            makeHistory([20, 21, 22, 23, 24, 25]),
            NOW
        ),
        "not_applicable"
    );
});

test("Wind speed tolerance", () => {

    assert.equal(
        classifyTrend(
            "wind_speed",
            "km/h",
            makeHistory([5, 6, 5.5, 6.5, 5.2, 6], 30),
            NOW
        ),
        "stable"
    );
});
