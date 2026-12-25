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
  const [step, setStep] = useState(""); // what we are waiting for, or empty
  const [selected, setSelected] = useState(0);
  const [hour, setHour] = useState(0);

  async function handleSubmit(form) {
    setError("");
    setTrip(null);
    try {
      setTrip(await planTrip(form, setStep));
      setSelected(0);
      setHour(0);
    } catch (problem) {
      setError(problem.message);
    }
    setStep("");
  }

  return (
    <div className="app">
      <header className="panel">
        <h1>Weather-Aware Truck Routing</h1>
        <TripForm loading={step !== ""} onSubmit={handleSubmit} />

        {error && (
          <p className="message bad" role="alert">
            {error}
          </p>
        )}
        {step && (
          <p className="message" role="status">
            <strong>{step}</strong> A new trip usually takes 5 to 20 seconds.
          </p>
        )}
        {trip && <Recommendation trip={trip} />}
      </header>

      <main className="map-area">
        <RouteMap trip={trip} hour={hour} selected={selected} onSelect={setSelected} />
        {trip && (
          <div className="map-controls">
            <h2>Weather on all routes, 48 hours from departure</h2>
            <p>
              Press Play or drag the slider: the <strong>wide color band</strong> shows
              the risk at that hour. The <strong>dots</strong> show the risk when the
              truck gets there, so they do not change.
            </p>
            <HourSlider trip={trip} hour={hour} onChange={setHour} />
            <Legend />
          </div>
        )}
      </main>

      {trip && <Routes trip={trip} selected={selected} onSelect={setSelected} />}
    </div>
  );
}

function Recommendation({ trip }) {
  return (
    <>
      <p className={trip.can_travel ? "message good" : "message bad"} role="status">
        {trip.recommendation}
      </p>
      {trip.notes.map((note) => (
        <p key={note} className="message">
          {note}
        </p>
      ))}
    </>
  );
}

function Routes({ trip, selected, onSelect }) {
  return (
    <section className="panel routes" aria-label="Routes">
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
