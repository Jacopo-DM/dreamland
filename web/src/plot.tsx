// A plot of measured numbers, drawn by uPlot, with a menu that changes how it is shown.

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import uPlot from "uplot";

import { automatic, type Bounds, digits, ends, FULL, isNarrow, isRound, logTicks, misfit, usable } from "./axes";
import { dash, figureSvg, FONT, INK, isPaper, legend, missing, PAPER, type Paper, points, PRINTED } from "./figure";
import { PopupView, Problem } from "./inputs";
import { csv, SaveMenu } from "./save";
import { readLook, readSize, settings, subscribeLook } from "./store";
import { type Plot, type PlotLine, type Scale } from "./types";

/** What the user changed in the menu. What is not here comes from the app. A zoom by dragging is not kept. */
interface Changes {
    scale?: Scale;
    x?: Bounds;
    y?: Bounds;
    colours?: Record<string, string>;
    paper?: Paper;
}

interface Shown {
    scale: Scale;
    x: Bounds;
    y: Bounds;
    colours: Record<string, string>;
}

// Drawn like the icon of the look's switch, because a text ⚙ is small and sits on the line of the text.
const GEAR = (
    <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M19.03 10.43 L21.39 10.58 L21.39 13.42 L19.03 13.57 L18.08 15.86 L19.65 17.64 L17.64 19.65 L15.86 18.08 L13.57 19.03 L13.42 21.39 L10.58 21.39 L10.43 19.03 L8.14 18.08 L6.36 19.65 L4.35 17.64 L5.92 15.86 L4.97 13.57 L2.61 13.42 L2.61 10.58 L4.97 10.43 L5.92 8.14 L4.35 6.36 L6.36 4.35 L8.14 5.92 L10.43 4.97 L10.58 2.61 L13.42 2.61 L13.57 4.97 L15.86 5.92 L17.64 4.35 L19.65 6.36 L18.08 8.14Z" />
        <circle cx="12" cy="12" r="3" />
    </svg>
);

const ACCENTS = ["purple", "gold", "ruby", "blue", "emerald"] as const;
type Accent = (typeof ACCENTS)[number];

// purple is the look's own accent, so its variable has another name.
const variable = (accent: string) => (accent === "purple" ? "--accent-bright" : `--${accent}-bright`);

// Every app has the same address, so each keeps its plots under its own name.
const changesKey = (label: string) => `dreamland-plot:${document.documentElement.dataset.app}:${label}`;

/** The kept changes, or null if they could not be read, which also deletes them. */
function readChanges(label: string): Changes | null {
    const kept = settings.getItem(changesKey(label));
    if (kept === null) return {};
    let read: unknown = null;
    try {
        read = JSON.parse(kept);
    } catch (error) {
        if (!(error instanceof SyntaxError)) throw error;
    }
    if (isChanges(read)) return read;
    settings.removeItem(changesKey(label));
    return null;
}

// The glow and the bands add to a colour as six-digit hex, which is also what the colour picker gives.
const HEX = /^#[0-9a-f]{6}$/i;

/** A colour of the look as six-digit hex, because a look can write it in any way that CSS knows, such as oklch(). */
function hex(colour: string): string {
    if (HEX.test(colour)) return colour;
    const pen = new OffscreenCanvas(1, 1).getContext("2d")!;
    pen.fillStyle = colour;
    pen.fillRect(0, 0, 1, 1);
    return `#${[...pen.getImageData(0, 0, 1, 1).data.slice(0, 3)].map((part) => part.toString(16).padStart(2, "0")).join("")}`;
}

// A swatch keeps its accent's name, so that the colour follows the look and prints as the accent.
const isAccent = (colour: string): colour is Accent => (ACCENTS as readonly string[]).includes(colour);

