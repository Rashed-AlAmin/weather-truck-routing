import { useEffect, useRef } from "react";
import L from "leaflet";
import { RISK_COLORS, ROUTE_STYLES } from "./colors.js";
import { colorHeatmap, drawHeatmap } from "./heatmap.js";

// How far along each route its label is, so labels do not cover each other.
const LABEL_PLACES = [0.5, 0.7, 0.3];

const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const CREDITS =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' +
  ' | Routes: <a href="https://project-osrm.org">OSRM</a>' +
  ' | Weather: <a href="https://open-meteo.com">Open-Meteo</a> (CC BY 4.0)';

export default function RouteMap({ trip, hour, selected, onSelect }) {
  const boxRef = useRef(null);
  const mapRef = useRef(null);
  const sectionsRef = useRef([]);

  // Create the map once.
  useEffect(() => {
    const map = L.map(boxRef.current, { zoomSnap: 0.5 }).setView([39.5, -98.5], 4);
    L.tileLayer(TILES, { attribution: CREDITS, maxZoom: 18 }).addTo(map);
    // The heatmap lies above the map tiles (200) and below the routes (400).
    map.createPane("heatmap").style.zIndex = 300;
    mapRef.current = map;
    return () => map.remove();
  }, []);

  // A new trip: draw its heatmap and zoom to it.
  useEffect(() => {
    if (!trip) return;
    const layer = L.layerGroup().addTo(mapRef.current);
    const allPoints = trip.routes.flatMap((route) => route.line);
    // The slider just appeared below the map, so the map is now smaller.
    mapRef.current.invalidateSize({ animate: false });
    mapRef.current.fitBounds(allPoints, { padding: [30, 30], animate: false });
    sectionsRef.current = drawHeatmap(trip.routes, layer);
    return () => layer.remove();
  }, [trip]);

  // The slider moved: only change the colors.
  useEffect(() => {
    if (trip) colorHeatmap(sectionsRef.current, hour);
  }, [trip, hour]);

  // Draw the routes. The selected one comes last, so it lies on top.
  useEffect(() => {
    if (!trip) return;
    const layer = L.layerGroup().addTo(mapRef.current);
    const others = [0, 1, 2].filter(
      (index) => index !== selected && index < trip.routes.length,
    );
    const order = [...others, selected];
    for (const index of order) {
      drawRoute(trip.routes[index], index, index === selected, onSelect, layer);
    }
    return () => layer.remove();
  }, [trip, selected, onSelect]);

  return <div ref={boxRef} className="map" />;
}

function drawRoute(route, index, isSelected, onSelect, layer) {
  const points = route.line.map((point) => point.slice(0, 2));
  const weight = isSelected ? 6 : 4;
  const style = { ...ROUTE_STYLES[index], opacity: isSelected ? 1 : 0.8 };

  // A white line below makes the route easy to see on the heatmap.
  L.polyline(points, { color: "white", weight: weight + 4 }).addTo(layer);
  L.polyline(points, { ...style, weight })
    .on("click", () => onSelect(index))
    .addTo(layer);

  L.tooltip({ permanent: true, direction: "top", className: "route-label" })
    .setLatLng(points[Math.floor(points.length * LABEL_PLACES[index])])
    .setContent(`Route ${index + 1}`)
    .addTo(layer);

  // Smaller dots on a long trip, so they do not cover each other.
  const bigDots = isSelected && route.checkpoints.length < 60;
  for (const checkpoint of route.checkpoints) {
    L.circleMarker([checkpoint.latitude, checkpoint.longitude], {
      radius: bigDots ? 7 : 4,
      color: isSelected ? "#111827" : "white",
      weight: bigDots ? 1.5 : 1,
      fillColor: RISK_COLORS[checkpoint.risk.overall],
      fillOpacity: 1,
    })
      .bindPopup(checkpointText(checkpoint, index))
      .addTo(layer);
  }
}

function checkpointText({ mile, eta, weather, risk, raised_by_load }, index) {
  const windRisk = raised_by_load ? `${risk.wind} (heavy load)` : risk.wind;

  return `
    <strong>Route ${index + 1}, mile ${mile}</strong><br>
    Arrives ${eta}
    <table>
      <tr><td>Wind</td><td>${weather.wind} mph</td><td>${windRisk}</td></tr>
      <tr><td>Rain</td><td>${weather.rain} in/hr</td><td>${risk.rain}</td></tr>
      <tr><td>Snow</td><td>${weather.snow} in/hr</td><td>${risk.snow}</td></tr>
    </table>
    <strong>Overall risk: ${risk.overall}</strong>`;
}
