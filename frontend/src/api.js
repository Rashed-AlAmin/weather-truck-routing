import { fetchWeather } from "./weather.js";

// Plan the trip in three requests. onStep tells the page what we are doing.
export async function planTrip(form, onStep) {
  const query = "?" + new URLSearchParams(form);

  onStep("Finding routes...");
  const { weather_request } = await askServer("/api/routes/" + query);

  onStep("Checking the weather...");
  const weather = await fetchWeather(weather_request);

  return askServer("/api/plan/" + query, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ weather_request, weather }),
  });
}

// Towns that start with this text. The form also works without suggestions.
export async function fetchTowns(text) {
  try {
    const { towns } = await askServer("/api/towns/?q=" + encodeURIComponent(text));
    return towns;
  } catch {
    return [];
  }
}

// Ask our Django server.
async function askServer(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error("The server could not be reached. Please try again.");
  }

  // If the server itself fails, the answer is not JSON.
  const answer = await response.json().catch(() => null);
  if (answer === null) {
    throw new Error("Something went wrong on the server. Please try again.");
  }
  if (!response.ok) {
    throw new Error(answer.error);
  }
  return answer;
}
