// The component of each part, and the parts that hold other parts.

import { type CSSProperties, Fragment, type KeyboardEvent as ReactKeyboardEvent, type MouseEvent as ReactMouseEvent, type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { CropBoxView } from "./crop";
import { DateBoxView } from "./date";
import { PaintBoxView } from "./paint";
import { PdfView } from "./pdf";
import { PictureView } from "./picture";
import { PlotView } from "./plot";
import { AreaChartView, BarChartView, LineChartView, ProgressBarView, ProgressRingView, Ring, shareOf } from "./charts";
import { CodeView, MarkView, scrollTo } from "./code";
import { FieldError, wrong } from "./field";
import { FrameView } from "./frame";
import { ChoiceView, CopyButtonView, MenuView, NumberBoxView, OpenButtonView, OpenPictureButtonView, SaveButtonView, SliderView, TextBoxView } from "./inputs";
import { letters, longestWord } from "./letters";
import { counted } from "./numbers";
import { useSides } from "./sides";
import { address, type Button, type Field, ICONS, type Link, type Number_, type Part, type Section, type Send, source, type Table, type Tree, type Twig } from "./types";
import { useWork } from "./work";

function FieldView({ part, send }: { part: Field; send: Send }) {
    const id = useId();
    const error = part.error === "" ? undefined : id;
    return (
        <div className={error === undefined ? "field" : "field wrong"} role="group" aria-label={part.title}>
            <p>{part.title}</p>
            <FieldError value={error}><PartViews parts={[part.inside]} send={send} /></FieldError>
            {error !== undefined && <p className="text error" id={error} role="alert">{part.error}</p>}
        </div>
    );
}

export function LinkPicture({ icon, picture }: Pick<Link, "icon" | "picture">) {
    if (picture !== null) return <img src={source(picture)} alt="" />;
    return icon !== null && <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[icon]} /></svg>;
}

