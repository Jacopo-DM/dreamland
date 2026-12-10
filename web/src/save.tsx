// The menu of a plot that saves its figure for a paper, and shows it first.

import { type ReactNode, useEffect, useState } from "react";

import { DPI, FORMATS, figurePng, HEIGHTS, type Paper, pixels, TEXTS, WIDTHS } from "./figure";
import { type Plot } from "./types";

// The rows of the CSV that the menu shows.
const SHOWN_ROWS = 6;

interface Save {
    // Counts the changes that did not come from typing, such as Reset, so the fields show them.
    version: number;
    label: string;
    open: boolean;
    paper: Paper;
    // Changes when the plot does, so that the figure is drawn again.
    shape: string;
    // The values of the plot as CSV.
    table: string;
    // The rows of values in the table, which its line breaks do not count when a name holds one.
    rows: number;
    // The SVG of the figure, with the width and height that it says it has.
    draw: (paper: Paper, outer: [string, string]) => Promise<string>;
    change: (paper: Paper, typed?: boolean) => void;
    fail: (problem: string) => void;
    close: () => void;
    reset: () => void;
    // The plot's own settings, which change the figure as they change the page.
    settings: ReactNode;
}

/** What Save downloads, shown before it does, with the size of the figure. */
export function SaveMenu({ version, label, open, paper, shape, table, rows, draw, change, fail, close, reset, settings }: Save) {
    const [svg, setSvg] = useState("");
    const preview = useObjectUrl(svg, "image/svg+xml");
    // The figure follows the values while the menu is open.
    useEffect(() => {
        // A CSV has no figure.
        if (!open || paper.format === "csv") return;
        let current = true;
        draw(paper, [`${paper.width}mm`, `${paper.height}mm`]).then((made) => {
            if (current) setSvg(made);
        }, (error: unknown) => {
            if (!(error instanceof Error)) throw error;
            fail(`The figure of ${label} could not be drawn: ${error.message}`);
        });
        return () => {
            current = false;
        };
    }, [open, shape, JSON.stringify(paper)]);
    const [across, down] = pixels(paper);
    // The fields whose value the figure leaves out, because it is empty or out of its range.
    const [outside, setOutside] = useState<Partial<Record<"height" | "text", boolean>>>({});
    useEffect(() => setOutside({}), [version]);
    const number = (key: "height" | "text", { low, high }: { low: number; high: number }, name: string) => (
        <input
            key={version} type="number" min={low} max={high} step="any" className="bound" aria-label={name} defaultValue={paper[key]}
            aria-invalid={outside[key] === true}
            onChange={(event) => {
                const value = Number(event.target.value);
                const usable = event.target.value !== "" && value >= low && value <= high;
                setOutside((now) => ({ ...now, [key]: !usable }));
                if (usable) change({ ...paper, [key]: value }, true);
            }}
        />
    );
    return (
        <div className="plot-menu plot-save-menu">
            {/* The figure on the left and its options on the right, so that all of it fits in the window. */}
            <div className="save-figure">
            <div className="row">
                <span>Format</span>
                <div className="scale-choice">
                    {FORMATS.map((format) => (
                        <button type="button" key={format} aria-pressed={paper.format === format} onClick={() => change({ ...paper, format })}>{format.toUpperCase()}</button>
                    ))}
                </div>
            </div>
            {paper.format === "csv" ? <CsvView table={table} values={rows} /> : <>
            <div className="plot-preview">{preview !== "" && <img src={preview} alt={`The figure of ${label} as it will be saved`} />}</div>
            <p>{paper.format === "png"
                ? `A PNG of ${across} by ${down} pixels, at ${DPI} dpi.`
                : `An SVG of ${paper.width} by ${paper.height} mm, whose text stays text that a journal can edit.`}</p>
            </>}
            </div>
            {paper.format !== "csv" && <div className="save-options">
            <div className="row">
                <span>Width</span>
                <div className="scale-choice">
                    {WIDTHS.map((width) => (
                        <button type="button" key={width} aria-pressed={paper.width === width} onClick={() => change({ ...paper, width })}>
                            {width === 89 ? "1 column" : "2 columns"} ({width} mm)
                        </button>
                    ))}
                </div>
            </div>
            <div className="row"><span>Height, mm</span>{number("height", HEIGHTS, "Height in millimetres")}</div>
            <div className="row"><span>Text, pt</span>{number("text", TEXTS, "Text size in points")}</div>
            {outside.height === true && (
                <p className="bound-problem">The height runs from {HEIGHTS.low} to {HEIGHTS.high} mm, so the figure keeps {paper.height} mm.</p>
            )}
            {outside.text === true && (
                <p className="bound-problem">The text runs from {TEXTS.low} to {TEXTS.high} points, so the figure keeps {paper.text} points.</p>
            )}
            {settings}
            </div>}
            <div className="row end">
                <button type="button" disabled={paper.format !== "csv" && svg === ""} onClick={() => {
                    const made = paper.format === "csv"
                        ? Promise.resolve(new Blob([table], { type: "text/csv" }))
                        : paper.format === "svg"
                        ? Promise.resolve(new Blob([svg], { type: "image/svg+xml" }))
                        // Drawn again at its size in pixels, because a browser may draw an SVG at its own size and then stretch it.
                        : draw(paper, [`${across}px`, `${down}px`]).then((sized) => figurePng(sized, paper));
                    made.then((file) => {
                        download(file, `${label}.${paper.format}`);
                        close();
                    }, (error: unknown) => {
                        if (!(error instanceof Error)) throw error;
                        fail(`The ${paper.format.toUpperCase()} of ${label} could not be made: ${error.message}`);
                    });
                }}>Download {paper.format.toUpperCase()}</button>
                <button type="button" onClick={reset}>Reset to the app's settings</button>
                <button type="button" onClick={close}>Close</button>
            </div>
        </div>
    );
}

