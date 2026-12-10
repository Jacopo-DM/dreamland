// Counts the pixels of the plot's canvas that have the look's ruby colour.
() => {
    const canvas = document.querySelector("figure canvas");
    const { data } = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
    const ruby = getComputedStyle(canvas).getPropertyValue("--ruby-bright").trim();
    const [r, g, b] = [1, 3, 5].map((at) => parseInt(ruby.slice(at, at + 2), 16));
    let count = 0;
    for (let at = 0; at < data.length; at += 4) {
        const near = Math.abs(data[at] - r) + Math.abs(data[at + 1] - g) + Math.abs(data[at + 2] - b);
        if (near < 24) count += 1;
    }
    return count;
}
