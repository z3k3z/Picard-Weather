/**
 * Picard Weather - Presentation State
 *
 * Role
 * ----
 * Maintain user-controlled presentation state independently
 * of environmental readings and analytical information.
 *
 * Responsibilities
 * ----------------
 * - Retain sensor-specific diagnostic expansion state.
 * - Provide default presentation preferences.
 * - Support restoration of presentation preferences
 *   following DOM reconstruction.
 *
 * Scope Boundaries
 * ----------------
 * This module does not retrieve information, maintain
 * environmental data, calculate analytics, schedule
 * refreshes or manipulate DOM elements.
 *
 * Requirements
 * ------------
 * - Maintain independent preferences for each sensor.
 * - Preserve preferences across application data refreshes.
 * - Default reception diagnostics to collapsed.
 * - Avoid coupling presentation preferences to analytical
 *   snapshot generations or measurement values.
 *
 * Semantics
 * ---------
 * Diagnostic expansion state is identified by sensor ID.
 *
 * An absent preference represents the default collapsed
 * state.
 *
 * Presentation state remains independent of sensor
 * availability and communication status.
 *
 * Design Decisions
 * ----------------
 * A Set retains the identifiers of sensors whose
 * diagnostic sections are expanded.
 *
 * Collapsed preferences do not require stored entries.
 *
 * Presentation state is owned by the application
 * presentation coordinator rather than individual
 * reconstructed DOM components.
 *
 * POC Limitations
 * ---------------
 * Preferences are retained only for the lifetime of
 * the application page.
 *
 * No persistent storage or preference synchronization
 * is implemented.
 *
 * Migration Considerations
 * ------------------------
 * Formal frontend engineering may introduce persistent
 * user preferences, configurable dashboards and shared
 * presentation state infrastructure.
 *
 * Future historical views may introduce additional
 * navigation and reporting period preferences.
 */

export class PresentationState {

    private readonly expandedDiagnostics =
        new Set<string>();


    /**
     * Determine whether reception diagnostics should
     * be presented in the expanded state.
     *
     * Unrecognized sensor identifiers default to false.
     */

    isDiagnosticsExpanded(
        sensorId: string
    ): boolean {

        return this.expandedDiagnostics.has(
            sensorId
        );
    }


    /**
     * Update the diagnostic expansion preference
     * for an individual sensor.
     *
     * Repeated assignments of the same value are
     * idempotent.
     */

    setDiagnosticsExpanded(
        sensorId: string,
        expanded: boolean
    ): void {

        if (expanded) {

            this.expandedDiagnostics.add(
                sensorId
            );

        } else {

            this.expandedDiagnostics.delete(
                sensorId
            );
        }
    }
}
