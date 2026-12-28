import { type RefObject, useLayoutEffect, useState } from "react";

/** Marks the sides of a box where more of its content waits, which get a shadow (3-data.css), and says whether it scrolls. */
export function useSides(box: RefObject<HTMLElement | null>): boolean {
    const [scrolls, setScrolls] = useState(false);
    // After each render, because new content can change neither the size of the box nor that of its first child.
    useLayoutEffect(() => {
        const around = box.current;
        if (around === null) return;
        const mark = () => {
            around.toggleAttribute("data-before", around.scrollLeft > 1);
            around.toggleAttribute("data-after", around.scrollLeft + around.clientWidth < around.scrollWidth - 1);
            setScrolls(around.clientWidth < around.scrollWidth - 1);
        };
        const watch = new ResizeObserver(mark);
        watch.observe(around);
        if (around.firstElementChild !== null) watch.observe(around.firstElementChild);
        around.addEventListener("scroll", mark);
        return () => {
            watch.disconnect();
            around.removeEventListener("scroll", mark);
        };
    });
    return scrolls;
}
