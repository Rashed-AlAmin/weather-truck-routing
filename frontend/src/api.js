// Ask our Django server to plan the trip.
export async function planTrip(form) {
  const response = await fetch("/api/plan/?" + new URLSearchParams(form));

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
