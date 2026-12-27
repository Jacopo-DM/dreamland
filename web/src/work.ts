// Lets a button show that its function runs.

import { useState } from "react";

// The press that waits until the browser has drawn its button.
let held: (() => void) | undefined;

/** Does the press that waits, if there is one, before anything else happens. */
export function release() {
    const run = held;
    held = undefined;
    run?.();
}

// The function of an app in the page runs on the page's own thread, where
// nothing can be drawn until it ends. So the button is drawn first.
function afterDrawing(run: () => void) {
    release();
    held = run;
    const mine = () => {
        if (held === run) release();
    };
    requestAnimationFrame(() => setTimeout(mine));
    // A page that nobody sees is not drawn.
    setTimeout(mine, 100);
}

// A press is done before the next event, whose call would else be one of the
// old page. keys.ts imports this file, so these listeners come before all others.
for (const event of ["pointerdown", "click", "keydown", "beforeinput", "input", "change", "submit", "focusin", "message", "hashchange", "storage", "pagehide"]) {
    addEventListener(event, release, true);
}

/**
 * Returns whether what `press` started still runs, and `press`, which starts `act`.
 * `name` is what the button says, because on a newer page another button may have taken its place.
 */
export function useWork(name: string, act: () => Promise<unknown>): [boolean, () => void] {
    // The names of the presses that still run.
    const [running, setRunning] = useState<string[]>([]);

    function press() {
        const run = () => void act().finally(() => setRunning((old) => old.filter((_, index) => index !== old.indexOf(name))));
        setRunning((old) => [...old, name]);
        if (document.documentElement.dataset["python"] === "computer") run();
        else afterDrawing(run);
    }

    return [running.includes(name), press];
}
