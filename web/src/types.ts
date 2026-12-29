// The parts that a page is made of, as src/dreamland/parts/ describes them. A
// field named on_... is the number of a call to send to Python.

export interface Page {
    title: string;
    parts: Part[];
    top: Part[];
    sidebar: Sidebar | null;
    fill: Frame | null;
    side: Section | null;
    keys: [key: string, on_press: number][];
    over: Question | Search | null;
    wide: boolean;
}

export interface Sidebar {
    title: string;
    links: Link[];
    groups: { title: string; links: Link[] }[];
    lit: string | null;
}

interface Question {
    part: "question";
    title: string;
    parts: Part[];
    on_cancel: number | null;
}

export interface Search {
    part: "search";
    label: string;
    options: [id: string, text: string][];
    on_choose: number;
    on_cancel: number;
}

export type Part =
    | AreaChart | BarChart | Bullets | Button | Checkbox | Choice | Code | CopyButton | CropBox | DateBox | Dropdown | Empty | Field | Fold | Frame | Grid | Heading
    | Line | LineChart | Link | List | Loading | Menu | Number_ | NumberBox | OpenButton | OpenPictureButton | Outline | PaintBox | Panel | Pdf | Picture | Plot | Post | ProgressBar | ProgressRing
    | SaveButton | Section | Slider | Status | Table | Text | TextBox | Tree;

export interface Button {
    part: "button";
    text: string;
    on_press: number;
    kind: "normal" | "main" | "quiet" | "delete" | "remove";
    enabled: boolean;
    key: string | null;
}

export interface CopyButton {
    part: "copy_button";
    text: string;
    copies: string;
}

// Bytes that Python holds under a key: `Held` in parts/base.py.
export interface Held {
    held: string;
}

export interface SaveButton {
    part: "save_button";
    text: string;
    file: string;
    saves: string | Held;
}

export interface OpenButton {
    part: "open_button";
    text: string;
    on_open: number;
}

export interface OpenPictureButton {
    part: "open_picture_button";
    text: string;
    on_open: number;
}

export interface Menu {
    part: "menu";
    text: string;
    buttons: Button[];
}

export interface Link {
    part: "link";
    text: string;
    page: string;
    note: string;
    mark: Mark | null;
    icon: Icon | null;
    picture: string | null;
}

export interface Message {
    text: string;
    buttons: (Button | CopyButton)[];
    kind: "normal" | "good" | "warning" | "error";
}

export interface TextBox {
    part: "text_box";
    label: string;
    hint: string | null;
    text: string | null;
    button: string | null;
    on_enter: number | null;
    on_type: number | null;
    key: string | null;
    kind: "normal" | "password" | "lines";
}

interface Checkbox {
    part: "checkbox";
    text: string;
    note: string;
    checked: boolean;
    on_press: number;
    kind: "task" | "choice" | "switch";
}

interface Dropdown {
    part: "dropdown";
    label: string;
    options: [option: string, text: string][];
    chosen: string;
    on_choose: number;
}

export interface Choice {
    part: "choice";
    label: string;
    options: [option: string, text: string][];
    chosen: string;
    on_choose: number | null;
    kind: "list" | "buttons" | "tabs" | "boxes";
    counts: Record<string, number>;
}

export interface Slider {
    part: "slider";
    label: string;
    value: number;
    low: number;
    high: number;
    step: number;
    on_change: number;
}

export interface NumberBox extends Omit<Slider, "part"> {
    part: "number_box";
}

/** Each day is a text such as 2026-05-03. */
export interface DateBox {
    part: "date_box";
    label: string;
    value: string | null;
    earliest: string | null;
    latest: string | null;
    on_change: number;
}

export interface Field {
    part: "field";
    title: string;
    inside: Part;
    error: string;
}

interface Text {
    part: "text";
    text: string;
    kind: "normal" | "quiet" | "code" | "quote" | "good" | "warning" | "error";
    as_typed: boolean;
}

export type Mark = "good" | "error";