function isChanges(read: unknown): read is Changes {
    if (typeof read !== "object" || read === null || Array.isArray(read)) return false;
    const { scale, x, y, colours, paper, ...rest } = read as Record<string, unknown>;
    const bounds = (value: unknown) =>
        value === undefined || (Array.isArray(value) && value.length === 2 && value.every((end) => end === null || typeof end === "number"));
    return Object.keys(rest).length === 0
        && (scale === undefined || scale === "linear" || scale === "log" || scale === "symlog")
        && bounds(x) && bounds(y) && (paper === undefined || isPaper(paper))
        && (colours === undefined || (typeof colours === "object" && colours !== null && !Array.isArray(colours)
            && Object.values(colours).every((colour) => typeof colour === "string" && (HEX.test(colour) || isAccent(colour)))));
}

function writeChanges(label: string, changes: Changes) {
    if (Object.values(changes).every((value) => value === undefined)) settings.removeItem(changesKey(label));
    else settings.setItem(changesKey(label), JSON.stringify(changes));
}

function short(value: number, most: number): string {
    return new Intl.NumberFormat("en", { maximumSignificantDigits: most }).format(value);
}

/** A value of an axis as text, as exact as the part of the axis that shows. */
function reading(drawn: uPlot, axis: "x" | "y", value: number): string {
    const { min, max } = drawn.scales[axis]!;
    return short(value, digits(value, min!, max!));
}

/** The data in the order of uPlot's series: x, then each line followed by the two edges of its band. On screen, the glow comes first. */
function columns(part: Plot, paper: boolean): uPlot.AlignedData {
    const glow = paper || part.lines.length === 0 ? [] : [part.lines[0]!.values];
    return [part.x, ...glow, ...part.lines.flatMap((line) => [line.values, ...(line.band ?? [])])];
}

interface Style {
    text: string;
    grid: string;
    // The colour of the X that marks a missing value.
    gap: string;
    font: number;
    paper: boolean;
}

