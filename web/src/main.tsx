import { type ReactNode } from "react";
import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";

import { ErrorView } from "./buttons";
import { ask, fetchHeld, listen, Stopped } from "./computer";
import { connect } from "./held";
import { MessagesView, PageView } from "./page";
import { type Session, startPython } from "./python";
import { keepFocus } from "./rows";
import { blocked, openStore, type Store } from "./store";
import { address, type Message, type Page, type Send } from "./types";
import { release } from "./work";

/** `View` in session.py. */
interface View {
    page: Page;
    pages: Record<string, Page>;
    messages: Message[];
    accepted: boolean;
}

/** `Reply` in session.py. */
interface Reply extends View {
    data: string;
}

/** `LocalReply` in local.py. */
interface LocalReply extends View {
    run: string;
    number: number;
}

const element = document.getElementById("root");
const app = document.documentElement.dataset["app"];
if (element === null || app === undefined) throw new Error("index.html is incomplete");
const root = createRoot(element);

function explain(error: unknown): string {
    const text = String(error).trim();
    // Pyodide gives the whole traceback, whose last line has the message.
    const [, message] = /\.(?:AppError|DataError): (.*)$/.exec(text) ?? [];
    return message ?? text;
}

// Draws the app again, until it fails.
let redraw: (() => void) | undefined;

// Shows an error after which the app cannot go on.
function fail(error: unknown) {
    console.error(error);
    redraw = undefined;
    root.render(
        <main>
            <ErrorView text={explain(error)}>
                <button type="button" onClick={() => location.reload()}>Try again</button>
            </ErrorView>
        </main>,
    );
}

addEventListener("unhandledrejection", (event) => fail(event.reason));

// The page that the address in the browser asks for.
function pick({ page, pages }: View): Page {
    // An app may have its other pages only later, once it has read its files.
    if (location.hash === "" || Object.keys(pages).length === 0) return page;
    const [, found] = Object.entries(pages).find(([name]) => address(name) === location.hash) ?? [];
    return found ?? {
        title: "This page does not exist", parts: [{ part: "link", text: "To the first page", page: "", note: "", mark: null, icon: null, picture: null }],
        top: [], sidebar: page.sidebar, fill: null, side: null, keys: [], over: null, wide: false,
    };
}

addEventListener("hashchange", () => {
    // A key in a choice that opens pages would otherwise work only once.
    const choice = document.activeElement?.closest(".choice")?.getAttribute("aria-label");
    redraw?.();
    if (typeof choice === "string") document.querySelector<HTMLElement>(`.choice[aria-label="${CSS.escape(choice)}"] input:checked`)?.focus();
    scrollTo(0, 0);
});

// Whether the page says that the browser blocks its storage.
let forgetful = blocked;

function show(view: View, send: Send, notice?: ReactNode) {
    redraw = () => show(view, send, notice);
    const { messages } = view;
    const page = pick(view);
    document.title = page.title;
    // At once, because the numbers of the calls on the old page no longer hold.
    keepFocus(() => flushSync(() => root.render(
        <>
            <PageView key={location.hash} page={page} send={send} />
            <MessagesView messages={messages} send={send}>
                {notice}
                {forgetful && (
                    <ErrorView text="This browser blocks storage. The page forgets your settings each time you reload it.">
                        <button type="button" onClick={() => {
                            forgetful = false;
                            redraw?.();
                        }}>Dismiss</button>
                    </ErrorView>
                )}
            </MessagesView>
        </>,
    )));
}

