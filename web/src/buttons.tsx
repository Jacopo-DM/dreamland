// The buttons and menus that the user presses, to copy, save and open too, and the messages that say what went wrong.

import { type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { content } from "./held";
import { keyName } from "./keys";
import { kindOf } from "./picked";
import { type Button, type CopyButton, type Menu, type OpenButton, type OpenPictureButton, type SaveButton, type Send } from "./types";
import { useWork } from "./work";

interface Popup {
    label: string;
    /** What is on the button that opens it. */
    face: ReactNode;
    className?: string;
    lines: (close: () => void) => ReactNode;
    /** Told when it opens and closes, for a popup whose lines are costly to keep up while it is closed. */
    onToggle?: (open: boolean) => void;
    /** In the middle of the window, over the page dimmed, for a popup too big to sit by its button. */
    centred?: boolean;
}

export function PopupView({ label, face, className, lines, onToggle, centred = false }: Popup) {
    const id = useId();
    const opener = useRef<HTMLButtonElement>(null);
    const box = useRef<HTMLDivElement>(null);

    // Below the button, or above it if there is more space.
    function place() {
        if (opener.current === null || box.current === null) return;
        const { left, top, bottom } = opener.current.getBoundingClientRect();
        // A closed box has no size. At the left edge it has room for its whole width.
        box.current.style.left = "0";
        box.current.style.display = "block";
        const { offsetWidth, offsetHeight } = box.current;
        box.current.style.display = "";
        const below = bottom + 4;
        const y = below + offsetHeight > innerHeight && top > innerHeight - bottom ? top - 4 - offsetHeight : below;
        // clientWidth leaves out the scrollbar, which innerWidth counts.
        const { clientWidth } = document.documentElement;
        box.current.style.left = `${Math.max(8, Math.min(left, clientWidth - offsetWidth - 8))}px`;
        box.current.style.top = `${Math.max(8, y)}px`;
    }

    return (
        <>
            <button type="button" className={className} ref={opener} popoverTarget={id} aria-label={label}>{face}</button>
            <div
                className={centred ? "menu centred" : "menu"} id={id} popover="auto" ref={box} role="group" aria-label={label}
                // The browser may draw the open box before it calls onToggle.
                onBeforeToggle={(event) => {
                    if (event.newState === "open" && !centred) place();
                }}
                onToggle={(event) => onToggle?.(event.newState === "open")}
            >
                {lines(() => box.current?.hidePopover())}
            </div>
        </>
    );
}

export function MenuView({ part, send }: { part: Menu; send: Send }) {
    return (
        <PopupView
            label={part.text} face={part.text} className="opener"
            lines={(close) => part.buttons.map(({ text, key, kind, enabled, on_press }, index) => (
                <button
                    key={index} type="button" className={kind} disabled={!enabled} data-key={key ?? undefined}
                    onClick={() => {
                        close();
                        void send(on_press);
                    }}
                >
                    {text}
                    {key !== null && <kbd aria-hidden="true">{keyName(key)}</kbd>}
                </button>
            ))}
        />
    );
}

/** An error, with a button that copies its text, and then its other buttons. */
export function ErrorView({ text, children }: { text: string; children: ReactNode }) {
    return (
        <div className="message error" role="alert">
            <p>{text}</p>
            <CopyButtonView part={{ part: "copy_button", text: "Copy", copies: text }} />
            {children}
        </div>
    );
}

// Says what went wrong on the page itself, below a button.
export function Problem({ text, onDismiss }: { text: string; onDismiss: () => void }) {
    return <ErrorView text={text}><button type="button" onClick={onDismiss}>Dismiss</button></ErrorView>;
}

// Says that a text was not copied, so a button to copy this would not help.
function CopyProblem({ text, onDismiss }: { text: string; onDismiss: () => void }) {
    return (
        <div className="message error" role="alert">
            <p>{text}</p>
            <button type="button" onClick={onDismiss}>Dismiss</button>
        </div>
    );
}

function copy(text: string): boolean {
    // The newer navigator.clipboard is missing in an installed app, and where the address starts with http.
    const box = document.createElement("textarea");
    box.className = "copied";
    box.value = text;
    const before = document.activeElement;
    document.body.append(box);
    box.select();
    const done = document.execCommand("copy");
    box.remove();
    (before as HTMLElement | null)?.focus();
    return done;
}

export function CopyButtonView({ part: { text, copies } }: { part: CopyButton }) {
    const [state, setState] = useState<"new" | "copied" | "empty" | "failed">("new");
    const [pressed, setPressed] = useState("");
    // What it says about one text does not hold for another.
    const current = pressed === copies ? state : "new";

    function press() {
        setPressed(copies);
        setState(copies === "" ? "empty" : copy(copies) ? "copied" : "failed");
    }

    useEffect(() => {
        if (state !== "copied") return;
        const timer = setTimeout(() => setState("new"), 2000);
        return () => clearTimeout(timer);
    }, [state]);

    return (
        <>
            <button type="button" onClick={press}>
                {current === "copied" ? "Copied" : text}
            </button>
            {current === "empty" && <CopyProblem text="There is no text to copy." onDismiss={() => setState("new")} />}
            {current === "failed" && <CopyProblem text="The text was not copied." onDismiss={() => setState("new")} />}
        </>
    );
}

export function download(file: string, blob: Blob) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = file;
    link.click();
    // The browser may start to read it only after a while.
    setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

export function SaveButtonView({ part: { text, file, saves } }: { part: SaveButton }) {
    const [problem, setProblem] = useState("");

    async function save() {
        setProblem("");
        if (typeof saves === "string") {
            download(file, new Blob([saves], { type: "text/plain" }));
            return;
        }
        try {
            // Without a type, some browsers would add an ending to the name.
            download(file, new Blob([await content(saves.held)], { type: "application/octet-stream" }));
        } catch (error) {
            console.error(error);
            setProblem(`${file} was not saved.`);
        }
    }

    return (
        <>
            <button type="button" onClick={() => void save()}>{text}</button>
            {problem !== "" && <Problem text={problem} onDismiss={() => setProblem("")} />}
        </>
    );
}

// What is wrong with the file, or else what the app gets.
type Read<T> = (file: File) => Promise<{ problem: string } | { got: T }>;

// A button with which the user picks a file. `give` passes on what `read` made of it.
function Picker<T>({ text, accept, read, give }: { text: string; accept?: string; read: Read<T>; give: (got: T) => void }) {
    const input = useRef<HTMLInputElement>(null);
    const [problem, setProblem] = useState("");
    // Undefined once the button is gone.
    const take = useRef<(got: T) => void>(undefined);
    // Done once every file picked so far has been read and passed on.
    const last = useRef(Promise.resolve());

    useLayoutEffect(() => {
        take.current = give;
        return () => {
            take.current = undefined;
        };
    });

    async function open(file: File, before: Promise<void>) {
        setProblem("");
        const reading = read(file);
        // A small file may be read before a large one that was picked first.
        await before;
        const result = await reading;
        if ("problem" in result) setProblem(result.problem);
        else take.current?.(result.got);
    }

    return (
        <>
            <button type="button" onClick={() => input.current?.click()}>{text}</button>
            <input
                ref={input}
                type="file"
                accept={accept}
                hidden
                onChange={({ target }) => {
                    const [file] = target.files ?? [];
                    if (file) last.current = open(file, last.current);
                    // The user may pick the same file again.
                    target.value = "";
                }}
            />
            {problem !== "" && <Problem text={problem} onDismiss={() => setProblem("")} />}
        </>
    );
}

const readText: Read<string> = async (file) => {
    try {
        return { got: new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()) };
    } catch (error) {
        console.error(error);
        return { problem: `${file.name} is not a text file, or cannot be read.` };
    }
};

