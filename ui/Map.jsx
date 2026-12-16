import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

export const levels = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const colors = ["#348366", "#c6a13b", "#da793a", "#c53f48", "#76234f"];
export const duration = (seconds) => {
  const mins = Math.round(seconds / 60);
  return (
    Math.floor(mins / 60) + "h " + String(mins % 60).padStart(2, "0") + "m"
  );
};
export const time = (date) =>
  new Date(date).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });

function tooltip(lines) {
  const div = document.createElement("div");
  lines.forEach((line, i) => {
    const el = document.createElement(i === 0 ? "strong" : "div");
    el.textContent = line;
    div.append(el);
  });
  return div;
}
const latLng = ([lon, lat]) => [lat, lon];

export function RouteMap({ trip, selected, onSelect, hour, heat }) {
  const container = useRef(null),
    map = useRef(null),
    base = useRef(null),
    overlay = useRef(null);
  const redraw = useRef(null);
  const heatCache = useRef(null);
  function fit() {
    if (trip)
      map.current.fitBounds(
        L.latLngBounds(trip.routes.flatMap((r) => r.geometry.map(latLng))),
        { padding: [36, 36] },
      );
  }
  useEffect(() => {
    const m = L.map(container.current, {
      zoomControl: false,
      preferCanvas: true,
      zoomSnap: 0.25,
      scrollWheelZoom: false,
    }).setView([40.18, -105.05], 8);
    map.current = m;
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(m);
    L.control.zoom({ position: "bottomright" }).addTo(m);
    base.current = L.layerGroup().addTo(m);
    const canvas = document.createElement("canvas");
    canvas.className = "heat-canvas";
    container.current.insertBefore(
      canvas,
      container.current.querySelector(".leaflet-control-container"),
    );
    overlay.current = canvas;
    const repaint = () => {
      heatCache.current = null;
      redraw.current?.();
    };
    m.on("move zoom resize", repaint);
    const observer = new ResizeObserver(() => m.invalidateSize());
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      canvas.remove();
      m.remove();
    };
  }, []);
  useEffect(() => {
    fit();
  }, [trip]);
  useEffect(() => {
    if (!trip) return;
    const layer = base.current.clearLayers();
    const ordered = [...trip.routes].sort(
      (a, b) => Number(a.id === selected) - Number(b.id === selected),
    );
    ordered.forEach((r) => {
      const active = r.id === selected,
        coords = r.geometry.map(latLng);
      L.polyline(coords, {
        color: "#fff",
        weight: active ? 7 : 5,
        opacity: 0.92,
      }).addTo(layer);
      L.polyline(coords, {
        color: active ? "#153f38" : "#667e83",
        weight: active ? 4 : 3,
        dashArray: active ? null : "7 5",
      })
        .addTo(layer)
        .on("click", () => onSelect(r.id))
        .bindTooltip(
          tooltip([
            r.name,
            duration(r.seconds) + " · " + Math.round(r.miles) + " mi",
          ]),
        );
      r.points.slice(1, -1).forEach((p) =>
        L.circleMarker(latLng(p.coord), {
          radius: active ? 6 : 4,
          color: "#fff",
          weight: 2,
          fillColor: colors[p.risk],
          fillOpacity: 1,
        })
          .addTo(layer)
          .bindPopup(
            tooltip([
              r.name,
              "Mile " + Math.round(p.mile) + " · " + levels[p.risk],
              "ETA " + time(p.eta),
              Number(p.weather[0].toFixed(1)) +
                " mph wind · " +
                Number(p.weather[1].toFixed(3)) +
                (trip.source === "National Weather Service"
                  ? " in/hr liquid · "
                  : " in/hr rain · ") +
                Number(p.weather[2].toFixed(3)) +
                " in/hr snow",
            ]),
          ),
      );
    });
    const r = ordered.at(-1);
    [r.points[0], r.points.at(-1)].forEach((p, i) =>
      L.marker(latLng(p.coord), {
        icon: L.divIcon({
          className: "endpoint",
          html: i ? "B" : "A",
          iconSize: [24, 24],
          iconAnchor: [12, 12],
        }),
      })
        .addTo(layer)
        .bindPopup(
          tooltip([
            i ? trip.destination : trip.origin,
            time(p.eta) + " · " + levels[p.risk],
          ]),
        ),
    );
  }, [trip, selected, onSelect]);
  useEffect(() => {
    function draw() {
      const canvas = overlay.current,
        m = map.current;
      if (!canvas || !m) return;
      const { x: w, y: h } = m.getSize();
      canvas.width = w;
      canvas.height = h;
      if (!trip || !heat) return;
      const ctx = canvas.getContext("2d");
      if (heatCache.current?.trip !== trip) {
        const samples = [];
        for (const route of trip.routes) {
          let checkpoint = 0,
            previous,
            travelled = 0;
          route.geometry.forEach((coord, i) => {
            const p = m.latLngToContainerPoint(latLng(coord));
            if (previous) travelled += p.distanceTo(previous);
            previous = p;
            if (i && i < route.geometry.length - 1 && travelled < 10) return;
            travelled = 0;
            while (
              checkpoint + 1 < route.points.length &&
              i >
                (route.points[checkpoint].vertex +
                  route.points[checkpoint + 1].vertex) /
                  2
            )
              checkpoint++;
            if (p.x >= -28 && p.x <= w + 28 && p.y >= -28 && p.y <= h + 28)
              samples.push({ p, hours: route.points[checkpoint].hours });
          });
        }
        heatCache.current = { trip, samples };
      }
      heatCache.current.samples.forEach(({ p, hours }) => {
        const color = colors[hours[hour]];
        const gradient = ctx.createRadialGradient(p.x, p.y, 1, p.x, p.y, 28);
        gradient.addColorStop(0, color + "85");
        gradient.addColorStop(1, color + "00");
        ctx.fillStyle = gradient;
        ctx.fillRect(p.x - 28, p.y - 28, 56, 56);
      });
    }
    redraw.current = draw;
    draw();
  }, [trip, hour, heat]);
  return (
    <div className="map-wrap">
      <div
        className="map"
        ref={container}
        aria-label="Interactive corridor and checkpoint map"
      />
      <button className="fit" onClick={fit} aria-label="Fit all routes">
        ⌖ <span>Fit routes</span>
      </button>
    </div>
  );
}