function options(part: Plot, shown: Shown, colour: (line: PlotLine) => string, style: Style, size: [number, number], newest = () => part): uPlot.Options {
    const font = `${style.font}px ${style.paper ? FONT : "system-ui, -apple-system, sans-serif"}`;
    const log = shown.scale === "log";
    const axis = (name: "x" | "y", label: string, space: number, high: number): uPlot.Axis => ({
        stroke: style.text, font, labelFont: font, label: style.paper ? label : undefined, labelSize: style.paper ? style.font * 1.8 : 0,
        grid: { stroke: style.grid, width: 1 }, ticks: { stroke: style.grid, width: 1 },
        // Long numbers beside each other need more room, here for up to two decimals.
        space: (_, __, low, high) => style.font * (name === "y" ? space : Math.max(space, 0.6 * (3 + Math.max(...[low, high].map((end) => short(Math.round(end), FULL).length))))),
        // The numbers beside the y axis can be long, such as 1,000.5.
        size: (_, labels: string[] | null) => {
            const longest = name === "y" && labels !== null ? Math.max(0, ...labels.map((label) => label.length)) : 0;
            return style.font * Math.max(high, longest * 0.6 + 1.5);
        },
        ...(name === "y" && log ? { splits: (_: uPlot, __: number, low: number, high: number) => logTicks(low, high) } : {}),
        // uPlot's types leave it out, but it gives null for a tick that it wants no label on, such as most of those on a log axis.
        values: (drawn, ticks) => {
            const { min, max } = drawn.scales[name]!;
            // The lines of a linear axis are at round numbers, so each number fits in full.
            if (name === "x" || shown.scale === "linear") return ticks.map((tick: number | null) => (tick === null ? "" : short(tick, FULL)));
            // uPlot would label only 1, 2 and 5 times a power of 10, of which a narrow range has too few.
            if (log && isNarrow(min!, max!)) return logTicks(min!, max!).map((tick) => short(tick, FULL));
            return ticks.map((tick: number | null) => (tick === null || (log && !isRound(tick)) ? "" : reading(drawn, "y", tick)));
        },
    });
    const series: uPlot.Series[] = [{ label: part.x_label === "" ? "x" : part.x_label, value: (drawn, value) => (value === null ? "" : reading(drawn, "x", value)) }];
    const bands: uPlot.Band[] = [];
    // Series that only draw, and that the legend leaves out.
    const unnamed = { class: "unnamed", points: { show: false } };
    for (const [number, line] of part.lines.entries()) {
        // The main line glows, as in DESIGN.md, from a wide faint copy under it.
        if (number === 0 && !style.paper) series.push({ ...unnamed, label: "glow", stroke: `${colour(line)}40`, width: 8 });
        const index = series.length;
        const width = style.paper ? style.font / 7 : 2;
        series.push({
            label: line.name, stroke: colour(line), width, dash: dash(number).map((step) => step * width),
            // A value between two missing ones has no line, so it gets a dot.
            points: { show: false, filter: alone, size: 3 * width, width: 0, fill: colour(line) },
            value: (drawn, value) => (value === null ? "" : reading(drawn, "y", value)),
        });
        if (line.band !== null) {
            series.push({ ...unnamed, label: "low", stroke: "transparent" }, { ...unnamed, label: "high", stroke: "transparent" });
            bands.push({ series: [index + 2, index + 1], fill: `${colour(line)}2e` });
        }
    }
    // uPlot gives null where there is no value, which its types leave out for what it takes back.
    const range = (axis: "x" | "y", wanted: Bounds) => (_: uPlot, low: number | null, high: number | null) =>
        ends(usable(wanted, axis === "y" && log), [low, high], automatic(axis, low, high, log)) as uPlot.Range.MinMax;
    const marks = series.map((one) => (typeof one.stroke === "string" ? marker(one.stroke, one.dash ?? []) : ""));
    return {
        width: size[0], height: size[1], series, bands,
        scales: {
            x: { time: false, range: range("x", shown.x) },
            y: { distr: DISTRIBUTION[shown.scale], log: 10, asinh: 1, range: range("y", shown.y) },
        },
        axes: [axis("x", part.x_label, 6, 3), axis("y", part.y_label, 3, 4)],
        hooks: { draw: [(drawn) => markGaps(drawn, newest(), style)] },
        // uPlot turns each stroke into a function, so the marks read the colours from here.
        legend: { show: !style.paper, markers: { width: 0, fill: (_, index) => marks[index]! } },
        cursor: { show: !style.paper, drag: { x: true, y: false, setScale: false }, points: { size: 8 } },
    };
}

// uPlot's numbers for the spacing of an axis. Its symlog is the inverse hyperbolic sine, which is linear near 0.
const DISTRIBUTION = { linear: 1, log: 3, symlog: 4 } as const;

/** The places of a series' values that have no value on either side, or null if there are none. */
function alone(drawn: uPlot, series: number): number[] | null {
    const values = drawn.data[series]!;
    const found = [...values.keys()].filter((at) => values[at] !== null && (values[at - 1] ?? null) === null && (values[at + 1] ?? null) === null);
    return found.length === 0 ? null : found;
}

/** The lines that have a band, which the footer names with what each band shows. */
function banded(part: Plot): PlotLine[] {
    return part.lines.filter((line) => line.band !== null);
}

/** The fill of a legend's mark: the line's colour, dashed as the line is. */
function marker(colour: string, steps: number[]): string {
    if (steps.length === 0) return colour;
    let at = 0;
    const stops = steps.map((step, index) => {
        const stop = `${index % 2 === 0 ? colour : "transparent"} ${at}px ${at + step}px`;
        at += step;
        return stop;
    });
    return `repeating-linear-gradient(90deg, ${stops.join(", ")})`;
}

/** Each value of a line in the order of uPlot's series, with its band. */
const readings = (line: PlotLine) => [line.values, ...(line.band ?? [])];

/** Whether every value is above 0, so that a log scale can show it. */
const positive = (part: Plot) => part.lines.every((line) => readings(line).every((values) => values.every((value) => value === null || value > 0)));

