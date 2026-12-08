// Stands in for the WebSocket that the canvas opens to its Python server.
// The page that holds the frame posts snapshots and results of runs (as JSON)
// to this frame, and the canvas gets them as if the server had sent them. The
// canvas's edits, and its wish to run, go to that page, which answers each one,
// in order, with true or false.
"use strict";

// The last snapshot, and the results that came after it.
let posted = [];
const sockets = [];
// The numbers of the edits that have no answer yet. A run has none.
const asked = [];

// element_51's colours, and the variables of dreamland's theme that set them.
// The colours of the wires are not among them: they show the data types.
const COLOURS = {
    canvas: "--dreamland-page-dark",
    dot: "--dreamland-button-light",
    card: "--dreamland-page",
    card_border: "--dreamland-line",
    header: "--dreamland-button-light",
    title: "--dreamland-text",
    label: "--dreamland-muted",
    text_dim: "--dreamland-muted",
    placeholder: "--dreamland-muted",
    icon: "--dreamland-muted",
    selected: "--dreamland-accent-bright",
    selected_wire: "--dreamland-text",
    refused: "--dreamland-error",
    field: "--dreamland-page-dark",
    field_text: "--dreamland-text",
    field_border: "--dreamland-line",
    menu: "--dreamland-button",
    menu_text: "--dreamland-text",
    menu_muted: "--dreamland-muted",
    menu_border: "--dreamland-line",
    menu_field: "--dreamland-page-dark",
    menu_shadow: "--dreamland-shadow",
    menu_hover: "--dreamland-button-light",
    menu_hover_text: "--dreamland-text",
    focus: "--dreamland-accent-bright",
    accent: "--dreamland-accent",
    error: "--dreamland-error-fill",
    error_text: "--dreamland-error",
};

// The colours that the canvas got with its last snapshot, and the ones of the
// look that dreamland has now.
let given = {};
let now = {};

function read(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function colours() {
    return Object.fromEntries(
        Object.entries(COLOURS).map(([key, name]) => [key, read(name)]),
    );
}

function themed(snapshot) {
    given = now = colours();
    const theme_changes = { colours: given, fonts: { family: read("--dreamland-font") } };
    return JSON.stringify({ ...JSON.parse(snapshot), theme_changes });
}

function translate(colour, from) {
    const key = Object.keys(from).find((each) => from[each] === colour);
    return key === undefined ? colour : now[key];
}

// The canvas takes new colours only with a snapshot, which would drop what is
// selected and undo what is not saved. So after a change of look, it goes on
// with its old colours, and they are translated whenever it draws.
for (const name of ["fillStyle", "strokeStyle"]) {
    const { get, set } = Object.getOwnPropertyDescriptor(
        CanvasRenderingContext2D.prototype,
        name,
    );
    Object.defineProperty(CanvasRenderingContext2D.prototype, name, {
        configurable: true,
        get,
        set(colour) {
            set.call(this, translate(colour, given));
        },
    });
}

new MutationObserver(() => {
    const before = now;
    now = colours();
    if (sockets.length === 0) {
        // The canvas has not read its first snapshot yet.
        posted = posted.map((data) =>
            JSON.parse(data).op === "snapshot" ? themed(data) : data,
        );
        return;
    }
    // The canvas's menus and boxes have their colours from here.
    const { style } = document.documentElement;
    for (const name of [...style]) {
        const colour = style.getPropertyValue(name);
        style.setProperty(name, translate(colour.trim(), before));
    }
    // The canvas draws itself again.
    dispatchEvent(new Event("resize"));
}).observe(document.documentElement, {
    attributeFilter: ["data-dreamland-look"],
});

addEventListener("message", (event) => {
    if (event.origin !== location.origin || event.source !== parent) {
        return;
    }
    let data = event.data;
    if (typeof data === "boolean") {
        const id = asked.shift();
        if (id === undefined) {
            return;
        }
        // The snapshot that follows a false undoes the edit. The canvas's own
        // way to refuse an edit would show the error a second time.
        data = JSON.stringify({ op: "ack", id });
    } else if (JSON.parse(data).op === "snapshot") {
        data = themed(data);
        posted = [data];
    } else {
        posted.push(data);
    }
    for (const socket of sockets) {
        socket.deliver(data);
    }
});

class StandInSocket extends EventTarget {
    constructor() {
        super();
        sockets.push(this);
        // The WebAssembly loads on its own time, so the first snapshot may
        // come before the socket or after it.
        // The canvas adds its listeners in the same synchronous code that
        // makes the socket, so a microtask runs after them.
        const before = posted;
        queueMicrotask(() => before.forEach((data) => this.deliver(data)));
    }

    deliver(data) {
        this.dispatchEvent(new MessageEvent("message", { data }));
    }

    send(text) {
        const message = JSON.parse(text);
        if (message.op === "run") {
            asked.push(undefined);
            parent.postMessage(JSON.stringify({ kind: "run" }), location.origin);
            return;
        }
        if (message.op !== "edit") {
            throw new Error(`The graph app cannot do this: ${message.op}`);
        }
        asked.push(message.id);
        parent.postMessage(JSON.stringify(message.edit), location.origin);
    }
}

window.WebSocket = StandInSocket;

// The canvas's buttons, away from the first card. Hidden are the theme menu,
// and View source code, which is the card menu's entry 0.
const style = document.createElement("style");
style.textContent =
    "#toolbar { left: auto !important; right: var(--button-x) } " +
    "#app-menu-button, #card-menu [data-card-action='0'] " +
    "{ display: none !important }";
document.head.append(style);
