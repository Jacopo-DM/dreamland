// What is wrong in a field, tied to the box in it for those who cannot see it.

import { createContext, useContext } from "react";

/** The id of the text that says what is wrong, if something is. */
export const FieldError = createContext<string | undefined>(undefined);

export function wrong(error: string | undefined) {
    return { "aria-describedby": error, "aria-invalid": error === undefined ? undefined : true };
}

export function useFieldError() {
    return wrong(useContext(FieldError));
}
