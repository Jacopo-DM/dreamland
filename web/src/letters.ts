// How much room a text needs, counted without drawing it.

// The letters that are about as wide as they are high, such as Chinese ones and emoji.
const WIDE = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\p{Emoji_Presentation}\u3000-\u303f\uff00-\uff60]/u;

function width(letter: string): number {
    if (WIDE.test(letter)) return 1.85;
    return letter === "," || letter === "." ? .5 : 1;
}

/** The width of a text, in Latin letters of average width. */
export function letters(text: string): number {
    return [...text].reduce((sum, letter) => sum + width(letter), 0);
}

/** The width of its longest word. A line breaks at a space, but not at a no-break space, which \s has too. */
export function longestWord(text: string): number {
    return Math.max(1, ...text.split(/[ \t\n]+/).map(letters));
}
