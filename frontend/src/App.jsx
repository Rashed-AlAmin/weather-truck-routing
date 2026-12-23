import { useState } from "react";
import { planTrip } from "./api.js";
import HourSlider from "./HourSlider.jsx";
import Legend from "./Legend.jsx";
import RouteCard from "./RouteCard.jsx";
import RouteMap from "./RouteMap.jsx";
import TripForm from "./TripForm.jsx";

export default function App() {
  const [trip, setTrip] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState(0);
  const [hour, setHour] = useState(0);

  async function handleSubmit(form) {
    setLoading(true);
    setError("");
    setTrip(null);
    try {
      setTrip(await planTrip(form));
      setSelected(0);
      setHour(0);
    } catch (problem) {
      setError(problem.message);
    }
    setLoading(false);
  }

  return (
    <div className="app">
      <aside className="panel">
        <h1>Weather-Aware Truck Routing</h1>
        <TripForm loading={loading} onSubmit={handleSubmit} />

        {error && (
          <p className="message bad" role="alert">
            {error}
          </p>
        )}
        {loading && (
          <p className="message" role="status">
            Finding three routes and checking the weather along each one. A new trip
            usually takes 5 to 20 seconds.
          </p>
        )}
        {trip && <Results trip={trip} selected={selected} onSelect={setSelected} />}
      </aside>

      <main className="map-area">
        <RouteMap trip={trip} hour={hour} selected={selected} onSelect={setSelected} />
        {trip && (
          <div className="map-controls">
            <HourSlider trip={trip} hour={hour} onChange={setHour} />
            <Legend />
          </div>
        )}
      </main>
    </div>
  );
}

function Results({ trip, selected, onSelect }) {
  return (
    <section aria-label="Results">
      <p className={trip.can_travel ? "message good" : "message bad"} role="status">
        {trip.recommendation}
      </p>
      {trip.notes.map((note) => (
        <p key={note} className="message">
          {note}
        </p>
      ))}
      {trip.routes.map((route, index) => (
        <RouteCard
          key={index}
          route={route}
          index={index}
          recommended={index === 0 && trip.can_travel}
          selected={index === selected}
          onSelect={onSelect}
        />
      ))}
      <p className="muted">
        From {trip.start.name} to {trip.finish.name}, leaving {trip.departure}. All times
        are in the time zone of the start ({trip.time_zone}). Driving time has no rest
        breaks.
      </p>
    </section>
  );
}
