"use strict";
// Draws what the server computed. No statistics happen here.

const $ = (id) => document.getElementById(id);
const REPLAY = document.querySelector('meta[name="app-mode"]').content === "replay";
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const state = { scenario: "works", analysis: "plain", seed: 0, day: 28 };
let options, evidence, recording, result, latestRequest = 0, playing = 0;

// ---------- data ----------
async function get(path) {
  if (REPLAY && path !== "replay.json") {
    if (!(path in recording.responses)) throw new Error("This recording does not include that experiment.");
    return recording.responses[path];
  }
  const response = await fetch(path);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || `The server answered ${response.status}.`);
  return body;
}

/** Load the chosen experiment, then show it. With `from`, let the days pass from there; `look` is the part to scroll to. */
async function load(from, look) {
  const request = ++latestRequest;
  stop();
  document.body.dataset.state = "loading";
  $("problem").hidden = true;
  $("guide-next").disabled = true;
  try {
    const next = await get(`api/run?scenario=${state.scenario}&seed=${state.seed}`);
    if (request !== latestRequest) return; // a newer choice replaced this one
    result = next;
    if (!(state.analysis in result.analyses)) state.analysis = Object.keys(result.analyses)[0];
    fillAnalyses();
    render();
    if (look) bringIntoView(look);
    if (from) await play(from, state.day);
    if (request !== latestRequest) return;
    document.body.dataset.state = "ready";
  } catch (problem) {
    if (request !== latestRequest) return;
    document.body.dataset.state = "error";
    $("problem").textContent = `${problem.message} Choose an experiment again, or restart with "make demo" if this continues.`;
    $("problem").hidden = false;
  }
  $("guide-next").disabled = false;
}

// ---------- text ----------
const whole = (value) => Math.round(value).toLocaleString("en-US");
const isRatio = () => result.unit === "clicks per session";
const amount = (value) => {
  const shown = isRatio() ? (value * 100).toFixed(1) : value.toFixed(2);
  return (Number(shown) > 0 ? "+" : "") + shown.replace(/^-(0\.0+)$/, "$1").replace("-", "−");
};
const units = () => (isRatio() ? "clicks per 100 sessions" : "minutes per user");
const percent = (value) => `${(value * 100).toFixed(value < 0.1 ? 1 : 0)}%`;
const chosen = () => result.analyses[state.analysis];
const ready = (day) => result.control[day - 1] + result.treatment[day - 1] >= result.first_look;
const reached = (day) => day !== null && day <= state.day;