// Runs an app whose Python is in the page.
// `saved` is what the store held when this tab last read or wrote it.
function run(session: Session, store: Store, saved: string | undefined) {
    // It never waits, so a press is done before the next one arrives.
    const send: Send = async (call, text = "", around = (_, draw) => draw(), content) => {
        // A press that waits belongs to the page as it is now. Not every call comes from an event that work.ts hears, such as that of a picked file.
        release();
        let accepted = false;
        try {
            around("answer", () => {
                // Without this, the old data of this tab would replace the new.
                if (!load()) accepted = save(session.send(JSON.stringify({ call, text }), content));
            });
            return accepted;
        } catch (error) {
            fail(error);
            return false;
        }
    };
    /** Takes over what another tab saved. Returns whether there was any. */
    function load(): boolean {
        const stored = store.read();
        if (stored === saved) return false;
        show(JSON.parse(session.load(stored)) as Reply, send);
        saved = stored;
        return true;
    }
    function save(json: string): boolean {
        const reply = JSON.parse(json) as Reply;
        if (reply.data !== saved) store.write(reply.data);
        saved = reply.data;
        show(reply, send);
        return reply.accepted;
    }
    // Another tab may have saved while Python started.
    if (!load()) save(session.reply());
    addEventListener("storage", () => {
        try {
            load();
        } catch (error) {
            fail(error);
        }
    });
}

// What the user presses now. It resolves once they let go.
let press: Promise<void> | undefined;
let letGo = () => {};

addEventListener("pointerdown", () => {
    letGo();
    const current = new Promise<void>((resolve) => {
        letGo = resolve;
    });
    press = current;
    void current.then(() => {
        if (press === current) press = undefined;
    });
    // The browser may never tell, as after a press on a scroll bar.
    setTimeout(letGo, 1000);
}, true);

for (const end of ["pointerup", "pointercancel"]) {
    // Later, so that the click comes first.
    addEventListener(end, () => setTimeout(letGo), true);
}

// Runs an app whose Python is on the computer.
async function runOnComputer() {
    connect(fetchHeld);
    let shown = JSON.parse(await ask("reply")) as LocalReply;
    // Whether the page says that Python has stopped.
    let warning = false;
    let last: Promise<unknown> = Promise.resolve();
    // How many answers are still to come.
    let waiting = 0;
    // The newest page that came by itself while waiting.
    let held: LocalReply | undefined;

    function draw() {
        // A click does what it says on the page where it was made.
        const { run, number } = shown;
        const send: Send = (call, text = "", around, content) => {
            waiting += 1;
            // One at a time, so that they arrive in order.
            const turn = last.then(async () => {
                try {
                    // Not `number`, because an earlier answer may have come since.
                    const seen = around === undefined ? null : shown.number;
                    const event = JSON.stringify({ call, text, run, number, seen });
                    // The bytes of a picked file come after a line break, which JSON never has.
                    const lines = (await ask("send", content === undefined ? event : new Blob([event, "\n", content]))).split("\n");
                    // A change could move what the user presses, and they would miss it.
                    await press;
                    for (const [index, line] of lines.entries()) {
                        shown = JSON.parse(line) as LocalReply;
                        if (around === undefined) draw();
                        else around(index < lines.length - 1 ? "before" : "answer", draw);
                    }
                    return shown.accepted;
                } catch (error) {
                    if (error instanceof Stopped) lose();
                    else fail(error);
                    return false;
                } finally {
                    waiting -= 1;
                    // Later, so that a frame first gets its answer.
                    setTimeout(catchUp);
                }
            });
            last = turn;
            return turn;
        };
        show(shown, send, warning && (
            <ErrorView text="The app has stopped. This page connects again once the app is back.">
                <button type="button" onClick={() => warn(false)}>Dismiss</button>
            </ErrorView>
        ));
    }

    function warn(on: boolean) {
        if (warning === on) return;
        warning = on;
        draw();
    }

    // A frame's own change must reach it as an answer, so it comes first.
    function catchUp() {
        if (waiting > 0 || held === undefined) return;
        if (press !== undefined) {
            void press.then(catchUp);
            return;
        }
        const reply = held;
        held = undefined;
        if (reply.run === shown.run && reply.number <= shown.number) return;
        shown = reply;
        draw();
    }

    draw();
    const lose = listen({
        take: (json) => {
            warn(false);
            held = JSON.parse(json) as LocalReply;
            catchUp();
        },
        stopped: () => warn(true),
        failed: fail,
    });
}

async function start(app: string) {
    if (document.documentElement.dataset["python"] === "computer") return runOnComputer();
    const store = await openStore(app);
    const saved = store.read();
    const session = await startPython(app, saved);
    connect(async (key) => new Blob([session.held(key)]));
    run(session, store, saved);
    store.started();
}

start(app).catch(fail);
