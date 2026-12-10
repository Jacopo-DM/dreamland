// A plot of measured numbers, drawn by uPlot, with a menu that changes how it is shown.

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import uPlot from "uplot";

import { PopupView } from "./inputs";
import { readLook, readSize, subscribeLook } from "./store";
import { type Plot, type PlotLine } from "./types";

type Bounds = [low: number | null, high: number | null];

/** What the user changed in the menu. What is not here comes from the app. */
interface Changes {
    log?: boolean;
    x?: Bounds;
    y?: Bounds;
    colours?: Record<string, string>;
}

interface Shown {
    log: boolean;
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

// purple is the look's own accent, so its variable has another name.
const variable = (accent: string) => (accent === "purple" ? "--accent-bright" : `--${accent}-bright`);

// Every app has the same address, so each keeps its plots under its own name.
const changesKey = (label: string) => `dreamland-plot:${document.documentElement.dataset.app}:${label}`;

function readChanges(label: string): Changes {
    const kept = localStorage.getItem(changesKey(label));
    return kept === null ? {} : (JSON.parse(kept) as Changes);
}

function writeChanges(label: string, changes: Changes) {
    if (Object.keys(changes).length === 0) localStorage.removeItem(changesKey(label));
    else localStorage.setItem(changesKey(label), JSON.stringify(changes));
}

function short(value: number): string {
    return new Intl.NumberFormat("en", { maximumSignificantDigits: 4 }).format(value);
}

/** The data in the order of uPlot's series: x, then each line followed by the two edges of its band. On screen, the glow comes first. */
function columns(part: Plot, paper: boolean): uPlot.AlignedData {
    const glow = paper || part.lines.length === 0 ? [] : [part.lines[0]!.values];
    return [part.x, ...glow, ...part.lines.flatMap((line) => [line.values, ...(line.band ?? [])])];
}

interface Style {
    text: string;
    grid: string;
    font: number;
    paper: boolean;
}

function options(part: Plot, shown: Shown, colour: (line: PlotLine) => string, style: Style, size: [number, number]): uPlot.Options {
    const font = `${style.font}px system-ui, -apple-system, sans-serif`;
    // A log axis labels only 1, 2 and 5 times a power of 10, and not its own edges, such as 1.087 after a zoom.
    const round = (tick: number) => [1, 2, 5].includes(Number((tick / 10 ** Math.floor(Math.log10(tick))).toPrecision(6)));
    const axis = (label: string, space: number, high: number, log = false): uPlot.Axis => ({
        stroke: style.text, font, labelFont: font, label: style.paper ? label : undefined, labelSize: style.paper ? style.font * 1.8 : 0,
        grid: { stroke: style.grid, width: 1 }, ticks: { stroke: style.grid, width: 1 }, size: style.font * high, space: style.font * space,
        // uPlot's types leave it out, but it gives null for a line that has no label, such as most of those on a log axis.
        values: (_, ticks) => ticks.map((tick: number | null) => (tick === null || (log && !round(tick)) ? "" : short(tick))),
    });
    const series: uPlot.Series[] = [{ label: part.x_label === "" ? "x" : part.x_label, value: (_, value) => (value === null ? "" : short(value)) }];
    const bands: uPlot.Band[] = [];
    // Series that only draw, and that the legend leaves out.
    const unnamed = { class: "unnamed", points: { show: false } };
    for (const [number, line] of part.lines.entries()) {
        // The main line glows, as in DESIGN.md, from a wide faint copy under it.
        if (number === 0 && !style.paper) series.push({ ...unnamed, label: "glow", stroke: `${colour(line)}40`, width: 8 });
        const index = series.length;
        series.push({
            label: line.name, stroke: colour(line), width: style.paper ? style.font / 7 : 2, points: { show: false },
            value: (_, value) => (value === null ? "" : short(value)),
        });
        if (line.band !== null) {
            series.push({ ...unnamed, label: "low", stroke: "transparent" }, { ...unnamed, label: "high", stroke: "transparent" });
            bands.push({ series: [index + 2, index + 1], fill: `${colour(line)}2e` });
        }
    }
    const bound = (bounds: Bounds, log: boolean) => (_: uPlot, low: number | null, high: number | null): uPlot.Range.MinMax => {
        const [lo, hi] = [low ?? 1, high ?? 1];
        // uPlot's own log range runs out to whole powers of 10, which can leave half the plot empty.
        const auto: uPlot.Range.MinMax = log ? [lo / 1.25, hi * 1.25] : uPlot.rangeNum(lo, hi, 0.1, true);
        return [bounds[0] ?? auto[0], bounds[1] ?? auto[1]];
    };
    const marks = series.map((one) => (typeof one.stroke === "string" ? one.stroke : ""));
    return {
        width: size[0], height: size[1], series, bands,
        scales: {
            x: { time: false, range: (_, low, high) => [shown.x[0] ?? low, shown.x[1] ?? high] },
            y: { distr: shown.log ? 3 : 1, log: 10, range: bound(shown.y, shown.log) },
        },
        axes: [axis(part.x_label, 6, 3), axis(part.y_label, 3, 4, shown.log)],
        // uPlot turns each stroke into a function, so the marks read the colours from here.
        legend: { show: !style.paper, markers: { width: 0, fill: (_, index) => marks[index]! } },
        cursor: { show: !style.paper, drag: { x: true, y: false, setScale: false }, points: { size: 8 } },
    };
}

export function PlotView({ part }: { part: Plot }) {
    const box = useRef<HTMLDivElement>(null);
    const chart = useRef<uPlot | null>(null);
    const [changes, setChanges] = useState<Changes>(() => readChanges(part.label));
    // Counts the changes that did not come from typing, so the menu's fields show them.
    const [version, setVersion] = useState(0);
    // The colours of the look, read again when the user changes it.
    const look = useSyncExternalStore(subscribeLook, () => `${readLook()} ${readSize()}`);
    const themed = (accent: string) => getComputedStyle(box.current ?? document.documentElement).getPropertyValue(variable(accent)).trim();
    const named = (line: PlotLine, index: number) => line.colour ?? ACCENTS[index % ACCENTS.length]!;
    const shown: Shown = {
        log: changes.log ?? part.log,
        x: changes.x ?? part.x_range,
        y: changes.y ?? part.y_range,
        colours: Object.fromEntries(part.lines.map((line, index) => [line.name, changes.colours?.[line.name] ?? themed(named(line, index))])),
    };
    const change = (more: Changes, typed = false) => {
        const next = { ...changes, ...more };
        writeChanges(part.label, next);
        setChanges(next);
        if (!typed) setVersion((count) => count + 1);
    };
    const colour = (line: PlotLine) => shown.colours[line.name]!;
    // What needs a new chart: anything but the values and the bounds.
    const shape = JSON.stringify([part.lines.map((line) => [line.name, line.band !== null]), part.x_label, part.y_label, shown.log, shown.colours, look]);
    const latest = useRef({ part, shown, change });
    latest.current = { part, shown, change };

    useEffect(() => {
        const element = box.current!;
        const text = getComputedStyle(element).getPropertyValue("--muted").trim();
        const grid = getComputedStyle(element).getPropertyValue("--edge").trim();
        const made = new uPlot(
            options(part, shown, colour, { text, grid, font: 11 * Math.max(1, readSize() / 14), paper: false }, [element.clientWidth, 260]),
            columns(part, false), element,
        );
        made.over.addEventListener("dblclick", () => latest.current.change({ x: [null, null] }));
        made.hooks.setSelect = [(drawn) => {
            const { left, width } = drawn.select;
            const at = (position: number) => Number(drawn.posToVal(position, "x").toPrecision(4));
            if (width > 4) latest.current.change({ x: [at(left), at(left + width)] });
            drawn.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
        }];
        chart.current = made;
        const resize = new ResizeObserver(() => made.setSize({ width: element.clientWidth, height: 260 }));
        resize.observe(element);
        return () => {
            resize.disconnect();
            made.destroy();
            chart.current = null;
        };
        // The chart is made again only when its shape changes. The effect below gives it new values.
    }, [shape]);

    useEffect(() => {
        const drawn = chart.current;
        if (drawn === null) return;
        // The scales read their bounds from `shown` when they are set again.
        const scales = options(part, shown, colour, { text: "", grid: "", font: 11, paper: false }, [0, 0]).scales!;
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
                    lines={(close) => <PlotMenu key={version} part={part} shown={shown} change={change} themed={themed} close={close} reset={() => {
                        writeChanges(part.label, {});
                        setChanges({});
                    }} />}
                />
            </figcaption>
            <div className="plot-chart" ref={box} />
            <footer>
                <span>{shown.log ? "log scale" : "linear scale"}{part.lines.some((line) => line.band !== null) ? " · shaded: the band of each line" : ""}</span>
                <button type="button" onClick={() => savePng(part, shown, colour)}>Save PNG</button>
            </footer>
        </figure>
    );
}

interface Menu {
    part: Plot;
    shown: Shown;
    change: (more: Changes, typed?: boolean) => void;
    themed: (accent: string) => string;
    close: () => void;
    reset: () => void;
}

function PlotMenu({ part, shown, change, themed, close, reset }: Menu) {
    const bound = (axis: "x" | "y", end: 0 | 1) => (
        <input
            type="number" step="any" placeholder="auto" aria-label={`${axis} ${end === 0 ? "from" : "to"}`}
            defaultValue={shown[axis][end] ?? ""}
            onChange={(event) => {
                const bounds: Bounds = [...shown[axis]];
                bounds[end] = event.target.value === "" ? null : Number(event.target.value);
                change({ [axis]: bounds }, true);
            }}
        />
    );
    return (
        <div className="plot-menu">
            <h3>Y axis</h3>
            <div className="row">
                <span>Scale</span>
                <div className="choice-of-two">
                    <button type="button" aria-pressed={!shown.log} onClick={() => change({ log: false, y: [null, null] })}>Linear</button>
                    <button type="button" aria-pressed={shown.log} onClick={() => change({ log: true, y: [null, null] })}>Log</button>
                </div>
            </div>
            <div className="row"><span>From, to</span>{bound("y", 0)}{bound("y", 1)}</div>
            <h3>X axis{part.x_label === "" ? "" : ` (${part.x_label})`}</h3>
            <div className="row"><span>From, to</span>{bound("x", 0)}{bound("x", 1)}</div>
            <p>Empty means automatic. Dragging across the plot fills these in, and a double click empties them.</p>
            <h3>Lines</h3>
            {part.lines.map((line) => (
                <div className="row" key={line.name}>
                    <span>{line.name}</span>
                    {ACCENTS.map((accent) => (
                        <button
                            type="button" key={accent} className="swatch" aria-label={accent} aria-pressed={shown.colours[line.name] === themed(accent)}
                            style={{ background: themed(accent) }}
                            onClick={() => change({ colours: { ...shown.colours, [line.name]: themed(accent) } })}
                        />
                    ))}
                    <input
                        type="color" aria-label={`Any colour for ${line.name}`} value={shown.colours[line.name]}
                        onChange={(event) => change({ colours: { ...shown.colours, [line.name]: event.target.value } }, true)}
                    />
                </div>
            ))}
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

// A figure for a paper: 1920 by 1140 pixels, white, with the axis titles and a legend, and no glow.
const PAPER = { width: 640, height: 380, scale: 3 };

function savePng(part: Plot, shown: Shown, colour: (line: PlotLine) => string) {
    // uPlot draws at the screen's pixel ratio, so the sizes make up for it.
    const grow = PAPER.scale / devicePixelRatio;
    const font = 13 * grow;
    const darker = (line: PlotLine) => `#${[1, 3, 5].map((at) => Math.round(parseInt(colour(line).slice(at, at + 2), 16) * 0.62).toString(16).padStart(2, "0")).join("")}`;
    const holder = document.createElement("div");
    holder.style.cssText = "position: fixed; left: -100000px; top: 0";
    document.body.append(holder);
    const settings = options(part, shown, darker, { text: "#222222", grid: "rgba(0, 0, 0, .12)", font, paper: true }, [PAPER.width * grow, PAPER.height * grow]);
    settings.hooks = {
        drawClear: [(drawn) => {
            drawn.ctx.fillStyle = "#ffffff";
            drawn.ctx.fillRect(0, 0, drawn.ctx.canvas.width, drawn.ctx.canvas.height);
        }],
        // uPlot sizes and draws the canvas only after it is made, so the PNG waits for the first drawing.
        draw: [(drawn) => {
            drawLegend(drawn, part, darker, font * devicePixelRatio);
            download(drawn, holder, part.label);
        }],
    };
    new uPlot(settings, columns(part, true), holder);
}

function download(drawn: uPlot, holder: HTMLElement, label: string) {
    drawn.ctx.canvas.toBlob((png) => {
        drawn.destroy();
        holder.remove();
        if (png === null) throw new Error(`The browser could not make a PNG of ${label}`);
        const link = document.createElement("a");
        link.href = URL.createObjectURL(png);
        link.download = `${label}.png`;
        link.click();
        // The browser may start to read it only after a while.
        setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
    });
}

function drawLegend(drawn: uPlot, part: Plot, colour: (line: PlotLine) => string, font: number) {
    const { ctx, bbox } = drawn;
    ctx.save();
    ctx.font = `${font}px system-ui, -apple-system, sans-serif`;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    // At the top right, on white, so that no line runs through the names.
    const widths = part.lines.map((line) => font * 3.5 + ctx.measureText(line.name).width);
    let x = bbox.left + bbox.width - widths.reduce((sum, width) => sum + width, 0);
    const y = bbox.top + font;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x - font * 0.5, bbox.top + font * 0.2, bbox.left + bbox.width - x, font * 1.6);
    for (const line of part.lines) {
        ctx.strokeStyle = colour(line);
        ctx.lineWidth = font / 6;
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x + font * 1.6, y);
        ctx.stroke();
        ctx.fillStyle = "#222222";
        ctx.fillText(line.name, x + font * 2, y);
        x += font * 3.5 + ctx.measureText(line.name).width;
    }
    ctx.restore();
}