/** The lowest and the highest value that a plot has on an axis, or null if it has none. On the y axis, only those that the x axis shows. */
function extent(part: Plot, axis: "x" | "y", x: Bounds): Bounds {
    const first = part.x[0] ?? null;
    const last = part.x.at(-1) ?? null;
    if (axis === "x") return [first, last];
    const [from, to] = ends(x, [first, last], [first, last]);
    const values = part.lines.flatMap(readings).flatMap((column) => column.filter((value, index) => value !== null && part.x[index]! >= from! && part.x[index]! <= to!));
    return values.reduce<Bounds>(([low, high], value) => [Math.min(low ?? value!, value!), Math.max(high ?? value!, value!)], [null, null]);
}

/** A red X where a line misses a value, so that a gap is not missed. */
function markGaps(drawn: uPlot, part: Plot, style: Style) {
    const { ctx } = drawn;
    const arm = (style.paper ? style.font / 3 : 4) * devicePixelRatio;
    ctx.save();
    // A gap outside a zoom would otherwise be drawn over the axes.
    ctx.beginPath();
    ctx.rect(drawn.bbox.left, drawn.bbox.top, drawn.bbox.width, drawn.bbox.height);
    ctx.clip();
    ctx.strokeStyle = style.gap;
    ctx.lineWidth = arm / 2;
    for (const line of part.lines) {
        for (const [index, near] of missing(part, line)) {
            const x = drawn.valToPos(part.x[index]!, "x", true);
            const y = near === null ? drawn.bbox.top + drawn.bbox.height / 2 : drawn.valToPos(near, "y", true);
            ctx.beginPath();
            ctx.moveTo(x - arm, y - arm);
            ctx.lineTo(x + arm, y + arm);
            ctx.moveTo(x + arm, y - arm);
            ctx.lineTo(x - arm, y + arm);
            ctx.stroke();
        }
    }
    ctx.restore();
}

