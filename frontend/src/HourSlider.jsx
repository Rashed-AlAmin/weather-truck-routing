import { useEffect, useState } from "react";
import { RISK_NAMES } from "./colors.js";

const LAST_HOUR = 48;
const HOURS_PER_SECOND = 5;

export default function HourSlider({ trip, hour, onChange }) {
  const [playing, setPlaying] = useState(false);

  // While playing, move forward a little on every frame of the screen.
  useEffect(() => {
    if (!playing) return;
    let frame;
    let lastTime = null;

    function step(time) {
      // The first frame only starts the clock, so we never go below hour 0.
      const hoursPassed = lastTime
        ? ((time - lastTime) / 1000) * HOURS_PER_SECOND
        : 0;
      lastTime = time;
      onChange((current) => (current + hoursPassed) % LAST_HOUR);
      frame = requestAnimationFrame(step);
    }
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [playing, onChange]);

  const fullHour = Math.floor(hour);
  const label = `Hour ${fullHour}: ${trip.slider_times[fullHour]}`;

  return (
    <div className="slider">
      <button type="button" onClick={() => setPlaying(!playing)}>
        {playing ? "Pause" : "Play"}
      </button>
      <div className="slider-main">
        <div className="slider-text">
          <strong>{label}</strong>
          <span>Worst risk on the map: {worstRisk(trip.routes, fullHour)}</span>
        </div>
        <input
          type="range"
          min="0"
          max={LAST_HOUR}
          step="0.1"
          value={hour}
          aria-label="Forecast hour"
          aria-valuetext={label}
          onChange={(event) => {
            setPlaying(false);
            onChange(Number(event.target.value));
          }}
        />
        <div className="slider-text muted">
          <span>0 h (departure)</span>
          <span>24 h</span>
          <span>48 h</span>
        </div>
      </div>
    </div>
  );
}

function worstRisk(routes, hour) {
  const heats = routes.flatMap((route) =>
    route.checkpoints.map((checkpoint) => checkpoint.heat[hour]),
  );
  return RISK_NAMES[Math.floor(Math.max(...heats))];
}
