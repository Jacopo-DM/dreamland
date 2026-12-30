// A PDF, in the browser's own viewer.

import { useEffect, useState } from "react";

import { download, Problem } from "./buttons";
import { content } from "./held";
import { type Pdf, source } from "./types";

interface Shown {
    blob: Blob;
    url: string;
}

// Playwright's WebKit shows a PDF only from a blob, and an app's own bytes have no address, so a file becomes one too.
async function read(file: Pdf["file"]): Promise<Blob> {
    let bytes: Blob;
    if (typeof file === "string") {
        const answer = await fetch(source(file));
        if (!answer.ok) throw new Error(`${file}: ${answer.status}`);
        bytes = await answer.blob();
    } else {
        bytes = await content(file.held);
    }
    // A viewer shows an empty box for what is no PDF. A PDF may have other bytes before its mark.
    const start = new TextDecoder("latin1").decode(await bytes.slice(0, 1024).arrayBuffer());
    if (!start.includes("%PDF-")) throw new Error("This is no PDF.");
    return new Blob([bytes], { type: "application/pdf" });
}

/** What this browser does not show of a PDF, or "". */
function missing(): string {
    const { pdfViewerEnabled, userAgent, maxTouchPoints } = navigator;
    // Without a viewer, the browser would save the file by itself.
    if (!pdfViewerEnabled) return "This browser does not show PDFs.";
    // An iPad says that it is a Mac, but no Mac has a touch screen.
    const isPhone = /iPhone|iPad/.test(userAgent) || (userAgent.includes("Macintosh") && maxTouchPoints > 1);
    return isPhone ? "Only the first page is shown here." : "";
}

export function PdfView({ part: { label, file, page } }: { part: Pdf }) {
    const key = JSON.stringify(file);
    // The old PDF stays until the new one is here.
    const [shown, show] = useState<Shown>();
    const [failed, fail] = useState(false);
    const [dismissed, dismiss] = useState(false);

    useEffect(() => {
        let gone = false;
        read(file).then(
            (blob) => {
                if (gone) return;
                show({ blob, url: URL.createObjectURL(blob) });
                fail(false);
            },
            (error: unknown) => {
                if (gone) return;
                console.error(error);
                // The old PDF under the name of the new one would mislead.
                show(undefined);
                fail(true);
                dismiss(false);
            },
        );
        return () => {
            gone = true;
        };
    }, [key]);

    useEffect(() => () => {
        if (shown !== undefined) URL.revokeObjectURL(shown.url);
    }, [shown]);

    if (failed) return !dismissed && <Problem text={`${label} cannot be shown.`} onDismiss={() => dismiss(true)} />;
    // All of it has its place already, so that nothing jumps when the PDF arrives.
    const less = missing();
    const address = shown && `${shown.url}#page=${page}&navpanes=0`;
    return (
        <>
            {navigator.pdfViewerEnabled && (address === undefined
                ? <div className="pdf" role="status" aria-label={`Loading ${label}`} />
                : <iframe key={address} className="pdf" title={label} src={address} />)}
            {less !== "" && (
                <div className="line">
                    <p className="text quiet">{less}</p>
                    <button type="button" disabled={shown === undefined} onClick={() => shown && download(`${label.replace(/\.pdf$/i, "")}.pdf`, shown.blob)}>Save the PDF</button>
                </div>
            )}
        </>
    );
}
