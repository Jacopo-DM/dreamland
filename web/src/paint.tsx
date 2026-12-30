// A picture that the user paints on.

import { type PointerEvent, useEffect, useLayoutEffect, useRef, useState } from "react";

import { Problem } from "./buttons";
import { content } from "./held";
import { PictureView } from "./picture";
import type { PaintBox, Send } from "./types";

type Point = [x: number, y: number];
type Box = [left: number, top: number, right: number, bottom: number];

/** Paints what a round brush touches on a straight way. Returns the box around what changed, if anything did. */
function stroke(
    paint: Uint8Array, [width, height]: Point, [fromX, fromY]: Point, [toX, toY]: Point, across: number, colour: number,
): Box | undefined {
    // The thinnest brush still touches the middle of the pixel that it is on.
    const radius = Math.max(across / 2, Math.SQRT1_2);
    const [wayX, wayY] = [toX - fromX, toY - fromY];
    const length = wayX * wayX + wayY * wayY;
    const left = Math.max(0, Math.floor(Math.min(fromX, toX) - radius));
    const right = Math.min(width, Math.ceil(Math.max(fromX, toX) + radius));
    const top = Math.max(0, Math.floor(Math.min(fromY, toY) - radius));
    const bottom = Math.min(height, Math.ceil(Math.max(fromY, toY) + radius));
    let changed = false;
    for (let row = top; row < bottom; row++) {
        for (let column = left; column < right; column++) {
            const [x, y] = [column + 0.5 - fromX, row + 0.5 - fromY];
            const share = length === 0 ? 0 : Math.min(Math.max((x * wayX + y * wayY) / length, 0), 1);
            const [offX, offY] = [x - share * wayX, y - share * wayY];
            const pixel = row * width + column;
            if (offX * offX + offY * offY > radius * radius || paint[pixel] === colour) continue;
            paint[pixel] = colour;
            changed = true;
        }
    }
    return changed ? [left, top, right, bottom] : undefined;
}

