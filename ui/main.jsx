import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { RouteMap, levels, colors, duration, time } from "./Map";
import "./style.css";

const future = new Date(Date.now() + 3600000);
future.setMinutes(0, 0, 0);
const localDate = new Date(
  future.getTime() - future.getTimezoneOffset() * 60000,
)
  .toISOString()
  .slice(0, 16);
const defaults = {
  origin: "Denver, Colorado",
  destination: "Fort Collins, Colorado",
  load: 36000,
  spacing: 10,
  departure: localDate,
  mode: "example",
};
function Risk({ level }) {
  return (
    <span className="risk">
      <i style={{ background: colors[level] }} />
      {levels[level]}
    </span>
  );
}
function App() {
  const [form, setForm] = useState(defaults),
    [trip, setTrip] = useState(null),
    [selected, setSelected] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [hour, setHour] = useState(0),
    [heat, setHeat] = useState(true),
    [play, setPlay] = useState(false),
    [tab, setTab] = useState("routes");
  const controller = useRef(null);
  const change = (key, value) => setForm((old) => ({ ...old, [key]: value }));
  async function run(values) {
    controller.current?.abort();
    const ctrl = new AbortController();
    controller.current = ctrl;
    setBusy(true);
    setError("");
    try {
      const params = new URLSearchParams({
        ...values,
        departure: new Date(values.departure).toISOString(),
      });
      const response = await fetch("/api/trip?" + params, {
        signal: ctrl.signal,
      });
      const data = await response.json();
      if (!response.ok) throw Error(data.error || "Unable to plan trip.");
      setTrip(data);
      setSelected(data.routes[0].id);
      setHour(0);
      setPlay(false);
      setTab("routes");
    } catch (err) {
      if (!ctrl.signal.aborted) setError(err.message);
    } finally {
      if (!ctrl.signal.aborted) setBusy(false);
    }
  }
  useEffect(() => {
    run(defaults);
    return () => controller.current?.abort();
  }, []);
  useEffect(() => {
    if (play) {
      const t = setInterval(() => setHour((h) => (h + 1) % 49), 500);
      return () => clearInterval(t);
    }
  }, [play]);
  const route = trip?.routes.find((r) => r.id === selected);
  return (
    <>
      <header>
        <div className="brand">
          <span className="logo">≋</span>Gradecast
        </div>
        <span className="divider" />
        <span>Dispatch workspace</span>
        <span className="top-right">
          <i /> Route planner
        </span>
      </header>
      <main>
        <div className="intro">
          <div className="kicker">DISPATCH / TRIP PLANNING</div>
          <h1>Route planner</h1>
          <p>Compare road weather and load exposure before departure.</p>
        </div>
        <div className="workspace">
          <aside>
            <h2>Trip details</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                run(form);
              }}
            >
              <label>
                Data source
                <select
                  value={form.mode}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      mode: e.target.value,
                      ...(e.target.value === "example"
                        ? {
                            origin: defaults.origin,
                            destination: defaults.destination,
                          }
                        : {}),
                    })
                  }
                >
                  <option value="example">Colorado example</option>
                  <option value="live">Live forecast</option>
                </select>
              </label>
              {["origin", "destination"].map((key, i) => (
                <label key={key}>
                  {i ? "Destination" : "Origin"}
                  <div className="place">
                    <b>{i ? "B" : "A"}</b>
                    <input
                      required
                      maxLength={160}
                      readOnly={form.mode === "example"}
                      value={form[key]}
                      onChange={(e) => change(key, e.target.value)}
                    />
                  </div>
                </label>
              ))}
              <label>
                Departure <small>Device local time</small>
                <input
                  required
                  type="datetime-local"
                  value={form.departure}
                  onChange={(e) => change("departure", e.target.value)}
                />
              </label>
              <label>
                Load weight
                <div className="with-unit">
                  <input
                    required
                    type="number"
                    min="0"
                    max="200000"
                    value={form.load}
                    onChange={(e) => change("load", e.target.value)}
                  />
                  <span>lb</span>
                </div>
              </label>
              <fieldset>
                <legend>Checkpoint interval</legend>
                <div className="segments">
                  {[10, 25, 50].map((s) => (
                    <button
                      key={s}
                      type="button"
                      aria-pressed={form.spacing === s}
                      onClick={() => change("spacing", s)}
                    >
                      {s} mi
                    </button>
                  ))}
                </div>
              </fieldset>
              <button className="submit" disabled={busy}>
                {busy ? "Checking corridors…" : "Compare routes"} <span>→</span>
              </button>
              {error && (
                <p role="alert">
                  {error}
                  {trip ? " Previous results are shown." : ""}
                </p>
              )}
            </form>
            <div className="source">
              <b>
                {trip?.mode === "example"
                  ? "Example conditions"
                  : "Forecast source"}
              </b>
              <p>
                {trip?.mode === "example"
                  ? "Recorded Colorado roads with simulated hourly weather."
                  : trip?.source === "National Weather Service"
                    ? "National Weather Service grid forecast. Liquid and snow totals are averaged over each forecast interval."
                    : "Hourly weather from Open-Meteo. Road geometry from OSRM."}
              </p>
            </div>
          </aside>
          <section className="map-panel">
            <div className="panel-head">
              <div>
                <div className="kicker">CORRIDOR MAP</div>
                <h2>
                  {trip
                    ? trip.origin.split(",")[0] +
                      " → " +
                      trip.destination.split(",")[0]
                    : "Planning corridor"}
                </h2>
              </div>
              <label className="toggle">
                <input
                  type="checkbox"
                  checked={heat}
                  onChange={(e) => setHeat(e.target.checked)}
                />{" "}
                Heatmap
              </label>
            </div>
            <RouteMap
              trip={trip}
              selected={selected}
              onSelect={setSelected}
              hour={hour}
              heat={heat}
            />
            <div className="forecast">
              <div className="timeline-title">
                <b>Corridor forecast</b>
                <strong>+{hour}h</strong>
                <small>
                  {trip && time(Date.parse(trip.departure) + hour * 3600000)}
                </small>
              </div>
              <div className="slider">
                <button
                  aria-label={play ? "Pause forecast" : "Play forecast"}
                  onClick={() => {
                    setHeat(true);
                    setPlay(!play);
                  }}
                >
                  {play ? "Ⅱ" : "▶"}
                </button>
                <div>
                  <input
                    aria-label="Forecast hours after departure"
                    type="range"
                    min="0"
                    max="48"
                    value={hour}
                    onChange={(e) => {
                      setPlay(false);
                      setHeat(true);
                      setHour(+e.target.value);
                    }}
                  />
                  <div className="ticks">
                    {[0, 12, 24, 36, 48].map((h) => (
                      <span key={h}>{h}h</span>
                    ))}
                  </div>
                </div>
              </div>
              <div className="legend">
                {levels.map((_, i) => (
                  <Risk key={i} level={i} />
                ))}
              </div>
            </div>
          </section>
        </div>
        {trip && (
          <section className="results">
            <div className="result-top">
              <h2>Route comparison</h2>
              <div className="tabs">
                {["routes", "checkpoints"].map((t) => (
                  <button
                    key={t}
                    aria-pressed={tab === t}
                    onClick={() => setTab(t)}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
            {trip.recommended === null && (
              <p role="alert">
                Every route has No Travel exposure. Delay departure and compare
                again.
              </p>
            )}
            {trip.routes.length < 3 && (
              <p>
                Routing returned {trip.routes.length} distinct road options for
                this trip.
              </p>
            )}
            {tab === "routes" ? (
              <div className="cards">
                {trip.routes.map((r) => (
                  <button
                    className={"card " + (selected === r.id ? "active" : "")}
                    onClick={() => setSelected(r.id)}
                    key={r.id}
                    aria-pressed={selected === r.id}
                  >
                    <div className="card-head">
                      <span className="kicker">
                        ROUTE {String(r.id + 1).padStart(2, "0")}
                      </span>
                      {r.id === trip.recommended && <em>✓ Recommended</em>}
                    </div>
                    <h3>{r.name}</h3>
                    <b>{duration(r.seconds)}</b>{" "}
                    <span>· {Math.round(r.miles)} mi</span>
                    <div className="bar">
                      {r.exposure.map((d, j) => (
                        <i
                          key={j}
                          style={{
                            width: (100 * d) / r.miles + "%",
                            background: colors[j],
                          }}
                        />
                      ))}
                    </div>
                    <div className="metrics">
                      <span>Peak risk</span>
                      <Risk level={Math.max(...r.points.map((p) => p.risk))} />
                    </div>
                    <div className="metrics">
                      <span>Arrival</span>
                      <b>
                        {time(Date.parse(trip.departure) + r.seconds * 1000)}
                      </b>
                    </div>
                    <div className="metrics">
                      <span>Severe / High miles</span>
                      <b>
                        {r.exposure[3].toFixed(1)} / {r.exposure[2].toFixed(1)}
                      </b>
                    </div>
                    <div className="metrics">
                      <span>Average risk</span>
                      <b>{r.average.toFixed(2)} / 4</b>
                    </div>
                  </button>
                ))}
              </div>
            ) : (
              <>
                <label className="route-select">
                  Inspect route{" "}
                  <select
                    value={selected}
                    onChange={(e) => setSelected(+e.target.value)}
                  >
                    {trip.routes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Mile",
                          "Estimated arrival",
                          "Risk at arrival",
                          "Wind (mph)",
                          trip.source === "National Weather Service"
                            ? "Liquid (in/hr)"
                            : "Rain (in/hr)",
                          "Snow (in/hr)",
                        ].map((t) => (
                          <th key={t}>{t}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {route.points.map((p, i) => (
                        <tr key={i}>
                          <td>{p.mile.toFixed(1)}</td>
                          <td>{time(p.eta)}</td>
                          <td>
                            <Risk level={p.risk} />
                          </td>
                          {p.weather.map((v, j) => (
                            <td key={j}>{Number(v.toFixed(3))}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </section>
        )}
        <footer>
          Gradecast{" "}
          <span>
            Weather planning only. Verify truck clearances, road restrictions
            and closures before travel.
          </span>
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
