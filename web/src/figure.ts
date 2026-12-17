// The figure that a plot saves for a paper: an SVG drawn in points, and a PNG made from it.

import uPlot from "uplot";

import { type Plot, type PlotLine } from "./types";

/** The saved figure. Journals print a figure one column (89 mm) or two columns (183 mm) wide. */
export interface Paper {
    format: Format;
    width: 89 | 183;
    // In millimetres.
    height: number;
    // The size of the text, in points.
    text: number;
}

// An SVG keeps its text as text, which Nature asks for in its main figures. A CSV has the values, for a figure of the user's own.
export const FORMATS = ["png", "svg", "csv"] as const;
export type Format = (typeof FORMATS)[number];

export const PAPER: Paper = { format: "png", width: 89, height: 60, text: 7 };
export const WIDTHS = [89, 183] as const;
// Nature's tallest figure is 170 mm, and its text is 5 to 7 points.
export const HEIGHTS = { low: 30, high: 170 };
export const TEXTS = { low: 5, high: 10 };

export function isPaper(value: unknown): value is Paper {
    if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
    const { format, width, height, text, ...rest } = value as Record<string, unknown>;
    const within = (number: unknown, { low, high }: { low: number; high: number }) => typeof number === "number" && number >= low && number <= high;
    return Object.keys(rest).length === 0 && FORMATS.some((one) => one === format) && WIDTHS.some((one) => one === width) && within(height, HEIGHTS) && within(text, TEXTS);
}

const POINTS_PER_MM = 72 / 25.4;
// Enough for line art, which most journals want at 600 dpi.
export const DPI = 600;

export const points = (paper: Paper): [number, number] => [paper.width * POINTS_PER_MM, paper.height * POINTS_PER_MM];
export const pixels = (paper: Paper): [number, number] => points(paper).map((size) => Math.round(size * DPI / 72)) as [number, number];

// The fonts that journals ask for. Arial stands in where Helvetica is missing, as on Windows.
export const FONT = "Helvetica, Arial, sans-serif";
// Okabe and Ito's colours, which readers with each kind of colour blindness tell apart, and which differ in
// grey too, for the accent that each stands for. A figure has them in every look, because it goes on white paper.
export const PRINTED = { purple: "#CC79A7", gold: "#E69F00", ruby: "#D55E00", blue: "#0072B2", emerald: "#009E73" } as const;
// The dash of each line by its place in the plot, in widths of the line: solid, dashed, dotted, dash-dot and long
// dash. Colour alone fails in grey print and for a reader who cannot tell two hues apart.
const DASHES = [[], [4, 2], [1, 1.5], [4, 1.5, 1, 1.5], [8, 2]];
export const dash = (index: number): number[] => DASHES[index % DASHES.length]!;
// The colour of the axes and the text, and of the X of a missing value, which no line has.
export const INK = "#222222";
const GRID = "#dddddd";
// The thinnest lines that print reliably: 0.25 pt for a light grid, 0.5 pt for ink.
const HAIR = 0.25;
const THIN = 0.5;
const LINE = 1;

