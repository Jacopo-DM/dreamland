// The switch between the dark look and the light ones.

import { useSyncExternalStore } from "react";

import { PopupView } from "./inputs";
import { readLook, writeLook } from "./store";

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

function subscribe(listener: () => void) {
    addEventListener("look", listener);
    addEventListener("storage", listener);
    return () => {
        removeEventListener("look", listener);
        removeEventListener("storage", listener);
    };
}

export function LookSwitch() {
    const chosen = useSyncExternalStore(subscribe, readLook);
    const icon = looks.find(([look]) => look === chosen)?.[2];
    return (
        <div className="look">
            <PopupView
                label="Light or dark" face={<svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon} /></svg>}
                lines={(close) => looks.map(([look, text]) => (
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
                ))}
            />
        </div>
    );
}