interface Bullets {
    part: "bullets";
    texts: string[];
    mark: Mark | null;
}

export interface Code {
    part: "code";
    text: string;
    language: "python" | "other";
    on_line: number | null;
    marks: [line: number, mark: Mark][];
    show: number | null;
}

interface Post {
    part: "post";
    name: string;
    time: string;
    parts: Part[];
}

interface Empty {
    part: "empty";
    title: string;
    parts: Part[];
}

interface Loading {
    part: "loading";
    label: string;
}

interface Heading {
    part: "heading";
    text: string;
}

export interface ProgressBar {
    part: "progress_bar";
    label: string;
    done: number | null;
    total: number;
}

export interface ProgressRing {
    part: "progress_ring";
    label: string;
    done: number;
    total: number;
}

export interface AreaChart {
    part: "area_chart";
    label: string;
    values: number[];
}

export interface LineChart {
    part: "line_chart";
    label: string;
    lines: [name: string, values: number[]][];
    marks: string[];
}

export interface PlotLine {
    name: string;
    // null where the measurement is missing.
    values: (number | null)[];
    band: [low: (number | null)[], high: (number | null)[]] | null;
    // What the band shows, such as "min to max of 5 seeds", given with the band.
    band_label: string | null;
    colour: "purple" | "blue" | "emerald" | "gold" | "ruby" | null;
}

export type Scale = "linear" | "log" | "symlog";

export interface Plot {
    part: "plot";
    label: string;
    x: number[];
    lines: PlotLine[];
    x_label: string;
    y_label: string;
    scale: Scale;
    x_range: [low: number | null, high: number | null];
    y_range: [low: number | null, high: number | null];
    // The values are still being measured, so none is missing after a line's last one.
    filling: boolean;
}

export interface BarChart {
    part: "bar_chart";
    label: string;
    bars: [name: string, value: number][];
}

export interface Table {
    part: "table";
    label: string;
    columns: [title: string, kind: "text" | "number" | "wide"][];
    rows: Part[][];
    ids: string[] | null;
    chosen: string | null;
    on_choose: number | null;
}

interface Status {
    part: "status";
    text: string;
    kind: "normal" | "quiet" | "main" | "info" | "good" | "warning" | "error";
}

interface Line {
    part: "line";
    parts: Part[];
}

interface Grid {
    part: "grid";
    parts: Part[];
}

interface Fold {
    part: "fold";
    title: string;
    parts: Part[];
    count: number | null;
}

export interface Section {
    part: "section";
    title: string;
    parts: Part[];
    kind: "use" | "read";
    wide: boolean;
    as_typed: boolean;
}

// Not "Number", which is JavaScript's own.
export interface Number_ {
    part: "number";
    label: string;
    text: string;
    parts: Part[];
    icon: Icon | null;
}

export interface Twig {
    text: string;
    twigs: Twig[];
    status: Status | null;
    quiet: boolean;
    selected: boolean;
    on_press: number | null;
}

interface Outline {
    part: "outline";
    label: string;
    twigs: Twig[];
}

interface Panel {
    part: "panel";
    title: string;
    parts: Part[];
    kind: "normal" | "warning";
}

interface Branch {
    title: string;
    done: number;
    total: number;
    rows: Line[];
}

export interface Tree {
    part: "tree";
    title: string;
    text: string;
    note: string;
    done: number | null;
    total: number;
    branches: [id: string, branch: Branch][];
    selected: string | null;
}

export interface Picture {
    part: "picture";
    label: string;
    file: string | Held;
    kind: "normal" | "small";
    /** The size of the file's picture in pixels, if Python could read it. */
    place: [width: number, height: number] | null;
}

export interface Pdf {
    part: "pdf";
    label: string;
    file: string | Held;
    page: number;
}

/** In pixels of the whole picture. */
export type Edges = [left: number, top: number, right: number, bottom: number];