const escape = (text: string) => text.replace(/[&<>"']/g, (character) => `&#${character.charCodeAt(0)};`);
const number = (value: number) => Number(value.toFixed(2));

interface Entry {
    line: PlotLine;
    // The name and band of the line, cut short with "…" when they would not fit on a row.
    label: string;
    x: number;
    y: number;
}

/** The name of a line in the legend, with what its band shows. */
const named = (line: PlotLine) => (line.band_label === null ? line.name : `${line.name} (shaded: ${line.band_label})`);

/** Where the names of the lines go, above the plot, from the left, on as many rows as they need. */
export function legend(part: Plot, paper: Paper): { entries: Entry[]; height: number } {
    const text = paper.text;
    const measure = document.createElement("canvas").getContext("2d")!;
    measure.font = `${text}px ${FONT}`;
    const [width] = points(paper);
    const entries: Entry[] = [];
    let [x, row] = [text, 0];
    const room = width - text * 5;
    for (const line of part.lines) {
        let label = named(line);
        if (measure.measureText(label).width > room) {
            while (label.length > 1 && measure.measureText(`${label}…`).width > room) label = label.slice(0, -1);
            label = `${label.trimEnd()}…`;
        }
        const size = text * 3 + measure.measureText(label).width;
        if (x + size > width - text && x > text) [x, row] = [text, row + 1];
        entries.push({ line, label, x, y: text * (1.2 + row * 1.5) });
        x += size + text * 1.5;
    }
    return { entries, height: entries.length === 0 ? 0 : text * (0.6 + (row + 1) * 1.5) };
}

/** The ticks that uPlot chose for an axis, which it keeps in fields that its types leave out. */
interface Ticks {
    _splits: number[] | null;
    _values: (string | null)[] | null;
}

/**
 * The SVG of a plot that uPlot has laid out in points, at the size of the paper.
 * `outer` is the width and height that the SVG says it has, such as "89mm".
 */
export function figureSvg(chart: uPlot, part: Plot, colour: (line: PlotLine) => string, gap: string, paper: Paper, outer: [string, string]): string {
    const [width, height] = points(paper);
    const text = paper.text;
    const ratio = uPlot.pxRatio;
    const box = { left: chart.bbox.left / ratio, top: chart.bbox.top / ratio, width: chart.bbox.width / ratio, height: chart.bbox.height / ratio };
    const bottom = box.top + box.height;
    const at = (value: number, scale: "x" | "y") => number((scale === "x" ? box.left : box.top) + chart.valToPos(value, scale));
    const out: string[] = [
        `<svg xmlns="http://www.w3.org/2000/svg" width="${outer[0]}" height="${outer[1]}" viewBox="0 0 ${number(width)} ${number(height)}" font-family="${FONT}" font-size="${text}" fill="${INK}">`,
        `<rect width="100%" height="100%" fill="#ffffff"/>`,
        `<clipPath id="area"><rect x="${number(box.left)}" y="${number(box.top)}" width="${number(box.width)}" height="${number(box.height)}"/></clipPath>`,
        // Wider by a dot's radius, so that the dot of a first or last value is whole.
        `<clipPath id="dots"><rect x="${number(box.left - LINE)}" y="${number(box.top - LINE)}" width="${number(box.width + 2 * LINE)}" height="${number(box.height + 2 * LINE)}"/></clipPath>`,
    ];
    const tick = text * 0.4;
    for (const [index, scale] of (["x", "y"] as const).entries()) {
        const { _splits: splits, _values: values } = chart.axes[index] as uPlot.Axis & Ticks;
        for (const [place, value] of (splits ?? []).entries()) {
            const position = at(value, scale);
            const label = escape(values?.[place] ?? "");
            if (scale === "x") {
                out.push(`<path d="M${position} ${number(box.top)}V${number(bottom)}" stroke="${GRID}" stroke-width="${HAIR}"/>`);
                out.push(`<path d="M${position} ${number(bottom)}v${number(tick)}" stroke="${INK}" stroke-width="${THIN}"/>`);
                if (label !== "") out.push(`<text x="${position}" y="${number(bottom + tick + text)}" text-anchor="middle">${label}</text>`);
            } else {
                out.push(`<path d="M${number(box.left)} ${position}H${number(box.left + box.width)}" stroke="${GRID}" stroke-width="${HAIR}"/>`);
                out.push(`<path d="M${number(box.left)} ${position}h${number(-tick)}" stroke="${INK}" stroke-width="${THIN}"/>`);
                if (label !== "") out.push(`<text x="${number(box.left - tick * 1.5)}" y="${number(position + text * 0.35)}" text-anchor="end">${label}</text>`);
            }
        }
    }
    out.push(`<path d="M${number(box.left)} ${number(box.top)}V${number(bottom)}H${number(box.left + box.width)}" fill="none" stroke="${INK}" stroke-width="${THIN}"/>`);
    if (part.x_label !== "") out.push(`<text x="${number(box.left + box.width / 2)}" y="${number(height - text * 0.6)}" text-anchor="middle">${escape(part.x_label)}</text>`);
    if (part.y_label !== "") {
        const [x, y] = [number(text * 1.2), number(box.top + box.height / 2)];
        out.push(`<text x="${x}" y="${y}" transform="rotate(-90 ${x} ${y})" text-anchor="middle">${escape(part.y_label)}</text>`);
    }
    out.push(`<g clip-path="url(#area)">`);
    for (const line of part.lines) {
        if (line.band !== null) out.push(band(line.band, part.x, colour(line), at));
    }
    const dots: string[] = [];
    for (const [index, line] of part.lines.entries()) {
        const shapes = drawn(line, part.x, colour(line), dash(index), at);
        dots.push(...shapes.filter((shape) => shape.startsWith("<circle")));
        out.push(...shapes.filter((shape) => !shape.startsWith("<circle")), ...gaps(part, line, gap, text, at, box));
    }
    out.push(`</g>`, `<g clip-path="url(#dots)">`, ...dots, `</g>`);
    for (const [index, { line, label, x, y }] of legend(part, paper).entries.entries()) {
        // Long enough for a long dash and its gap.
        out.push(`<path d="M${number(x)} ${number(y)}h${number(text * 2.4)}" stroke="${escape(colour(line))}" stroke-width="${LINE}"${dashed(dash(index))}/>`);
        out.push(`<text x="${number(x + text * 3)}" y="${number(y + text * 0.35)}">${escape(label)}</text>`);
    }
    out.push(`</svg>`);
    return out.join("\n");
}

type At = (value: number, scale: "x" | "y") => number;

/** The stretches of a line without a missing value, as lists of points. */
function stretches(values: (number | null)[], x: number[], at: At): [number, number][][] {
    const found: [number, number][][] = [[]];
    for (const [index, value] of values.entries()) {
        if (value === null) found.push([]);
        else found.at(-1)!.push([at(x[index]!, "x"), at(value, "y")]);
    }
    return found.filter((stretch) => stretch.length > 0);
}

function dashed(steps: number[]): string {
    return steps.length === 0 ? "" : ` stroke-dasharray="${steps.map((step) => step * LINE).join(" ")}"`;
}

function drawn(line: PlotLine, x: number[], colour: string, steps: number[], at: At): string[] {
    const stroke = escape(colour);
    return stretches(line.values, x, at).map((stretch) => stretch.length === 1
        // A point alone has no line, so it gets a dot.
        ? `<circle cx="${stretch[0]![0]}" cy="${stretch[0]![1]}" r="${LINE}" fill="${stroke}"/>`
        : `<path d="M${stretch.map(([px, py]) => `${px} ${py}`).join("L")}" fill="none" stroke="${stroke}" stroke-width="${LINE}" stroke-linejoin="round"${dashed(steps)}/>`);
}

function band([low, high]: [(number | null)[], (number | null)[]], x: number[], colour: string, at: At): string {
    // Only where both edges have a value.
    const both = (edge: (number | null)[]) => edge.map((value, index) => (low[index] === null || high[index] === null ? null : value));
    const highs = stretches(both(high), x, at);
    const lows = stretches(both(low), x, at);
    const shapes = highs.map((top, index) => [...top, ...[...lows[index]!].reverse()].map(([px, py]) => `${px} ${py}`).join("L"));
    return `<path d="${shapes.map((shape) => `M${shape}Z`).join("")}" fill="${escape(colour)}" fill-opacity="0.18"/>`;
}

/**
 * The places where a line's missing value gets an X, each with the value whose height it has: the one before it, or
 * else the line's first, or null for a line without a value. A filling plot has none after the line's last value.
 */
export function missing(part: Plot, line: PlotLine): [index: number, near: number | null][] {
    const filled = line.values.reduce<number>((end, value, index) => (value === null ? end : index + 1), 0);
    const end = part.filling ? filled : line.values.length;
    const found: [number, number | null][] = [];
    let last = line.values.find((value) => value !== null) ?? null;
    for (const [index, value] of line.values.slice(0, end).entries()) {
        if (value === null) found.push([index, last]);
        else last = value;
    }
    return found;
}

/** A cross where a line misses a value, as on the page. */
function gaps(part: Plot, line: PlotLine, colour: string, text: number, at: At, box: { top: number; height: number }): string[] {
    const arm = text / 3;
    return missing(part, line).map(([index, near]) => {
        const [px, py] = [at(part.x[index]!, "x"), near === null ? number(box.top + box.height / 2) : at(near, "y")];
        return `<path d="M${number(px - arm)} ${number(py - arm)}l${number(2 * arm)} ${number(2 * arm)}m0 ${number(-2 * arm)}l${number(-2 * arm)} ${number(2 * arm)}" stroke="${escape(colour)}" stroke-width="${THIN}"/>`;
    });
}

/** A PNG of the SVG, at the dpi above, which it also records, so that it opens at the size of the paper. */
export async function figurePng(svg: string, paper: Paper): Promise<Blob> {
    const address = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
    try {
        const image = new Image();
        image.src = address;
        await image.decode();
        const canvas = document.createElement("canvas");
        [canvas.width, canvas.height] = pixels(paper);
        canvas.getContext("2d")!.drawImage(image, 0, 0, canvas.width, canvas.height);
        const png = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/png"));
        if (png === null) throw new Error("the browser could not make a PNG");
        return withDpi(png);
    } finally {
        URL.revokeObjectURL(address);
    }
}

/** The PNG with a pHYs chunk after its header, which says how many pixels make a metre, in place of any it had. */
async function withDpi(png: Blob): Promise<Blob> {
    const bytes = withoutChunk(new Uint8Array(await png.arrayBuffer()), "pHYs");
    // The signature (8 bytes) and the IHDR chunk (25 bytes) come first.
    const header = 33;
    const chunk = new Uint8Array(21);
    const view = new DataView(chunk.buffer);
    const perMetre = Math.round(DPI / 0.0254);
    view.setUint32(0, 9);
    chunk.set([..."pHYs"].map((character) => character.charCodeAt(0)), 4);
    view.setUint32(8, perMetre);
    view.setUint32(12, perMetre);
    chunk[16] = 1;
    view.setUint32(17, crc(chunk.subarray(4, 17)));
    return new Blob([bytes.subarray(0, header), chunk, bytes.subarray(header)], { type: "image/png" });
}

/** The PNG without its chunks of a type, because a PNG may have only one pHYs. */
function withoutChunk(bytes: Uint8Array<ArrayBuffer>, type: string): Uint8Array<ArrayBuffer> {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const kept: Uint8Array<ArrayBuffer>[] = [bytes.subarray(0, 8)];
    // Each chunk is its length (4 bytes), its type (4), its data and its CRC (4).
    for (let at = 8; at < bytes.length;) {
        const end = at + 12 + view.getUint32(at);
        if (String.fromCharCode(...bytes.subarray(at + 4, at + 8)) !== type) kept.push(bytes.subarray(at, end));
        at = end;
    }
    const joined = new Uint8Array(kept.reduce((sum, part) => sum + part.length, 0));
    let at = 0;
    for (const part of kept) {
        joined.set(part, at);
        at += part.length;
    }
    return joined;
}

const CRC_TABLE = Array.from({ length: 256 }, (_, index) => {
    let value = index;
    for (let bit = 0; bit < 8; bit++) value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
    return value >>> 0;
});

function crc(bytes: Uint8Array): number {
    let value = 0xffffffff;
    for (const byte of bytes) value = CRC_TABLE[(value ^ byte) & 0xff]! ^ (value >>> 8);
    return (value ^ 0xffffffff) >>> 0;
}
