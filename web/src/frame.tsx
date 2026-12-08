// A page of the app's own, in a frame, and the messages to and from it.

import { useEffect, useLayoutEffect, useRef } from "react";

import { pressKey } from "./keys";
import { type Frame, type Send } from "./types";

// Gives the page in a frame the look that the app has now.
function colour(frame: HTMLIFrameElement | null) {
    const page = frame?.contentDocument;
    if (page == null) return;
    const { look } = document.documentElement.dataset;
    if (look === undefined) delete page.documentElement.dataset.dreamlandLook;
    else page.documentElement.dataset.dreamlandLook = look;
}

// Gives the page in a frame the keys, and the theme under names that it cannot have itself.
function dress(frame: HTMLIFrameElement | null) {
    const page = frame?.contentDocument;
    if (page == null || page.getElementById("dreamland-theme") !== null) return;
    const style = page.createElement("style");
    style.id = "dreamland-theme";
    page.addEventListener("keydown", pressKey, true);
    const theme = document.getElementById("theme")?.textContent ?? "";
    style.textContent = theme.replaceAll("--", "--dreamland-").replaceAll("data-look", "data-dreamland-look");
    page.head.append(style);
    colour(frame);
}

export function FrameView({ part, send }: { part: Frame; send: Send }) {
    const frame = useRef<HTMLIFrameElement>(null);
    const loaded = useRef(false);
    // Whether the page now draws what the frame asked for, or what came before.
    const asking = useRef<"before" | "answer">(null);
    // How many of the frame's messages still wait for their answer.
    const waiting = useRef(0);
    // Whether the frame gets the newest text after those answers.
    const missed = useRef(false);
    const latest = useRef({ part, send });
    // The messages that the frame has, once it has a text.
    const posted = useRef<Map<string, string>>(null);

    function postText() {
        missed.current = false;
        if (!loaded.current) return;
        post(latest.current.part.text);
        posted.current = new Map();
        postMessages();
    }

    function postMessages() {
        // After a text, all of them go to the frame again.
        if (posted.current === null || missed.current) return;
        const { messages } = latest.current.part;
        for (const [id, text] of messages) {
            if (posted.current.get(id) !== text) post(text);
        }
        posted.current = new Map(messages);
    }

    function post(message: string | boolean) {
        // Before it has loaded, a frame has another origin and does not listen.
        if (loaded.current) frame.current?.contentWindow?.postMessage(message, location.origin);
    }

    useLayoutEffect(() => {
        latest.current = { part, send };
    });

    useLayoutEffect(() => {
        // The frame already shows the change that it asked for.
        if (asking.current === "answer") return;
        // Later, because a text without what the frame asks for would undo it there.
        if (waiting.current > 0) missed.current = true;
        else postText();
    }, [part.text]);

    useLayoutEffect(postMessages);

    useEffect(() => {
        async function receive({ source, origin, data }: MessageEvent<unknown>) {
            if (origin !== location.origin || source !== frame.current?.contentWindow) return;
            if (typeof data !== "string") return;
            // A frame that talks also listens, even if its load is not over.
            loaded.current = true;
            dress(frame.current);
            waiting.current += 1;
            const accepted = await latest.current.send(latest.current.part.on_message, data, (what, draw) => {
                asking.current = what;
                try {
                    draw();
                } finally {
                    asking.current = null;
                }
            });
            waiting.current -= 1;
            post(accepted);
            if (!accepted) missed.current = true;
            if (missed.current && waiting.current === 0) postText();
        }
        addEventListener("message", receive);
        return () => removeEventListener("message", receive);
    }, []);

    useEffect(() => {
        const observer = new MutationObserver(() => colour(frame.current));
        observer.observe(document.documentElement, { attributeFilter: ["data-look"] });
        return () => observer.disconnect();
    }, []);

    return (
        <iframe
            ref={frame}
            title={part.title}
            src={`files/${part.file}`}
            onLoad={() => {
                loaded.current = true;
                dress(frame.current);
                postText();
            }}
        />
    );
}
