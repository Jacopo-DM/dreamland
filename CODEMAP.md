# Code map

An app is one Python file with a class that inherits from `App`. `dreamland run`
serves a web page that runs this file inside the browser, with Pyodide (Python
for the browser). React draws what the app's `page()` method returns. If the class inherits from `LocalApp` instead, its Python runs on the
computer, and the page sends it what the user does.

## The Python package, `src/dreamland/`

| Module | Public interface | Uses | Lines |
| --- | --- | --- | --- |
| `__init__.py` | all that an app imports. It loads `serve` and `PortError` only when they are used, because an `App` runs inside the page, where no server can start | `app`, `formats`, `parts`, and for these two `start` and `server` | 170 |
| `formats.py` | `clock(time, now)`, `duration(seconds)` and `plural(count, noun, many)`, the texts of a time, a length of time and a count, the same in every app | nothing | 76 |
| `model.py` | `Model`, the base of dreamland's records, which nobody changes, and `KnownError`, the base of the errors that the command shows as one line | | 13 |
| `shapes.py` | `read_size(file)`, the width and height of a PNG, JPEG, GIF or WebP picture, from the first bytes of its file, or None | nothing | 121 |
| `parts/` | the parts on screen, such as `Page`, `TextBox` and `Frame` (an HTML page of the app, which exchanges texts with the app), their base `Part`, and `Drawing`, which keeps the functions that a page can call and the bytes that its JSON leaves out. The table below has its files | `model`, `shapes` | 2333 |
| `app.py` | `Record`, one thing that an app keeps, `UserError`, which an app raises to show the user an error, and `App`, whose fields are the app's data and whose `page()` describes the page and `pages()` its other pages, and `LocalApp`, an `App` whose Python runs on the computer, with `change()`, `in_background()`, `every()` and `redraw()` for work that changes the page by itself, `end_program()`, which ends the program that serves it, and `is_open`, which says whether a tab shows the app, and `describe(error)`, the text of an error in an app's code. For dreamland itself it has `host_of(app)`, which gives the `Host` of a `LocalApp`: its lock, its open tabs and its background work | `parts` | 420 |
| `session.py` | `find(module_name)`, which finds the app in a module, `read(app, saved)`, which makes it with its saved data, `start(module_name, saved)`, which starts it, and `Session`, what the web page calls: it sends an `Event`, with the bytes of a picked file, gets a `Reply`, and asks with `held(key)` for the bytes of a page | `app`, `model`, `parts` | 269 |
| `pyodide.py` | `fetch(folder)`, which downloads Pyodide, and `VERSION` | `model` | 84 |
| `theme.py` | `Theme`, the colours, fonts and corners of the dark look, its `css(root)`, its `colours()`, which writes the colours as CSS for a project that does not use dreamland, and `Silver` and `Ivory`, the same for the two light looks | `model` | 123 |
| `local.py` | `load(app_file)`, which imports the file of a `LocalApp`, `start(app, file)`, which starts a `LocalApp` whose data is in a file, and `LocalSession`, the `Session` that writes this file, if the app has one, numbers its pages and keeps the calls of the last ones. Its `newer()` waits for the next page, and gives a `Newest` | `app`, `model`, `parts`, `session` | 368 |
| `server.py` | the web servers, which only this computer can reach and other websites cannot use: `for_files(folder, port)` for an app whose Python runs in the page, and `for_app(start, folder, port)` for a `LocalApp`, whose address `/pages` is the live stream of pages | `local`, `model`, `session` | 322 |
| `start.py` | `serve(app, port, data)`, with which a project starts a `LocalApp` from its own code, from its class or from a function that makes it, with or without a file for its data, with or without a browser, and can end it, `find(app, ports, data)`, which finds the port where an app already runs, `hold(data)`, which keeps an app's data to one program with a lock, `runs(data)`, which says whether a program holds it, and `run(web)`, which opens a server's page in the browser and serves it. For the command it has `find_app(app_file)`, which says whether a file holds a `LocalApp`, `open_page(app_file, pyodide, port)` and `open_local(app, name, ports)` | `app`, `bundle`, `local`, `server`, `session` | 368 |
| `testing.py` | for an app's own tests: `serving(app, data, file)`, which serves a `LocalApp` that the test made, until the block ends, and gives its address, and `start(app)`, which starts the app's work in the background without a page and gives a queue with the errors of that work | `app`, `bundle`, `local`, `server` | 87 |
| `bundle.py` | `build(app_file, pyodide, folder)`, which puts all files of the web page in a folder, without Pyodide for a `LocalApp`, with the app's own files in `files/` and, with Pyodide, its licence texts | `theme`, `web/`, `pyodide.LICENSE.txt` | 80 |
| `install.py` | `install(app_file, pyodide, device, icon)`, which builds an app with Xcode and installs it on the Mac or the iPhone, but not over a Mac app that runs, `prepare(app_file, pyodide, folder, icon)`, which only makes the Xcode project, and `InstallError`. The app of a `LocalApp` holds its code and a Python environment | `bundle`, `model`, `outside`, `project`, `session`, `start` | 381 |
| `project.py` | the files of the Xcode project: `write(folder, title, stem, local)`, the Swift program and the settings, `draw_assets(project, with_icon)`, the colours and the list of icons, and `copy_code(app_file, folder)`, the app's code, and `identifier(stem)`, the name by which the Mac and iOS tell the app apart | `theme`, `shell/` | 201 |
| `outside.py` | one function for each thing that `install.py` reads from another program: `title`, `identifier`, `packages`, `paid_teams` and `iphones` | `model` | 195 |
| `window.py` | `main()`, the Python of an installed `LocalApp`, which serves the page for its window, holds the app's data while it runs, and stops when the window's program ends | `bundle`, `local`, `model`, `server`, `start` | 56 |
| `cli.py` | `main()`, the `dreamland` command, which reads the command line | `install`, `model`, `pyodide`, `start`, `theme` | 71 |

