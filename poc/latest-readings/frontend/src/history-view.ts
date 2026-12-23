/**
 * Picard Weather - Historical Presentation Controller
 *
 * Role
 * ----
 * Coordinate historical data retrieval, snapshot
 * retention and presentation.
 *
 * Responsibilities
 * ----------------
 * - Initiate historical retrieval during application startup.
 * - Retain the successfully retrieved historical snapshot.
 * - Coordinate historical presentation.
 * - Report retrieval status and failures.
 * - Support application shutdown.
 *
 * Requirements
 * ------------
 * - Retrieve historical information once per page load.
 * - Remain independent of dashboard polling.
 * - Maintain fixed temporal boundaries after retrieval.
 * - Prevent concurrent or repeated retrieval requests.
 *
 * Scope Boundaries
 * ----------------
 * This module does not perform aggregation, calculate
 * analytical results or implement plotting geometry.
 *
 * POC Constraints
 * ---------------
 * The lookback duration is fixed at eight hours.
 * No automatic refresh or retry is performed.
 * A page reload initiates a new historical retrieval.
 *
 * Migration Considerations
 * ------------------------
 * Future implementations may support configurable
 * temporal boundaries, interactive retrieval and
 * independently managed historical views.
 */

import { getHistoricalReadings } from "./history-api";

import type {
    HistoricalReadings
} from "./history-models";

const LOOKBACK_MINUTES = 480;

const REQUEST_TIMEOUT_MS = 5000;


export class HistoryView {

    private readonly statusElement: HTMLElement;

    private readonly plotsElement: HTMLElement;

    private controller: AbortController | null = null;

    private snapshot: HistoricalReadings | null = null;

    private started = false;

    private stopped = false;


    constructor(
        statusElement: HTMLElement,
        plotsElement: HTMLElement
    ) {

        this.statusElement = statusElement;

        this.plotsElement = plotsElement;
    }


    /**
     * Expose the accepted historical snapshot.
     */

    get data(): HistoricalReadings | null {

        return this.snapshot;
    }


    /**
     * Initiate a single historical retrieval.
     *
     * Repeated startup calls do not initiate
     * additional requests.
     */

    start(): void {

        if (this.started || this.stopped) {

            return;
        }

        this.started = true;

        void this.retrieve();
    }


    /**
     * Cancel any outstanding retrieval during
     * application shutdown.
     */

    stop(): void {

        this.stopped = true;

        this.controller?.abort();
    }


    private async retrieve(): Promise<void> {

        const controller = new AbortController();

        this.controller = controller;

        const timeout = window.setTimeout(
            () => controller.abort(),
            REQUEST_TIMEOUT_MS
        );

        this.statusElement.textContent =
            "Loading historical readings...";

        try {

            const snapshot = await getHistoricalReadings(
                LOOKBACK_MINUTES,
                controller.signal
            );

            if (this.stopped) {

                return;
            }

            this.snapshot = snapshot;

            this.render(snapshot);

        } catch (error) {

            if (!this.stopped) {

                this.statusElement.textContent =
                    "Unable to retrieve historical readings: "
                    + (
                        controller.signal.aborted
                            ? "Request timed out"
                            : String(error)
                    );
            }

        } finally {

            window.clearTimeout(timeout);

            this.controller = null;
        }
    }


    /**
     * Present the accepted historical snapshot.
     *
     * Plot construction will be delegated to dedicated
     * presentation modules in the next milestone.
     */

    private render(
        snapshot: HistoricalReadings
    ): void {

        const start = new Date(
            snapshot.window_start
        ).toLocaleString();

        const end = new Date(
            snapshot.window_end
        ).toLocaleString();

        this.statusElement.textContent =
            `${start} — ${end}`
            + ` | ${snapshot.series.length} series`
            + ` | ${snapshot.interval_count} intervals`;


        // Temporary verification presentation.
        // This will be replaced by scatter plots.

        const summary = document.createElement("ul");

        for (const series of snapshot.series) {

            const populated = series.intervals.filter(
                interval => interval.count > 0
            ).length;

            const entry = document.createElement("li");

            entry.textContent =
                `${series.sensor_name}`
                + ` — ${series.measurement_id}`
                + `: ${populated}`
                + `/${snapshot.interval_count} intervals`;

            summary.appendChild(entry);
        }

        this.plotsElement.replaceChildren(summary);
    }
}