export function PlotView({ part }: { part: Plot }) {
    const box = useRef<HTMLDivElement>(null);
    const chart = useRef<uPlot | null>(null);
    // The chart outlives the values that it was made with.
    const latest = useRef(part);
    latest.current = part;
    const [kept] = useState(() => readChanges(part.label));
    const [changes, setChanges] = useState<Changes>(kept ?? {});
    const [problem, setProblem] = useState(kept === null
        ? "The changes that this browser kept for this plot could not be read, so they were deleted. The plot shows the app's settings."
        : "");
    // A zoom by dragging lasts until a reload, so that a live plot shows its new values again.
    const [zoom, setZoom] = useState<Bounds | null>(null);
    // Counts the changes that did not come from typing, so the menu's fields show them.
    const [version, setVersion] = useState(0);
    // The figure is drawn only while the save menu is open.
    const [saving, setSaving] = useState(false);
    // The colours of the look, read again when the user changes it.
    const look = useSyncExternalStore(subscribeLook, () => `${readLook()} ${readSize()}`);
    const themed = (accent: string) => hex(getComputedStyle(box.current ?? document.documentElement).getPropertyValue(variable(accent)).trim());
    const named = (line: PlotLine, index: number) => line.colour ?? ACCENTS[index % ACCENTS.length]!;
    const scale = changes.scale ?? part.scale;
    const shown: Shown = {
        // Values can fall to 0 or less while a run goes on, and a log axis cannot show them.
        scale: scale === "log" && !positive(part) ? "linear" : scale,
        x: zoom ?? changes.x ?? part.x_range,
        y: changes.y ?? part.y_range,
        colours: Object.fromEntries(part.lines.map((line, index) => {
            const kept = changes.colours?.[line.name] ?? named(line, index);
            return [line.name, isAccent(kept) ? themed(kept) : kept];
        })),
    };
    // What the menu's fields show: the bounds without the zoom.
    const limits = { x: changes.x ?? part.x_range, y: shown.y };
    const change = (more: Changes, typed = false) => {
        // Typed bounds would not show under a zoom.
        if ("x" in more) setZoom(null);
        const next = { ...changes, ...more };
        writeChanges(part.label, next);
        setChanges(next);
        if (!typed) setVersion((count) => count + 1);
    };
    const colour = (line: PlotLine) => shown.colours[line.name]!;
    // On paper an accent, also one picked in the menu, has its printed colour. A colour that the user typed stays as typed.
    const paperColours = Object.fromEntries(part.lines.map((line, index) => {
        const kept = changes.colours?.[line.name] ?? named(line, index);
        return [line.name, isAccent(kept) ? PRINTED[kept] : kept];
    }));
    // Only this line's colour, so that the others still follow the look.
    const pick = (line: PlotLine, colour: string, typed = false) => change({ colours: { ...changes.colours, [line.name]: colour } }, typed);
    const printed = (line: PlotLine) => paperColours[line.name]!;
    const reset = () => {
        writeChanges(part.label, {});
        setChanges({});
        setZoom(null);
        // So that the fields of both menus show the app's settings.
        setVersion((count) => count + 1);
    };
    // What needs a new chart: anything but the values and the bounds.
    const shape = JSON.stringify([part.lines.map((line) => [line.name, line.band !== null]), part.x_label, part.y_label, shown.scale, shown.colours, look]);

    useEffect(() => {
        const element = box.current!;
        const text = getComputedStyle(element).getPropertyValue("--muted").trim();
        const grid = getComputedStyle(element).getPropertyValue("--edge").trim();
        const style = { text, grid, gap: themed("ruby"), font: 11 * Math.max(1, readSize() / 14), paper: false };
        const made = new uPlot(options(part, shown, colour, style, [element.clientWidth, 260], () => latest.current), columns(part, false), element);
        element.style.minHeight = "";
        made.over.addEventListener("dblclick", () => setZoom(null));
        made.hooks.setSelect = [(drawn) => {
            const { left, width } = drawn.select;
            const at = (position: number) => Number(drawn.posToVal(position, "x").toPrecision(4));
            if (width > 4) setZoom([at(left), at(left + width)]);
            drawn.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
        }];
        chart.current = made;
        const resize = new ResizeObserver(() => made.setSize({ width: element.clientWidth, height: 260 }));
        resize.observe(element);
        return () => {
            resize.disconnect();
            // Until the next chart is in, so the page does not get shorter. Safari would move a page that is scrolled to its end.
            element.style.minHeight = `${element.getBoundingClientRect().height}px`;
            made.destroy();
            chart.current = null;
        };
        // The chart is made again only when its shape changes. The effect below gives it new values.
    }, [shape]);

    useEffect(() => {
        const drawn = chart.current;
        if (drawn === null) return;
        // The scales read their bounds from `shown` when they are set again.
        const scales = options(part, shown, colour, { text: "", grid: "", gap: "", font: 11, paper: false }, [0, 0]).scales!;
        drawn.scales.x!.range = scales.x!.range!;
        drawn.scales.y!.range = scales.y!.range!;
        drawn.setData(columns(part, false));
    });

    return (
        <figure className="plot">
            <figcaption>
                <span>{part.label}</span>
                <PopupView
                    label={`Settings of ${part.label}`} face={GEAR} className="plot-settings"
                    lines={(close) => <PlotMenu key={version} part={part} shown={shown} limits={limits} change={change} pick={pick} themed={themed} close={close} reset={reset} />}
                />
            </figcaption>
            {problem !== "" && <Problem text={problem} onDismiss={() => setProblem("")} />}
            <div className="plot-chart" ref={box} />
            <footer>
                <span>{[`${shown.scale} scale`, ...banded(part).map(({ name, band_label }) => `shaded: ${band_label} (${name})`)].join(" · ")}</span>
                <PopupView
                    label={`Save ${part.label}`} face="Save…" className="plot-save" onToggle={setSaving} centred
                    lines={(close) => (
                        <SaveMenu
                            version={version} label={part.label} open={saving} paper={changes.paper ?? PAPER} shape={JSON.stringify([part, shown])} table={csv(part)} rows={part.x.length}
                            draw={(paper, outer) => figure(part, shown, printed, INK, paper, outer)}
                            change={(paper, typed) => change({ paper }, typed)} fail={setProblem} close={close} reset={reset}
                            settings={
                                <PlotSettings key={version}
                                    part={part} shown={shown} limits={limits} change={change} pick={pick} themed={themed}
                                    face={(accent) => PRINTED[accent]} painted={printed}
                                />
                            }
                        />
                    )}
                />
            </footer>
        </figure>
    );
}

