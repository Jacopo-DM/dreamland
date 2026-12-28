// What happens to the mouse and the keyboard when the rows of a list come, go or move, and to the keyboard when another part goes.

// parts.tsx gives this attribute to the rows that have an id, which stay the same row when they move.
const ROW = "li[data-row]";
// The longest time between the two clicks of a double-click, and how far apart they may be. Two taps of a finger are
// less close than two clicks, and the middles of two rows are at least 32 pixels apart.
const QUICK = 500;
const NEAR = 20;

const rowOf = (target: EventTarget | null) => target instanceof Element ? target.closest<HTMLElement>(ROW) : null;
// A row, or what is over the page, which can open under the mouse.
const placeOf = (target: EventTarget | null) => target instanceof Element ? target.closest<HTMLElement>(`${ROW}, .over`) : null;

// The last press that was not dropped.
let last: { place: HTMLElement | null; time: number; x: number; y: number } | undefined;
// Whether the press that goes on is a double-click whose first click moved another place under the mouse.
let slipped = false;

addEventListener("pointerdown", ({ target, timeStamp: time, clientX: x, clientY: y }) => {
    const place = placeOf(target);
    slipped = last !== undefined && last.place !== null && place !== null && place !== last.place
        && time - last.time < QUICK && Math.hypot(x - last.x, y - last.y) < NEAR;
    // A dropped press does not count, or steady quick clicks would all be dropped.
    if (!slipped) last = { place, time, x, y };
}, true);

// The focus stays too, such as in the text box of a question that just opened.
addEventListener("mousedown", (event) => {
    if (slipped) event.preventDefault();
}, true);

// When Enter or Space was last pressed, and the last button that they pressed and that was not dropped. Neither is kept once
// another key or a text comes, because the next Enter is then no second press of the same one. A shortcut stops in keys.ts.
let struck: number | undefined;
let entered: { button: HTMLButtonElement; name: string; time: number } | undefined;

const forget = () => struck = entered = undefined;
addEventListener("keydown", ({ key, timeStamp }) => {
    if (key === "Enter" || key === " ") struck = timeStamp;
    else forget();
}, true);
addEventListener("input", forget, true);

/** Whether a key pressed a button that quickly took the place of the one that it pressed before. */
function slippedKey({ target, timeStamp: time, isTrusted }: MouseEvent): boolean {
    // A shortcut also gives a click, which `isTrusted` tells apart. It names its button, so it presses the right one.
    if (!isTrusted || !(target instanceof HTMLButtonElement)) return false;
    const name = target.ariaLabel ?? target.textContent;
    // React shows the next button in the element of the one that went, which keeps the focus.
    if (entered?.button === target && entered.name !== name && time - entered.time < QUICK) return true;
    entered = { button: target, name, time };
    return false;
}

/** Gives the focus to `part`. A quick second press of the key that was just pressed does not press it, if it is a button, or send it, if it is a text box. */
export function handFocus(part: HTMLElement | null | undefined) {
    // Enter in a text box presses the button of its form.
    const button = part instanceof HTMLInputElement ? part.form?.querySelector("button") : part;
    // No button has an empty name, so for `slippedKey` it took the place of the one that was pressed.
    if (struck !== undefined && button instanceof HTMLButtonElement) entered = { button, name: "", time: struck };
    part?.focus();
}

addEventListener("click", (event) => {
    // A key that presses a button gives a click too, whose detail is 0.
    if (event.detail === 0 ? !slippedKey(event) : !slipped) return;
    event.preventDefault();
    event.stopImmediatePropagation();
}, true);

// The part outside the messages that had the focus last.
let outside: HTMLElement | undefined;

addEventListener("focusin", ({ target }) => {
    if (target instanceof HTMLElement && target.closest(".messages") === null) outside = target;
}, true);

/** Gives a function that finds `part` again after the page is drawn, or else what took its place among `parts`. */
function follow(part: HTMLElement | null, parts: () => HTMLElement[]) {
    const place = part === null ? -1 : parts().indexOf(part);
    return () => part === null || part.isConnected ? part : parts()[Math.min(place, parts().length - 1)];
}

/**
 * Calls `draw`, which draws the page. If the part with the keyboard's focus goes away, a place near it gets the focus:
 *
 * - After a part of a row, that row, or the one that took its place.
 * - After a button of a message, a row that came back, as after Undo, or else the row or the field that had the focus before
 *   the message. On the way there, Tab passes the last button of the page, which Enter must not press.
 * - After any other part of a card, that card, or the one that took its place.
 * - The title of the page, if there is no such place.
 *
 * A row, a card, a field and a title have nothing that a second Enter could press by mistake.
 */
export function keepFocus(draw: () => void) {
    const before = document.activeElement;
    const main = document.querySelector("main");
    const row = rowOf(before);
    const inMessage = before !== null && before.closest(".messages") !== null;
    // After a press of the mouse, nobody looks for the focus.
    if (before === null || main === null || (row === null && before.closest("main, .messages") === null) || !before.matches(":focus-visible")) {
        draw();
        return;
    }
    const list = row?.parentElement;
    const nextRow = follow(row, () => [...list?.children ?? []] as HTMLElement[]);
    const nextCard = follow(before.closest<HTMLElement>(".card"), () => [...main.querySelectorAll<HTMLElement>(".card")]);
    const old = new Set(document.querySelectorAll(ROW));
    draw();
    // Another page is a new start.
    if (before.isConnected || !main.isConnected || document.activeElement !== document.body) return;
    const next = inMessage
        ? [...document.querySelectorAll<HTMLElement>(ROW)].find((each) => !old.has(each)) ?? rowOf(outside ?? null) ?? (outside?.matches("input, textarea, select") ? outside : undefined)
        : row === null ? nextCard() : nextRow();
    const target = next?.isConnected ? next : main.querySelector("h1");
    // The user cannot reach it with Tab.
    if (target?.matches(`${ROW}, .card, h1`)) target.tabIndex = -1;
    target?.focus();
}