export function OpenButtonView({ part, send }: { part: OpenButton; send: Send }) {
    return <Picker text={part.text} read={readText} give={(text) => void send(part.on_open, text)} />;
}

const readPicture: Read<{ name: string; bytes: Uint8Array<ArrayBuffer> }> = async (file) => {
    let bytes;
    try {
        bytes = new Uint8Array(await file.arrayBuffer());
    } catch (error) {
        console.error(error);
        return { problem: `${file.name} cannot be read.` };
    }
    if (bytes.length === 0) return { problem: `${file.name} is empty.` };
    const wrong = { problem: `${file.name} is not a PNG, JPEG or HEIC picture, or is damaged.` };
    const kind = kindOf(bytes);
    if (kind === undefined) return wrong;
    try {
        // The browser reads the pixels too, so the app need not check that it can be shown.
        if (kind === "web") (await createImageBitmap(file)).close();
    } catch (error) {
        console.error(error);
        return wrong;
    }
    return { got: { name: file.name, bytes } };
};

export function OpenPictureButtonView({ part, send }: { part: OpenPictureButton; send: Send }) {
    return (
        <Picker
            text={part.text} accept="image/png,image/jpeg,image/heic,image/heif,.heic,.heif" read={readPicture}
            give={({ name, bytes }) => void send(part.on_open, name, undefined, bytes)}
        />
    );
}

export function ButtonView({ part, send }: { part: Button; send: Send }) {
    const [works, press] = useWork(part.text, () => send(part.on_press));
    return (
        <button
            type="button"
            className={part.kind}
            aria-label={part.text}
            aria-busy={works || undefined}
            disabled={!part.enabled}
            data-key={part.key ?? undefined}
            onClick={press}
        >
            {part.kind === "remove" ? "\u00d7" : part.text}
        </button>
    );
}
