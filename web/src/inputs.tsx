// What the user types into, chooses from or drags.

import { type CSSProperties, type FormEvent, type PointerEvent, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { useFieldError } from "./field";
import { clean, counted } from "./numbers";
import { address, type Choice, type NumberBox, type Send, type Slider, type TextBox } from "./types";
import { release } from "./work";

export function ChoiceView({ part: { label, options, chosen, on_choose, kind, counts }, send }: { part: Choice; send: Send }) {
    const name = useId();
    const choose = (option: string) => {
        if (on_choose === null) location.hash = address(option);
        else void send(on_choose, option);
    };
    return (
        <div className={`choice ${kind === "buttons" ? "strip" : kind}`} role="radiogroup" aria-label={label}>
            {options.map(([option, text]) => {
                const count = Object.hasOwn(counts, option) ? counts[option] : undefined;
                return (
                    <label key={option}>
                        <input type="radio" name={name} checked={option === chosen} onChange={() => choose(option)} />
                        <span>{text}</span>
                        {count !== undefined && <span className="status">{counted(count)}</span>}
                    </label>
                );
            })}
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
            <output>{clean(shown)}</output>
        </div>
    );
}

/** The step nearest to a number, or the limit that it passes. */
function fit({ low, high, step }: NumberBox, number: number): number {
    if (number >= high) return high;
    return Math.min(high, Math.max(low, clean(low + Math.round((number - low) / step) * step)));
}

/** The next step up or down. A number between two steps goes to the one beside it. */
function next({ low, high, step }: NumberBox, number: number, way: 1 | -1): number {
    const steps = clean((number - low) / step);
    const moved = way === 1 ? Math.floor(steps) + 1 : Math.ceil(steps) - 1;
    return Math.min(high, Math.max(low, clean(low + moved * step)));
}

/**
 * Shows `text` in a box for a number or a date. Call `keep` with what the user typed, at each event of the typing.
 *
 * With `value`, React would write the old number over typing whose event has not come yet, and then drop that event.
 */
export function useBoxText(text: string) {
    const input = useRef<HTMLInputElement>(null);
    // What the box had when it last showed `text` or told of typing. Anything else there is typing without its event.
    const shown = useRef<string>(undefined);

    useLayoutEffect(() => {
        const box = input.current;
        if (box === null || (shown.current !== undefined && box.value !== shown.current)) return;
        // Only a new text, because this moves the cursor.
        if (box.value !== text) box.value = text;
        shown.current = box.value;
    });

    function keep(typed: string) {
        shown.current = typed;
    }

    return { input, keep };
}

export function NumberBoxView({ part, send }: { part: NumberBox; send: Send }) {
    const { label, value, low, high, step } = part;
    // What the user typed or chose, until the app has answered.
    const [typed, type] = useState<string>();
    const now = typed === undefined || typed === "" ? value : Number(typed);
    const latest = useRef({ part, send, now });
    const { input, keep } = useBoxText(typed ?? String(clean(value)));
    // What the arrows chose and the app does not have yet.
    const chosen = useRef<number>(undefined);
    // Gives the app what the arrows chose, a moment after the last press.
    const timer = useRef<number>(undefined);
    // Makes one step after the other while the user holds an arrow.
    const repeat = useRef<number>(undefined);
    // The mouse has made the step already, before the click comes.
    const pressed = useRef(false);
    // What the app is working on, so that Enter and then leaving the box do not send it twice.
    const sent = useRef<string>(undefined);

    useLayoutEffect(() => {
        latest.current = { part, send, now };
    });

    useEffect(() => {
        // What the user does next, such as Save, must come after the number.
        function flush(event: globalThis.PointerEvent) {
            const inside = event.target instanceof Node && input.current?.parentElement?.contains(event.target);
            if (chosen.current !== undefined && !inside) give(chosen.current);
        }
        addEventListener("pointerdown", flush, true);
        return () => {
            removeEventListener("pointerdown", flush, true);
            drop();
        };
    }, []);

    function drop() {
        clearTimeout(timer.current);
        clearInterval(repeat.current);
        chosen.current = undefined;
    }

    async function give(number: number) {
        drop();
        const { part, send } = latest.current;
        const same = number === part.value;
        const text = String(same ? number : fit(part, number));
        // While the app works on another number, the old one is a change.
        if (sent.current === undefined && text === String(part.value)) {
            type(undefined);
            return;
        }
        type(text);
        if (text === sent.current) return;
        sent.current = text;
        await send(part.on_change, text);
        if (sent.current === text) sent.current = undefined;
        type((other) => other === text ? undefined : other);
    }

    function finish() {
        if (typed === "") type(undefined);
        else if (typed !== undefined) void give(now);
    }

    function move(way: 1 | -1) {
        clearTimeout(timer.current);
        const { part, now } = latest.current;
        chosen.current = next(part, chosen.current ?? now, way);
        type(String(chosen.current));
    }

    // It waits a moment, so that a row of presses gives the app only the last number.
    function settle() {
        clearInterval(repeat.current);
        clearTimeout(timer.current);
        timer.current = setTimeout(() => {
            release();
            if (chosen.current !== undefined) void give(chosen.current);
        }, 300);
    }

    function press(event: PointerEvent<HTMLButtonElement>, way: 1 | -1) {
        const box = input.current;
        // A finger may only want to scroll, and the cursor would open the keyboard.
        // On a Mac, Control and a click open a menu, and the release may never come.
        pressed.current = event.pointerType !== "touch" && event.button === 0 && !event.ctrlKey;
        if (!pressed.current) {
            // Another box gives its number when it loses the cursor.
            if (document.activeElement !== box && document.activeElement instanceof HTMLElement) document.activeElement.blur();
            return;
        }
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        box?.focus();
        move(way);
        const start = Date.now();
        repeat.current = setInterval(() => {
            if (Date.now() - start > 400) move(way);
        }, 60);
    }

    const error = useFieldError();
    const arrow = (way: 1 | -1, name: string, off: boolean, path: string) => (
        <button
            type="button" tabIndex={-1} aria-label={`${name} ${label}`} aria-disabled={off}
            onPointerDown={(event) => press(event, way)}
            onLostPointerCapture={settle}
            onClick={() => {
                if (!pressed.current) {
                    move(way);
                    settle();
                }
                pressed.current = false;
            }}
        >
            <svg viewBox="0 0 24 12" aria-hidden="true"><path d={path} /></svg>
        </button>
    );

    return (
        <div className="number-box">
            <input
                ref={input} type="number" aria-label={label} {...error} min={low} max={high} step={step}
                onChange={({ target }) => {
                    keep(target.value);
                    drop();
                    type(target.value);
                }}
                onBlur={finish}
                onKeyDown={(event) => {
                    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
                        event.preventDefault();
                        move(event.key === "ArrowUp" ? 1 : -1);
                    } else if (event.key === "Enter") {
                        finish();
                    }
                }}
                onKeyUp={({ key }) => {
                    if (key === "ArrowUp" || key === "ArrowDown") settle();
                }}
            />
            <span>
                {arrow(1, "Raise", now >= high, "M7 9l5-5 5 5")}
                {arrow(-1, "Lower", now <= low, "M7 3l5 5 5-5")}
            </span>
        </div>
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
        ref: input, "aria-label": part.label, ...useFieldError(), placeholder: part.hint ?? part.label, autoComplete: "off", onInput: type,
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