interface Menu {
    part: Plot;
    shown: Shown;
    limits: { x: Bounds; y: Bounds };
    change: (more: Changes, typed?: boolean) => void;
    pick: (line: PlotLine, colour: string, typed?: boolean) => void;
    themed: (accent: string) => string;
    close: () => void;
    reset: () => void;
}

interface Settings {
    part: Plot;
    shown: Shown;
    limits: { x: Bounds; y: Bounds };
    change: (more: Changes, typed?: boolean) => void;
    // Keeps a line's colour: an accent's name or a typed colour.
    pick: (line: PlotLine, colour: string, typed?: boolean) => void;
    themed: (accent: string) => string;
    // The colour that a swatch shows, which on paper is the printed one.
    face: (accent: Accent) => string;
    // The colour that a line's colour field shows.
    painted: (line: PlotLine) => string;
}

// The characters that a number can have, such as "-1.5e3".
const NUMBER_KEYS = /^[-+.\deE]*$/;

function PlotMenu({ part, shown, limits, change, pick, themed, close, reset }: Menu) {
    return (
        <div className="plot-menu">
            <PlotSettings
                part={part} shown={shown} limits={limits} change={change} pick={pick} themed={themed} face={themed}
                painted={(line) => shown.colours[line.name]!}
            />
            <div className="row end">
                <button type="button" onClick={() => {
                    reset();
                    close();
                }}>Reset to the app's settings</button>
                <button type="button" onClick={close}>Close</button>
            </div>
        </div>
    );
}

