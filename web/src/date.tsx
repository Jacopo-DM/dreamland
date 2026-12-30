// A box for one date, which the user types or picks in the browser's calendar.

import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { Problem } from "./buttons";
import { useFieldError } from "./field";
import { useBoxText } from "./inputs";
import { type DateBox, type Send } from "./types";

const NAME = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });

/** A day such as 2026-05-03 as "3 May 2026". */
const named = (day: string) => NAME.format(new Date(day));

/** What is wrong with the date in the box, or "". */
function fault(box: HTMLInputElement, { earliest, latest }: DateBox): string {
    const day = box.value;
    // The value of a box with half a date, or with 31 February, is empty too. Firefox does not tell of half a date.
    if (box.validity.badInput) return "This date is not complete, or does not exist.";
    if (day === "") return "";
    // Someone who types 26 for the year has the year 26 in the box.
    if (day < "1000") return "Type all four digits of the year.";
    // Days of four-digit years are in the order of their letters.
    if ((earliest === null || day >= earliest) && (latest === null || day <= latest)) return "";
    if (latest === null) return `Choose ${named(earliest ?? "")} or a later day.`;
    if (earliest === null) return `Choose ${named(latest)} or an earlier day.`;
    return `Choose a day from ${named(earliest)} to ${named(latest)}.`;
}

export function DateBoxView({ part, send }: { part: DateBox; send: Send }) {
    const { label, value, earliest, latest: last } = part;
    // What the user typed or picked, until the app has answered.
    const [typed, type] = useState<string>();
    const [problem, tell] = useState("");
    const { input, keep } = useBoxText(typed ?? value ?? "");
    const latest = useRef({ part, send });
    // While the user types, the box has a whole date after the first digit of the year.
    const typing = useRef(false);
    // What the app is working on, so that Enter and then leaving the box do not send it twice.
    const sent = useRef<string>(undefined);

    useLayoutEffect(() => {
        latest.current = { part, send };
    });

    // The app may move the limits while the box has a day that they did not allow.
    useEffect(() => {
        if (problem !== "" && input.current !== null) finish(input.current);
    }, [earliest, last]);

    async function give(day: string) {
        const { part, send } = latest.current;
        // While the app works on another day, the old one is a change.
        if (sent.current === undefined && day === part.value) {
            type(undefined);
            return;
        }
        type(day);
        if (day === sent.current) return;
        sent.current = day;
        await send(part.on_change, day);
        if (sent.current === day) sent.current = undefined;
        type((other) => other === day ? undefined : other);
    }

    function finish(box: HTMLInputElement) {
        typing.current = false;
        const wrong = fault(box, latest.current.part);
        tell(wrong);
        if (wrong !== "") return;
        if (box.value === "") restore(box);
        else void give(box.value);
    }

    // Shows the app's date again. React may see no change here, because the value of a box with half a date is "" too.
    function restore(box: HTMLInputElement) {
        // WebKit leaves half a date in the box when "" replaces "".
        box.value = "2000-01-01";
        box.value = latest.current.part.value ?? "";
        keep(box.value);
        type(undefined);
    }

    function dismiss() {
        if (input.current !== null) restore(input.current);
        tell("");
    }

    return (
        <>
            <input
                // Without a last day, a browser gives the year six digits.
                ref={input} type="date" aria-label={label} min={earliest ?? undefined} max={last ?? "9999-12-31"}
                {...useFieldError()} {...(problem !== "" && { "aria-invalid": true })}
                onPointerDown={() => {
                    typing.current = false;
                }}
                onChange={({ target }) => {
                    keep(target.value);
                    type(target.value);
                    tell("");
                    if (!typing.current) finish(target);
                }}
                onBlur={({ target }) => finish(target)}
                onKeyDown={({ key, currentTarget }) => {
                    if (key === "Enter") finish(currentTarget);
                    else typing.current = true;
                }}
            />
            {problem !== "" && <Problem text={problem} onDismiss={dismiss} />}
        </>
    );
}
