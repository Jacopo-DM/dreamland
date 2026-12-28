// The page, with its sidebar, its cards and what is over it.

import { type KeyboardEvent as ReactKeyboardEvent, type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";

import { MarkView } from "./code";
import { type Area, gridSpan, type Need, rowSpans } from "./columns";
import { FrameView } from "./frame";
import { useKeys } from "./keys";
import { characters, coded, counter, LinkPicture, nameOf, NumberView, PartView, PartViews, SectionView } from "./parts";
import { handFocus } from "./rows";
import { readFolded, readSize, subscribeLook, writeFolded } from "./store";
import { LookSwitch } from "./switch";
import { address, type Choice, type Link, type Message, type Number_, type Page, type Part, type Search, type Section, type Send, type Sidebar } from "./types";

export function PageView({ page, send }: { page: Page; send: Send }) {
    const { title, parts, top, sidebar, fill, side, over, wide } = page;
    const overView = useRef<HTMLDivElement>(null);
    const overName = over === null ? null : over.part === "search" ? `search ${over.label}` : `question ${over.title}`;

    useKeys(page, send);

    // What is over the page takes the focus, and then gives it back.
    useLayoutEffect(() => {
        if (overName === null) return;
        const before = document.activeElement;
        const inside = overView.current;
        const box = inside?.querySelector<HTMLInputElement>("input, textarea");
        handFocus(box ?? inside?.querySelector("button"));
        box?.select();
        return () => handFocus(before as HTMLElement | null);
    }, [overName]);

    // The keyboard can scroll a long text of a question. Safari needs the tabindex.
    useLayoutEffect(() => {
        const measure = () => {
            for (const text of overView.current?.querySelectorAll<HTMLElement>("[role=dialog] > .text") ?? []) {
                if (text.scrollHeight > text.clientHeight) text.tabIndex = 0;
                else text.removeAttribute("tabindex");
            }
        };
        measure();
        addEventListener("resize", measure);
        return () => removeEventListener("resize", measure);
    });

    const sideView = side !== null && (
        <aside><SectionView key={nameOf(side)} part={side} send={send} look="blue" /></aside>
    );
    const kinds = [side === null ? "" : "beside", wide ? "wide" : ""].filter(Boolean).join(" ");
    return (
        <div className={sidebar === null ? undefined : "app"}>
            {sidebar !== null && <SidebarView sidebar={sidebar} inert={over !== null} />}
            {fill === null
                ? (
                    <main className={kinds === "" ? undefined : kinds} inert={over !== null}>
                        <header>
                            <h1>{title}</h1>
                            <PartViews parts={top} send={send} />
                            <LookSwitch />
                        </header>
                        <CardViews parts={parts} send={send} columns={side === null ? 12 : 8} />
                        {sideView}
                    </main>
                )
                : (
                    <main className="window" inert={over !== null}>
                        <header>
                            <h1>{title}</h1>
                            <PartViews parts={[...parts, ...top]} send={send} />
                            <LookSwitch />
                        </header>
                        <div>
                            <FrameView part={fill} send={send} />
                            {sideView}
                        </div>
                    </main>
                )}
            {over !== null && (
                <div className="over" ref={overView} key={overName}>
                    {over.part === "search"
                        ? <SearchView part={over} send={send} />
                        : (
                            <div className="card" role="dialog" aria-modal="true" aria-label={over.title}>
                                <h2>{coded(over.title)}</h2>
                                <PartViews parts={over.parts} send={send} />
                            </div>
                        )}
                </div>
            )}
        </div>
    );
}

// Where the open sidebar is drawn over the page. The same width is in 1-page.css.
const narrowWindow = matchMedia("(max-width: 900px)");
// Where the phone layout starts. The same width is in 6-phone.css.
const phoneWindow = matchMedia("(max-width: 700px)");

function onPhone(listener: () => void) {
    phoneWindow.addEventListener("change", listener);
    return () => phoneWindow.removeEventListener("change", listener);
}

function onNarrow(listener: () => void) {
    narrowWindow.addEventListener("change", listener);
    return () => narrowWindow.removeEventListener("change", listener);
}

function SidebarView({ sidebar: { title, links, groups, lit }, inert }: { sidebar: Sidebar; inert: boolean }) {
    const nav = useRef<HTMLElement>(null);
    const button = useRef<HTMLButtonElement>(null);
    const narrow = useSyncExternalStore(onNarrow, () => narrowWindow.matches);
    // In a wide window the app remembers it. In a narrow one the sidebar starts folded.
    const [kept, setKept] = useState(readFolded);
    const [open, setOpen] = useState(false);
    const folded = narrow ? !open : kept;

    function toggle() {
        if (narrow) {
            setOpen(!open);
        } else {
            writeFolded(!kept);
            setKept(!kept);
        }
    }

    useEffect(() => {
        // A window over the page takes the keys.
        if (!narrow || !open || inert) return;
        const end = new AbortController();
        const close = () => setOpen(false);
        const { signal } = end;
        const leave = (event: Event) => {
            if (!nav.current?.contains(event.target as Node)) close();
        };
        addEventListener("pointerdown", leave, { signal });
        addEventListener("focusin", leave, { signal });
        // Before the app's own keys.
        addEventListener("keydown", (event) => {
            if (event.key !== "Escape" || event.isComposing) return;
            event.stopPropagation();
            close();
            button.current?.focus();
        }, { signal, capture: true });
        // A press in a frame only takes the focus from this window.
        addEventListener("blur", close, { signal });
        return () => {
            end.abort();
            close();
        };
    }, [narrow, open, inert]);

    // What a folded link without a picture shows: its first letter. Links that start with the same one add the first letter in which they differ, or another one if a link before them shows the same two.
    const plain = [links, ...groups.map((group) => group.links)].flat().filter(({ icon, picture }) => icon === null && picture === null);
    const letter = ({ text }: Link, at: number) => characters(text)[at]?.toLowerCase();
    const shorts = new Map<Link, string>();
    for (const link of plain) {
        const [first = "", ...rest] = characters(link.text);
        const alike = plain.filter((other) => other !== link && letter(other, 0) === letter(link, 0));
        const own = rest.find((each, at) => each.trim() !== "" && alike.every((other) => letter(other, at + 1) !== each.toLowerCase()));
        const pairs = [own, ...rest.filter((each) => each.trim() !== "")].flatMap((each) => each === undefined ? [] : [first + each]);
        const taken = [...shorts.values()];
        shorts.set(link, alike.length === 0 ? first : pairs.find((pair) => !taken.includes(pair)) ?? pairs[0] ?? first);
    }

    const view = (link: Link, index: number) => {
        const { text, page, note, mark, icon, picture } = link;
        const href = page === "" ? "" : address(page);
        return (
            <a
                key={index} href={href === "" ? "#" : href} title={folded ? text : undefined} onClick={() => setOpen(false)}
                aria-current={(lit === null ? location.hash === href : page === lit) ? "page" : undefined}
            >
                <LinkPicture icon={icon} picture={picture} />
                {folded && icon === null && picture === null && <span className="letter" aria-hidden="true">{shorts.get(link)}</span>}
                <span className="words">{text}</span>
                {note !== "" && <span className={note.length > SHORT_NOTE ? "count long" : "count"}>{note}</span>}
                {mark !== null && <span className="count marked"><MarkView mark={mark} /></span>}
            </a>
        );
    };
    return (
        <nav className={folded ? "sidebar folded" : "sidebar"} ref={nav} inert={inert}>
            <header>
                <button ref={button} type="button" aria-label="Sidebar" aria-expanded={!folded} title={folded ? "Open the sidebar" : "Fold the sidebar"} onClick={toggle}>
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h18v16H3zM9 4v16" /></svg>
                </button>
                <p className="name">{title}</p>
            </header>
            {links.map(view)}
            {groups.map((group, index) => (
                <div key={index} role="group" aria-label={group.title}>
                    <p className="label">{group.title}</p>
                    {group.links.map(view)}
                </div>
            ))}
        </nav>
    );
}

function SearchView({ part, send }: { part: Search; send: Send }) {
    const [typed, setTyped] = useState("");
    const [place, setPlace] = useState(0);
    const id = useId();
    const words = typed.toLowerCase().split(/\s+/);
    const found = part.options.filter(([, text]) => words.every((word) => text.toLowerCase().includes(word)));
    const marked = Math.min(place, found.length - 1);

    function press(event: ReactKeyboardEvent) {
        const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
        const chosen = found[marked];
        if (event.nativeEvent.isComposing) return;
        if (step !== undefined) setPlace(Math.max(0, Math.min(marked + step, found.length - 1)));
        else if (event.key === "Enter" && chosen !== undefined) void send(part.on_choose, chosen[0]);
        else return;
        event.preventDefault();
    }

    useLayoutEffect(() => {
        document.getElementById(`${id}-${marked}`)?.scrollIntoView({ block: "nearest" });
    }, [marked]);

    return (
        <>
            <div className="behind" onClick={() => send(part.on_cancel)} />
            <div className="card" role="dialog" aria-modal="true" aria-label={part.label}>
                <input
                    type="text" role="combobox" aria-label={part.label} placeholder={part.label} autoComplete="off"
                    aria-expanded="true" aria-controls={id} aria-activedescendant={found.length > 0 ? `${id}-${marked}` : undefined}
                    value={typed} onKeyDown={press}
                    onChange={(event) => {
                        setTyped(event.target.value);
                        setPlace(0);
                    }}
                />
                <ul id={id} role="listbox" aria-label="Found">
                    {found.map(([option, text], index) => (
                        <li
                            key={option} id={`${id}-${index}`} role="option" aria-selected={index === marked}
                            onClick={() => send(part.on_choose, option)}
                        >
                            {text}
                        </li>
                    ))}
                </ul>
                {found.length === 0 && <p className="text quiet">Nothing found</p>}
            </div>
        </>
    );
}

type Card = Section | Number_;

const isCard = (part: Part): part is Card => part.part === "section" || part.part === "number";

// A longer note would cover the icon of its link in the folded sidebar.
const SHORT_NOTE = 3;

// The colours of the cards, and of the numbers, in turn.
const JEWELS = ["purple", "blue", "gold", "emerald", "ruby"];
const NUMBER_JEWELS = ["blue", "emerald", "gold", "ruby", "purple"];

const isBare = (part: Part): part is Choice => part.part === "choice" && part.kind === "boxes";

// How wide the area of the cards is, and the gap between its columns, which is
// the gap between two cards. In a narrow window the gaps alone are wider than
// the page, so it has two columns.
function useArea(columns: number) {
    const box = useRef<HTMLDivElement>(null);
    const [area, setArea] = useState<Area>({ width: 0, columns, gap: 0 });
    useLayoutEffect(() => {
        const cards = box.current;
        if (cards === null) return;
        const measure = () => {
            const width = cards.clientWidth;
            const gap = parseFloat(getComputedStyle(cards).rowGap);
            const fitting = (columns - 1) * gap < width ? columns : 2;
            setArea((last) => last.width === width && last.gap === gap && last.columns === fitting ? last : { width, columns: fitting, gap });
        };
        measure();
        // Draws the new columns before the browser paints the new width.
        const watch = new ResizeObserver(() => flushSync(measure));
        watch.observe(cards);
        return () => watch.disconnect();
    }, [columns]);
    return { box, area };
}

// Parts that are in no section share a card with those next to them, except
// for a choice that has boxes of its own. Cards in a line or a grid are next to
// each other, and each covers whole columns of the page (columns.ts).
function CardViews({ parts, send, columns }: { parts: Part[]; send: Send; columns: number }) {
    const { box, area } = useArea(columns);
    // The narrowest a card may be grows with large letters, as --grow in 1-page.css.
    const grow = Math.max(1, useSyncExternalStore(subscribeLook, readSize) / 14);
    const phone = useSyncExternalStore(onPhone, () => phoneWindow.matches);
    const need = (card: Card, grid: boolean): Need => card.part === "section"
        // A phone shows one section under the next.
        ? { min: phone ? Infinity : (card.wide && !grid ? 440 : 300) * grow, weight: card.wide && !grid ? 1.6 : 1 }
        : { min: (phone && !grid ? 140 : 210) * grow, weight: 1 };

    const rows: ({ cards: Card[]; look: "" | "row" | "row grid" } | { bare: Choice } | Part[])[] = [];
    for (const part of parts) {
        const last = rows.at(-1);
        if (isCard(part)) rows.push({ cards: [part], look: "" });
        else if (isBare(part)) rows.push({ bare: part });
        else if (part.part === "line" && part.parts.length > 0 && part.parts.every(isCard)) rows.push({ cards: part.parts, look: "row" });
        else if (part.part === "grid" && part.parts.every(isCard)) {
            if (part.parts.length > 0) rows.push({ cards: part.parts, look: "row grid" });
        } else if (Array.isArray(last)) last.push(part);
        else rows.push([part]);
    }
    const across = { gridTemplateColumns: `repeat(${area.columns}, minmax(0, 1fr))` };
    const nextKey = counter();
    let cards = 0;
    let numbers = 0;
    const nextJewel = () => JEWELS[cards++ % JEWELS.length];
    const view = (card: Card, look = "", equal = false, span?: number) => card.part === "section"
        ? (
            <SectionView
                key={nextKey(nameOf(card))} part={card} send={send} look={`${nextJewel()}${card.wide && !equal ? " wide" : look}`} span={span}
            />
        )
        : (
            <NumberView
                key={nextKey(nameOf(card))} part={card} send={send}
                look={`card ${NUMBER_JEWELS[numbers++ % NUMBER_JEWELS.length]}`} span={span}
            />
        );
    const views = rows.flatMap((row) => {
        if (Array.isArray(row)) {
            return <div key={nextKey("card")} className={`card ${nextJewel()}`}><PartViews parts={row} send={send} /></div>;
        }
        if ("bare" in row) return <PartView key={nextKey(nameOf(row.bare))} part={row.bare} send={send} />;
        if (row.look === "") return row.cards.map((card) => view(card));
        const grid = row.look === "row grid";
        const needs = row.cards.map((card) => need(card, grid));
        const spans = grid ? needs.map(() => gridSpan(needs, area)) : rowSpans(needs, area);
        // The cards of a grid come and go, and it stays.
        const key = nextKey(grid ? "grid" : `row ${row.cards.map(nameOf).join()}`);
        return <div key={key} className={row.look} style={across}>{row.cards.map((card, index) => view(card, " small", grid, spans[index]))}</div>;
    });
    return <div className="cards" ref={box}>{views}</div>;
}

/** The messages at the bottom of the window, which keep off the part with the keyboard's focus. */
export function MessagesView({ messages, send, children }: { messages: Message[]; send: Send; children?: ReactNode }) {
    const view = useRef<HTMLDivElement>(null);
    const nextKey = counter();

    useLayoutEffect(() => {
        const box = view.current;
        if (box === null) return;
        const { style } = document.documentElement;
        const keepOff = () => {
            const none = box.childElementCount === 0;
            const { top, left, right } = box.getBoundingClientRect();
            style.setProperty("--covered", none ? "0px" : `${innerHeight - top}px`);
            const focused = document.activeElement;
            // The sidebar, a dialog and the messages stay where they are when the page scrolls.
            if (none || focused === null || !focused.matches("main :focus-visible")) return;
            // A part that the user has scrolled out of the window stays there.
            const place = focused.getBoundingClientRect();
            if (place.top < innerHeight && place.bottom > top && place.left < right && place.right > left) focused.scrollIntoView({ block: "nearest" });
        };
        const watch = new ResizeObserver(keepOff);
        // The space around the messages changes too, when a sidebar comes on a phone.
        watch.observe(box, { box: "border-box" });
        // A browser sees no need to scroll to a part that is only covered.
        addEventListener("focusin", keepOff);
        return () => {
            watch.disconnect();
            removeEventListener("focusin", keepOff);
            style.removeProperty("--covered");
        };
    }, []);

    return (
        <div className="messages" ref={view}>
            {messages.map((message) => <MessageView key={nextKey(`${message.kind} ${message.text}`)} message={message} send={send} />)}
            {children}
        </div>
    );
}

function MessageView({ message, send }: { message: Message; send: Send }) {
    return (
        <div className={`message ${message.kind}`} role={message.kind === "error" ? "alert" : "status"}>
            <p>{message.text}</p>
            <PartViews parts={message.buttons} send={send} />
        </div>
    );
}