/** The scale, the bounds and the colours of a plot, which the settings and the save menu both show. */
function PlotSettings({ part, shown, limits, change, pick, themed, face, painted }: Settings) {
    const canLog = positive(part);
    // A new scale clears only the bounds that the user typed, so the app's own y range comes back.
    const scaleButton = (scale: Scale, name: string, enabled = true) => (
        <button type="button" aria-pressed={shown.scale === scale} disabled={!enabled} onClick={() => change({ scale, y: undefined })}>{name}</button>
    );
    // Safari lets any word into a number field, so a key or a paste that is not part of a number is refused.
    // The plot leaves out a y end at 0 or below on a log axis, so the field says so.
    const unusable = (axis: "x" | "y", end: 0 | 1) => axis === "y" && shown.scale === "log" && (limits.y[end] ?? 1) <= 0;
    const log = shown.scale === "log";
    const wrong = (axis: "x" | "y") => {
        // The text is for the user, who cannot change what the app set.
        if (limits[axis] === part[`${axis}_range`]) return "";
        const [low, high] = extent(part, axis, shown.x);
        return misfit(usable(limits[axis], axis === "y" && log), [low, high], automatic(axis, low, high, log));
    };
    const problems = { x: wrong("x"), y: wrong("y") };
    const bound = (axis: "x" | "y", end: 0 | 1) => (
        <input
            type="number" step="any" className="bound" placeholder="auto" aria-label={`${axis} ${end === 0 ? "from" : "to"}`}
            aria-invalid={unusable(axis, end) || (problems[axis] !== "" && limits[axis][end] !== null)}
            defaultValue={limits[axis][end] ?? ""}
            onBeforeInput={(event) => {
                if (!NUMBER_KEYS.test(event.data)) event.preventDefault();
            }}
            onPaste={(event) => {
                if (!NUMBER_KEYS.test(event.clipboardData.getData("text"))) event.preventDefault();
            }}
            onChange={(event) => {
                // A start such as "-" or "1e" is not a number yet, and waits for the rest.
                if (event.target.validity.badInput) return;
                const bounds: Bounds = [...limits[axis]];
                bounds[end] = event.target.value === "" ? null : Number(event.target.value);
                change({ [axis]: bounds }, true);
            }}
        />
    );
    const auto = (axis: "x" | "y") => (
        <button type="button" aria-label={`Automatic ${axis} bounds`} disabled={limits[axis].every((end) => end === null)} onClick={() => change({ [axis]: [null, null] })}>Auto</button>
    );
    return (
        <>
            <h3>Y axis</h3>
            <div className="row">
                <span>Scale</span>
                <div className="strip">
                    {scaleButton("linear", "Linear")}
                    {scaleButton("log", "Log", canLog)}
                    {scaleButton("symlog", "Symlog")}
                </div>
            </div>
            {!canLog && <p>Log needs every value above 0. Symlog also shows 0 and values below it.</p>}
            <div className="row"><span>From, to</span>{bound("y", 0)}{bound("y", 1)}{auto("y")}</div>
            {(unusable("y", 0) || unusable("y", 1)) && (
                <p className="bound-problem">A log axis cannot reach 0 or below, so this end follows the values. Symlog can show it.</p>
            )}
            {problems.y !== "" && <p className="bound-problem">{problems.y}</p>}
            <h3>X axis{part.x_label === "" ? "" : ` (${part.x_label})`}</h3>
            <div className="row"><span>From, to</span>{bound("x", 0)}{bound("x", 1)}{auto("x")}</div>
            {problems.x !== "" && <p className="bound-problem">{problems.x}</p>}
            <p>Empty means automatic, and Auto empties both. Dragging across the plot zooms in until the page is reloaded, and a double click zooms out.</p>
            <h3>Lines</h3>
            {part.lines.map((line) => (
                <div className="row" key={line.name}>
                    <span>{line.name}</span>
                    {ACCENTS.map((accent) => (
                        <button
                            type="button" key={accent} className="swatch" aria-label={accent} aria-pressed={shown.colours[line.name] === themed(accent)}
                            style={{ background: face(accent) }}
                            onClick={() => pick(line, accent)}
                        />
                    ))}
                    <input
                        type="color" aria-label={`Any colour for ${line.name}`} value={painted(line)}
                        onChange={(event) => pick(line, event.target.value, true)}
                    />
                </div>
            ))}
        </>
    );
}

/** The SVG of the plot at the size of the paper, laid out by uPlot in points, off the page. */
function figure(part: Plot, shown: Shown, colour: (line: PlotLine) => string, gap: string, paper: Paper, outer: [string, string]): Promise<string> {
    const holder = document.createElement("div");
    holder.style.cssText = "position: fixed; left: -100000px; top: 0";
    document.body.append(holder);
    const text = paper.text;
    const settings = options(part, shown, colour, { text: "", grid: "", gap, font: text, paper: true }, points(paper));
    settings.padding = [legend(part, paper).height + text * 0.5, text * 1.5, 0, 0];
    return new Promise<string>((done, fail) => {
        // uPlot lays the chart out only after it is made, so the figure waits for the first drawing.
        settings.hooks = {
            draw: [(drawn) => {
                try {
                    done(figureSvg(drawn, part, colour, gap, paper, outer));
                } catch (error) {
                    fail(error);
                } finally {
                    drawn.destroy();
                    holder.remove();
                }
            }],
        };
        try {
            new uPlot(settings, columns(part, true), holder);
        } catch (error) {
            holder.remove();
            fail(error);
        }
    });
}
