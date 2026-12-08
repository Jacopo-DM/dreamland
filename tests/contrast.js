// Finds each text in one place of the page that is not disabled, with its colour and its boxes.
(place) => {
    const ink = document.createElement("canvas").getContext("2d");
    const mix = (colour) => {
        ink.clearRect(0, 0, 1, 1);
        ink.fillStyle = colour;
        ink.fillRect(0, 0, 1, 1);
        return [...ink.getImageData(0, 0, 1, 1).data];
    };
    const clip = (rect, holder) => {
        let { left, top, right, bottom } = rect;
        for (; holder !== document.body; holder = holder.parentElement) {
            if (getComputedStyle(holder).overflow === "visible") continue;
            const edge = holder.getBoundingClientRect();
            left = Math.max(left, edge.left);
            top = Math.max(top, edge.top);
            right = Math.min(right, edge.right);
            bottom = Math.min(bottom, edge.bottom);
        }
        return [left, top, right, bottom];
    };
    const found = [];
    const add = (text, holder, colour, rects) => {
        if (!holder.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return;
        if (holder.closest(":disabled")) return;
        let opacity = 1;
        for (let each = holder; each; each = each.parentElement) opacity *= getComputedStyle(each).opacity;
        const boxes = [...rects].map((rect) => clip(rect, holder)).filter(([l, t, r, b]) => r - l >= 1 && b - t >= 1);
        const [red, green, blue, alpha] = mix(colour);
        if (boxes.length) found.push({ text, colour: [red, green, blue], opacity: opacity * alpha / 255, boxes });
    };
    const root = document.querySelector(place);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
        const node = walker.currentNode;
        const holder = node.parentElement;
        if (!node.data.trim() || holder.closest("script, style, select, textarea")) continue;
        const range = document.createRange();
        range.selectNodeContents(node);
        const style = getComputedStyle(holder);
        add(node.data, holder, holder.closest("svg") ? style.fill : style.color, range.getClientRects());
    }
    for (const box of root.querySelectorAll("select, textarea, input:not([type=checkbox], [type=radio], [type=range], [type=file])")) {
        const style = getComputedStyle(box, box.value ? null : "::placeholder");
        const { left, top, right, bottom } = box.getBoundingClientRect();
        const own = getComputedStyle(box);
        const text = box.value || box.placeholder;
        const inner = {
            left: left + parseFloat(own.paddingLeft), right: right - parseFloat(own.paddingRight),
            top: (top + bottom) / 2 - 7, bottom: (top + bottom) / 2 + 7,
        };
        if (text) add(text, box, style.color, [inner]);
    }
    return found;
}
