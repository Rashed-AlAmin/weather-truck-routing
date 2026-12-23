export default function TripForm({ loading, onSubmit }) {
  function handleSubmit(event) {
    event.preventDefault();
    onSubmit(Object.fromEntries(new FormData(event.target)));
  }

  return (
    <form className="trip-form" onSubmit={handleSubmit}>
      <label>
        Start
        <input name="start" defaultValue="Denver, CO" required />
      </label>
      <label>
        Finish
        <input name="finish" defaultValue="Salt Lake City, UT" required />
      </label>
      <label className="wide">
        Departure (local time at the start)
        <input
          name="departure"
          type="datetime-local"
          defaultValue={tomorrowMorning()}
          required
        />
      </label>
      <label>
        Load weight (lb)
        <input
          name="load"
          type="number"
          min="0"
          max="80000"
          defaultValue="42000"
          required
        />
      </label>
      <label>
        Check weather every
        <select name="spacing" defaultValue="25">
          <option value="10">10 miles</option>
          <option value="25">25 miles</option>
          <option value="50">50 miles</option>
        </select>
      </label>
      <button className="wide" disabled={loading}>
        {loading ? "Planning..." : "Find the safest route"}
      </button>
    </form>
  );
}

// Returns text such as 2026-12-24T08:00, which the date input understands.
function tomorrowMorning() {
  const day = new Date();
  day.setDate(day.getDate() + 1);
  const month = String(day.getMonth() + 1).padStart(2, "0");
  const date = String(day.getDate()).padStart(2, "0");
  return `${day.getFullYear()}-${month}-${date}T08:00`;
}