/** The first rows of the CSV, and how many there are. */
function CsvView({ table, values }: { table: string; values: number }) {
    // Lines, not rows: a quoted name may hold a line break.
    const lines = table.split("\r\n");
    return (
        <>
            <pre className="plot-table" aria-label="The first rows of the CSV">{lines.slice(0, SHOWN_ROWS).join("\n")}</pre>
            <p>A CSV of {values} {values === 1 ? "row" : "rows"}, with every value of the plot. An empty cell is a missing value.</p>
        </>
    );
}

/** The values of a plot as CSV: a column for x and each line, and a low and a high column for each band. */
export function csv(part: Plot): string {
    const cell = (text: string) => (/[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text);
    const number = (value: number | null | undefined) => (value === null || value === undefined ? "" : String(value));
    const head = [part.x_label === "" ? "x" : part.x_label];
    const columns: (number | null)[][] = [part.x];
    for (const line of part.lines) {
        head.push(line.name);
        columns.push(line.values);
        if (line.band !== null) {
            head.push(`${line.name} low`, `${line.name} high`);
            columns.push(...line.band);
        }
    }
    const rows = part.x.map((_, index) => columns.map((column) => number(column[index])).join(","));
    // A spreadsheet runs a cell that starts with one of these as a formula, so a name gets a ' before it.
    const text = (name: string) => cell(/^[=+\-@\t\r]/.test(name) ? `'${name}` : name);
    return `${[head.map(text).join(","), ...rows].join("\r\n")}\r\n`;
}

/** An address for the text as a file, which the browser forgets when the text changes. */
function useObjectUrl(text: string, type: string): string {
    const [address, setAddress] = useState("");
    useEffect(() => {
        if (text === "") return;
        const made = URL.createObjectURL(new Blob([text], { type }));
        setAddress(made);
        return () => URL.revokeObjectURL(made);
    }, [text]);
    return address;
}

function download(file: Blob, name: string) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = name;
    link.click();
    // The browser may start to read it only after a while.
    setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}
