// The weather heatmap: a wide, blurred band along every route.
import L from "leaflet";
import { heatColor, mix } from "./colors.js";

const SECTIONS_PER_ROUTE = 120;

// Cut every route into short sections and draw them once.
// Returns the sections, so the slider only has to change their colors.
export function drawHeatmap(routes, layer) {
  const renderer = L.canvas({ pane: "heatmap", padding: 0.5 });

  const style = { pane: "heatmap", renderer, weight: 30, interactive: false };
  const sections = [];

  for (const route of routes) {
    for (const section of cutIntoSections(route)) {
      section.line = L.polyline(section.points, style).addTo(layer);
      sections.push(section);
    }
  }
  return sections;
}

// Color the band for one hour of the slider. No request to the server.
export function colorHeatmap(sections, hour) {
  for (const section of sections) {
    const before = heatAt(section.before, hour);
    const after = heatAt(section.after, hour);
    section.line.setStyle({ color: heatColor(mix(before, after, section.share)) });
  }
}

// The slider can stop between two hours, for example at 5.5.
function heatAt(checkpoint, hour) {
  const start = Math.floor(hour);
  const end = Math.min(start + 1, checkpoint.heat.length - 1);
  return mix(checkpoint.heat[start], checkpoint.heat[end], hour - start);
}

function cutIntoSections(route) {
  const sectionMiles = route.miles / SECTIONS_PER_ROUTE;
  const lastPoint = route.line[route.line.length - 1];
  const sections = [];
  let points = [];

  for (const point of route.line) {
    const [latitude, longitude, mile] = point;
    points.push([latitude, longitude]);

    const sectionEnd = sectionMiles * (sections.length + 1);
    if (mile >= sectionEnd || point === lastPoint) {
      const { before, after, share } = findNeighbours(route.checkpoints, mile);
      sections.push({ points, before, after, share });
      points = [[latitude, longitude]]; // the next section starts here
    }
  }
  return sections;
}

// Find the checkpoints before and after this mile, and how far between we are.
function findNeighbours(checkpoints, mile) {
  let index = 1;
  while (index < checkpoints.length - 1 && checkpoints[index].mile < mile) {
    index += 1;
  }
  const before = checkpoints[index - 1];
  const after = checkpoints[index];
  const share = (mile - before.mile) / (after.mile - before.mile);
  return { before, after, share: Math.min(share, 1) };
}