// Backticks mark the code in a text.
export function coded(text: string): ReactNode[] {
    return text.split(/`([^`]+)`/).map((piece, index) => index % 2 === 1 ? <code key={index}>{piece}</code> : piece);
}

/** The characters of a text as a person sees them. An emoji or a flag can be several signs. */
export const characters = (text: string) => [...new Intl.Segmenter().segment(text)].map(({ segment }) => segment);

/** What the square beside a post shows: a name that fits in it, or its first character. */
function face(name: string): string {
    const all = characters(name);
    const [first] = all;
    return first !== undefined && (all.length > 3 || letters(name) > 4) ? first : name;
}

/** The text in the circle of a tree. It may go on in the next line after a slash, as in 1,284/1,000,000. */
function CircleText({ text }: { text: string }) {
    const pieces = text.split(/(?<=\/)/);
    // Only a number gets smaller letters, because most letters are narrower than a digit.
    const longest = Math.max(1, ...pieces.filter((piece) => /\d/.test(piece)).map(longestWord));
    return (
        <b style={{ "--longest": longest } as CSSProperties}>
            {pieces.map((piece, index) => <Fragment key={index}>{index > 0 && <wbr />}{piece}</Fragment>)}
        </b>
    );
}

// How many of the page's columns a card covers, in a row of cards (columns.ts).
const covering = (span: number | undefined) => span === undefined ? undefined : { gridColumn: `span ${span}` };

export function SectionView({ part: { title, parts, kind, as_typed }, send, look, span }: { part: Section; send: Send; look: string; span?: number }) {
    return (
        <section className={`card ${kind} ${look}`} style={covering(span)}>
            <h2>{as_typed ? title : coded(title)}</h2>
            <PartViews parts={parts} send={send} />
        </section>
    );
}

export function NumberView({ part: { label, text, parts, icon }, send, look, span }: { part: Number_; send: Send; look: string; span?: number }) {
    return (
        <div className={`number read small ${look}`} role="group" aria-label={label} style={covering(span)}>
            <div>
                <p className="label">{label}</p>
                <p className="value" style={{ "--longest": longestWord(text) } as CSSProperties}>{text}</p>
                <PartViews parts={parts} send={send} />
            </div>
            {icon !== null && <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[icon]} /></svg>}
        </div>
    );
}

// Gives each part a key, which tells React whether it is still the same part.
export function counter() {
    const counts = new Map<string, number>();
    return (name: string) => {
        const count = counts.get(name) ?? 0;
        counts.set(name, count + 1);
        return `${count} ${name}`;
    };
}

export function PartViews({ parts, send }: { parts: Part[]; send: Send }) {
    const nextKey = counter();
    // Counted by name, so that a text box keeps its text when a button before
    // it comes or goes.
    return parts.map((part) => <PartView key={nextKey(nameOf(part))} part={part} send={send} />);
}

export function nameOf(part: Part): string {
    switch (part.part) {
        case "text_box":
        case "choice":
        case "crop_box":
        case "date_box":
        case "dropdown":
        case "number":
        case "number_box":
        case "paint_box":
        case "pdf":
        case "slider":
        case "table":
            return `${part.part} ${part.label}`;
        case "field":
        case "fold":
        case "panel":
        case "section":
        case "tree":
            return `${part.part} ${part.title}`;
        // So that its error does not move to the next one.
        case "copy_button":
            return `${part.part} ${part.text}`;
        default:
            return part.part;
    }
}

function ButtonView({ part, send }: { part: Button; send: Send }) {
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

export function PartView({ part, send }: { part: Part; send: Send }) {
    switch (part.part) {
        case "button":
            return <ButtonView part={part} send={send} />;
        case "copy_button":
            return <CopyButtonView part={part} />;
        case "save_button":
            return <SaveButtonView part={part} />;
        case "open_button":
            return <OpenButtonView part={part} send={send} />;
        case "open_picture_button":
            return <OpenPictureButtonView part={part} send={send} />;
        case "menu":
            return <MenuView part={part} send={send} />;
        case "link":
            return (
                <a href={address(part.page)}>
                    <LinkPicture icon={part.icon} picture={part.picture} />
                    {part.text}
                    {part.note !== "" && <span className="status">{part.note}</span>}
                    {part.mark !== null && <MarkView mark={part.mark} />}
                </a>
            );
        case "text_box":
            return <TextBoxView part={part} send={send} />;
        case "list":
            return (
                <ul>
                    {part.rows.map((row, index) => (
                        <li key={part.ids?.[index] ?? index} data-row={part.ids?.[index]}><PartViews parts={row} send={send} /></li>
                    ))}
                </ul>
            );
        case "frame":
            return <FrameView part={part} send={send} />;
        case "picture":
            return <PictureView part={part} />;
        case "pdf":
            return <PdfView part={part} />;
        case "crop_box":
            return <CropBoxView part={part} send={send} />;
        case "paint_box":
            return <PaintBoxView part={part} send={send} />;
        case "checkbox":
            return (
                <label className={part.kind}>
                    <input
                        type="checkbox" role={part.kind === "switch" ? "switch" : undefined}
                        checked={part.checked} onChange={() => send(part.on_press)}
                    />
                    <span>{part.text}{part.note !== "" && <small>{part.note}</small>}</span>
                </label>
            );
        case "dropdown":
            return (
                <FieldError.Consumer>
                    {(error) => (
                        <select
                            aria-label={part.label} {...wrong(error)}
                            value={part.chosen}
                            onChange={(event) => send(part.on_choose, event.target.value)}
                        >
                            {part.options.map(([option, text]) => <option key={option} value={option}>{text}</option>)}
                        </select>
                    )}
                </FieldError.Consumer>
            );
        case "choice":
            return <ChoiceView part={part} send={send} />;
        case "slider":
            return <SliderView part={part} send={send} />;
        case "number_box":
            return <NumberBoxView part={part} send={send} />;
        case "date_box":
            return <DateBoxView part={part} send={send} />;
        case "field":
            return <FieldView part={part} send={send} />;
        case "bullets":
            return <ul className={part.mark === null ? "bullets" : "bullets marked"}>{part.texts.map((text, index) => <li key={index}>{part.mark !== null && <MarkView mark={part.mark} />}{coded(text)}</li>)}</ul>;
        case "code":
            return <CodeView part={part} send={send} />;
        case "post":
            return (
                <div className="post">
                    <span className="face" aria-hidden="true">{face(part.name)}</span>
                    <div>
                        <p>{part.name} <span>{part.time}</span></p>
                        <PartViews parts={part.parts} send={send} />
                    </div>
                </div>
            );
        case "empty":
            return (
                <div className="empty">
                    <p>{part.title}</p>
                    <PartViews parts={part.parts} send={send} />
                </div>
            );
        case "loading":
            return <div className="loading" role="status" aria-label={part.label}><i /><i /><i /></div>;
        case "line_chart":
            return <LineChartView part={part} />;
        case "plot":
            return <PlotView part={part} />;
        case "bar_chart":
            return <BarChartView part={part} />;
        case "table":
            return <TableView part={part} send={send} />;
        case "outline":
            return <div className="outline" role="group" aria-label={part.label}><TwigViews twigs={part.twigs} send={send} /></div>;
        case "number":
            return <NumberView part={part} send={send} look="" />;
        case "text":
            return <p className={`text ${part.kind}`}>{part.kind === "code" || part.as_typed ? part.text : coded(part.text)}</p>;
        case "heading":
            return <h3>{coded(part.text)}</h3>;
        case "progress_bar":
            return <ProgressBarView part={part} />;
        case "line":
            return <div className="line"><PartViews parts={part.parts} send={send} /></div>;
        case "grid":
            return <div className="grid"><PartViews parts={part.parts} send={send} /></div>;
        case "fold":
            return (
                <details>
                    <summary>{coded(part.title)}{part.count !== null && ` (${counted(part.count)})`}</summary>
                    <div className="inside"><PartViews parts={part.parts} send={send} /></div>
                </details>
            );
        case "progress_ring":
            return <ProgressRingView part={part} />;
        case "area_chart":
            return <AreaChartView part={part} />;
        case "status":
            return <span className={`status ${part.kind}`}>{part.text}</span>;
        case "panel":
            return (
                <div className={`panel ${part.kind}`} role="group" aria-label={part.title.replace(/`([^`]+)`/g, "$1")}>
                    <p className="label">{coded(part.title)}</p>
                    <PartViews parts={part.parts} send={send} />
                </div>
            );
        case "tree":
            return <TreeView part={part} send={send} />;
        case "section":
            return <SectionView part={part} send={send} look="purple" />;
    }
}

