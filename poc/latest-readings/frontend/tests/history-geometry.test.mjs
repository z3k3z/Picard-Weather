import test from "node:test";

import assert from "node:assert/strict";

import {
    PLOT_GEOMETRY,
    intervalToX,
    xToInterval
} from "../src/history-geometry.ts";


const COUNT = 480;

const LEFT = PLOT_GEOMETRY.left;

const RIGHT =
    PLOT_GEOMETRY.width - PLOT_GEOMETRY.right;


test("First interval midpoint", () => {

    assert.equal(
        xToInterval(intervalToX(0, COUNT), COUNT),
        0
    );
});


test("Last interval midpoint", () => {

    assert.equal(
        xToInterval(
            intervalToX(COUNT - 1, COUNT),
            COUNT
        ),
        COUNT - 1
    );
});


test("Every interval midpoint round-trips", () => {

    for (let index = 0; index < COUNT; index++) {

        assert.equal(
            xToInterval(
                intervalToX(index, COUNT),
                COUNT
            ),
            index
        );
    }
});


test("Interval positions increase monotonically", () => {

    for (let index = 1; index < COUNT; index++) {

        assert.ok(
            intervalToX(index, COUNT)
            > intervalToX(index - 1, COUNT)
        );
    }
});


test("Left boundary selects first interval", () => {

    assert.equal(xToInterval(LEFT, COUNT), 0);
});


test("Right boundary selects last interval", () => {

    assert.equal(
        xToInterval(RIGHT, COUNT),
        COUNT - 1
    );
});


test("Temporal midpoint selects second half", () => {

    assert.equal(
        xToInterval((LEFT + RIGHT) / 2, COUNT),
        COUNT / 2
    );
});


test("Coordinates outside domain are rejected", () => {

    assert.equal(xToInterval(LEFT - 1, COUNT), null);

    assert.equal(xToInterval(RIGHT + 1, COUNT), null);
});


test("Non-finite coordinates are rejected", () => {

    for (const value of [NaN, Infinity, -Infinity]) {

        assert.equal(
            xToInterval(value, COUNT),
            null
        );
    }
});


test("Invalid interval counts are rejected", () => {

    for (const count of [0, -1, 1.5, NaN, Infinity]) {

        assert.equal(
            xToInterval(LEFT, count),
            null
        );
    }
});


test("Single-interval domain", () => {

    assert.equal(xToInterval(LEFT, 1), 0);

    assert.equal(xToInterval(RIGHT, 1), 0);

    assert.equal(
        intervalToX(0, 1),
        (LEFT + RIGHT) / 2
    );
});


test("Alternate temporal resolutions", () => {

    for (const count of [8, 60, 120, 1440]) {

        for (let index = 0; index < count; index++) {

            assert.equal(
                xToInterval(
                    intervalToX(index, count),
                    count
                ),
                index
            );
        }
    }
});