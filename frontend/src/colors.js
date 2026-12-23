// Risk levels, in order from 0 to 4. The names come from the server.
export const RISK_COLORS = {
  Low: "#2f9e5f",
  Moderate: "#f4c430",
  High: "#f07d1a",
  Severe: "#d3222f",
  "No Travel": "#5c1a78",
};
export const RISK_NAMES = Object.keys(RISK_COLORS);

// One look per route, so they differ by line style and not only by color.
export const ROUTE_STYLES = [
  { color: "#1d4ed8", dashArray: null },
  { color: "#0e7490", dashArray: "14 9" },
  { color: "#64748b", dashArray: "3 9" },
];

// Turn a heat number (0 to 4) into a color between two risk colors.
export function heatColor(heat) {
  const colors = Object.values(RISK_COLORS);
  const lower = Math.min(Math.floor(heat), colors.length - 2);
  return mixColors(colors[lower], colors[lower + 1], heat - lower);
}

function mixColors(first, second, share) {
  const parts = [1, 3, 5].map((start) => {
    const a = parseInt(first.slice(start, start + 2), 16);
    const b = parseInt(second.slice(start, start + 2), 16);
    return Math.round(mix(a, b, share));
  });
  return `rgb(${parts.join(",")})`;
}

// Example: mix(10, 20, 0.5) is 15.
export function mix(a, b, share) {
  return a + (b - a) * share;
}