function TableView({ part, send }: { part: Table; send: Send }) {
    const { label, columns, rows, ids, chosen, on_choose } = part;
    const box = useRef<HTMLDivElement>(null);

    // The chosen row is in sight, and has the focus if a row had it.
    useLayoutEffect(() => {
        const row = box.current?.querySelector<HTMLElement>("tr.chosen");
        if (!box.current || !row) return;
        scrollTo(box.current, row, "nearest");
        if (document.activeElement?.matches("tr") && box.current.contains(document.activeElement)) row.focus();
    }, [chosen]);

    useSides(box);

    const choosing = (index: number) => {
        if (on_choose === null || ids === null) return {};
        const choose = (id: string | undefined) => id !== undefined && id !== chosen && send(on_choose, id);
        return {
            "aria-selected": ids[index] === chosen,
            // Tab goes to the chosen row only.
            tabIndex: index === Math.max(0, chosen === null ? 0 : ids.indexOf(chosen)) ? 0 : -1,
            onClick: (event: ReactMouseEvent) => {
                if (!(event.target as Element).closest("a, button, input, label, select, summary, textarea")) choose(ids[index]);
            },
            onKeyDown: (event: ReactKeyboardEvent) => {
                if (event.target !== event.currentTarget) return;
                const next = { ArrowUp: index - 1, ArrowDown: index + 1, Enter: index, " ": index }[event.key];
                if (next === undefined) return;
                event.preventDefault();
                choose(ids[next]);
            },
        };
    };

    const canChoose = on_choose !== null;
    return (
        <div className={`table${canChoose ? " choose" : ""}`} ref={box} tabIndex={canChoose ? undefined : 0} role="group" aria-label={label}>
            <table aria-label={label} role={canChoose ? "grid" : undefined}>
                <thead><tr>{columns.map(([title, kind], index) => <th key={index} className={kind}>{title}</th>)}</tr></thead>
                <tbody>
                    {rows.map((row, index) => (
                        <tr
                            key={ids?.[index] ?? index}
                            className={ids !== null && ids[index] === chosen ? "chosen" : undefined}
                            {...choosing(index)}
                        >
                            {row.map((cell, column) => (
                                <td key={column} className={columns[column]?.[1]}><PartView part={cell} send={send} /></td>
                            ))}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

function TwigViews({ twigs, send }: { twigs: Twig[]; send: Send }) {
    return (
        <ul>
            {twigs.map(({ text, twigs, status, quiet, selected, on_press }, index) => {
                const inside = <><span>{text}</span>{status !== null && <PartView part={status} send={send} />}</>;
                const look = `twig${selected ? " selected" : ""}${quiet ? " quiet" : ""}`;
                return (
                    <li key={index}>
                        {on_press === null
                            ? <div className={look}>{inside}</div>
                            : (
                                <button type="button" className={look} aria-pressed={selected} onClick={() => send(on_press)}>
                                    {inside}
                                </button>
                            )}
                        {twigs.length > 0 && <TwigViews twigs={twigs} send={send} />}
                    </li>
                );
            })}
        </ul>
    );
}

function TreeView({ part, send }: { part: Tree; send: Send }) {
    const [chosen, choose] = useState(part.selected);
    const tree = useRef<HTMLDivElement>(null);
    const dim = useRef<SVGPathElement>(null);
    const bright = useRef<SVGPathElement>(null);
    // The chosen tile may be gone.
    const ids = part.branches.map(([id]) => id);
    const selected = chosen !== null && ids.includes(chosen) ? chosen : part.selected;
    const branch = part.branches.find(([id]) => id === selected)?.[1];

    // Any branch counts, so that the tree keeps its layout when the tile changes.
    const tabled = part.branches.some(([, { rows }]) => rows.some(({ parts }) => parts.some(({ part }) => part === "table")));

    function drawLines() {
        const box = tree.current?.getBoundingClientRect();
        const circle = tree.current?.querySelector(".circle")?.getBoundingClientRect();
        if (box === undefined || circle === undefined) return;
        const lines = { dim: "", bright: "" };
        function connect(from: DOMRect, to: DOMRect, kind: "dim" | "bright") {
            if (box === undefined) return;
            const [x1, y1] = [from.right - box.left, from.top + from.height / 2 - box.top];
            const [x2, y2] = [to.left - box.left, to.top + to.height / 2 - box.top];
            const middle = (x1 + x2) / 2;
            lines[kind] += `M${x1},${y1}C${middle},${y1} ${middle},${y2} ${x2},${y2}`;
        }
        for (const tile of tree.current?.querySelectorAll(".tile") ?? []) {
            const rect = tile.getBoundingClientRect();
            const isSelected = tile.ariaPressed === "true";
            connect(circle, rect, isSelected ? "bright" : "dim");
            if (!isSelected) continue;
            for (const row of tree.current?.querySelectorAll(":scope > ul > li") ?? []) {
                connect(rect, row.getBoundingClientRect(), "dim");
            }
        }
        dim.current?.setAttribute("d", lines.dim);
        bright.current?.setAttribute("d", lines.bright);
    }

    useLayoutEffect(drawLines);

    useEffect(() => {
        if (tree.current === null) return;
        const observer = new ResizeObserver(drawLines);
        observer.observe(tree.current);
        return () => observer.disconnect();
    }, []);

    return (
        <div className="fan" role="group" aria-label={part.title}>
            <div className={tabled ? "tree tabled" : "tree"} ref={tree}>
                <svg aria-hidden="true"><path ref={dim} /><path ref={bright} className="bright" /></svg>
                <div
                    className="circle"
                    {...part.done !== null && {
                        "role": "progressbar",
                        "aria-label": part.title,
                        "aria-valuemin": 0,
                        "aria-valuemax": part.total,
                        "aria-valuenow": part.done,
                    }}
                >
                    {part.done !== null && <Ring size={108} radius={51} share={shareOf(part.done, part.total)} />}
                    <span className="label">{part.title}</span>
                    {part.text !== "" && <CircleText text={part.text} />}
                    {part.note !== "" && <span className="label">{part.note}</span>}
                </div>
                <div className="tiles">
                    {part.branches.map(([id, { title, done, total }]) => (
                        <button
                            key={id}
                            type="button"
                            className="tile"
                            aria-pressed={id === selected}
                            onClick={() => choose(id)}
                        >
                            <span>{title}</span>
                            <span className="count">{counted(done)}/{counted(total)}</span>
                            <i><b style={{ width: `${total === 0 ? 0 : 100 * done / total}%` }} /></i>
                        </button>
                    ))}
                </div>
                {branch !== undefined && (
                    <ul key={selected}>
                        {branch.rows.map((row, index) => (
                            <li key={index}><PartViews parts={row.parts} send={send} /></li>
                        ))}
                    </ul>
                )}
            </div>
        </div>
    );
}