export interface CropBox extends Pick<Picture, "label" | "file" | "place"> {
    part: "crop_box";
    size: [width: number, height: number];
    crop: Edges;
    on_change: number;
}

export interface PaintBox extends Pick<Picture, "label" | "file" | "place"> {
    part: "paint_box";
    size: [width: number, height: number];
    /** A byte for each pixel, row by row: 0 without paint, or which of `colours` it has, counted from 1. */
    paint: { held: string };
    colours: string[];
    colour: number;
    brush: number;
    on_change: number;
}

export interface Frame {
    part: "frame";
    title: string;
    file: string;
    text: string;
    messages: [id: string, text: string][];
    on_message: number;
}

interface List {
    part: "list";
    rows: Part[][];
    ids: string[] | null;
}

/**
 * Returns whether the app did what was asked. `around` is given the function
 * that draws the answer, and must call it. If the app changed before it did
 * what was asked, `around` is first called for that change. `content` is the
 * bytes of a file that the user picked.
 */
export type Send = (
    call: number, text?: string, around?: (what: "before" | "answer", draw: () => void) => void, content?: Uint8Array<ArrayBuffer>,
) => Promise<boolean>;

/** The part of the address after the page's own, for one of the app's pages. */
export function address(page: string): string {
    return `#${encodeURIComponent(page)}`;
}

export const ICONS = {
    book: "M4 19V5a2 2 0 012-2h14v18H6a2 2 0 010-4h14",
    box: "M3 4h18v5H3zM5 9v11h14V9M10 13h4",
    chat: "M4 5h16v11H11l-5 4v-4H4z",
    check: "M4 12l5 5L20 6",
    circuit: "M7 5h5a7 7 0 010 14H7zM2 9h5M2 15h5M19 12h3",
    clock: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l4 2",
    code: "M6 3h12a3 3 0 013 3v12a3 3 0 01-3 3H6a3 3 0 01-3-3V6a3 3 0 013-3zM10 9l-3 3 3 3M14 9l3 3-3 3",
    dna: "M7 3c0 9 10 9 10 18M17 3c0 9-10 9-10 18M8 7h8M8 17h8",
    folder: "M3 18V6a2 2 0 012-2h4l3 3h7a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2z",
    grid: "M4 4h16v16H4zM4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16",
    image: "M4 4h16v16H4zM4 17l5-5 4 4 3-3 4 4M15 8.5h.01",
    keyboard: "M3 6h18v12H3zM7 10h.01M12 10h.01M17 10h.01M8 14h8",
    network: "M5 8.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5zM5 20.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5zM19 14.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5zM7.3 7l9.4 4M7.3 17l9.4-4",
    palette: "M12 3a9 9 0 100 18c2 0 2-1.5 1.5-2.5-.8-1.5.2-3 2-3H18a3 3 0 003-3C21 7 17 3 12 3zM8 9h.01M12 7h.01M16 9h.01M7 13h.01",
    pen: "M4 20l1-5L16 4l4 4L9 19zM13 7l4 4",
    plan: "M3 3h18v18H3zM3 12h7M14 12h7M12 3v5M12 21v-4",
    robot: "M6 9h12a2 2 0 012 2v7a2 2 0 01-2 2H6a2 2 0 01-2-2v-7a2 2 0 012-2zM12 9V4M9 13v2M15 13v2",
    tag: "M3 5a2 2 0 012-2h7l9 9a2 2 0 010 2.8l-6.2 6.2a2 2 0 01-2.8 0l-9-9zM8 8h.01",
    terminal: "M6 3h12a3 3 0 013 3v12a3 3 0 01-3 3H6a3 3 0 01-3-3V6a3 3 0 013-3zM7 9l3 3-3 3M12 15h5",
    tree: "M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4",
    trend: "M3 17l6-6 4 4 8-9M15 6h6v6",
};

type Icon = keyof typeof ICONS;

export function source(file: string): string {
    return file.startsWith("https://") ? file : `files/${file.split("/").map(encodeURIComponent).join("/")}`;
}
