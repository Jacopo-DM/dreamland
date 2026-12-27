// A picture with a frame that the user drags over the part to keep.

import { type KeyboardEvent, type PointerEvent, useLayoutEffect, useRef, useState } from "react";

import { PictureView } from "./picture";
import type { CropBox, Edges, Send } from "./types";

// What each handle moves: the left or right edge, and the top or bottom one.
type Way = -1 | 0 | 1;

const HANDLES: [name: string, x: Way, y: Way][] = [
    ["Top left corner", -1, -1], ["Top edge", 0, -1], ["Top right corner", 1, -1], ["Right edge", 1, 0],
    ["Bottom right corner", 1, 1], ["Bottom edge", 0, 1], ["Bottom left corner", -1, 1], ["Left edge", -1, 0],
];

const ARROWS: Record<string, [x: Way, y: Way]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

// How small a drag can make the frame on the screen, so that the next drag can still take hold of it.
const LEAST = 30;

function between(low: number, value: number, high: number): number {
    return Math.min(Math.max(value, low), high);
}

/** One side of the frame after a move, at least `least` long. `way` 0 moves both of its edges. */
function slide(from: number, to: number, by: number, size: number, least: number, way: Way): [from: number, to: number] {
    if (way === -1) return [between(0, from + by, to - least), to];
    if (way === 1) return [from, between(from + least, to + by, size)];
    const step = between(-from, by, size - to);
    return [from + step, to + step];
}

export function CropBoxView({ part, send }: { part: CropBox; send: Send }) {
    const { label, file, size: [width, height], crop, on_change } = part;
    // Where the user has the frame, until the app has answered. The events
    // read `place`, because several can come before the page is drawn again.
    const [moved, draw] = useState<Edges>();
    const place = useRef<Edges>(undefined);
    // What the app got and has not answered yet.
    const said = useRef<Edges>(undefined);
    const area = useRef<HTMLDivElement>(null);
    // Which pointer drags, where it and the frame were at the start, what `place` was then, and whether it has moved.
    const drag = useRef<{ id: number; x: number; y: number; edges: Edges; before: Edges | undefined; moved: boolean }>(undefined);
    const [left, top, right, bottom] = moved ?? crop;

    function move(edges: Edges | undefined) {
        place.current = edges;
        draw(edges);
    }

    // Edges in the pixels of another picture mean nothing here.
    const picture = JSON.stringify([file, width, height]);
    useLayoutEffect(() => {
        drag.current = undefined;
        said.current = undefined;
        move(undefined);
    }, [picture]);

    async function give() {
        const edges = place.current;
        if (edges === undefined) return;
        if (String(edges) === String(said.current ?? crop)) {
            // The very same edges as `said`, so that its answer clears them.
            move(said.current);
            return;
        }
        said.current = edges;
        await send(on_change, JSON.stringify(edges));
        // Unless the user has gone on meanwhile.
        if (said.current === edges) said.current = undefined;
        if (place.current === edges) move(undefined);
    }

    // The same for the frame, which moves as a whole, and for each handle.
    function moves(wayX: Way, wayY: Way) {
        function shift([left, top, right, bottom]: Edges, x: number, y: number, leastX: number, leastY: number) {
            // A handle in the middle of an edge moves only that edge.
            const whole = wayX === 0 && wayY === 0;
            // The frame may be smaller already.
            const [newLeft, newRight] = whole || wayX !== 0
                ? slide(left, right, x, width, Math.min(leastX, right - left), wayX) : [left, right];
            const [newTop, newBottom] = whole || wayY !== 0
                ? slide(top, bottom, y, height, Math.min(leastY, bottom - top), wayY) : [top, bottom];
            move([newLeft, newTop, newRight, newBottom]);
        }

        function follow(event: PointerEvent) {
            const box = area.current?.getBoundingClientRect();
            if (drag.current?.id !== event.pointerId || box === undefined || box.width === 0 || box.height === 0) return;
            const { x, y, edges, moved } = drag.current;
            // The app may have moved the frame since the press.
            if (!moved && event.clientX === x && event.clientY === y) return;
            drag.current.moved = true;
            const [scaleX, scaleY] = [width / box.width, height / box.height];
            shift(
                edges, Math.round((event.clientX - x) * scaleX), Math.round((event.clientY - y) * scaleY),
                Math.ceil(LEAST * scaleX), Math.ceil(LEAST * scaleY),
            );
        }

        return {
            onPointerDown(event: PointerEvent) {
                if (drag.current !== undefined || event.button !== 0 || event.ctrlKey || !event.isPrimary) return;
                // Before the picture is here, the box is not as large as it will be.
                const image = area.current?.querySelector("img");
                if (!image?.complete || image.naturalWidth === 0) return;
                event.currentTarget.setPointerCapture(event.pointerId);
                drag.current = {
                    id: event.pointerId, x: event.clientX, y: event.clientY,
                    edges: place.current ?? crop, before: place.current, moved: false,
                };
            },
            onPointerMove: follow,
            // It may have moved since the last event.
            onPointerUp(event: PointerEvent) {
                if (drag.current?.id !== event.pointerId) return;
                follow(event);
                drag.current = undefined;
                void give();
            },
            onPointerCancel(event: PointerEvent) {
                if (drag.current?.id !== event.pointerId) return;
                if (drag.current.moved) move(drag.current.before);
                drag.current = undefined;
                void give();
            },
            onKeyDown(event: KeyboardEvent) {
                const arrow = ARROWS[event.key];
                if (arrow === undefined || event.metaKey || event.ctrlKey || event.altKey) return;
                event.preventDefault();
                event.stopPropagation();
                if (drag.current !== undefined) return;
                const far = event.shiftKey ? 10 : 1;
                shift(place.current ?? crop, arrow[0] * far, arrow[1] * far, 1, 1);
            },
            // A held key gives the app only the last place.
            onKeyUp(event: KeyboardEvent) {
                if (event.key in ARROWS && drag.current === undefined) void give();
            },
            // The key may come up elsewhere, as after a switch to another app.
            onBlur() {
                if (drag.current === undefined) void give();
            },
        };
    }

    return (
        // When the app moves the frame away from under a held mouse, the browser would drag the picture itself.
        // WebKit on Linux even crashes then.
        <div className="crop-box" ref={area} role="group" aria-label={label} onDragStart={(event) => event.preventDefault()}>
            <PictureView part={{ part: "picture", label, file, kind: "normal", place: part.place }} />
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
