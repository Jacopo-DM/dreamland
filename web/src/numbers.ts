// How a number reads for a person.

/** A number without the rounding faults of a computer, such as 0.30000000000000004 for 3 times 0.1. */
export const clean = (number: number) => Number.isInteger(number) ? number : Number(number.toPrecision(14));

const COUNT = new Intl.NumberFormat("en");

/** A count with commas, such as 1,000,000. */
export const counted = (count: number) => COUNT.format(count);
