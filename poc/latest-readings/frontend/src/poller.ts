/**
 * Picard Weather - Periodic Request Poller
 *
 * Role
 * ----
 * Provide reusable lifecycle management for periodic
 * asynchronous data retrieval.
 *
 * Responsibilities
 * ----------------
 * - Execute an initial request immediately.
 * - Schedule subsequent requests.
 * - Prevent overlapping requests within a poller.
 * - Apply bounded request timeouts.
 * - Communicate successful and failed retrievals.
 * - Support orderly start and stop operations.
 *
 * Scope Boundaries
 * ----------------
 * This module does not define API contracts, retain
 * application data, interpret HTTP status codes,
 * assess data freshness or render information.
 *
 * Requirements
 * ------------
 * - Support configurable polling intervals.
 * - Support configurable request timeouts.
 * - Prevent duplicate polling loops.
 * - Continue polling following retrieval failures.
 * - Cancel active retrieval when stopped.
 * - Suppress obsolete callbacks following shutdown.
 *
 * Semantics
 * ---------
 * The first request begins immediately upon startup.
 *
 * The polling interval is a fixed delay following
 * completion of the preceding request attempt.
 *
 * A timeout requests cancellation through AbortSignal.
 *
 * Explicit shutdown cancellation is not reported as
 * a retrieval failure.
 *
 * Each poller operates independently of other pollers.
 *
 * Constraints
 * -----------
 * Polling intervals and request timeouts must be
 * finite and positive.
 *
 * Retrieval functions must honor AbortSignal for
 * bounded request completion.
 *
 * Result and error callbacks execute synchronously.
 *
 * Design Decisions
 * ----------------
 * Recursive setTimeout scheduling prevents overlapping
 * retrieval attempts.
 *
 * AbortController provides cooperative cancellation.
 *
 * Lifecycle generation identifiers prevent callbacks
 * from obsolete polling sessions.
 *
 * Restart is prohibited while a previously cancelled
 * request remains active.
 *
 * POC Limitations
 * ---------------
 * No adaptive scheduling, exponential backoff or
 * document visibility handling is implemented.
 *
 * Browser timer throttling may affect polling frequency.
 *
 * Cancellation depends on cooperation from the
 * supplied retrieval implementation.
 *
 * Migration Considerations
 * ------------------------
 * Formal platform engineering may introduce shared
 * request scheduling, connectivity monitoring,
 * retry policies and application lifecycle coordination.
 */

export interface PollerOptions<T> {

    intervalMs: number;
    timeoutMs: number;

    retrieve: (signal: AbortSignal) => Promise<T>;

    onSuccess: (value: T) => void;
    onError: (error: unknown) => void;
}


export class Poller<T> {

    private running = false;

    private generation = 0;

    private timer:
        ReturnType<typeof setTimeout> | undefined;

    private controller: AbortController | undefined;

    private readonly options: PollerOptions<T>;

    constructor(
        options: PollerOptions<T>
    ) {

        this.options = options;

        for (const duration of [
            options.intervalMs,
            options.timeoutMs
        ]) {

            if (
                !Number.isFinite(duration)
                || duration <= 0
            ) {

                throw new Error(
                    "Polling durations must be finite and positive"
                );
            }
        }
    }

    /**
     * Start polling immediately.
     *
     * Duplicate startup requests are ignored.
     */

    start(): void {

        if (this.running) {
            return;
        }

        if (this.controller !== undefined) {

            throw new Error(
                "Previous polling request has not completed"
            );
        }

        this.running = true;

        const generation = ++this.generation;

        void this.execute(generation);
    }

    /**
     * Stop scheduling requests and cancel active retrieval.
     */

    stop(): void {

        this.running = false;

        ++this.generation;

        if (this.timer !== undefined) {

            clearTimeout(this.timer);

            this.timer = undefined;
        }

        this.controller?.abort();
    }

    get isRunning(): boolean {

        return this.running;
    }

    private isCurrent(generation: number): boolean {

        return (
            this.running
            && this.generation === generation
        );
    }

    private async execute(
        generation: number
    ): Promise<void> {

        if (!this.isCurrent(generation)) {
            return;
        }

        const controller = new AbortController();

        this.controller = controller;

        const timeout = setTimeout(
            () => controller.abort(
                new Error("Request timed out")
            ),
            this.options.timeoutMs
        );

        try {

            const value = await this.options.retrieve(
                controller.signal
            );

            if (!this.isCurrent(generation)) {
                return;
            }

            // Prevent a retrieval that ignored its
            // timeout signal from being accepted.

            if (controller.signal.aborted) {

                throw controller.signal.reason;
            }

            this.options.onSuccess(value);

        } catch (error) {

            if (this.isCurrent(generation)) {

                this.options.onError(error);
            }

        } finally {

            clearTimeout(timeout);

            if (this.controller === controller) {

                this.controller = undefined;
            }

            if (this.isCurrent(generation)) {

                this.timer = setTimeout(
                    () => {

                        this.timer = undefined;

                        void this.execute(generation);
                    },
                    this.options.intervalMs
                );
            }
        }
    }
}
