import { RISK_COLORS, RISK_NAMES } from "./colors.js";

export default function Legend() {
  return (
    <div className="legend">
      {RISK_NAMES.map((name) => (
        <span key={name}>
          <i style={{ background: RISK_COLORS[name] }} />
          {name}
        </span>
      ))}
    </div>
  );
}
