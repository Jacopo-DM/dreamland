// How many of the page's columns each card covers (DESIGN.md, The page grid).
// A card covers whole columns, so the side edges of cards line up from row to row.

// What a card needs: the narrowest it may be, in pixels, and its share of a row.
export type Need = { min: number; weight: number };

// The page area is `width` pixels across, cut into `columns` with `gap` between them.
export type Area = { width: number; columns: number; gap: number };

type Sized = { min: number; span: number };

const across = ({ width, columns, gap }: Area, span: number) => span * (width - (columns - 1) * gap) / columns + (span - 1) * gap;

// The columns of one row, as equal as whole columns allow: the cards with the
// largest leftover fraction get the spare columns, and the first ones on a tie.
// Three cards in 8 columns cover 3, 3 and 2.
function share(needs: Need[], columns: number): Sized[] {
    const total = needs.reduce((sum, { weight }) => sum + weight, 0);
    const exact = needs.map(({ weight }) => columns * weight / total);
    const spare = columns - exact.reduce((sum, part) => sum + Math.max(1, Math.floor(part)), 0);
    const order = exact
        .map((part, index) => ({ rest: part - Math.floor(part), index }))
        .sort((a, b) => b.rest - a.rest || a.index - b.index)
        .map(({ index }) => index);
    const gets = new Set(order.slice(0, Math.max(0, spare)));
    return needs.map(({ min, weight }, index) => {
        const span = Math.max(1, Math.floor(columns * weight / total));
        return { min, span: gets.has(index) ? span + 1 : span };
    });
}

// The cards of a row that the app wrote side by side. If one would be narrower
// than it may be, they go two to a row, each on half the columns, and a card
// left alone covers all of them. If even that is too narrow, one to a row.
export function rowSpans(needs: Need[], area: Area): number[] {
    const { columns } = area;
    const fits = (sized: Sized[]) => sized.every(({ min, span }) => across(area, span) >= min);
    const spans = (sized: Sized[]) => sized.map(({ span }) => span);
    const one = share(needs, columns);
    if (needs.length <= columns && fits(one)) return spans(one);
    const half = needs.map(({ min }, index) => ({ min, span: index === needs.length - 1 && index % 2 === 0 ? columns : columns / 2 }));
    if (columns % 2 === 0 && fits(half)) return spans(half);
    return needs.map(() => columns);
}

// The cards of a grid have one width: the narrowest whole share of the columns
// that every card fits in.
export function gridSpan(needs: Need[], area: Area): number {
    const min = Math.max(...needs.map((need) => need.min));
    for (let span = 1; span < area.columns; span += 1) {
        if (area.columns % span === 0 && across(area, span) >= min) return span;
    }
    return area.columns;
}
