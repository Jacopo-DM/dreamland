// Starts the app's Python inside the page.

/** A running app: `Session` in session.py. */
export interface Session {
    reply(): string;
    send(event: string, content?: Uint8Array): string;
    load(saved: string | undefined): string;
    held(key: string): Uint8Array<ArrayBuffer>;
}

// Bytes of Python, which stay there until they are let go of by hand.
interface Bytes {
    toJs(): Uint8Array<ArrayBuffer>;
    destroy(): void;
}

interface PythonSession {
    reply(): string;
    send(event: string, content?: Uint8Array): string;
    load(saved: string | undefined): string;
    held(key: string): Bytes;
}

interface Pyodide {
    loadPackage(name: string, options: {
        messageCallback: (text: string) => void;
        errorCallback: (text: string) => void;
    }): Promise<unknown>;
    unpackArchive(content: ArrayBuffer, format: string): void;
    pyimport(module: "dreamland.session"): { start(module: string, saved: string | undefined): PythonSession };
}

export async function startPython(app: string, saved: string | undefined): Promise<Session> {
    const path = "./pyodide/pyodide.mjs";
    const { loadPyodide } = await import(path) as { loadPyodide(): Promise<Pyodide> };
    const [pyodide, code] = await Promise.all([
        loadPyodide(),
        download("python.zip"),
        // loadPyodide never settles if this file does not load, and may not
        // report it. So load it here too, only to notice a failure.
        download("pyodide/pyodide.asm.wasm"),
    ]);

    // loadPackage reports a failed download only through errorCallback.
    const problems: string[] = [];
    await pyodide.loadPackage("pydantic", {
        messageCallback: () => {},
        errorCallback: (text) => problems.push(text),
    });
    if (problems.length > 0) throw new Error(problems.join("\n"));

    pyodide.unpackArchive(code, "zip");
    const session = pyodide.pyimport("dreamland.session").start(app, saved);
    return {
        reply: () => session.reply(),
        load: (stored) => session.load(stored),
        // Python would get an `undefined` as None.
        send: (event, content) => content === undefined ? session.send(event) : session.send(event, content),
        held(key) {
            const bytes = session.held(key);
            try {
                return bytes.toJs();
            } finally {
                bytes.destroy();
            }
        },
    };
}

async function download(url: string): Promise<ArrayBuffer> {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url}: ${response.status} ${response.statusText}`);
    return response.arrayBuffer();
}
