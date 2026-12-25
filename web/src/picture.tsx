// A picture, from a file or from the bytes that Python holds.

import { useEffect, useState } from "react";

import { acquire, ready, release } from "./held";
import { type Picture, source } from "./types";

export function PictureView({ part: { label, file, kind } }: { part: Picture }) {
    const key = typeof file === "string" ? null : file.held;
    // The old picture stays until the new one is here.
    const [shown, show] = useState(() => (key === null ? undefined : ready(key)));

    useEffect(() => {
        if (key === null) return;
        let gone = false;
        acquire(key).then(
            (url) => {
                if (!gone) show(url);
            },
            // The page has changed since, and its next drawing has another key.
            (error: unknown) => console.error(error),
        );
        return () => {
            gone = true;
            release(key);
        };
    }, [key]);

    // The website of a picture has no need to know which app shows it.
    return (
        <img
            className={`picture ${kind}`} src={typeof file === "string" ? source(file) : shown} alt={label}
            loading="lazy" decoding="async" referrerPolicy="no-referrer"
        />
    );
}
