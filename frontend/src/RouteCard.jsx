import { RISK_COLORS, RISK_NAMES, ROUTE_STYLES } from "./colors.js";

export default function RouteCard({ route, index, recommended, selected, onSelect }) {
  const { color, dashArray } = ROUTE_STYLES[index];
  const levels = RISK_NAMES.filter((name) => route.level_miles[name] > 0);

  return (
    <button
      type="button"
      className={selected ? "route-card selected" : "route-card"}
      aria-pressed={selected}
      onClick={() => onSelect(index)}
    >
      <span className="card-title">
        <svg width="36" height="8" aria-hidden="true">
          <line
            x1="0"
            y1="4"
            x2="36"
            y2="4"
            stroke={color}
            strokeWidth="5"
            strokeDasharray={dashArray}
          />
        </svg>
        <strong>Route {index + 1}</strong>
        {recommended && <span className="badge">Recommended</span>}
      </span>

      <span className="card-facts">
        <span>{formatHours(route.hours)}</span>
        <span>{Math.round(route.miles)} miles</span>
        <span>Average risk {route.average_risk.toFixed(1)} of 4</span>
      </span>
      <span className="muted">Arrives {route.arrival}</span>

      <span className="risk-bar" aria-hidden="true">
        {levels.map((name) => (
          <span
            key={name}
            style={{ flexGrow: route.level_miles[name], background: RISK_COLORS[name] }}
          />
        ))}
      </span>
      <span className="muted">
        {levels.map((name) => `${name} ${route.level_miles[name]} mi`).join(" · ")}
      </span>
    </button>
  );
}

// Example: 9.75 becomes "9 h 45 min".
function formatHours(hours) {
  const minutes = Math.round(hours * 60);
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}
