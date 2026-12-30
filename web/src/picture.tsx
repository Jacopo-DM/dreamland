// A picture, from a file or from the bytes that Python holds.

import { type CSSProperties, useEffect, useRef, useState } from "react";

import { Problem } from "./buttons";
import { acquire, ready, release } from "./held";
import { type Picture, source } from "./types";

export function PictureView({ part: { label, file, kind, place } }: { part: Picture }) {
    const key = typeof file === "string" ? null : file.held;
    // The old picture stays until the new one is here.
    const [shown, show] = useState(() => (key === null ? undefined : ready(key)));
    // The key of the bytes that did not come.
    const [failed, fail] = useState<string>();

    // Until the first picture is here, or cannot be shown, its place has its size.
    const [waiting, wait] = useState(true);
    const kept = waiting && place !== null ? { "--wide": `${place[0]}px`, "--shape": place[0] / place[1] } as CSSProperties : undefined;

    // The key of the newest picture, and of the one on the screen, whose address must stay.
    const wanted = useRef<string | null>(null);
    const held = useRef<string | null>(null);
    const loading = useRef(false);

    // One at a time. If a new picture ended the wait for the one before, an app
    // that changes it faster than it comes would show none.
    async function load() {
        if (loading.current) return;
        loading.current = true;
        while (wanted.current !== held.current) {
            const next = wanted.current;
            let url: string | undefined;
            if (next !== null) {
                try {
                    url = await acquire(next);
                } catch (error) {
                    console.error(error);
                    release(next);
                    if (wanted.current !== next) continue;
                    fail(next);
                    wait(false);
                    break;
                }
            }
            if (held.current !== null) release(held.current);
            held.current = next;
            show(url);
        }
        loading.current = false;
    }

    useEffect(() => {
        wanted.current = key;
        void load();
    }, [key]);

    // Once this part is gone, it wants no picture, so it lets go of the address.
    useEffect(() => () => {
        wanted.current = null;
        void load();
    }, []);

    // The website of a picture has no need to know which app shows it.
    return (
        <>
            <img
                className={`picture ${kind}${kept === undefined ? "" : " waiting"}`} style={kept}
                onLoad={() => wait(false)} onError={() => wait(false)}
                src={typeof file === "string" ? source(file) : shown} alt={label}
                loading="lazy" decoding="async" referrerPolicy="no-referrer"
            />
            {key !== null && key === failed && <Problem text={`${label} cannot be shown.`} onDismiss={() => fail(undefined)} />}
        </>
    );
}