function between(half) {
  const middle = chosen().effect[state.day - 1], width = half[state.day - 1];
  return width === null ? "not yet" : `${amount(middle - width)} to ${amount(middle + width)}`;
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// ---------- decision ----------
function decision() {
  const word = chosen().verdict[state.day - 1], day = chosen().day_valid_stops;
  if (reached(result.day_split_alarm)) {
    return ["no", "✕ Do not use this result", "The split alarm rang: users are missing from one arm. Whatever the intervals say, the arms can no longer be compared. Find the bug and start again."];
  }
  if (state.analysis === "cuped" && reached(result.day_covariate_alarm)) {
    return ["no", "✕ Do not use this adjustment", "The \"past\" behaviour differs between the arms, so the page has probably changed it. Adjusting by it removes part of the real effect. Use the plain difference."];
  }
  if (word === "too early") return ["wait", "● Too early", `No decision before ${whole(result.first_look)} users.`];
  if (word === "keep running") return ["wait", "● Keep running", "The always-valid interval still includes zero. Looking again tomorrow is safe."];
  if (word === "no clear difference") return ["wait", "● No clear difference", "The planned end. The always-valid interval never excluded zero."];
  const up = word === "better", when = state.day === day ? "The always-valid interval excludes zero." : `You could have stopped on day ${day}. The later days are shown only for comparison.`;
  return [up ? "yes" : "no", up ? "▲ Stop: the new page is better" : "▼ Stop: the new page is worse", when];
}

function events() {
  const a = chosen(), truth = result.true_effect, list = [];
  const real = (day) => {
    const up = a.effect[day - 1] > 0;
    return truth === 0 ? "This is a false alarm." : up === truth > 0 ? "The effect is real." : "But it points the wrong way.";
  };
  if (a.day_peeking_stops) list.push([a.day_peeking_stops, `The ordinary interval excludes zero. ${truth === 0 ? "Stopping here would be a false alarm." : "But it allows only one look, at the end."}`]);
  if (a.day_valid_stops) list.push([a.day_valid_stops, `The always-valid interval excludes zero. ${real(a.day_valid_stops)}`]);
  if (result.day_split_alarm) list.push([result.day_split_alarm, "The split alarm rings: users are missing."]);
  if (result.day_covariate_alarm && state.analysis === "cuped") list.push([result.day_covariate_alarm, "Past behaviour differs between the arms. It should not."]);
  list.push([result.control.length, `The planned end. One ordinary look today: ${a.fixed_at_the_end ? "excludes" : "includes"} zero.`]);
  return list.sort((x, y) => x[0] - y[0]);
}

function repeats() {
  const all = evidence.repeated, here = all.scenarios[state.scenario], a = here.analyses[state.analysis];
  const parts = [`This run was picked as a clear example. In ${whole(all.runs)} other runs of this experiment and analysis, the ordinary interval excluded zero on some evening in ${percent(a.peeking_stops.rate)}, and at a single look at the end in ${percent(a.one_look_at_the_end.rate)}.`,
    `The always-valid interval excluded it in ${percent(a.valid_stops.rate)}${a.valid_day ? `, half of all runs by day ${a.valid_day}` : ""}.`];
  if (here.split_alarm.rate > 0.5) parts.push(`The split alarm rang in ${percent(here.split_alarm.rate)}, half of all runs by day ${here.split_day}.`);
  if (state.analysis === "cuped" && here.covariate_alarm.rate > 0.5) parts.push(`The past-behaviour alarm rang in ${percent(here.covariate_alarm.rate)}.`);
  return parts.join(" ");
}

// ---------- page ----------
function render() {
  $("lesson").textContent = `${result.lesson} Plan: ${result.control.length} days, ${whole(result.users_per_day)} new users a day, split 50/50.`
    + (result.smallest_effect ? ` One look at the end would find an effect of ${result.smallest_effect.toFixed(2)} minutes 80% of the time.` : "");
  $("chart-title").textContent = `Effect of the new page, in ${units()}`;
  $("truth-key").textContent = result.true_effect === 0 ? "True effect: zero" : "True effect";
  $("repeats").textContent = repeats();
  renderTable();
  renderDay();
}

function renderDay() {
  const i = state.day - 1, a = chosen(), [tone, title, reason] = decision();
  $("day").value = state.day;
  $("day-text").textContent = state.day;
  $("day").setAttribute("aria-valuetext", `Day ${state.day}: ${title}`);
  $("verdict").textContent = title;
  $("verdict-short").textContent = `Day ${state.day}: ${title}`;
  $("verdict").dataset.tone = $("verdict-short").dataset.tone = tone;
  $("reason").textContent = reason;
  const users = result.control[i] + result.treatment[i];
  const facts = [
    ["Always-valid interval", ready(state.day) ? between(a.valid) : "not yet"],
    ["Ordinary interval", ready(state.day) ? between(a.fixed) : "not yet"],
    ["True effect", `${amount(result.true_effect)} ${units()} (simulated)`],
    ["Users", `${whole(result.control[i])} control, ${whole(result.treatment[i])} new page (${(100 * result.treatment[i] / users).toFixed(1)}%)`],
    ["Split check", reached(result.day_split_alarm) ? `✕ Alarm since day ${result.day_split_alarm}` : "✓ No sign of missing users"],
  ];
  if (state.analysis === "cuped") facts.push(["Past behaviour", reached(result.day_covariate_alarm) ? `✕ Differs since day ${result.day_covariate_alarm}` : "✓ No sign of a difference"]);
  $("facts").replaceChildren(...facts.map(([name, value]) => {
    const row = element("div");
    row.append(element("dt", name), element("dd", value));
    return row;
  }));
  const seen = events().filter(([day]) => day <= state.day);
  $("log").replaceChildren(...(seen.length ? seen : [["", "Nothing to report yet."]]).map(([day, text]) => {
    const row = element("li");
    row.append(element("b", day && `Day ${day}`), element("span", text));
    return row;
  }));
  drawEffect();
  drawSplit();
}

function renderTable() {
  const a = chosen(), head = element("tr"), body = element("tbody"), top = element("thead");
  head.append(...["Day", "Control", "New page", "Estimate", "Ordinary ±", "Always-valid ±", "Decision rule", "Split evidence"].map((text) => element("th", text)));
  top.append(head);
  const size = (value) => (value === null ? "" : amount(value).replace("+", ""));
  const odds = (value) => (value >= 1e4 ? "over 10,000" : value >= 0.01 ? value.toFixed(2) : "under 0.01");
  a.effect.forEach((effect, i) => {
    const row = element("tr");
    row.append(...[i + 1, whole(result.control[i]), whole(result.treatment[i]), amount(effect), size(a.fixed[i]), size(a.valid[i]),
      a.verdict[i], odds(result.split_evidence[i])].map((text) => element("td", text)));
    body.append(row);
  });
  $("table").replaceChildren(top, body);
}

function renderEvidence() {
  const { groups, target, simulations } = evidence.calibration, end = 0.45, place = (value) => `${Math.min(100, 100 * value / end)}%`;
  $("evidence-note").textContent = `Share of simulated experiments, at least ${whole(simulations)} per row, that claimed an effect although there was none. The red line is the promised ${percent(target).replace(".0", "")}. The bar through each dot is its 95% simulation error. Saved results from make bench.`;
  $("calibration").replaceChildren(...groups.map(({ title, rows }) => {
    const box = element("div");
    box.append(element("h3", title), ...rows.map(({ label, rate, low, high }) => {
      const row = element("div", undefined, low > target ? "rate over" : "rate"), track = element("div", undefined, "track");
      const [line, bar, dot] = [element("u"), element("i"), element("s")];
      line.style.left = place(target);
      bar.style.left = place(low);
      bar.style.width = place(high - low);
      dot.style.left = place(rate);
      track.append(line, bar, dot);
      row.append(element("span", label), element("b", `${low > target ? "✕ " : ""}${percent(rate)}`), track);
      return row;
    }));
    return box;
  }));
}

// ---------- charts ----------
const LEFT = 46, RIGHT = 14, TOP = 12, BOTTOM = 22;

function svg(tag, attributes, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function niceStep(span) {
  const rough = span / 5, power = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 5, 10].map((m) => m * power).find((step) => step >= rough);
}

function frame(holder, height, low, high, ticks, name) {
  const width = Math.max(260, holder.clientWidth), days = result.control.length;
  const x = (day) => LEFT + (width - LEFT - RIGHT) * (day - 1) / (days - 1);
  const y = (value) => TOP + (height - TOP - BOTTOM) * (high - value) / (high - low);
  const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": name });
  for (const [value, label] of ticks) {
    root.append(svg("line", { x1: LEFT, x2: width - RIGHT, y1: y(value), y2: y(value), class: "grid" }),
      svg("text", { x: LEFT - 6, y: y(value) + 4, "text-anchor": "end" }, label));
  }
  for (const day of [1, 7, 14, 21, 28]) {
    root.append(svg("text", { x: x(day), y: height - 5, "text-anchor": day === days ? "end" : "middle" }, day === 1 ? "Day 1" : day));
  }
  const clip = `clip-${holder.id}`, inner = svg("g", { "clip-path": `url(#${clip})` }), box = svg("clipPath", { id: clip });
  box.append(svg("rect", { x: LEFT, y: TOP - 4, width: width - LEFT - RIGHT + 8, height: height - TOP - BOTTOM + 8 }));
  root.append(box, inner);
  holder.replaceChildren(root);
  const path = (points) => "M" + points.map(([day, value]) => `${x(day)},${y(value)}`).join("L");
  return { x, y, root, width,
    line: (points, kind) => points.length && inner.append(svg("path", { d: path(points), class: `line ${kind}` })),
    area: (upper, lower, kind) => upper.length && inner.append(svg("path", { d: `${path([...upper, ...lower.toReversed()])}Z`, class: `area ${kind}` })),
    dot: (day, value, kind) => root.append(svg("circle", { cx: x(day), cy: y(Math.min(high, Math.max(low, value))), r: 6, class: `dot ${kind}` })),
    now: () => root.append(svg("line", { x1: x(state.day), x2: x(state.day), y1: TOP, y2: height - BOTTOM, class: "now" })) };
}

/** Points for every day so far. Nothing is drawn before the first look or after the chosen day. */
function series(value) {
  return result.control.map((_, i) => [i + 1, i]).filter(([day]) => ready(day) && day <= state.day).map(([day, i]) => [day, value(i)]);
}

function drawEffect() {
  const a = chosen(), truth = result.true_effect, all = [0, truth];
  a.effect.forEach((middle, i) => { if (i >= 3 && a.valid[i] !== null) all.push(middle - a.valid[i], middle + a.valid[i]); });
  const step = niceStep(Math.max(...all) - Math.min(...all)), low = Math.floor(Math.min(...all) / step) * step, high = Math.ceil(Math.max(...all) / step) * step;
  const ticks = [];
  for (let value = low; value <= high + step / 2; value += step) ticks.push([value, isRatio() ? (value * 100).toFixed(1).replace("-", "−") : value.toFixed(1).replace("-", "−")]);
  const plot = frame($("effect-plot"), 330, low, high, ticks,
    `Day ${state.day}. ${decision()[1]}. Always-valid interval ${between(a.valid)}, ordinary interval ${between(a.fixed)}, in ${units()}.`);
  const upper = series((i) => a.effect[i] + a.valid[i]), lower = series((i) => a.effect[i] - a.valid[i]);
  plot.area(upper, lower, "valid");
  plot.root.append(svg("line", { x1: LEFT, x2: plot.width - RIGHT, y1: plot.y(0), y2: plot.y(0), class: "zero" }));
  plot.line([[1, truth], [result.control.length, truth]], "truth");
  plot.now();
  plot.line(upper, "valid");
  plot.line(lower, "valid");
  plot.line(series((i) => a.effect[i] + a.fixed[i]), "fixed");
  plot.line(series((i) => a.effect[i] - a.fixed[i]), "fixed");
  plot.line(series((i) => a.effect[i]), "effect");
  const flag = (day, half, kind) => {
    if (!reached(day)) return;
    const middle = a.effect[day - 1], edge = middle - Math.sign(middle) * half[day - 1];
    plot.dot(day, edge, kind);
    const below = middle > 0; // write on the side away from the band
    plot.root.append(svg("text", { x: plot.x(day), y: plot.y(edge) + (below ? 22 : -13), "text-anchor": "middle" }, `day ${day}`));
  };
  flag(a.day_peeking_stops, a.fixed, "fixed");
  flag(a.day_valid_stops, a.valid, "valid");
  if (ready(state.day)) plot.dot(state.day, a.effect[state.day - 1], "effect");
}

function drawSplit() {
  const log = (value) => Math.min(6, Math.max(-2, Math.log10(value))), limit = Math.log10(result.split_limit), values = result.split_evidence;
  const plot = frame($("split-plot"), 120, -2, 6, [[0, "1"], [3, "1,000"], [6, "10⁶"]],
    `Evidence of missing users on day ${state.day}: ${values[state.day - 1].toPrecision(2)} to 1. The alarm is at 1,000 to 1.`);
  plot.line([[1, limit], [values.length, limit]], "alarm");
  plot.root.append(svg("text", { x: LEFT + 6, y: plot.y(limit) - 5 }, "Alarm"));
  plot.now();
  plot.line(values.slice(0, state.day).map((value, i) => [i + 1, log(value)]), "effect");
  if (reached(result.day_split_alarm)) plot.dot(result.day_split_alarm, log(values[result.day_split_alarm - 1]), "alarm");
  plot.dot(state.day, log(values[state.day - 1]), "effect");
}

// ---------- time ----------
function setDay(day) {
  state.day = Math.min(result.control.length, Math.max(1, day));
  renderDay();
}

function stop() {
  playing++;
  $("play").textContent = "Play";
}

/** Let the evenings pass one by one. Anyone who prefers less motion gets the last one at once. */
async function play(from, to) {
  stop();
  const mine = playing;
  if (calm.matches) return setDay(to);
  $("play").textContent = "Pause";
  for (let day = from; day <= to; day++) {
    setDay(day);
    await new Promise((done) => setTimeout(done, 90));
    if (mine !== playing) return;
  }
  stop();
}

// ---------- guided demo ----------
const STEPS = [
  { set: { scenario: "works", analysis: "plain", day: 6 }, from: 1, look: "run", title: "Someone will look before the end",
    text: "Half the users get a new page. The dashed interval is the ordinary one: it is honest for one look at the end. The blue one is wider, because it must stay honest however often you look. Both start wide and shrink." },
  { set: { scenario: "works", analysis: "plain", day: 15 }, from: 6, look: "run", title: "Stop early, safely",
    text: "On day 15 the blue interval leaves zero. The experiment can stop, 13 days before its planned end. The true effect is 0.6 minutes, which we know only because the users are simulated." },
  { set: { scenario: "nothing", analysis: "plain", day: 10 }, from: 1, look: "run", title: "A win that is not there",
    text: "This page changes nothing. Yet from day 8 the ordinary interval lies above zero. A team that checks every evening would celebrate and ship it. The blue interval says keep running." },
  { set: { scenario: "nothing", analysis: "plain", day: 28 }, from: 10, look: "run", title: "The win fades",
    text: "By day 13 it is gone. The ordinary interval broke its promise because it was read 28 times, not once. Under \"Not just this run\" you see how often that happens." },
  { set: { scenario: "small", analysis: "cuped", day: 15 }, from: 1, look: "run", title: "Use what you already knew",
    text: "A smaller effect. CUPED subtracts what each user's past behaviour predicts, so less noise is left. It decides on day 15. Switch the analysis to the plain difference: that never decides in this run." },
  { set: { scenario: "leak", analysis: "cuped", day: 28 }, from: 1, look: "run", title: "Refused: the past was not the past",
    text: "Here the \"past\" numbers were collected after the start, so the page changed them. The adjusted estimate says worse. The truth is better. The check on past behaviour catches it on day 2." },
  { set: { scenario: "lost", analysis: "plain", day: 18 }, from: 1, look: "run", title: "Refused: users are missing",
    text: "The new page loses some light viewers, so the remaining ones look better. Even the blue interval is fooled on day 18. The split alarm rang on day 9. An interval cannot protect you from broken data." },
  { set: { scenario: "nothing", analysis: "plain", day: 28 }, look: "evidence", title: "Do not trust the formulas. Count.",
    text: "Each row is thousands of experiments where nothing changed. Watching breaks the ordinary interval and not the always-valid one. But with very skewed spending and only 10% treated, both fail. That is a real limit." },
];
let step = 0;

function showStep(index) {
  step = index;
  const { set, from, look, title, text } = STEPS[index];
  Object.assign(state, set, { seed: options.scenarios.find((s) => s.id === set.scenario).seed });
  const last = state.day;
  if (from && !calm.matches) state.day = from;
  $("guide").hidden = false;
  $("guide-count").textContent = `${REPLAY ? "Recorded replay. " : ""}Step ${index + 1} of ${STEPS.length}`;
  $("guide-title").textContent = title;
  $("guide-text").textContent = text;
  $("guide-next").textContent = index + 1 < STEPS.length ? "Next" : "Finish";
  $("scenario").value = state.scenario;
  $("guide-title").focus({ preventScroll: true });
  state.day = last;
  return load(from, look);
}

function bringIntoView(id) {
  const top = $(id).getBoundingClientRect().top + scrollY - (REPLAY ? $("replay-notice").offsetHeight : 0) - 8;
  scrollTo({ top, behavior: calm.matches ? "auto" : "smooth" });
}

function closeGuide() {
  $("guide").hidden = true;
  $("guide-start").focus();
}

// ---------- controls ----------
function choices(items) {
  return items.map(([value, text]) => {
    const node = element("option", text);
    node.value = value;
    return node;
  });
}

function fillAnalyses() {
  $("analysis").replaceChildren(...choices(Object.entries(result.analyses).map(([key, a]) => [key, a.title])));
  $("analysis").value = state.analysis;
}

function listen() {
  $("controls").addEventListener("submit", (event) => event.preventDefault());
  $("scenario").addEventListener("change", (event) => {
    state.scenario = event.target.value;
    state.seed = options.scenarios.find((s) => s.id === state.scenario).seed;
    load();
  });
  $("analysis").addEventListener("change", (event) => { state.analysis = event.target.value; if (result) render(); });
  $("redraw").addEventListener("click", () => { state.seed = (state.seed + 1) % (options.max_seed + 1); load(); });
  $("day").addEventListener("input", (event) => { if (result) { stop(); setDay(Number(event.target.value)); } });
  $("play").addEventListener("click", () => {
    if (!result) return;
    if ($("play").textContent === "Pause") return stop();
    play(state.day === result.control.length ? 1 : state.day, result.control.length);
  });
  $("guide-start").addEventListener("click", () => showStep(0));
  $("guide-next").addEventListener("click", () => (step + 1 < STEPS.length ? showStep(step + 1) : closeGuide()));
  $("guide-close").addEventListener("click", closeGuide);
  for (const plot of document.querySelectorAll(".plot")) {
    const move = (event) => {
      if (!result || document.body.dataset.state !== "ready") return;
      const box = plot.getBoundingClientRect(), share = (event.clientX - box.left - LEFT) / (box.width - LEFT - RIGHT);
      stop();
      setDay(1 + Math.round(share * (result.control.length - 1)));
    };
    plot.addEventListener("pointerdown", move);
    plot.addEventListener("pointermove", (event) => { if (event.buttons) move(event); });
  }
  addEventListener("resize", () => { if (result) renderDay(); });
}

async function main() {
  if (REPLAY) {
    recording = await get("replay.json");
    $("replay-notice").textContent = `Recorded replay: saved results from ${recording.recorded_at.slice(0, 10)}, nothing is computed here. The day slider works.`;
    $("redraw").disabled = true;
    $("redraw").title = "Not available in the recording. Run the app to draw new users.";
  }
  [options, evidence] = await Promise.all([get("api/options"), get("api/evidence")]);
  $("scenario").replaceChildren(...choices(options.scenarios.map((s) => [s.id, s.title])));
  $("scenario").value = state.scenario;
  state.seed = options.scenarios.find((s) => s.id === state.scenario).seed;
  renderEvidence();
  listen();
  await load();
}

main().catch((problem) => {
  document.body.dataset.state = "error";
  $("problem").textContent = `The demo could not start: ${problem.message} Reload the page, or run "make demo" again.`;
  $("problem").hidden = false;
});
