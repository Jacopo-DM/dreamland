# The parts of a page

A part is one thing that can be on a page, such as a button or a table. Each part is a pydantic model, which checks the values that the app gives it. dreamland sends it to the web page as JSON. `CODEMAP.md`, in the root of the repo, lists the files.

A part assumes two things of the TypeScript in `web/src/`, in the root of the repo: `types.ts` has the part's fields, and a React component draws the part. So a new part, or a new field, needs a change there too.

JSON cannot hold a Python function, such as the one that a button calls. So `session.py` or `local.py` passes a `Drawing` along when it makes the JSON. The part adds the function to its list, and the JSON holds the function's place in it. When the user presses the button, the web page sends this number back, and Python calls the function.

Bytes, such as those of a picture, are left out of the JSON in the same way. The `Drawing` keeps them under a key, which the JSON holds, and the web page asks for the bytes by it. A new field for bytes has the type `Content`.

A part must never depend on:

- any module of dreamland except `model.py`, `shapes.py` and the other files in this folder
- how it looks. `theme.py` has the colours, the fonts and the corners, and `web/src/look/` has the stylesheet, whose file `1-page.css` sets the letter sizes and the spaces.

Other modules import from `dreamland.parts`, never from a file inside it.
