// What the user types into, chooses from, or copies, saves and opens with.

import { type CSSProperties, type FormEvent, type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { content } from "./held";
import { keyName } from "./keys";
import { kindOf } from "./picked";
import {
    address, type Choice, type CopyButton, type Menu, type NumberBox, type OpenButton, type OpenPictureButton, type SaveButton, type Send, type Slider, type TextBox,
} from "./types";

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
        const { offsetWidth, offsetHeight } = box.current;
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
                onToggle={(event) => {
                    if (event.newState === "open" && !centred) place();
                    onToggle?.(event.newState === "open");
                }}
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
                    key={index} type="button" className={kind} disabled={!enabled} data-key={key ?? undefined} aria-label={text}
                    onClick={() => {
                        close();
                        void send(on_press);
                    }}
                >
                    {text}
                    {key !== null && <kbd>{keyName(key)}</kbd>}
                </button>
            ))}
        />
    );
}

export function ChoiceView({ part: { label, options, chosen, on_choose, kind, counts }, send }: { part: Choice; send: Send }) {
    const name = useId();
    const choose = (option: string) => {
        if (on_choose === null) location.hash = address(option);
        else void send(on_choose, option);
    };
    return (
        <div className={`choice ${kind}`} role="radiogroup" aria-label={label}>
            {options.map(([option, text]) => (
                <label key={option}>
                    <input type="radio" name={name} checked={option === chosen} onChange={() => choose(option)} />
                    <span>{text}</span>
                    {Object.hasOwn(counts, option) && <span className="status">{counts[option]}</span>}
                </label>
            ))}
        </div>
    );
}

export function SliderView({ part, send }: { part: Slider; send: Send }) {
    const { label, value, low, high, step, on_change } = part;
    const input = useRef<HTMLInputElement>(null);
    // Where the user has dragged it, until the app has answered.
    const [dragged, drag] = useState<number>();
    const latest = useRef({ send, on_change });
    const shown = dragged ?? value;

    useLayoutEffect(() => {
        latest.current = { send, on_change };
    });

    useEffect(() => {
        const slider = input.current;
        // React's own onChange comes at each step.
        async function letGo() {
            if (slider === null) return;
            const text = slider.value;
            await latest.current.send(latest.current.on_change, text);
            if (slider.value === text) drag(undefined);
        }
        slider?.addEventListener("change", letGo);
        return () => slider?.removeEventListener("change", letGo);
    }, []);

    return (
        <div className="slider">
            <input
                ref={input} type="range" aria-label={label} min={low} max={high} step={step} value={shown}
                style={{ "--share": `${high === low ? 0 : 100 * (shown - low) / (high - low)}%` } as CSSProperties}
                onChange={(event) => drag(event.target.valueAsNumber)}
            />
            <output>{shown}</output>
        </div>
    );
}

export function NumberBoxView({ part, send }: { part: NumberBox; send: Send }) {
    const { label, value, low, high, step } = part;
    // What the user typed or chose, until the app has answered.
    const [typed, type] = useState<string>();
    const latest = useRef({ part, send });
    // What the app is working on, so that Enter and then leaving the box do not send it twice.
    const sent = useRef<string>(undefined);
    const timer = useRef<number>(undefined);
    const shown = typed ?? String(value);
    const now = typed === undefined || typed === "" ? value : Number(typed);

    useLayoutEffect(() => {
        latest.current = { part, send };
    });

    useEffect(() => () => clearTimeout(timer.current), []);

    // The nearest step within the limits. Rounded, because 3 times 0.1 is 0.30000000000000004.
    function fit(wanted: number) {
        const stepped = Number((low + Math.round((wanted - low) / step) * step).toPrecision(12));
        return String(Math.min(high, Math.max(low, stepped)));
    }

    async function give(text: string) {
        clearTimeout(timer.current);
        if (text === sent.current) return;
        const { part, send } = latest.current;
        if (text === String(part.value)) {
            type(undefined);
            return;
        }
        type(text);
        sent.current = text;
        await send(part.on_change, text);
        if (sent.current === text) sent.current = undefined;
        type((other) => other === text ? undefined : other);
    }

    function finish() {
        if (typed === "") type(undefined);
        // A number that the user did not touch stays, also between two steps.
        else if (typed !== undefined) void give(fit(now));
    }

    // It waits a moment, so that a row of presses gives the app only the last number.
    function move(by: number) {
        const text = fit(now + by);
        type(text);
        clearTimeout(timer.current);
        timer.current = setTimeout(() => void give(text), 300);
    }

    return (
        <div className="number-box">
            <input
                type="number" aria-label={label} min={low} max={high} step={step} value={shown}
                onChange={({ target }) => {
                    clearTimeout(timer.current);
                    type(target.value);
                }}
                onBlur={finish}
                onKeyDown={(event) => {
                    if (event.key === "Enter") finish();
                    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
                    event.preventDefault();
                    move(event.key === "ArrowUp" ? step : -step);
                }}
            />
            {/* The keyboard has its own arrows. A press here leaves the cursor in the box. */}
            <span onPointerDown={(event) => event.preventDefault()}>
                <button type="button" tabIndex={-1} aria-label={`Raise ${label}`} aria-disabled={now >= high} onClick={() => move(step)}>
                    <svg viewBox="0 0 24 12" aria-hidden="true"><path d="M7 9l5-5 5 5" /></svg>
                </button>
                <button type="button" tabIndex={-1} aria-label={`Lower ${label}`} aria-disabled={now <= low} onClick={() => move(-step)}>
                    <svg viewBox="0 0 24 12" aria-hidden="true"><path d="M7 3l5 5 5-5" /></svg>
                </button>
            </span>
        </div>
    );
}

