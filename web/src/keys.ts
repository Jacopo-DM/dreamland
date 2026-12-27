// The keyboard shortcuts.

import { useLayoutEffect } from "react";

import { type Page, type Send } from "./types";
import { release } from "./work";

// What the keys do now.
let onKeys: { page: Page; send: Send } | undefined;

const isApple = /^(Mac|iP)/.test(navigator.platform);

function pressed({ key, code, altKey }: KeyboardEvent): string {
    // On a Mac, Option makes the A key an "å". Its place on the keyboard still tells.
    const [, letter] = /^(?:Key|Digit)(.)$/.exec(code) ?? [];
    if (altKey && letter !== undefined && !/^[a-z0-9]$/i.test(key)) return letter.toLowerCase();
    return key === " " ? "space" : key.toLowerCase();
}

function matches(key: string, event: KeyboardEvent): boolean {
    const [, modifiers = "", name] = /^((?:\w+\+)*)(.+)$/.exec(key) ?? [];
    // Shift and Caps Lock change the letter that the browser reports.
    if (name?.toLowerCase() !== pressed(event)) return false;
    // Which signs need Shift depends on the keyboard.
    const sign = /^[^a-z]$/i.test(name);
    const [mod, other] = isApple ? [event.metaKey, event.ctrlKey] : [event.ctrlKey, event.metaKey];
    return modifiers.includes("Mod") === mod
        && !other
        && modifiers.includes("Alt") === event.altKey
        && (sign || modifiers.includes("Shift") === event.shiftKey);
}

// Not `instanceof`, because what is in a frame has classes of its own.
function isTypingIn(element: HTMLElement): boolean {
    const noText = "[type=checkbox], [type=radio], [type=button], [type=submit], [type=range], [type=color]";
    return element.isContentEditable || element.matches(`input:not(${noText}), textarea, select`);
}

export function pressKey(event: KeyboardEvent) {
    // The listeners in work.ts do not hear a key that is pressed in a frame.
    release();
    if (onKeys === undefined || event.isComposing) return;
    const { page: { keys, over }, send } = onKeys;
    const target = event.target as HTMLElement;
    const find = () => {
        if (over !== null) {
            const cancel = over.on_cancel;
            return event.key === "Escape" && cancel !== null ? () => send(cancel) : undefined;
        }
        if (isTypingIn(target)) return event.key === "Escape" && target.dataset["key"] !== undefined ? () => target.blur() : undefined;
        // These keys press what has the focus.
        if (["Enter", " "].includes(event.key) && target.matches("a, button, summary, input")) return undefined;
        if (["Enter", " ", "ArrowUp", "ArrowDown"].includes(event.key) && target.matches("[role=grid] tr")) return undefined;
        if (event.key.startsWith("Arrow") && target.matches("[type=range], [type=radio], .crop-frame > button")) return undefined;
        const [, call] = keys.find(([key]) => matches(key, event)) ?? [];
        if (call !== undefined) return () => send(call);
        const found = [...document.querySelectorAll<HTMLElement>("[data-key]")];
        const part = found.find(({ dataset }) => matches(dataset["key"] ?? "", event));
        return part && (() => {
            if (part instanceof HTMLButtonElement) return part.click();
            const box = part as HTMLInputElement;
            box.focus();
            box.select();
        });
    };
    const act = find();
    if (act === undefined) return;
    // The browser and the page in a frame may have another use for the key.
    event.preventDefault();
    event.stopImmediatePropagation();
    void act();
}

addEventListener("keydown", pressKey, true);

export function keyName(key: string): string {
    const name = key.replaceAll("Mod+", isApple ? "Cmd+" : "Ctrl+");
    return name.replace(/(^|\+)([a-z])$/, (_, before: string, letter: string) => before + letter.toUpperCase());
}

/** Lets the keys do what this page says, for as long as it is on screen. */
export function useKeys(page: Page, send: Send) {
    useLayoutEffect(() => {
        onKeys = { page, send };
    });

    useLayoutEffect(() => () => {
        onKeys = undefined;
    }, []);
}
