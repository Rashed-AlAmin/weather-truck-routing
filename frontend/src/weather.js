// The browser asks Open-Meteo itself. The free limit counts per internet address,
// so every visitor has their own limit instead of sharing the one of our server.
const FORECAST_URL = "https://api.open-meteo.com/v1/forecast";
const LONGEST_WAIT = 30_000; // milliseconds

// Weather we already have. Changing only the load needs no new request.
const saved = new Map();

// Returns the hourly wind, rain, showers and snowfall of every place.
export async function fetchWeather(weatherRequest) {
  const key = JSON.stringify(weatherRequest);
  if (!saved.has(key)) {
    saved.set(key, await askOpenMeteo(weatherRequest));
  }
  return saved.get(key);
}

async function askOpenMeteo(weatherRequest) {
  let response;
  let answer;
  try {
    // The places are in the request body, because a long URL is refused.
    response = await fetch(FORECAST_URL, {
      method: "POST",
      body: new URLSearchParams(weatherRequest),
      signal: AbortSignal.timeout(LONGEST_WAIT),
    });
    answer = await response.json();
  } catch {
    throw new Error("The weather service is not available. Please try again.");
  }

  if (response.status === 429) {
    throw new Error(
      "The free weather limit for your internet connection is reached. " +
        "Please try again later.",
    );
  }
  if (!response.ok) {
    throw new Error("The weather service could not answer this request.");
  }

  // One place gives one answer, more places give a list.
  const places = Array.isArray(answer) ? answer : [answer];
  return places.map((place) => {
    const { time, ...values } = place.hourly; // the server knows the times already
    return values;
  });
}
