// The bytes that a page holds only the key of, such as those of a picture that
// the app made. They come from Python once, however often the page is drawn.

type Fetch = (key: string) => Promise<Blob>;

let get: Fetch;

/** Says how to get them from Python. It runs before the first page is drawn. */
export function connect(how: Fetch) {
    get = how;
}

/** The bytes under a key, now. */
export function content(key: string): Promise<Blob> {
    return get(key);
}

interface Address {
    users: number;
    url: Promise<string>;
    /** The same, once it is there. */
    ready?: string;
}

const addresses = new Map<string, Address>();

/** The address for the bytes under a key, if it is there already. */
export function ready(key: string): string | undefined {
    return addresses.get(key)?.ready;
}

/** An address for the bytes under a key, until `release` is called. */
export function acquire(key: string): Promise<string> {
    let address = addresses.get(key);
    if (address === undefined) {
        const made: Address = {
            users: 0,
            url: content(key).then((blob) => (made.ready = URL.createObjectURL(blob))),
        };
        addresses.set(key, (address = made));
    }
    address.users += 1;
    return address.url;
}

export function release(key: string) {
    const address = addresses.get(key);
    if (address === undefined) return;
    address.users -= 1;
    // Later, because a new drawing may move the picture, which lets go of it and takes it again.
    setTimeout(() => {
        if (address.users > 0 || addresses.get(key) !== address) return;
        addresses.delete(key);
        void address.url.then(URL.revokeObjectURL, () => {});
    });
}
