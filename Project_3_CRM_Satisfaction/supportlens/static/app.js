"use strict";
const el = (id) => document.getElementById(id);
const fmt = (value) => (value == null ? "—" : value.toFixed(1) + "%");
const set = (id, value) => {
  el(id).textContent = value;
};
const make = (tag, text) => {
  const n = document.createElement(tag);
  n.textContent = text;
  return n;
};
const dateText = (value) =>
  new Date(value + "T00:00:00Z").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
let page = 1,
  revision = 0;

function plot(rows) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "chart");
  svg.setAttribute("viewBox", "0 0 500 194");
  svg.setAttribute("role", "img");
  svg.setAttribute(
    "aria-label",
    rows
      .map(
        (r) =>
          dateText(r.start) +
          ": " +
          fmt(r.csat) +
          " from " +
          r.rated +
          " ratings",
      )
      .join("; "),
  );
  function add(tag, attrs, text) {
    const n = document.createElementNS(svg.namespaceURI, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text !== undefined) n.textContent = text;
    svg.append(n);
    return n;
  }
  const x = (i) => 48 + (i * 420) / (rows.length - 1),
    y = (v) => 145 - 1.18 * v;
  for (const v of [0, 50, 100]) {
    add("line", { x1: 38, x2: 477, y1: y(v), y2: y(v), class: "grid" });
    add(
      "text",
      { x: 34, y: y(v) + 4, "text-anchor": "end", class: "axis" },
      v + "%",
    );
  }
  rows.forEach((r, i) => {
    const xx = x(i);
    if (i === 0 || i === rows.length - 1 || rows.length <= 4)
      add(
        "text",
        { x: xx, y: 173, "text-anchor": "middle", class: "axis" },
        dateText(r.start),
      );
    if (r.csat === null) return;
    const yy = y(r.csat);
    if (i && rows[i - 1].csat !== null)
      add("line", {
        x1: x(i - 1),
        y1: y(rows[i - 1].csat),
        x2: xx,
        y2: yy,
        class: "line",
      });
    add("circle", { cx: xx, cy: yy, r: 4, class: "dot" });
    add(
      "text",
      { x: xx, y: yy - 10, class: "point-label", "text-anchor": "middle" },
      Math.round(r.csat) + "%",
    );
  });
  el("trend").replaceChildren(svg);
}

function emptyRow(cols, text) {
  const r = document.createElement("tr"),
    c = make("td", text);
  c.colSpan = cols;
  c.className = "empty";
  r.append(c);
  return r;
}

function render(d) {
  const s = d.summary;
  const startYear = d.start.slice(0, 4),
    endYear = d.end.slice(0, 4);
  set(
    "period",
    dateText(d.start) +
      (startYear !== endYear ? ", " + startYear : "") +
      " – " +
      dateText(d.end) +
      ", " +
      endYear,
  );
  set("csat", fmt(s.csat));
  set("csat-detail", s.satisfied + " positive / " + s.rated + " rated");
  set("response", fmt(s.response_rate));
  set("response-detail", s.rated + " replies / " + s.surveyed + " invited");
  set("invites", fmt(s.invitation_rate));
  set("invites-detail", s.surveyed + " invited / " + s.closed + " closed");
  set("low", s.low);
  set(
    "change",
    d.delta_pp === null
      ? "Comparison unavailable for the preceding period."
      : (d.delta_pp > 0 ? "+" : "") +
          d.delta_pp.toFixed(1) +
          " percentage points vs " +
          dateText(d.previous_start) +
          " – " +
          dateText(d.previous_end) +
          " (" +
          d.previous.rated +
          " ratings).",
  );
  plot(d.trend);
  const topics = d.topics.map((g) => {
    const row = document.createElement("tr"),
      cell = document.createElement("td"),
      btn = make("button", g.topic);
    btn.className = "topic-link";
    btn.onclick = () => {
      el("topic").value = g.topic;
      page = 1;
      refresh();
    };
    cell.append(btn);
    row.append(
      cell,
      make("td", g.rated),
      make("td", fmt(g.csat) + (g.small_sample ? " *" : "")),
      make("td", g.low),
    );
    return row;
  });
  el("topic-rows").replaceChildren(
    ...(topics.length
      ? topics
      : [emptyRow(4, "No tickets match these filters.")]),
  );
  const q = d.queue;
  set("queue-count", q.total + " tickets");
  const tickets = q.tickets.map((t) => {
    const row = document.createElement("tr"),
      id = make("td", t.ticket_id),
      res = make("td", t.resolution_min + " min");
    id.append(make("small", t.topic));
    res.append(make("small", "First reply: " + t.first_reply_min + " min"));
    if (t.reopened) res.append(make("small", "Reopened"));
    const rating = make("td", t.rating + " / 5");
    rating.className = "rating";
    row.append(
      id,
      make("td", t.channel),
      rating,
      res,
      make("td", t.feedback || "No comment supplied"),
    );
    return row;
  });
  el("tickets").replaceChildren(
    ...(tickets.length
      ? tickets
      : [emptyRow(5, "No low-rated tickets in this selection.")]),
  );
  el("prev").disabled = page === 1;
  el("next").disabled = page * q.size >= q.total;
  set(
    "page-info",
    q.total
      ? "Showing " +
          ((page - 1) * q.size + 1) +
          "–" +
          Math.min(page * q.size, q.total) +
          " of " +
          q.total
      : "0 tickets",
  );
}
async function get(path) {
  const r = await fetch(path);
  if (!r.ok) throw Error("Request failed (" + r.status + ")");
  return r.json();
}
async function refresh() {
  const token = ++revision,
    params = new URLSearchParams({ days: el("days").value, page });
  for (const k of ["channel", "topic"])
    if (el(k).value) params.set(k, el(k).value);
  el("results").setAttribute("aria-busy", "true");
  el("prev").disabled = el("next").disabled = true;
  try {
    const data = await get("/api/report?" + params);
    if (token !== revision) return;
    render(data);
    el("results").hidden = false;
    el("error").hidden = true;
  } catch (e) {
    if (token === revision) failure(e);
  } finally {
    if (token === revision) el("results").setAttribute("aria-busy", "false");
  }
}
function failure(e) {
  el("results").hidden = true;
  set("error", "Could not load CRM data. " + e.message);
  el("error").hidden = false;
}
async function start() {
  const options = await get("/api/options");
  set("source", options.source);
  for (const [id, values] of [
    ["channel", options.channels],
    ["topic", options.topics],
  ])
    for (const v of values) el(id).add(new Option(v, v));
  for (const id of ["days", "channel", "topic"])
    el(id).onchange = () => {
      page = 1;
      refresh();
    };
  el("reset").onclick = () => {
    el("days").value = "28";
    el("channel").value = el("topic").value = "";
    page = 1;
    refresh();
  };
  el("prev").onclick = () => {
    page--;
    refresh();
  };
  el("next").onclick = () => {
    page++;
    refresh();
  };
  await refresh();
}
start().catch(failure);
