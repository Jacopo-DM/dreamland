// Where an app's data is kept, and the look and the size of the text that the user chose.

export interface Store {
    read(): string | undefined;
    write(data: string): void;
    /** Tells that the app can be used now. */
    started(): void;
}

/** What the page asks of the installed app that shows it: `Request` in Shell.swift. */
type Request =
    | { op: "load" }
    | { op: "save"; data: string }
    | { op: "started"; milliseconds: number };

/** What the user chose with the switch, the light look that they chose last, the size of the text, and whether they folded the sidebar: `Look` in Shell.swift. */
interface Look {
    look?: string;
    light?: string;
    size?: number;
    folded?: boolean;
}

declare global {
    interface Window {
        webkit?: {
            messageHandlers?: {
                dreamland?: { postMessage(request: Request): Promise<string | null> };
                dreamlandLook?: { postMessage(look: Look): Promise<null> };
            };
        };
        /** An installed app sets this before the page loads, because it keeps the look itself. */
        dreamlandLook?: Look;
    }
}

// Every app has the same address, so each keeps its look under its own name.
// The script in index.html reads the look too, and draws it.
const lookKey = (name: "look" | "light" | "size") => `dreamland-${name}:${document.documentElement.dataset.app}`;

export function readLook(): string {
    const look = window.dreamlandLook === undefined ? localStorage.getItem(lookKey("look")) : window.dreamlandLook.look;
    return look ?? "device";
}

export function writeLook(look: string) {
    const chosen: Look = look === "silver" || look === "ivory" ? { look, light: look } : { look };
    if (window.dreamlandLook === undefined) {
        for (const name of ["look", "light"] as const) {
            if (chosen[name] !== undefined) localStorage.setItem(lookKey(name), chosen[name]);
        }
    } else {
        tellShell(chosen);
    }
}

export const smallest = 5;
export const largest = 40;

export function readSize(): number {
    const size = Number(window.dreamlandLook === undefined ? localStorage.getItem(lookKey("size")) : window.dreamlandLook.size);
    // Without a size that the menu can give, the default in 1-page.css, as in index.html.
    return Number.isInteger(size) && size >= smallest && size <= largest ? size : 14;
}

export function writeSize(size: number) {
    if (window.dreamlandLook === undefined) localStorage.setItem(lookKey("size"), String(size));
    else tellShell({ size });
}

/** Calls the listener when the look or the size of the text may have changed, in this tab or in another one. */
export function subscribeLook(listener: () => void) {
    addEventListener("look", listener);
    addEventListener("storage", listener);
    return () => {
        removeEventListener("look", listener);
        removeEventListener("storage", listener);
    };
}

function tellShell(chosen: Look) {
    window.dreamlandLook = { ...window.dreamlandLook, ...chosen };
    // As below, main.tsx shows an error.
    void window.webkit!.messageHandlers!.dreamlandLook!.postMessage(window.dreamlandLook);
}

const foldedKey = `dreamland-sidebar:${document.documentElement.dataset.app}`;

export const readFolded = () =>
    window.dreamlandLook === undefined ? localStorage.getItem(foldedKey) === "folded" : window.dreamlandLook.folded === true;

export function writeFolded(folded: boolean) {
    if (window.dreamlandLook === undefined) localStorage.setItem(foldedKey, folded ? "folded" : "open");
    else tellShell({ folded });
}

export async function openStore(app: string): Promise<Store> {
    const shell = window.webkit?.messageHandlers?.dreamland;
    if (shell === undefined) return browserStore(app);

    // No other tab can change the data, so it is loaded only once.
    // Pyodide turns undefined into None, but not null.
    let data = await shell.postMessage({ op: "load" }) ?? undefined;
    // A request that fails rejects its promise, and main.tsx shows that as an error.
    return {
        read: () => data,
        write(changed) {
            data = changed;
            void shell.postMessage({ op: "save", data: changed });
        },
        started: () => void shell.postMessage({ op: "started", milliseconds: performance.now() }),
    };
}

function browserStore(app: string): Store {
    // Every app has the same address, so each keeps its data under its own name.
    const key = `dreamland:${app}`;
    return {
        read: () => localStorage.getItem(key) ?? undefined,
        write: (data) => localStorage.setItem(key, data),
        started() {},
    };
}
