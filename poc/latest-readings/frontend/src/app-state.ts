/**
 * Picard Weather - Application State
 *
 * Role
 * ----
 * Maintain independent frontend state for latest
 * environmental readings and analytical snapshots.
 *
 * Responsibilities
 * ----------------
 * - Retain the latest successfully accepted data.
 * - Maintain independent retrieval statuses.
 * - Preserve successful data following retrieval failures.
 * - Track retrieval completion and success timestamps.
 * - Track consecutive unsuccessful retrieval attempts.
 * - Construct analytical indexes before state replacement.
 * - Expose read-only state references to consumers.
 *
 * Scope Boundaries
 * ----------------
 * This module does not perform HTTP requests, schedule
 * polling, calculate analytical values, assess temporal
 * freshness or manipulate the DOM.
 *
 * Requirements
 * ------------
 * - Maintain independent latest-reading and analytical state.
 * - Distinguish initial, available, unavailable and error states.
 * - Preserve existing data following unsuccessful retrievals.
 * - Replace analytical snapshots and indexes together.
 * - Reject invalid analytical index construction without
 *   replacing previously accepted analytical information.
 * - Accept valid snapshots following backend restarts.
 *
 * Semantics
 * ---------
 * Retrieval status describes the outcome of the most
 * recent completed retrieval attempt.
 *
 * Available status does not establish observation freshness
 * or validity of individual analytical results.
 *
 * Retrieval timestamps represent frontend communication
 * events, not sensor observation or analytical evaluation
 * timestamps.
 *
 * An unavailable retrieval is counted as an unsuccessful
 * attempt but remains distinguishable from an unexpected
 * retrieval error.
 *
 * Snapshot generation identifiers are process-local.
 * A lower generation identifier may indicate a backend
 * restart and does not prevent snapshot acceptance.
 *
 * Design Decisions
 * ----------------
 * A generic RetrievalState contract supports independent
 * state management for multiple data sources.
 *
 * State objects are replaced rather than modified in place.
 *
 * Analytical snapshot and index construction occur before
 * successful analytical state replacement.
 *
 * Retrieval timestamps use epoch milliseconds.
 *
 * The caller may supply timestamps for deterministic
 * verification.
 *
 * POC Limitations
 * ---------------
 * State is retained only for the lifetime of the page.
 *
 * Read-only TypeScript contracts do not enforce deep
 * runtime immutability.
 *
 * No explicit in-progress retrieval state is maintained.
 *
 * No application state persistence or event subscription
 * framework is implemented.
 *
 * Migration Considerations
 * ------------------------
 * Formal engineering may introduce shared application
 * state infrastructure, reactive subscriptions,
 * immutable data structures and persistent client state.
 *
 * Retrieval status may eventually participate in common
 * Picard connectivity and operational health reporting.
 */

import type { LatestReadings } from "./models";

import type {
    AnalysisResponse
} from "./analysis-models";

import { AnalysisIndex } from "./analysis-index";


export type RetrievalStatus =
    | "initializing"
    | "available"
    | "unavailable"
    | "error";


export interface RetrievalState<T> {

    readonly data: T | null;

    readonly status: RetrievalStatus;

    readonly lastAttemptAt: number | null;
    readonly lastSuccessAt: number | null;

    readonly consecutiveFailures: number;

    readonly error: string | null;
}


export interface IndexedAnalysis {

    readonly snapshot: AnalysisResponse;
    readonly index: AnalysisIndex;
}


function initialState<T>(): RetrievalState<T> {

    return {
        data: null,
        status: "initializing",
        lastAttemptAt: null,
        lastSuccessAt: null,
        consecutiveFailures: 0,
        error: null
    };
}


function successfulState<T>(
    data: T,
    timestamp: number
): RetrievalState<T> {

    return {
        data,
        status: "available",
        lastAttemptAt: timestamp,
        lastSuccessAt: timestamp,
        consecutiveFailures: 0,
        error: null
    };
}


function unsuccessfulState<T>(
    previous: RetrievalState<T>,
    status: "unavailable" | "error",
    error: unknown,
    timestamp: number
): RetrievalState<T> {

    return {
        ...previous,
        status,
        lastAttemptAt: timestamp,
        consecutiveFailures:
            previous.consecutiveFailures + 1,
        error: error instanceof Error
            ? error.message
            : String(error)
    };
}


export class ApplicationState {

    private latestState =
        initialState<LatestReadings>();

    private analysisState =
        initialState<IndexedAnalysis>();


    get latest(): RetrievalState<LatestReadings> {

        return this.latestState;
    }


    get analysis(): RetrievalState<IndexedAnalysis> {

        return this.analysisState;
    }


    /**
     * Accept successfully retrieved latest readings.
     */

    acceptLatest(
        readings: LatestReadings,
        timestamp = Date.now()
    ): void {

        this.latestState = successfulState(
            readings,
            timestamp
        );
    }


    /**
     * Record a latest-readings retrieval failure without
     * discarding previously accepted readings.
     */

    failLatest(
        error: unknown,
        timestamp = Date.now()
    ): void {

        this.latestState = unsuccessfulState(
            this.latestState,
            "error",
            error,
            timestamp
        );
    }


    /**
     * Construct and accept a complete analytical state.
     *
     * Index construction must succeed before replacing
     * the existing analytical state.
     *
     * Construction failures propagate to the caller,
     * which is responsible for recording the failure.
     */

    acceptAnalysis(
        snapshot: AnalysisResponse,
        timestamp = Date.now()
    ): void {

        const index = new AnalysisIndex(snapshot);

        this.analysisState = successfulState(
            {
                snapshot,
                index
            },
            timestamp
        );
    }


    /**
     * Record explicit analytical snapshot unavailability.
     */

    unavailableAnalysis(
        error: unknown,
        timestamp = Date.now()
    ): void {

        this.analysisState = unsuccessfulState(
            this.analysisState,
            "unavailable",
            error,
            timestamp
        );
    }


    /**
     * Record an unexpected analytical retrieval or
     * response processing failure.
     */

    failAnalysis(
        error: unknown,
        timestamp = Date.now()
    ): void {

        this.analysisState = unsuccessfulState(
            this.analysisState,
            "error",
            error,
            timestamp
        );
    }
}
