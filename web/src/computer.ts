// Talks to the app's Python on the computer: `for_app` in server.py.

/** Python does not answer. */
export class Stopped extends Error {}

/** Returns a `LocalReply` of local.py as JSON, and with `seen` in the body maybe an earlier one on a line before it. */
export async function ask(path: "reply" | "send", body: string | Blob = ""): Promise<string> {
    let response: Response;
    let text: string;
    try {
        response = await fetch(path, { method: "POST", body });
        text = await response.text();
    } catch {
        throw new Stopped("The app has stopped.");
    }
    // A text for the user, such as that the data is damaged.
    if (response.status === 500) throw text;
    if (!response.ok) throw new Error(`${path}: ${response.status} ${response.statusText}`);
    return text;
}

/** The bytes that the page holds only the key of. */
export async function fetchHeld(key: string): Promise<Blob> {
    const response = await fetch(`held/${key}`);
    if (!response.ok) throw new Error(`held/${key}: ${response.status} ${response.statusText}`);
    return response.blob();
}

interface Listener {
    /** Gets the newest `LocalReply` as JSON, now and after each change. */
    take(json: string): void;
    /** Called when Python stops, until `take` is called again. */
    stopped(): void;
    /** Called if Python comes back but cannot run the app. */
    failed(error: unknown): void;
}

/** Returns what to call if Python turns out to have stopped. */
export function listen({ take, stopped, failed }: Listener): () => void {
    let stream: EventSource | undefined;
    let lost = false;

    function connect() {
        stream?.close();
        // A browser allows only six connections to one server, and each stream
        // is one, so a tab that nobody sees has none.
        if (document.hidden || lost) return;
        stream = new EventSource("pages");
        stream.onmessage = ({ data }: MessageEvent<string>) => take(data);
        stream.onerror = lose;
    }

    async function lose() {
        stopped();
        if (lost) return;
        lost = true;
        stream?.close();
        while (lost) {
            await new Promise((resolve) => setTimeout(resolve, 1000));
            try {
                take(await ask("reply"));
                lost = false;
            } catch (error) {
                // Any other error may come from a program that took the port.
                if (typeof error === "string") return failed(error);
            }
        }
        connect();
    }

    document.addEventListener("visibilitychange", connect);
    connect();
    return lose;
}
