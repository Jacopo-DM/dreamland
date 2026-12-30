// What part of an axis a plot shows, and where a log axis has its lines.

import uPlot from "uplot";

export type Bounds = [low: number | null, high: number | null];

/** What an axis shows when nothing sets its ends, for values from `low` to `high`. */
export function automatic(axis: "x" | "y", low: number | null, high: number | null, log: boolean): Bounds {
    if (axis === "x") return [low, high];
    const [lo, hi] = [low ?? 1, high ?? 1];
    // uPlot's own log range runs out to whole powers of 10, which can leave half the plot empty.
    return log ? [lo / 1.25, hi * 1.25] : uPlot.rangeNum(lo, hi, 0.1, true) as Bounds;
}

/** The ends that a log axis can have, which has no place for 0 or less, such as the 0 of an app's range set for the linear scale. */
export const usable = ([low, high]: Bounds, log: boolean): Bounds => [log && low !== null && low <= 0 ? null : low, log && high !== null && high <= 0 ? null : high];

/** Why an axis cannot have these ends, so that it shows all values, or "" if it can. `values` is the lowest and the highest value. */
export function misfit([from, to]: Bounds, values: Bounds, auto: Bounds): string {
    if (from !== null && to !== null) return from < to ? "" : "From must be below To, so this axis shows all values.";
    // Without an automatic end, there is no value at all. At that end itself, the axis would have no length.
    if (from !== null && ((values[1] !== null && from > values[1]) || auto[1] === null || from >= auto[1])) {
        return "No value is past From yet, so this axis shows all values.";
    }
    if (to !== null && ((values[0] !== null && to < values[0]) || auto[0] === null || to <= auto[0])) {
        return "No value is before To yet, so this axis shows all values.";
    }
    return "";
}

/** The ends of an axis: those that are set where they fit, and otherwise the automatic ones. */
export function ends(wanted: Bounds, values: Bounds, auto: Bounds): Bounds {
    return misfit(wanted, values, auto) === "" ? [wanted[0] ?? auto[0], wanted[1] ?? auto[1]] : auto;
}

// A log axis labels only 1, 2 and 5 times a power of 10, and not its own edges, such as 1.087 after a zoom.
export const isRound = (tick: number) => [1, 2, 5].includes(Number((tick / 10 ** Math.floor(Math.log10(tick))).toPrecision(6)));

/** The multiples of the powers of 10 from `low` to `high`, such as 0.9, 1, 2 and 3. */
function multiples(low: number, high: number): number[] {
    const found: number[] = [];
    for (let power = Math.floor(Math.log10(low)); 10 ** power <= high; power++) {
        for (let digit = 1; digit < 10; digit++) {
            const tick = Number(`${digit}e${power}`);
            if (tick >= low && tick <= high) found.push(tick);
        }
    }
    return found;
}

/** Whether a log axis has fewer than two round numbers to label. */
export const isNarrow = (low: number, high: number) => multiples(low, high).filter(isRound).length < 2;

/** The step of a narrow log axis: 1, 2 or 5 times a power of 10. */
function evenStep(low: number, high: number): number {
    const rough = (high - low) / 5;
    const power = 10 ** Math.floor(Math.log10(rough));
    return [1, 2, 5, 10].map((digit) => digit * power).find((size) => size >= rough)!;
}

/** Where a log axis has its lines. A narrow one has them at even steps, as a linear axis does. */
export function logTicks(low: number, high: number): number[] {
    if (!isNarrow(low, high)) return [low, ...multiples(low, high).filter((tick) => tick > low)];
    const step = evenStep(low, high);
    const first = Math.ceil(low / step);
    // At most six fit. Counting up from `first` itself would never end where it is too large to grow by 1.
    return [0, 1, 2, 3, 4, 5].map((more) => Number(((first + more) * step).toPrecision(15))).filter((tick) => tick <= high);
}

/** The place of a number's first digit, such as 4 for 12,345 and -1 for 0.5. */
const place = (value: number) => Math.floor(Math.log10(value));

/** The most digits that a number can have without its rounding fault, such as that of 0.1 + 0.2. */
const FULL = 15;

/** A number as text. One with 15 zeros or more is short, such as 1E30, because it would push the plot aside. */
export function short(value: number, most = FULL): string {
    const extreme = value !== 0 && Math.abs(place(Math.abs(value))) >= FULL;
    return new Intl.NumberFormat("en", { maximumSignificantDigits: most, notation: extreme ? "scientific" : "standard" }).format(value);
}

/** The most characters that a number on an axis can have: its whole part, a point and the decimals of a tenth of the axis or less. */
export function longest(low: number, high: number): number {
    const whole = Math.max(short(Math.trunc(low)).length, short(Math.trunc(high)).length);
    // One more, for a step such as 0.25. An axis without a length has only one number.
    return high > low ? whole + 1 + Math.max(0, 1 - place((high - low) / 10)) : whole;
}

/** How many digits show a value down to its whole part, or to a thousandth of its axis if that is finer, but at least 4. */
export function digits(value: number, low: number, high: number): number {
    const step = high > low ? Math.min(1, (high - low) / 1000) : 1;
    return Math.min(FULL, Math.max(4, place(Math.abs(value)) - place(step) + 1));
}