`web/AtkinsonHyperlegibleNext.ttf` is the page's font. `web/index.html` is the web page, and the build makes its look, `web/dreamland.css`, and its code, `web/dreamland.js`, from
`web/src/` below. `shell/Shell.swift` (413 lines) is the Mac and iPhone program that shows the page of an installed app, keeps its data in a file and its look in the system's settings of the app, and lets the user save and open other files. For a `LocalApp` it starts `window.py`, which keeps the data instead.
`app`, `formats`, `model`, `parts`, `session` and `shapes` run in the browser, or on the computer for a `LocalApp`. The other modules run on the computer.
`install` and `local` also use `session` there, to look at the app.

Other modules import from `parts/` only what its `__init__.py` lists. These are its files:

| File in `parts/` | Holds | Uses | Lines |
| --- | --- | --- | --- |
| `__init__.py` | the list of all that other modules use | the others | 137 |
| `base.py` | `Part`, the types of the fields that call the app, such as `OnPress`, the types `Key`, `File`, `OwnFile` (a file that is not on another website) and `Content` (the bytes of a file), `Drawing`, `Held` and `Call` (what a part calls, with the app's own function), and `Row`, the type of one row of a page, and `Line`, with which `lines(rows)` puts parts next to each other and `row_parts(row)` leaves out the parts that are None, and `Measured`, a picture of which the JSON holds the size | `model`, `shapes` | 318 |
| `buttons.py` | `Button`, `CopyButton`, `SaveButton`, `OpenButton`, `OpenPictureButton`, `Menu` and `Link`, and the type `Icon` | `base`, `texts` | 199 |
| `inputs.py` | `TextBox`, `Checkbox`, `Dropdown`, `Choice`, `Slider`, `NumberBox`, `DateBox` and `Field` | `base` | 348 |
| `texts.py` | `Text`, `Bullets`, `Code`, `Loading`, `Heading` and `Status`, and `TextKind` and `StatusKind`, the names of their kinds, `Mark`, a tick or a cross, and `quiet(text)`, a quiet `Text` | `base` | 148 |
| `charts.py` | `ProgressBar`, `ProgressRing`, `AreaChart`, `LineChart`, `BarChart`, `Plot` and its `PlotLine`, and `check_share`, which refuses to show more than all of something | `base` | 299 |
| `frame.py` | `Picture`, `Pdf`, `CropBox`, `PaintBox` and `Frame` | `base` | 260 |
| `holders.py` | `Post`, `Empty`, `Table`, `List`, `Fold`, `Section`, `Grid`, `Number` and `Panel`, and `PanelKind`, the name of a panel's kinds, `or_empty`, which gives a quiet text in place of no parts, and `copyable(text)`, an error with a copy button | `base`, `buttons`, `texts` | 289 |
| `trees.py` | `Branch`, `Tree`, `Twig` and `Outline` | `base`, `charts`, `texts` | 120 |
| `page.py` | `Page`, with `Sidebar`, `LinkGroup`, `Message`, `Question` and `Search` | `base`, `buttons`, `frame`, `holders`, `inputs` | 215 |

## The parts on screen, `web/src/` (TypeScript)

- `main.tsx` (272 lines) is the entry point. It starts Python and draws the page, or the error. It
  shows what another tab saves.
- `store.ts` (163 lines) has `settings`, where the page keeps what the user chose, `blocked`, which says whether the browser refuses its storage, `readLook` and `writeLook`, which keep the look that the user chose, `readSpacing` and `writeSpacing`, which keep the spacing, `readSize` and `writeSize`, which keep the size of the text, `readWidth` and `writeWidth`, which keep the width of the page in percent of the width that dreamland gives it, `subscribeLook`, which tells when any of them changes, `readFolded` and `writeFolded`, which keep whether the sidebar is folded, and `openStore(app)`, which keeps the app's data. In a browser this is the browser's storage, under `dreamland:` and
  the name of the app's file. In an installed app, the page asks `Shell.swift` to load and save.
- `python.ts` (74 lines) has `startPython(app, saved)`, which loads Pyodide, pydantic and the app, and
  returns the Python `Session`.
- `computer.ts` (74 lines) has `ask(path, body)`, which sends something to a `LocalApp` on the computer, `fetchHeld(key)`, which gets the bytes of a page from it, and `listen(listener)`, which gets its pages as they change and connects again after Python stopped.
- `page.tsx` (394 lines) has `PageView`, the whole page with its sidebar, its cards and what is over it, and `MessagesView`, the messages at the bottom, which keep off the part with the keyboard's focus. It measures the width of the cards and lays them out on the page's columns. It uses `code.tsx`, `columns.ts`, `frame.tsx`, `keys.ts`, `parts.tsx`, `rows.ts`, `store.ts`, `switch.tsx` and `types.ts`.
- `columns.ts` (54 lines) has `rowSpans` and `gridSpan`, which say how many of the page's columns each card of a row or a `Grid` covers. It uses nothing else.
- `switch.tsx` (141 lines) has `LookSwitch`, the button at the top right and its menu of looks, with the spacing, drawn by the file's own `SpacingView`, and the size of the text and the width of the page, each drawn by its `StepView`. It uses `buttons.tsx`, `inputs.tsx` and `store.ts`.
- `parts.tsx` (456 lines) has `PartView`, which chooses the React component of a part, and the components of the tables, the trees and the parts that hold other parts. It uses `buttons.tsx`, `charts.tsx`, `code.tsx`, `crop.tsx`, `date.tsx`, `field.ts`, `frame.tsx`, `inputs.tsx`, `letters.ts`, `numbers.ts`, `paint.tsx`, `pdf.tsx`, `picture.tsx`, `plot.tsx`, `sides.ts` and `types.ts`.
- `buttons.tsx` (293 lines) has the buttons and menus that the user presses, `PopupView`, which places what opens over the page, the buttons that copy, save and open, and `ErrorView`, an error with a Copy button. It uses `held.ts`, `keys.ts`, `picked.ts`, `types.ts` and `work.ts`.
- `inputs.tsx` (345 lines) has the components that the user types into, chooses from or drags. It uses `field.ts`, `numbers.ts`, `types.ts` and `work.ts`.
- `charts.tsx` (214 lines) has the charts, the progress bar and the progress ring. It uses `letters.ts`, `sides.ts`, `store.ts` and `types.ts`.
- `field.ts` (14 lines) has `FieldError`, the id of the text that says what is wrong in a `Field`, and `wrong` and `useFieldError`, with which a box in the field points to that text. It uses nothing else.
- `letters.ts` (19 lines) has `letters`, which estimates the width of a text, and `longestWord`. It uses nothing else.
- `numbers.ts` (9 lines) has `clean`, which takes the rounding fault out of a number, and `counted`, which writes a count with commas. It uses nothing else.
- `sides.ts` (25 lines) has `useSides`, which marks the sides of a table or a bar chart where more of it waits, and says whether it scrolls. It uses nothing else.
- `plot.tsx` (535 lines) has `PlotView`, a `Plot` drawn by uPlot, with its menu and `PlotSettings`, the settings that the menu and the save menu share, the changes that the browser keeps, and the red X of a missing value. It lays out the figure for a paper with uPlot. It uses `axes.ts`, `buttons.tsx`, `figure.ts`, `save.tsx`, `store.ts` and `types.ts`.
- `axes.ts` (93 lines) has what part of an axis a plot shows (`ends`), why it cannot show the part that was set (`misfit`), where a log axis has its lines (`logTicks`), and how a number is written (`short`), with how many digits (`digits`).
- `save.tsx` (182 lines) has `SaveMenu`, the menu of a plot that shows the figure for a paper and downloads it, and `csv`, the values of a plot as CSV. It uses `figure.ts` and `types.ts`.
- `figure.ts` (284 lines) draws the figure of a plot for a paper as SVG, in points, at the size that the user chose, and makes the PNG from it. It uses `types.ts`.
- `code.tsx` (92 lines) has `CodeView`, code with its colours, `scrollTo`, which the tables use too, and `MarkView`, the drawn tick or cross of a link or a list. It uses `types.ts`.
- `frame.tsx` (134 lines) has `FrameView`, a page of the app's own, and the messages to and from it. It uses `keys.ts` and `types.ts`.
- `held.ts` (56 lines) gets the bytes that a page holds only the key of, from whichever Python runs the app, and keeps their `blob:` addresses while something shows them. It uses nothing else.
- `picked.ts` (81 lines) has `kindOf(bytes)`, which says whether a picked file is a whole PNG, JPEG or HEIC file. It uses nothing else.
- `picture.tsx` (75 lines) has `PictureView`, a `Picture` from a file or from bytes, whose place the page keeps until it is here. It uses `buttons.tsx`, `held.ts` and `types.ts`.
- `date.tsx` (113 lines) has `DateBoxView`, the box for a date, and the messages for a wrong one. It uses `buttons.tsx`, `field.ts`, `inputs.tsx` and `types.ts`.
- `pdf.tsx` (90 lines) has `PdfView`, a PDF in the browser's own viewer, and what the page says where there is none. It uses `buttons.tsx`, `held.ts` and `types.ts`.
- `crop.tsx` (169 lines) has `CropBoxView`, a picture with the frame that the user drags. It uses `picture.tsx` and `types.ts`.
- `paint.tsx` (186 lines) has `PaintBoxView`, a picture that the user paints on. It keeps the paint as a byte for each pixel and draws it on a canvas over the picture. It uses `buttons.tsx`, `held.ts`, `picture.tsx` and `types.ts`.
- `keys.ts` (90 lines) has the keyboard shortcuts: `useKeys(page, send)`, which lets the keys do what a page says, `pressKey`, which frames call too, and `keyName`. It uses `types.ts` and `work.ts`.
- `work.ts` (50 lines) has `useWork(name, act)`, which says whether the function of the button with that name still runs, and `release()`, which starts a press that waits until its button is drawn. It uses nothing.
- `rows.ts` (119 lines) drops the second click of a double-click if the first one moved another row, or a question or search box over the page, under the mouse, drops a quick second press of Enter or Space on a button that took the place of the first, and has `handFocus(part)`, with which a question gives the focus to a button or a text box that a quick second press must not press or send, and `keepFocus(draw)`, which gives the keyboard's focus a place when the part that had it goes away. It uses nothing.
- `types.ts` (466 lines) has the fields of each part in `parts/`, as TypeScript types, the icons, and the addresses of the app's pages and files.
- `look/` is the look, in eight files with 1452 lines. The build joins them in the order of their names, because a later rule wins over an earlier one: `1-page.css` (the variables, the page and its sidebar), `2-cards.css` (cards, numbers, texts and code), `3-data.css` (progress, tables, charts, plots, panels and trees), `4-window.css` (frames, the side panel and what is over the page), `5-inputs.css` (links, buttons, inputs and lists), `6-phone.css` (the messages, and what differs on a phone), `7-light.css` (what differs in the light looks) and `8-react.css` (how a part reacts to the mouse, to a press and to being turned off).
- `main.tsx` uses `buttons.tsx`, `computer.ts`, `held.ts`, `page.tsx`, `python.ts`, `rows.ts`, `store.ts`, `types.ts` and `work.ts`.

## Where languages and programs meet

- A page goes from Python to React as JSON. The Python `parts/` writes it and `types.ts` has the same fields as TypeScript types, so a change of one needs a change of the other. The field `part` says which part it is. A function of the app becomes a number, its place in the list `calls` of the `Drawing` of that page (`parts/base.py`).
- With Python inside the page, `python.ts` loads Pyodide and the file `python.zip` that `bundle.py` made, and calls `session.start(module, saved)`. It then calls `reply()`, `send(event)` and `load(saved)` of the `Session`. An event is `{"call", "text"}` as JSON, with the bytes of a picked file beside it, and each answer is a `Reply` as JSON, with the data to save. Where a page shows or saves bytes, its JSON has `{"held": key}`, and `held(key)` gives them.
- With Python on the computer, `computer.ts` calls the web server of `server.py`. A POST to `/reply` or `/send` gets a `LocalReply` as JSON, on the last line of the answer. The body of `/send` is the event, and for a picked file a line break and its bytes. A GET of `/held/<key>` gives the bytes of a page. The event has three more fields: `run` and `number` say on which page the user pressed, and `seen` which page the tab shows. A GET of `/pages` is a stream of server-sent events, each with the newest `LocalReply`. Status 500 holds a text for the user.
- `index.html` tells the page in `data-app` which module the app is, and in `data-python` where Python runs: `page` or `computer`. `theme.py` writes the look's values there as CSS variables, which `dreamland.css` uses. A script in `index.html` sets `data-look` on the `<html>` element to `silver` or `ivory`, and removes it for the dark look. It reads `dreamland-look:<data-app>` (`device`, `silver`, `ivory` or `dark`) and `dreamland-light:<data-app>` (the light look that the user chose last) from `window.dreamlandSettings`, where `store.ts` writes them. The script sets this to the browser's `localStorage`, or to a stand-in in memory if the browser refuses it. In an installed app, `Shell.swift` sets `window.dreamlandLook` instead, with the keys `look` and `light`, before the page loads, and `store.ts` sends it each new choice in the message `dreamlandLook`. The spacing, the size of the text and the width of the page go the same way, under `dreamland-spacing:<data-app>` and the like, and the script sets `data-spacing` to `normal` or `roomy`, and removes it for compact. After that, `switch.tsx` sends the window the event `look`, and the script reads them again.
- The page in an installed app whose Python is inside the page sends `Shell.swift` a `Request`: `load`, `save` with the data, or `started` with the milliseconds. The answer to `load` is the data, or null if there is none. `Shell.swift` serves the page's files as `dreamland://app/`.
- An installed app holds either the folder `page`, with the web page, or the folder `python`, with the code of a `LocalApp` in `app` and its Python in `env`. `install.py` puts them there, and before that it runs `env/bin/python` once, to try whether the app's imports work. The key `DreamlandFile` of the app's `Info.plist` names the file of a `LocalApp`.
- For a `LocalApp`, `Shell.swift` starts `window.main()` with two arguments, the app's file and its data file. Python writes the port of its web server to standard output and closes it. All else that it prints goes to `log.txt`. It stops when its parent process ends.
- A `Frame` and the app's page exchange texts with the browser's `postMessage`. The docstring of `Frame` in `parts/frame.py` says which, and dreamland does not look into them.
- `install.py` runs other programs: uv, `xcodegen`, `xcodebuild`, `xcrun`, `sips` and `defaults`. `outside.py` reads what they write.
- `start.py` finds a running app by the address `/app` of its web server, which names the app's file, its class or the function that makes it, and its data file if it has one.

## The rest

- `README.md` in `src/dreamland/`, `src/dreamland/parts/`, `src/dreamland/shell/` and `web/src/`: what each of these modules assumes about the others, and what it must never depend on.
- `CONTRIBUTING.md`: how to set up, test and build dreamland, for people who want to change it.
- `examples/todo.py`: the to-do app. `examples/todo/icon.png` is its icon.
- `examples/downloads.py`: pretend downloads, a `LocalApp` that changes its page by itself.
- `examples/experiment.py`: a made-up training run, a `LocalApp` whose two `Plot`s grow every second, one on a log scale and both with bands.
- `examples/videos.py`: pretend videos to download, a `LocalApp` that uses most parts. `examples/videos/` has the pictures.
- `examples/progress.py`: how far some projects have come, with made-up numbers from `examples/progress/data.json`. It has a page for each project and one for all of them.
- `examples/look.py`: look 237 of `docs/looks.html`, made of the real parts.
- `examples/note.py`: a note that can be copied, saved as a file and replaced by a file's text.
- `examples/photo.py`: a picture from the user's device, shown and saved as a copy.
- `examples/paint.py`: a photo that the user paints on, with a brush and an eraser, a `LocalApp`.
- `examples/film.py`: a drawn picture that changes 20 times a second, a `LocalApp`.
- `examples/gallery.py`: an example of each part, a `LocalApp`. `docs/parts.md` is made from it. `examples/gallery/` has its files.
- `examples/book.py`: the app at the top of `docs/parts.md`.
- `examples/quiz.py`: a quiz about code, with made-up questions from `examples/quiz/data.json`.
- `examples/bibliography.py`: a review of doubtful references, made up, from `examples/bibliography/data.json`.
- `examples/outline.py`: an editor of a tree of nodes that the keyboard works on, a `LocalApp`. `examples/outline/index.html` is its canvas.
- `examples/grid.py`: a made-up greenhouse whose page shows the 12 page columns beside a side panel.
- `tests/`: one file per Python module with logic of its own. `test_todo.py` runs the to-do app in
  Chromium, WebKit and Firefox, and covers `bundle.py` and the TypeScript.
  `test_local.py` covers `LocalApp`, `local.py` and `server.py`, and `test_live.py` covers the changes that Python makes by itself. `test_download_page.py` covers the parts that `examples/videos.py` uses. `test_progress_page.py` covers the parts that `examples/progress.py` uses, and `test_pages.py` an app with several pages. `test_frame_messages.py` and `test_frame_window.py` cover the messages to a `Frame` and a `Frame` that fills the window, with the app in `framed.py`. `test_grid.py` covers `Grid`. `test_page_grid.py` covers the page's 12 columns and `examples/grid.py`. `test_dates.py` covers `DateBox`, and `test_pdf.py` covers `Pdf`. `test_look.py` covers the parts that only `examples/look.py` uses. `test_light.py` covers the light looks, and that all text is readable in every look, with the measure in `contrast.py` and `contrast.js` and the app in `kinds.py`, and the browsers of the other tests ask for the dark one. `test_long_text.py` covers names, numbers and labels that are too long for a phone. `test_odd_values.py` covers sums with a rounding fault, large counts, names in emoji or Chinese, line breaks, a long question and the narrowest windows. `test_choose.py` covers code and tables in which the user chooses something, and the two examples that use them. `test_files.py` covers the buttons that copy a text, and save and open a file or a picture, and `examples/photo.py`. `test_pictures.py` covers pictures, and `test_paint.py` covers `PaintBox` and `examples/paint.py`. `test_plot.py` covers `Plot` and `examples/experiment.py`, and counts the pixels of a red X with `ruby_pixels.js`. `test_plot_edges.py` covers its ranges, its log axis, its long numbers and its colours, and `test_blocked.py` a browser that blocks storage. `test_keys.py` covers the keyboard shortcuts, and `test_side_panel.py` the side panel, `Question`, `Search` and `examples/outline.py`. `test_parts_page.py` fails if `docs/parts.md` is not up to date, and `parts_page.py` makes that page. `sample.py` is an app whose page each test gives. `browsers.py` has what the browser tests share: the web servers, and `shared`, which holds one event loop and one browser of each kind. `conftest.py` closes these at the end.
  `test_work.py` covers a button whose function still runs, and `test_shapes.py` covers `shapes.py`.
  `test_testing.py` covers `testing.py`, which the browser tests also use, through `serve_app` in `browsers.py`.
  `test_task_numbers.py` runs `tools/task_numbers.py` in temporary repositories.
  `stray_tests.py` finds the test files that are not in git, and `conftest.py` prints a warning that names them. `test_stray_tests.py` covers both.
  `test_package.py` builds the package, installs it in a new uv project in a temporary folder, and starts an app there.
  `locked.py` gives the versions of `uv.lock` to the uv projects that `test_package.py` and `test_install.py` make.
- `tools/`: scripts that check notebooks and images, `tools/measure.py`, which measures the size of the files, their imports and the copied code, `tools/styles.py`, which counts the raw values in the styles, `tools/task_numbers.py`, which checks the task numbers in commit titles before a push, `tools/screens/`, which takes pictures of the screens, and `tools/simulator/`, which tests the to-do app in the iPhone simulator.
- `tools/screens/capture.py`: takes a picture of each screen in each state, in the 3 looks and at 4 widths, and counts accessibility mistakes, faint texts and layout shift. Its list `SCREENS` names the example app that draws each screen and what is pressed before the picture. `tools/screens/states.py` is an app with the parts in every state, with odd names, numbers and pictures. `downloads.py`, `experiment.py` and `film.py` have no picture, because they change by themselves.
- `experiments/phone_speed/`: a throwaway web page that times how fast Python
  starts in a browser. `index.html` is the whole page. `fetch.sh` downloads
  Pyodide and pydantic into `pyodide/`, which git ignores.
- `docs/logo.png`: the logo at the top of `README.md`.
- `docs/data_errors/`: screenshots of the to-do app when it cannot read or save its data.
- `docs/parts.md`: all parts, each with an example and its picture from `docs/gallery/`.
- `docs/conf.py`, `docs/index.md`, `docs/reference.md` and `docs/_templates/`: the Sphinx site, with `index.md` as its start page, `parts.md` and one reference page per module in `docs/api/`, which the build writes and git ignores. `.github/workflows/docs.yml` builds it and publishes it to GitHub Pages.
- `docs/looks.html`: the built-in look on a sample app. `docs/picture.html`: the
  example picture that the look's 3D effect follows.

The files that are downloaded or generated, which a session does not read, are listed in CLAUDE.md, under Ignore, which is not in the public repo.
