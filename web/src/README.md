# The web page

This code runs in the browser, or in the window of an installed app. It draws the page that an app's Python describes, and tells Python what the user does. `CODEMAP.md`, in the root of the repo, lists the files.

The code assumes that Python sends JSON with the fields that `types.ts` lists. If you change a field in `types.ts`, change the Python class in `src/dreamland/parts/` too. Python serves the built files in `src/dreamland/web/`, not the files here. So after a change here, run `npm --prefix web run build` in the root of the repo, or the page stays as it was.

The code must never depend on:

- one particular app
- any npm package except React and uPlot. Only the build may use others.
- a server on the internet, because an installed app must work without a network

It must never change an app's data. It sends Python what the user did, Python changes the data, and the code draws the new page.
