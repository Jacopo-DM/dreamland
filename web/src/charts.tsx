// The charts, and what shows how much is done.

import { type CSSProperties, useId, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";

import { letters, longestWord } from "./letters";
import { useSides } from "./sides";
import { readSize, subscribeLook } from "./store";
import { type AreaChart, type BarChart, type LineChart, type ProgressBar, type ProgressRing } from "./types";

const SIZE = { left: 34, right: 10, top: 12, bottom: 28 };
// Of a letter of 12px, on average.
const LETTER = 6.6;

// A round number of at least `most`, which three steps divide well.
function roundUp(most: number): number {
    if (most === 0) return 3;
    const unit = 10 ** Math.floor(Math.log10(most / 3));
    const step = [1, 2, 5, 10].find((each) => 3 * each * unit >= most) ?? 10;
    return 3 * step * unit;
}

function short(value: number): string {
    return new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 3 }).format(value);
}

// The marks that do not touch the one before. An empty mark takes no space.
function fitting(marks: string[], x: (index: number) => number, letter: number): Set<number> {
    const shown = new Set<number>();
    let end = -Infinity;
    marks.forEach((mark, index) => {
        const size = letters(mark) * letter;
        const start = index === 0 ? x(index) : x(index) - (index === marks.length - 1 ? size : size / 2);
        if (mark === "" || start < end) return;
        shown.add(index);
        end = start + size + letter;
    });
    return shown;
}

export function LineChartView({ part: { label, lines, marks } }: { part: LineChart }) {
    const fill = useId();
    const drawing = useRef<SVGSVGElement>(null);
    // One unit of the drawing is one pixel, so that the letters have the same size in every window.
    const [width, setWidth] = useState(400);
    useLayoutEffect(() => {
        const svg = drawing.current;
        if (svg === null) return;
        const measure = () => {
            // A chart in a closed fold has no width.
            const { width } = svg.getBoundingClientRect();
            if (width > 0) setWidth(width);
        };
        measure();
        const watch = new ResizeObserver(() => flushSync(measure));
        watch.observe(svg);
        return () => watch.disconnect();
    }, []);
    const height = width * 3 / 8;
    // The space around the lines grows with the letters in it, as --grow in 1-page.css.
    const grow = Math.max(1, useSyncExternalStore(subscribeLook, readSize) / 14);
    const { right } = SIZE;
    const [left, top, bottom] = [SIZE.left * grow, SIZE.top * grow, SIZE.bottom * grow];
    const high = roundUp(Math.max(0, ...lines.flatMap(([, values]) => values)));
    const inside = width - left - right;
    const x = (index: number) => left + (marks.length < 2 ? inside / 2 : index * inside / (marks.length - 1));
    const y = (value: number) => top + height - height * value / high;
    const points = (values: number[]) => values.map((value, index) => `${x(index)},${y(value)}`).join(" ");
    const [main] = lines;
    const fits = fitting(marks, x, LETTER * grow);
    const told = lines.map(([name, values]) => `${name} ${values.join(", ")}`).join("; ");
    return (
        <figure className="lines">
            <figcaption>
                {lines.map(([name], index) => <span key={name} className={`line-${index}`}><i />{name}</span>)}
            </figcaption>
            <svg ref={drawing} viewBox={`0 0 ${width} ${top + height + bottom}`} role="img" aria-label={`${label}: ${told}`}>
                <linearGradient id={fill} x1="0" y1="0" x2="0" y2="1">
                    <stop className="top" offset="0" />
                    <stop className="bottom" offset="1" />
                </linearGradient>
                {[0, 1, 2, 3].map((step) => (
                    <g key={step}>
                        <path d={`M${left} ${y(high * step / 3)}H${width - right}`} />
                        <text x={left - 8} y={y(high * step / 3) + 4 * grow} textAnchor="end">{short(high * step / 3)}</text>
                    </g>
                ))}
                {marks.map((mark, index) => fits.has(index) && (
                    <text
                        key={index} x={x(index)} y={top + height + 22 * grow}
                        textAnchor={marks.length > 1 && index === marks.length - 1 ? "end" : index === 0 ? "start" : "middle"}
                    >
                        {mark}
                    </text>
                ))}
                {main !== undefined && marks.length > 1 && (
                    <polygon points={`${x(0)},${y(0)} ${points(main[1])} ${x(marks.length - 1)},${y(0)}`} fill={`url(#${fill})`} />
                )}
                {lines.map(([name, values], index) => values.length === 1
                    ? <circle key={name} className={`line-${index}`} cx={x(0)} cy={y(values[0] ?? 0)} r="3" />
                    : <polyline key={name} className={`line-${index}`} points={points(values)} />)}
            </svg>
        </figure>
    );
}

