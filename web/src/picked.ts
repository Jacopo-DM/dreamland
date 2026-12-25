// What kind of picture a picked file is, and whether all of it is there. It
// reads how the file is built, never the pixels.

/** A browser can show `web`, which is a PNG or a JPEG file. Chromium cannot show `heic`. */
type Kind = "web" | "heic";

/** Undefined for any other file, and for one that is cut off. */
export function kindOf(bytes: Uint8Array<ArrayBuffer>): Kind | undefined {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (startsWith(bytes, PNG)) return isWholePng(view) ? "web" : undefined;
    if (startsWith(bytes, JPEG)) return isWholeJpeg(view) ? "web" : undefined;
    return isWholeHeic(view) ? "heic" : undefined;
}

const PNG = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
const JPEG = [0xff, 0xd8, 0xff];

function startsWith(bytes: Uint8Array, start: number[]): boolean {
    return start.every((byte, index) => bytes[index] === byte);
}

function name(view: DataView, at: number): string {
    return String.fromCharCode(view.getUint8(at), view.getUint8(at + 1), view.getUint8(at + 2), view.getUint8(at + 3));
}

// Each chunk has its length, its name, its content and a checksum.
function isWholePng(view: DataView): boolean {
    for (let at = PNG.length; at + 12 <= view.byteLength; at += 12 + view.getUint32(at)) {
        if (name(view, at + 4) === "IEND") return true;
    }
    return false;
}

function isWholeJpeg(view: DataView): boolean {
    let at = 2;
    while (at + 4 <= view.byteLength) {
        const marker = view.getUint8(at + 1);
        // Filler, which may stand before a marker.
        if (view.getUint8(at) !== 0xff || marker === 0xff) at += 1;
        // The pixels start here, so an end before it is that of a small preview.
        else if (marker === 0xda) return hasEnd(view, at);
        else at += 2 + view.getUint16(at + 2);
    }
    return false;
}

// Some cameras add bytes after the end, so it need not come last.
function hasEnd(view: DataView, start: number): boolean {
    for (let at = view.byteLength - 2; at > start; at -= 1) {
        if (view.getUint8(at) === 0xff && view.getUint8(at + 1) === 0xd9) return true;
    }
    return false;
}

// The kinds that the first box of a HEIC or HEIF file can name.
const HEIC = /^(hei[cxms]|hev[cxms]|mif1|msf1)$/;

// The file is a row of boxes, each with its size, its name and its content.
function isWholeHeic(view: DataView): boolean {
    if (view.byteLength < 16 || name(view, 4) !== "ftyp" || !HEIC.test(name(view, 8))) return false;
    const kinds = Math.min(view.getUint32(0), view.byteLength);
    for (let at = 16; at + 4 <= kinds; at += 4) {
        // An AVIF file may start in the same way.
        if (/^avi[fs]$/.test(name(view, at))) return false;
    }
    let described = false;
    let pixels = false;
    // Some phones add bytes after these boxes.
    for (let at = 0; at + 8 <= view.byteLength && !(described && pixels);) {
        const left = view.byteLength - at;
        let size = view.getUint32(at);
        if (size === 0) size = left;
        else if (size === 1 && left >= 16) size = Number(view.getBigUint64(at + 8));
        if (size < 8 || size > left) return false;
        const box = name(view, at + 4);
        described ||= box === "meta" || box === "moov";
        pixels ||= box === "mdat";
        at += size;
    }
    return described;
}
