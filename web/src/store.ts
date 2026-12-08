// Where an app's data is kept.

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

declare global {
    interface Window {
        webkit?: { messageHandlers?: { dreamland?: { postMessage(request: Request): Promise<string | null> } } };
    }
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
