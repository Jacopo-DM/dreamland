// A picture with a frame that the user drags over the part to keep.

import { type KeyboardEvent, type PointerEvent, useRef, useState } from "react";

import { PictureView } from "./picture";
import type { CropBox, Edges, Send } from "./types";

// What each handle moves: the left or right edge, and the top or bottom one.
type Way = -1 | 0 | 1;

const HANDLES: [name: string, x: Way, y: Way][] = [
    ["Top left corner", -1, -1], ["Top edge", 0, -1], ["Top right corner", 1, -1], ["Right edge", 1, 0],
    ["Bottom right corner", 1, 1], ["Bottom edge", 0, 1], ["Bottom left corner", -1, 1], ["Left edge", -1, 0],
];

const ARROWS: Record<string, [x: Way, y: Way]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

function between(low: number, value: number, high: number): number {
    return Math.min(Math.max(value, low), high);
}

/** One side of the frame after a move. `way` 0 moves both of its edges. */
function slide(from: number, to: number, by: number, size: number, way: Way): [from: number, to: number] {
    if (way === -1) return [between(0, from + by, to - 1), to];
    if (way === 1) return [from, between(from + 1, to + by, size)];
    const step = between(-from, by, size - to);
    return [from + step, to + step];
}

export function CropBoxView({ part, send }: { part: CropBox; send: Send }) {
    const { label, file, size: [width, height], crop, on_change } = part;
    // Where the user has the frame, until the app has answered.
    const [moved, move] = useState<Edges>();
    const [left, top, right, bottom] = moved ?? crop;
    const area = useRef<HTMLDivElement>(null);
    // Where the pointer and the frame were when the drag began.
    const drag = useRef<{ x: number; y: number; edges: Edges }>(undefined);

    function after([left, top, right, bottom]: Edges, x: number, y: number, wayX: Way, wayY: Way): Edges {
        // A handle in the middle of an edge moves only that edge.
        const whole = wayX === 0 && wayY === 0;
        const [newLeft, newRight] = whole || wayX !== 0 ? slide(left, right, x, width, wayX) : [left, right];
        const [newTop, newBottom] = whole || wayY !== 0 ? slide(top, bottom, y, height, wayY) : [top, bottom];
        return [newLeft, newTop, newRight, newBottom];
    }

    async function give(edges: Edges) {
        if (String(edges) !== String(crop)) await send(on_change, JSON.stringify(edges));
        // Unless the user has gone on meanwhile.
        move((other) => other === edges ? undefined : other);
    }

    // The same for the frame, which moves as a whole, and for each handle.
    function moves(wayX: Way, wayY: Way) {
        return {
            onPointerDown(event: PointerEvent) {
                if (event.button !== 0 || event.ctrlKey || !event.isPrimary) return;
                event.currentTarget.setPointerCapture(event.pointerId);
                drag.current = { x: event.clientX, y: event.clientY, edges: [left, top, right, bottom] };
            },
            onPointerMove(event: PointerEvent) {
                const box = area.current?.getBoundingClientRect();
                if (drag.current === undefined || box === undefined || box.width === 0 || box.height === 0) return;
                const { x, y, edges } = drag.current;
                const alongX = Math.round((event.clientX - x) * width / box.width);
                const alongY = Math.round((event.clientY - y) * height / box.height);
                move(after(edges, alongX, alongY, wayX, wayY));
            },
            onPointerUp() {
                if (drag.current === undefined) return;
                drag.current = undefined;
                if (moved !== undefined) void give(moved);
            },
            onPointerCancel() {
                drag.current = undefined;
                move(undefined);
            },
            onKeyDown(event: KeyboardEvent) {
                const arrow = ARROWS[event.key];
                if (arrow === undefined || event.metaKey || event.ctrlKey || event.altKey) return;
                event.preventDefault();
                event.stopPropagation();
                const far = event.shiftKey ? 10 : 1;
                move(after([left, top, right, bottom], arrow[0] * far, arrow[1] * far, wayX, wayY));
            },
            // A held key gives the app only the last place.
            onKeyUp(event: KeyboardEvent) {
                if (event.key in ARROWS && moved !== undefined) void give(moved);
            },
            // The key may come up elsewhere, as after a switch to another app.
            onBlur() {
                if (drag.current === undefined && moved !== undefined) void give(moved);
            },
        };
    }

    return (
        <div className="crop-box" ref={area} role="group" aria-label={label}>
            <PictureView part={{ part: "picture", label, file, kind: "normal" }} />
            <div
                className="crop-frame"
                style={{
                    left: `${100 * left / width}%`, top: `${100 * top / height}%`,
                    width: `${100 * (right - left) / width}%`, height: `${100 * (bottom - top) / height}%`,
                }}
            >
                <button type="button" className="crop-inside" aria-label="Whole frame" {...moves(0, 0)} />
                {HANDLES.map(([name, x, y]) => (
                    <button
                        key={name} type="button" aria-label={name} {...moves(x, y)}
                        className="crop-handle" data-x={x} data-y={y}
                    />
                ))}
            </div>
        </div>
    );
}
