// Code, and the colours in it.

import { type ReactNode, useLayoutEffect, useRef } from "react";

import { type Code, type Mark, type Send } from "./types";

// Scrolls a box, and not the page around it, until something in it is in sight.
export function scrollTo(box: HTMLElement, inside: HTMLElement, where: "center" | "nearest") {
    const outer = box.getBoundingClientRect();
    const inner = inside.getBoundingClientRect();
    if (where === "center") box.scrollTop += (inner.top + inner.bottom - outer.top - outer.bottom) / 2;
    else box.scrollTop += Math.min(0, inner.top - outer.top) + Math.max(0, inner.bottom - outer.bottom);
}

export function CodeView({ part, send }: { part: Code; send: Send }) {
    return part.on_line === null && part.marks.length === 0 && part.show === null
        ? <pre tabIndex={0}>{colour(part).map(view)}</pre>
        : <LinesOfCode part={part} send={send} />;
}

function LinesOfCode({ part, send }: { part: Code; send: Send }) {
    const { text, on_line, marks, show } = part;
    const box = useRef<HTMLPreElement>(null);

    useLayoutEffect(() => {
        if (!box.current) return;
        const line = show === null ? undefined : box.current.children[show - 1];
        if (line === undefined) box.current.scrollTop = 0;
        else scrollTo(box.current, line as HTMLElement, "center");
    }, [text, show]);

    // A string may go on for several lines.
    const lines: Piece[][] = [[]];
    for (const [kind, piece] of colour(part)) {
        piece.split("\n").forEach((rest, index) => {
            if (index > 0) lines.push([]);
            lines.at(-1)?.push([kind, rest]);
        });
    }
    const looks = new Map(marks);
    return (
        <pre className="lines-of-code" ref={box} tabIndex={on_line === null ? 0 : undefined}>
            {lines.map((pieces, index) => {
                const look = `line ${looks.get(index + 1) ?? ""}`.trim();
                const inside = <><span className="at">{index + 1}</span><code>{pieces.map(view)}</code></>;
                return on_line === null
                    ? <div key={index} className={look}>{inside}</div>
                    : <button key={index} type="button" className={look} onClick={() => send(on_line, String(index + 1))}>{inside}</button>;
            })}
        </pre>
    );
}

const PYTHON = new RegExp(
    [
        String.raw`(?<comment>#.*)`,
        String.raw`(?<string>(?:\b[bfrtu]{1,2})?(?:"""[^]*?(?:"""|$)|'{3}[^]*?(?:'{3}|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?))`,
        String.raw`(?<keyword>@[\w.]+|\b(?:and|as|assert|async|await|break|case|class|continue|def|del|elif|else|except|finally|for`
            + String.raw`|from|global|if|import|in|is|lambda|match|nonlocal|not|or|pass|raise|return|try|type|while|with|yield|None|True|False)\b)`,
        String.raw`(?<number>\b\d[\w.]*)`,
    ].join("|"),
    "g",
);

type Piece = [kind: string | undefined, text: string];

// Finds the comments, strings, keywords and numbers of Python code, which have a colour.
function colour({ text, language }: Code): Piece[] {
    if (language === "other") return [[undefined, text]];
    const pieces: Piece[] = [];
    let end = 0;
    for (const found of text.matchAll(PYTHON)) {
        const [kind] = Object.entries(found.groups ?? {}).find(([, part]) => part !== undefined) ?? [];
        pieces.push([undefined, text.slice(end, found.index)], [kind, found[0]]);
        end = found.index + found[0].length;
    }
    return [...pieces, [undefined, text.slice(end)]];
}

function view([kind, text]: Piece, index: number): ReactNode {
    return kind === undefined ? text : <span key={index} className={kind}>{text}</span>;
}

// A tick or a cross is drawn, because browsers do not centre the emoji.
export function MarkView({ mark }: { mark: Mark }) {
    const path = mark === "good" ? "M4 12.5l5.5 5.5L20 7" : "M6 6l12 12M18 6L6 18";
    return (
        <svg className={`mark ${mark}`} viewBox="0 0 24 24" role="img" aria-label={mark === "good" ? "yes" : "no"}>
            <path d={path} />
        </svg>
    );
}
