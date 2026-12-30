// The menu with the dark look, the light ones, the spacing, the size of the text and the width of the page.

import { useId, useState, useSyncExternalStore } from "react";

import { PopupView } from "./buttons";
import { useBoxText } from "./inputs";
import {
    largest, narrowest, readLook, readSize, readSpacing, readWidth, smallest, type Spacing, spacings, subscribeLook, widest, writeLook, writeSize,
    writeSpacing, writeWidth,
} from "./store";

const sun = "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5";
const looks: [look: string, text: string, icon: string][] = [
    ["device", "Same as the device", "M3 4h18v12H3zM8 21h8M12 16v5"],
    ["silver", "Silver", sun],
    ["ivory", "Ivory", sun],
    ["dark", "Dark", "M20 14.5A8.5 8.5 0 119.5 4a7 7 0 0010.5 10.5z"],
];

function choose(look: string) {
    writeLook(look);
    dispatchEvent(new Event("look"));
}

const spacingNames: Record<Spacing, string> = { compact: "Compact", normal: "Normal", roomy: "Roomy" };

// The menu stays open, so that the user can compare the three on the page.
function SpacingView() {
    const id = useId();
    const chosen = useSyncExternalStore(subscribeLook, readSpacing);
    return (
        <div className="size" role="group" aria-labelledby={id}>
            <span id={id}>Spacing</span>
            <div className="strip">
                {spacings.map((spacing) => (
                    <button
                        key={spacing} type="button" aria-pressed={spacing === chosen}
                        onClick={() => {
                            writeSpacing(spacing);
                            dispatchEvent(new Event("look"));
                        }}
                    >
                        {spacingNames[spacing]}
                    </button>
                ))}
            </div>
        </div>
    );
}

/** A number in the menu, which the user sets with − and + or types. */
interface Step {
    label: string;
    less: string;
    more: string;
    lowest: number;
    highest: number;
    step: number;
    read: () => number;
    write: (value: number) => void;
}

const textSize: Step = {
    label: "Text size", less: "Smaller text", more: "Larger text", lowest: smallest, highest: largest, step: 1, read: readSize, write: writeSize,
};

// In percent of the width that dreamland picks for the page, so that a page of text stays narrower than one of plots.
const pageWidth: Step = {
    label: "Page width, %", less: "Narrower page", more: "Wider page", lowest: narrowest, highest: widest, step: 10, read: readWidth, write: writeWidth,
};

// The buttons use aria-disabled, because a button that turns disabled loses the keyboard's focus.
function StepView({ step: { label, less, more, lowest, highest, step, read, write } }: { step: Step }) {
    const id = useId();
    const value = useSyncExternalStore(subscribeLook, read);
    // What the user is typing, which may not be a value yet.
    const [typed, type] = useState<string>();
    // When another tab changes the value, the box shows it and drops what was typed. What the user typed here, such as "05", stays.
    const [shown, show] = useState(value);
    if (value !== shown) {
        show(value);
        if (Number(typed) !== value) type(undefined);
    }
    const { input, keep } = useBoxText(typed ?? String(value));

    function set(wanted: number) {
        // A typed value goes to the nearest step, so that − and + stay on the steps.
        write(Math.min(highest, Math.max(lowest, Math.round(wanted / step) * step)));
        dispatchEvent(new Event("look"));
    }

    function finish() {
        if (typed !== undefined && typed !== "") set(Number(typed));
        type(undefined);
    }

    return (
        <div className="size">
            <label htmlFor={id}>{label}</label>
            <button type="button" aria-label={less} aria-disabled={value <= lowest} onClick={() => set(value - step)}>−</button>
            <input
                ref={input} id={id} type="number" min={lowest} max={highest} step={step}
                onChange={({ target }) => {
                    keep(target.value);
                    type(target.value);
                    const wanted = Number(target.value);
                    if (Number.isInteger(wanted / step) && wanted >= lowest && wanted <= highest) set(wanted);
                }}
                onBlur={finish}
                onKeyDown={({ key }) => {
                    if (key === "Enter") finish();
                }}
            />
            <button type="button" aria-label={more} aria-disabled={value >= highest} onClick={() => set(value + step)}>+</button>
        </div>
    );
}

export function LookSwitch() {
    const chosen = useSyncExternalStore(subscribeLook, readLook);
    const icon = looks.find(([look]) => look === chosen)?.[2];
    return (
        <div className="look">
            <PopupView
                label="Light or dark" face={<svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon} /></svg>}
                lines={(close) => [...looks.map(([look, text]) => (
                    <button
                        key={look} type="button" aria-pressed={look === chosen}
                        onClick={() => {
                            close();
                            choose(look);
                        }}
                    >
                        {text}
                        {look === chosen && <span aria-hidden="true">✓</span>}
                    </button>
                )), <SpacingView key="spacing" />, <StepView key="size" step={textSize} />, <StepView key="width" step={pageWidth} />]}
            />
        </div>
    );
}
