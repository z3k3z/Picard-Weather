import type { Trend } from "./trends";

interface IndicatorDefinition {
    label: string;
    path: string;
}

const INDICATORS: Record<
    Exclude<Trend, "not_applicable">,
    IndicatorDefinition
> = {
    stable: {
        label: "Stable",
        path: "M3 12 H29"
    },
    plateauing_up: {
        label: "Plateauing upward",
        path: "M3 21 C10 6 19 4 29 4"
    },
    plateauing_down: {
        label: "Plateauing downward",
        path: "M3 3 C10 18 19 20 29 20"
    },
    transitioning_up: {
        label: "Transitioning upward",
        path: "M3 21 L29 3"
    },
    transitioning_down: {
        label: "Transitioning downward",
        path: "M3 3 L29 21"
    },
    variable: {
        label: "Variable",
        path: "M3 12 L9 4 L16 20 L23 4 L29 12"
    },
    insufficient_data: {
        label: "Insufficient data",
        path: "M3 12 H7 M14 12 H18 M25 12 H29"
    }
};

const SVG_NS = "http://www.w3.org/2000/svg";

export function createTrendIndicator(
    trend: Trend
): HTMLElement | null {

    if (trend === "not_applicable") {
        return null;
    }

    const definition = INDICATORS[trend];

    const indicator = document.createElement("span");

    indicator.className =
        `trend-indicator trend-${trend}`;

    indicator.title = definition.label;
    indicator.setAttribute("role", "img");
    indicator.setAttribute(
        "aria-label",
        definition.label
    );

    const svg = document.createElementNS(
        SVG_NS,
        "svg"
    );

    svg.setAttribute("viewBox", "0 0 32 24");
    svg.setAttribute("aria-hidden", "true");

    const path = document.createElementNS(
        SVG_NS,
        "path"
    );

    path.setAttribute("d", definition.path);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "2");
    path.setAttribute("stroke-linecap", "round");
    path.setAttribute("stroke-linejoin", "round");

    svg.appendChild(path);
    indicator.appendChild(svg);

    return indicator;
}