export function PaintBoxView({ part, send }: { part: PaintBox; send: Send }) {
    const { label, file, size: [width, height], paint: { held: key }, colours, colour, brush, on_change } = part;
    const canvas = useRef<HTMLCanvasElement>(null);
    // The paint on the screen, a byte for each pixel. There is none until Python's is here.
    const paint = useRef<Uint8Array<ArrayBuffer>>(undefined);
    // The newest paint that came from Python.
    const stored = useRef<{ key: string; bytes: Uint8Array<ArrayBuffer> }>(undefined);
    // How many strokes the app has not answered yet.
    const waiting = useRef(0);
    const wanted = useRef(key);
    // Which pointer paints, where it was last, the paint before the stroke, and whether the stroke changed anything.
    const drag = useRef<{ id: number; at: Point; before: Uint8Array<ArrayBuffer>; changed: boolean }>(undefined);
    // The key of the paint that did not come.
    const [failed, fail] = useState<string>();

    function draw([left, top, right, bottom]: Box) {
        const context = canvas.current?.getContext("2d");
        if (!context || paint.current === undefined || right <= left || bottom <= top) return;
        const image = context.createImageData(right - left, bottom - top);
        const pixels = new Uint32Array(image.data.buffer);
        // Red comes first in the memory, so it is the lowest byte of the number.
        const inks = [0, ...colours.map((each) => {
            const [red, green, blue] = [1, 3, 5].map((start) => parseInt(each.slice(start, start + 2), 16)) as [number, number, number];
            return (0xff000000 | (blue << 16) | (green << 8) | red) >>> 0;
        })];
        let next = 0;
        for (let row = top; row < bottom; row++) {
            for (let pixel = row * width + left; pixel < row * width + right; pixel++) pixels[next++] = inks[paint.current[pixel]!]!;
        }
        context.putImageData(image, left, top);
    }

    /** Shows Python's paint, unless the user has painted since. */
    function settle() {
        if (drag.current !== undefined || waiting.current > 0 || stored.current?.key !== wanted.current) return;
        paint.current = stored.current.bytes.slice();
        draw([0, 0, width, height]);
    }

    // An answer may come after a newer drawing, whose size and colours count.
    const show = useRef(settle);
    useLayoutEffect(() => {
        show.current = settle;
    });

    // Paint on another picture means nothing here.
    const picture = JSON.stringify([file, width, height]);
    useLayoutEffect(() => {
        drag.current = undefined;
        paint.current = undefined;
    }, [picture]);

    useLayoutEffect(() => {
        wanted.current = key;
    }, [key]);

    useEffect(() => {
        if (stored.current?.key === key) {
            settle();
            return;
        }
        let gone = false;
        content(key).then((blob) => blob.arrayBuffer()).then(
            (bytes) => {
                if (gone) return;
                stored.current = { key, bytes: new Uint8Array(bytes) };
                show.current();
            },
            (error: unknown) => {
                if (gone) return;
                console.error(error);
                fail(key);
            },
        );
        return () => {
            gone = true;
        };
    }, [key, picture, String(colours)]);

    function place(event: { clientX: number; clientY: number }, box: DOMRect): Point {
        return [(event.clientX - box.left) * width / box.width, (event.clientY - box.top) * height / box.height];
    }

    function follow(event: PointerEvent) {
        const box = canvas.current?.getBoundingClientRect();
        if (drag.current?.id !== event.pointerId || paint.current === undefined || !box?.width || !box.height) return;
        // The browser may put several moves into one event.
        const all = event.nativeEvent.getCoalescedEvents?.() ?? [];
        for (const each of [...all, event]) {
            const to = place(each, box);
            const changed = stroke(paint.current, [width, height], drag.current.at, to, brush, colour);
            drag.current.at = to;
            if (changed === undefined) continue;
            drag.current.changed = true;
            draw(changed);
        }
    }

    async function give(bytes: Uint8Array<ArrayBuffer>) {
        waiting.current += 1;
        try {
            await send(on_change, "", undefined, bytes);
        } finally {
            waiting.current -= 1;
            // The app may have refused the stroke.
            show.current();
        }
    }

    return (
        // The browser must not drag the picture itself: CropBoxView says why.
        <div className="paint-box" role="group" aria-label={label} onDragStart={(event) => event.preventDefault()}>
            <PictureView part={{ part: "picture", label, file, kind: "normal", place: part.place }} />
            <canvas
                ref={canvas} width={width} height={height} aria-hidden="true"
                onPointerDown={(event) => {
                    if (drag.current !== undefined || paint.current === undefined) return;
                    if (event.button !== 0 || event.ctrlKey || !event.isPrimary) return;
                    // Before the picture is here, the canvas is not as large as it will be.
                    const image = canvas.current?.parentElement?.querySelector("img");
                    if (!image?.complete || image.naturalWidth === 0) return;
                    event.currentTarget.setPointerCapture(event.pointerId);
                    const at = place(event, event.currentTarget.getBoundingClientRect());
                    drag.current = { id: event.pointerId, at, before: paint.current.slice(), changed: false };
                    follow(event);
                }}
                onPointerMove={follow}
                onPointerUp={(event) => {
                    if (drag.current?.id !== event.pointerId) return;
                    follow(event);
                    const { changed } = drag.current;
                    drag.current = undefined;
                    if (changed && paint.current !== undefined) void give(paint.current.slice());
                    else settle();
                }}
                onPointerCancel={(event) => {
                    if (drag.current?.id !== event.pointerId) return;
                    paint.current = drag.current.before;
                    drag.current = undefined;
                    draw([0, 0, width, height]);
                    settle();
                }}
            />
            {key === failed && <Problem text={`The paint on ${label} cannot be shown.`} onDismiss={() => fail(undefined)} />}
        </div>
    );
}
