// The menu with the dark look, the light ones and the size of the text.

import { useId, useState, useSyncExternalStore } from "react";

import { PopupView } from "./inputs";
import { largest, readLook, readSize, smallest, subscribeLook, writeLook, writeSize } from "./store";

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

function resize(size: number) {
    writeSize(Math.min(largest, Math.max(smallest, Math.round(size))));
    dispatchEvent(new Event("look"));
}

// The buttons use aria-disabled, because a button that turns disabled loses the keyboard's focus.
function SizeView() {
    const id = useId();
    const size = useSyncExternalStore(subscribeLook, readSize);
    // What the user is typing, which may not be a size yet.
    const [typed, type] = useState<string>();
    // When another tab changes the size, the box shows it and drops what was typed. What the user typed here, such as "05", stays.
    const [shown, show] = useState(size);
    if (size !== shown) {
        show(size);
        if (Number(typed) !== size) type(undefined);
    }

    function finish() {
        if (typed !== undefined && typed !== "") resize(Number(typed));
        type(undefined);
    }

    return (
        <div className="size">
            <label htmlFor={id}>Text size</label>
            <button type="button" aria-label="Smaller text" aria-disabled={size <= smallest} onClick={() => resize(size - 1)}>−</button>
            <input
                id={id} type="number" min={smallest} max={largest} step={1} value={typed ?? size}
                onChange={({ target }) => {
                    type(target.value);
                    const wanted = Number(target.value);
                    if (Number.isInteger(wanted) && wanted >= smallest && wanted <= largest) resize(wanted);
                }}
                onBlur={finish}
                onKeyDown={({ key }) => {
                    if (key === "Enter") finish();
                }}
            />
            <button type="button" aria-label="Larger text" aria-disabled={size >= largest} onClick={() => resize(size + 1)}>+</button>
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
                )), <SizeView key="size" />]}
            />
        </div>
    );
}