// A longer word below a bar goes on in the next line.
const LONGEST_WORD = 10;

export function BarChartView({ part: { label, bars } }: { part: BarChart }) {
    const box = useRef<HTMLElement>(null);
    const scrolls = useSides(box);
    // Each bar has room for its number and a word. If the card is too narrow for all, they scroll.
    const longest = Math.max(1, ...bars.map(([name, value]) => Math.max(short(value).length, Math.min(LONGEST_WORD, longestWord(name)))));
    const most = Math.max(0, ...bars.map(([, value]) => value)) || 1;
    return (
        <figure
            ref={box} className="bars" role="img" tabIndex={scrolls ? 0 : undefined} style={{ "--longest": longest } as CSSProperties}
            aria-label={`${label}: ${bars.map(([name, value]) => `${name} ${value}`).join(", ")}`}
        >
            {bars.map(([name, value]) => (
                <div key={name}>
                    <div>
                        <span>{short(value)}</span>
                        <i style={{ height: `${80 * value / most}px` }} />
                    </div>
                    <span>{name}</span>
                </div>
            ))}
        </figure>
    );
}

const MOST_SEGMENTS = 24;

export function ProgressBarView({ part: { label, done, total } }: { part: ProgressBar }) {
    // Each segment stands for the same whole number.
    let count = Math.min(total, MOST_SEGMENTS);
    while (total % count !== 0) count -= 1;
    const filled = (done ?? 0) * count / total;
    return (
        <div
            className={done === null ? "progress unknown" : "progress"}
            role="progressbar"
            aria-label={label}
            aria-valuemin={0}
            aria-valuemax={total}
            aria-valuenow={done ?? undefined}
        >
            {Array.from({ length: count }, (_, index) => (
                <i key={index}><b style={{ width: `${100 * Math.min(Math.max(filled - index, 0), 1)}%` }} /></i>
            ))}
        </div>
    );
}

export function shareOf(done: number, total: number): number {
    return total === 0 ? 0 : done / total;
}

export function Ring({ size, radius, share }: { size: number; radius: number; share: number }) {
    const middle = size / 2;
    const round = 2 * Math.PI * radius;
    return (
        <svg viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
            <circle cx={middle} cy={middle} r={radius} />
            <circle className="done" cx={middle} cy={middle} r={radius} strokeDasharray={`${share * round} ${round}`} />
        </svg>
    );
}

export function ProgressRingView({ part: { label, done, total } }: { part: ProgressRing }) {
    const share = shareOf(done, total);
    return (
        <div
            className="ring"
            role="progressbar"
            aria-label={label}
            aria-valuemin={0}
            aria-valuemax={total}
            aria-valuenow={done}
        >
            <Ring size={64} radius={26} share={share} />
            {/* 100% only when all of it is done. */}
            <span>{share === 1 ? 100 : Math.min(Math.round(100 * share), 99)}%</span>
        </div>
    );
}

const CHART = { width: 180, height: 44, space: 4 };

export function AreaChartView({ part: { label, values } }: { part: AreaChart }) {
    const fill = useId();
    const { width, height, space } = CHART;
    const top = Math.max(0, ...values) || 1;
    // One value is a flat line.
    const shown = values.length === 1 ? [...values, ...values] : values;
    const line = shown
        .map((value, index) => `${index * width / (shown.length - 1)},${height - (height - space) * value / top}`)
        .join(" ");
    return (
        <figure className="chart" role="img" aria-label={`${label}: ${values.join(", ")}`}>
            <svg viewBox={`0 ${-space} ${width} ${height + 2 * space}`} preserveAspectRatio="none">
                <linearGradient id={fill} x1="0" y1="0" x2="0" y2="1">
                    <stop className="top" offset="0" />
                    <stop className="bottom" offset="1" />
                </linearGradient>
                <polygon points={`0,${height} ${line} ${width},${height}`} fill={`url(#${fill})`} />
                <polyline points={line} />
            </svg>
            <figcaption className="label">{label}</figcaption>
        </figure>
    );
}