// Says what went wrong on the page itself, below a button.
export function Problem({ text, onDismiss }: { text: string; onDismiss: () => void }) {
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
            {current === "empty" && <Problem text="There is no text to copy." onDismiss={() => setState("new")} />}
            {current === "failed" && <Problem text="The text was not copied." onDismiss={() => setState("new")} />}
        </>
    );
}

function download(file: string, blob: Blob) {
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

    useLayoutEffect(() => {
        take.current = give;
        return () => {
            take.current = undefined;
        };
    });

    async function open(file: File) {
        setProblem("");
        const result = await read(file);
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
                    if (file) void open(file);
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

export function TextBoxView({ part, send }: { part: TextBox; send: Send }) {
    const input = useRef<HTMLInputElement & HTMLTextAreaElement>(null);
    const latest = useRef(part);
    // Whether the user typed something that the app may not have yet.
    const typed = useRef(false);
    // What on_enter last got, until the user types again.
    const entered = useRef<string>(undefined);
    const lastKey = useRef(Promise.resolve(true));
    // The text that the box had when it last showed the app's text or sent the user's. Another text there is typing
    // whose event has not come yet, which a drawing must not undo.
    const shown = useRef<string>(undefined);

    // Shows what the app has.
    function fill() {
        const box = input.current;
        if (box !== null && shown.current !== undefined && box.value !== shown.current) return;
        typed.current = false;
        const { text } = latest.current;
        // Only a new text, because this moves the cursor.
        if (box !== null && text !== null && box.value !== text) box.value = text;
        if (box !== null) shown.current = box.value;
    }

    useLayoutEffect(() => {
        latest.current = part;
        if (!typed.current) fill();
    });

    function type() {
        if (input.current === null) return;
        typed.current = true;
        shown.current = input.current.value;
        entered.current = undefined;
        if (part.on_type !== null) lastKey.current = send(part.on_type, input.current.value);
    }

    async function enter(box: HTMLInputElement, call: number) {
        const text = box.value;
        entered.current = text;
        const accepted = send(call, text);
        if (part.text !== null) {
            if (await accepted && box.value === text) fill();
            return;
        }
        // At once, so that the next text can be typed while the app is busy.
        box.value = shown.current = "";
        if (!await accepted && box.value === "") box.value = shown.current = text;
    }

    function submit(event: FormEvent) {
        event.preventDefault();
        if (input.current === null || part.on_enter === null) return;
        void enter(input.current, part.on_enter);
        input.current.focus();
    }

    // A text that the app refused gets another try when the user leaves again.
    function come() {
        entered.current = undefined;
    }

    async function leave() {
        const box = input.current;
        if (box === null || !typed.current) return;
        if (part.on_enter !== null && part.button === null) {
            // Not twice, as after Enter, and no empty box for something new.
            const empty = part.text === null && box.value === "";
            if (!empty && box.value !== entered.current) void enter(box, part.on_enter);
        } else if (part.on_type !== null) {
            // While the user types, the app's own version of the text would
            // get in the way.
            const text = box.value;
            if (await lastKey.current && box.value === text && document.activeElement !== box) fill();
        }
    }

    const fields = {
        ref: input, "aria-label": part.label, placeholder: part.hint ?? part.label, autoComplete: "off", onInput: type,
        "data-key": part.key ?? undefined,
        onFocus: come, onBlur: leave,
    };
    return (
        <form onSubmit={submit}>
            {part.kind === "lines"
                ? <textarea rows={3} {...fields} />
                : <input type={part.kind === "password" ? "password" : "text"} {...fields} />}
            {part.button !== null && <button className="main">{part.button}</button>}
        </form>
    );
}
