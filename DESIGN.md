# Design

## Specs

### Words

- App: one Python file with a class that inherits from `App`. Its fields are its data, and its `page()` method says what is on screen.
- Local app: an app whose class inherits from `LocalApp`, so its Python runs on the computer behind a small web server, not inside the page.
- Part: anything that can be on screen, such as a `Button` or a `Page`. Each is a class in `dreamland.parts`.
- Page: one screen of an app, the part that `page()` returns.
- Card: a box on a page. A `Section` is a card with a title, and the parts that are in no section share one card.
- Kind: what a part is for, such as "main" or "delete" for a button, which the look turns into a colour or a shape. App code names a kind, never a colour.
- Look: the colours, fonts and shapes that every app shares. There is a dark look and two light ones, Silver and Ivory.
- Theme: the Python object `Theme`, which holds the values of a look.
- Frame: an HTML page of the app's own, shown inside a page.

### The first version (done 2026-12-07)

The first version is used only by its author, from its folder. Its non-goals are:

- Syncing between devices: the Mac and the iPhone keep separate lists.
- A PyPI release, a docs site, public web hosting and the App Store.
- Moving element_51 to the library, and touch support for its canvas.
- A light theme.
- Any on-screen part that the to-do app does not use. It uses a page, a list, a
  button, a text box, a checkbox and an error message.

### phone-speed (2026-12-07)

The test is one throwaway web page, `experiments/phone_speed/index.html`, which the
Mac serves over home Wi-Fi. At each start it loads Pyodide and pydantic, adds a
task through Python, and saves the time in the browser's storage. The first start
does not count, because it downloads Python. Ten more follow, and the user quits
Safari before each. The test passes if all ten work and the slowest takes at most 5
seconds. A start that fails or never finishes counts as a failure. The page shows the
slowest time, the median and the verdict.

The clock starts when Safari begins to load the page, so it leaves out the time
that Safari itself takes to open. The page loads no library code and no React,
which the to-do app will add.

Rejected: building the library's skeleton first. If Python had been too slow on the
iPhone, the app code would have moved to TypeScript and much of that work been lost.

### todo-browser (2026-12-07)

`uv run dreamland run examples/todo.py` opens the to-do app in the Mac's browser.

- Add: the user types a task and presses Add or Enter. A text that is empty or only
  spaces shows an error with a Dismiss button. The error also goes once the user adds a task in that tab.
- Tick: the task is struck through and moves below the open ones. Unticking returns
  it to its old place, because the saved order never changes. A double-click ticks one
  task, although another task takes its place under the mouse after the first click.
- Edit: each task has an Edit button before its cross. It opens a box over the page with the
  task's text, Save and Cancel. Enter saves too, and Escape cancels. The task keeps its place and
  its tick. A text that is empty or only spaces shows an error, and the box stays open. If the
  task is deleted in another tab, the box closes. The user chose the button on 2026-12-28.
  Rejected: a press on the text, because it ticks the task, and one Edit button that turns all
  tasks into text boxes, because one correction then takes one more press.
  Cancel and Save stand together on the line below the text box, at the right, with Save last. The
  user chose this from pictures on 2026-12-29. Before, Save stood beside the text box and Cancel alone
  on the line below, which looked misaligned on their iPhone. Rejected: Save and then Cancel at the
  left, as in the box of `examples/outline.py` that asks before it deletes a node; two wide buttons that
  share the width of the text box; and the text box, Save and Cancel on one line, which makes the text
  box 165px wide on a phone, where the chosen layout gives it 326px.
- Delete: the task is gone at once, and a message with Undo and Dismiss appears.
  Undo puts the task back in its old place. The message has no timer. It stays until
  one of its buttons is pressed, another task is deleted or the page is reloaded.
  With the keyboard, the focus then goes to the row that took the task's place, to the
  row above if there is none, or to the page's title if the list is empty. After Undo it
  goes to the row that came back. It is on the whole row and on none of its buttons, so a
  second Enter deletes nothing.
- Saved data that is damaged: the app shows an error and leaves the data as it is.
- Two tabs: a change in one also shows in the other. If a tab has missed a change when the user
  presses something there, that press only brings the tab up to date, and the user presses
  again.

The app's Python runs in the page. After Add, for example, the browser sends the text
to Python, a method of the app adds the task to its data, the library saves the data and calls
the app's `page()` method, which describes the whole page again, and React
updates what changed. Typing stays in the browser until Add or Enter.

The app's code describes the page. This
example only adds and lists tasks, and the names may change:

```python
class Todo(App):
    tasks: list[Task] = []

    def page(self) -> Page:
        return Page(
            "To do",
            TextBox("New task", button="Add", on_enter=self.add),
            List({
                task.id: Checkbox(task.text, task.done) for task in self.tasks
            }),
        )

    def add(self, text: str) -> None:
        self.tasks.append(Task(text=text))
```

The tasks are in the browser's storage, which belongs to one address, port included.
So the port never changes. Safari may erase them after seven days of use without a
visit to the app, so Chrome is the safer browser for it.

### canvas (2026-12-07, deleted 2026-12-09)

`examples/graph.py` showed element_51's node editor in a frame (an HTML `iframe`, a page inside the page), with a small script that stood in for element_51's server inside the frame. dreamland got one general part for such frames, `Frame`, and knew nothing of element_51. The graph example was deleted on 2026-12-09, because element_51 is to depend on dreamland and never the other way (Rules that keep element_51's move possible). `git log --diff-filter=D -- examples/graph.py` finds the commit that deleted its files, and they are in the commit before it. `Frame` stays.

### installed-apps (2026-12-07)

`uv run dreamland install examples/todo.py mac` builds the to-do app and puts it in the Mac's `/Applications` folder.
With `iphone` in place of `mac`, it puts the app on the iPhone. Running the command again replaces the app and
keeps its tasks. An app starts with no tasks, because it cannot see those in the browser.

- The app is a small Swift program with one window, or one screen on the iPhone, which shows the same page as the
  browser. The page and Pyodide are inside the app, so it needs no network. On the Mac, closing the window quits the app.
- The Swift program is part of the library and is the same for every app. `xcodegen` and Xcode build it.
- The tasks are in a file that belongs to the app, because iOS may erase a page's own storage when
  the phone is full. Without a file, as at the first start, the list is empty. If the file is damaged or cannot be read or written, the page shows an
  error, and the file stays as it was.
- iOS may stop the page while the app is in the background. The app then loads the page again.
- If the app cannot be built, signed or installed, the command says why, and the installed copy stays as it was. A Mac app that is
  open keeps running the old version until the user quits it.
- The app's name and icon are its own.

When the user adds a task, for example, Python adds it to the data as in the browser. The page then passes the data to
the Swift program, which writes the file. At the next start the Swift program passes the file's text to the page.

Automatic tests add, tick and delete a task, try to add an empty one and restart the app, in the iPhone simulator. They use a test copy of the app
there, never the installed copies. To measure the start on the iPhone, the Mac starts the app 11 times over the cable and
leaves out the first, as in phone-speed. The slowest of the other ten must take at most 5 seconds. The clock runs from when the page begins to load until the app can be used.

### local-python (2026-12-07)

An app can run its Python on the computer, the Mac or a Linux machine, instead of inside the page. Such an app inherits from
`LocalApp` instead of `App`. The to-do app and other apps that inherit from `App` stay as they are. This example only
shows the idea, and the names may change:

```python
class Downloads(LocalApp):
    videos: list[Video] = []

    def add(self, name: str) -> None:
        video = Video(name=name)
        self.videos.append(video)
        self.in_background(partial(self.download, video))

    def download(self, video: Video) -> None:
        for percent in range(101):
            time.sleep(0.1)  # stands in for the real work
            with self.change():  # save, then redraw the page
                video.percent = percent
```

The user types a name and presses Add. The page sends that to Python on the computer, which adds the video and starts the
download in a background thread, so the page stays usable. Each time the percentage changes, Python saves the data
and sends the new page to the browser.

What the user sees:

- Running: `dreamland run` works as now, at port 8051, or at the next free port up to 8060 if another program uses that one. A second `dreamland run` of the same app only opens it. Two apps whose files have the same name would share their data, so the second one does not start. Nor does a second copy of an app that does not answer, for example because Control+Z suspended it: each running app holds a lock on the file `lock` next to its data, in a folder that only the user can read. An installed Mac app holds the same lock on its data in `~/Library/Application Support/<identifier>`, so `dreamland install` refuses to replace it while it runs, because its Python would lose its files. A project's own build can ask the same with `start.runs(data)`. An `App` always uses port 8051, because the browser ties its data to the address. The app's file can import other Python files of its project. From its own code, a
  project can start an app at a port that it picks: `dreamland.serve(Downloads, port=8061, data=path)`. Without `data`, dreamland saves nothing, and the fields of the app start afresh each time. Then `serve` also takes, in place of the class, a function without arguments that returns the app. Such a function can give the app an object that no file can hold, such as a database connection. With `data`, `serve` takes only the class and otherwise raises a `TypeError`, because it makes the app from the saved fields. If the port is taken, `serve` asks the program there for its name. The name holds the file that defines the class or function, its `__qualname__`, and the path of the data if there is one. If the name is the same, `serve` only opens the running app, and otherwise it raises a `PortError`. So two `lambda` functions in one file can count as the same app, and so can two `functools.partial` of one function. The function must be in the file of the app's class, because the page gets the folder of pictures and other files that has the name of the function's file. With `browser=False` no browser opens. The app can end its own server with `end_program`, about half a second later so that the click still gets its answer; `until` is then set too. With `until=event` the app ends once
  that `threading.Event` is set. An app's class can name files from elsewhere in `more_files`, such as `{"logos/a.png": path}`. Each request looks in `more_files` again, so an app can add files while it runs. The page gets no other file of their folders. A folder in `more_files` counts as a missing file.
- Updates: a change shows at most one second after Python made it. The text that the user is typing and the scroll position stay. A click does what the
  button said when it was clicked, even if the page is just changing.
- Several tabs: all show the same page. The app can ask whether any tab shows it (`is_open`), so that it does costly work only then. `every(seconds, work)` repeats work in a thread, and `seconds` may be a function, so that an app waits 30 seconds between rounds while a tab shows it and 600 while none does. It has no option for that case, because one app also ends its wait early when something else happens: it waits a second at a time and decides itself. An error ends one round, not the rounds. `redraw()` shows the page again for a change outside the app's fields, such as in an object that another thread fills. Starting an app that already runs opens the page of the running one.
- Errors: an error in the app's code, also in the background, shows on the page with a Copy button and a Dismiss button, and the app keeps running. Copy copies the error's text, so the user can paste it into a report without typing it. An app's own message from `show` may hold a `CopyButton`, such as "Copy error" with the full text of an error, and an error from `show` without one gets "Copy" with its text. Unlike its other buttons, a copy button leaves the message on screen. If Python
  stops, the page says so, and it connects again by itself once Python is back.
- Data: it is in a file. `dreamland run` and the installed app each have their own. That of `dreamland run` is `~/.local/share/dreamland/<name of the app's file>/data.json`. If the file is damaged, the app shows an error and leaves the file as it is.
- Safety: only programs on the same computer can connect, and requests from other websites are refused.
- Mac app: it has a window of its own. Closing the window keeps the app and its background work going, so that a long download is not lost. Command+Q stops everything. An installed app that inherits from `App`, such as the to-do app, still quits when its window is closed.

Non-goals:

- The iPhone, where an app cannot start a second process. `dreamland install FILE iphone` refuses such an app and says why.
- Resuming background work after a restart: the app keeps its data and decides what to start again.
- Running inside another project's web server.

How it is built:

- The server is Python's own `http.server`, and the live updates are Server-Sent Events (the browser's `EventSource`). So no
  new package is needed. Rejected: Starlette, which is needed only for an app inside another project's web server. Some
  examples of element_51 (`examples/f_embedding` there) do that, so the day when element_51 uses dreamland may bring Starlette back.
- The address has no secret code, so that it can be typed, as in `http://localhost:8051/`, also through
  `ssh -L`. Instead, the server listens only on 127.0.0.1 and ::1 (the two addresses that `localhost` can mean, because another program could pose as the app at one left free), refuses a request whose `Host` is not `localhost` or `127.0.0.1`
  or whose `Origin` is another website, and forbids other websites to show the page in a frame. A program of another
  user account on the same computer can still send the app clicks. A code against this was dropped, because a Mac has one account.
- When a page changes by itself, the user can press a button of a page that is no longer the newest. A `Session` keeps only the calls of the newest page, in its `Drawing`. So `LocalSession` in `local.py` numbers each page that it sends and
  keeps the calls of the last 250 pages.
- React finds the rows of a list by their place, so a text box in a row would lose its text to another row when rows move. So a `List` can get its rows as a dict, whose keys are the rows' ids. Only rows with ids are safe from a double-click that hits two rows, and keep the keyboard's focus near a row that goes away (`web/src/rows.ts`). If the part that goes away is in a card but in no row, the card gets the focus, or the card that took its place if the card is gone too. After a press of the mouse, nothing gets the focus. A click on a row is ignored if it comes within half a second after a click on another row, less than 20 pixels away. The same holds between a row and a question or search box over the page, because the box can open under the mouse: a double-click on Edit in the to-do app pressed Cancel in the box. With the keyboard, a button can take the place of another one: when the first of two buttons in a card goes, React shows the second in the same element, which keeps the focus. So a second press of Enter or Space on that element is ignored if its button has another text by then and less than half a second has passed since the first press. A question or search box over the page gives the focus to its own first button or text box when it opens, and back to what had it before when it closes, which can be another button by then. That button ignores a quick second press in the same way, whatever its text is (`handFocus`), also if the first press was not on a button but on a row of a table, in a text box or in the search box. A text box in a question with a button does not send its text then either. A second press counts if another key or a new text came between, except a shortcut. A press half a second after the first counts again, also one from a key that is held down. Two buttons with the same text cannot be told apart, so give each its own, such as "Delete Rent". A button that changes its own text, such as Start to Stop, ignores a quick second press too. Rejected: a React key that names the button, because a button that changes its text would then lose the focus. Also rejected: to ignore every quick press on another button than the last one, because then a user who moves on quickly would lose a press.
- An error that an app raises as `UserError` goes once the same function does what the user asks for. Any other call leaves it, because the page inside a `Frame` can call the app without the user, which would take the error away before the user has read it. `Session` compares the functions, so a `lambda` or a `partial`, which are new on each page, keep their error until Dismiss. So does any function of a `Checkbox`, a `DateBox` or a `PaintBox`, because these parts wrap it in a new one on each page. An error in the background or in the app's code also stays until Dismiss.
- The Mac app holds a copy of the app's code (every `.py` file in the folder of the app's file and below, and the app's own files) and a Python environment, which `uv sync` makes. So the app's file must be in a uv project with a `uv.lock`.
  `Shell.swift` starts `window.py` there, at any free port, and shows its page. An app that is opened from `/Applications` does not find Homebrew's programs, such as yt-dlp, so `window.py` adds Homebrew's folders to `PATH`.
  The app's data is `data.json` in `~/Library/Application Support/<the app's identifier>`. What Python prints is in `log.txt` next to it, until the next start.

Details:

- Locking: `change()` holds one lock, and so do a click and `page()`, so only one of them uses the data at a time. A click may itself call `change()`. Slow work must stay outside
  `change()`, because clicks wait for it. If the block fails, what it changed until then stays, is saved and is shown, as after a click that fails with `UserError` today.
- Port: if a program already uses it, dreamland asks that program which app it runs. If it is the same app with the same data file, its page opens. If not, the command stops with an error that names the port.
- Old pages: the server sends at most 25 pages a second by itself (the answer to a click is not counted) and keeps the calls of the last 250, which covers at least 10 seconds. A click on an older page, or on one from before
  Python restarted, does nothing but bring the newest page, with a message that asks the user to press again.
- A file that cannot be written: the page shows an error with a Dismiss button, and the app goes on with its data in memory. It tries to write the file again at the next change.
- The Mac app's window: a click on the app's icon in the Dock brings it back.

### The videos example

`uv run dreamland run examples/videos.py` opens an app that pretends to download videos. Its parts are `Text`, `Heading`, `Section`, `Field`, `Dropdown`, `Fold`, `Loading` and `ProgressBar`, and a `TextBox` that does more than that of the to-do app.

- A `Section` is a card of its own. Parts that are in no section share a card, as before.
- Parts in a tuple share one row, also outside a `List`. A row or a part in a row that is None is left out, so an app writes `Text("Looking up…") if looking else None` where it would otherwise build a list and unpack it.
- A `TextBox` with a `text` is for something that the app already has, such as a setting. It sends the new text when the user presses Enter or leaves the box. While the user types, a change by the app does not touch the box. If the app refuses the text, it stays in the box.
- A `TextBox` with `on_type` tells the app of each key, as for a search.
- The error of a `Field` belongs to the text box, number box, date box or dropdown in it: a screen reader reads the error aloud when it appears and again with the box.
- A finished download keeps the folder and the quality that it was started with, so its path stays right when the user changes the settings later. After Download no video is ticked, so a second click downloads nothing twice.
- After a preset is deleted or replaced, and after unsaved changes are left, the message has an Undo button.
- A `Fold` starts closed. Whether it is open is not saved.
- A `Choice` of kind "boxes" has this look: no card, all boxes as wide as each other, and the chosen one filled with purple in place of the glowing marker. Tabs of kind "tabs" stay in one row that scrolls, which hides most of 15 options.
- A `Choice` without `on_choose` opens pages, so that each option has an address. The new page's choice of the same name gets the focus, so that the arrow keys go on.
- A `Checkbox` calls `on_change` with the opposite of what the page showed, so that an app need not work out the new value. The user gets what they saw themselves choose, even if the app has changed the value since. Two quick clicks before the page has changed therefore call it twice with the same value.
- A ticked `Checkbox` is struck through only if its kind is "task", which is the default, because the to-do app has it. This example uses the kind "choice".

A `Picture`, such as that of a video, is a file of the app, an `https://` address or the bytes of a picture file. The example only pretends to pick a folder, because dreamland does not open the Mac's window for that.

### The progress example

`uv run dreamland run examples/progress.py` opens an app that shows how far some made-up projects have come. It has one card for each project, with the open goals of that project.

- A `Panel` is a box to read inside a card, with a small title. Panels in a tuple share a row.
- A `Status` is a label of one or two words. Its kind gives its colour: blue for "info", green for "good", amber for "warning" and red for "error".
- A `Table` column of the kind "wide" gets the space that is left, and the other columns of that table do not wrap. A table of tasks puts their titles there.
- A `Link` outside a sidebar shows its icon or picture too.
- dreamland got `ProgressRing` and `AreaChart` for this example, which no longer uses them (Look). The ring shows 100% only when all is done, and the chart starts at 0.
- A `Tree` shows a circle, and tiles that grow out of it. With `done` and `total`, the edge of the circle is a progress ring, so that a card needs no second circle. Lines lead from the selected tile to its rows. Which tile is selected belongs to one browser tab and is not saved, so it stays when the app changes the page. On a narrow screen the circle, the tiles and the rows are below each other, without lines. A tree with a table in any of its branches does this already below 900px, because the table needs the room.
- An app's other pages are in the dict that `pages()` returns. `Link("All projects", "all")` leads to the page "all" of that dict, and a `Link` without a page leads to `page()`. The page that a tab shows is in its address, as in `http://localhost:8051/#all`, so the browser's Back button works and each tab can show another page. The app sends all its pages at each change, which is simpler and fast enough for a few pages.

### A frame that fills the window

- A `Frame` has `messages`, a dict from an id to a text. When the app changes the dict, only the new and changed texts go to the page in the frame. After each new `text` all of them go there again, because a page that redraws itself from its `text` may lose what the messages added. The dict stays in Python, so a second tab or a frame that loads late still gets every message.
- `Page("Outline", Button(...), fill=Frame(...))` makes the frame fill the window. The other parts are in the bar.
- dreamland puts the theme into the page in each frame, as CSS variables such as `--dreamland-accent`. When the look changes, so do the variables, without a reload. The frame's `html` element then has the look in `data-dreamland-look` (`silver` or `ivory`, and nothing for dark), so a script that draws with the colours can watch that attribute and draw again.

### The outline example

`uv run dreamland run examples/outline.py` opens an editor with a small tree of nodes on a canvas of its own. The keyboard selects, renames, finds and deletes nodes, and Command+Z undoes. The text of the selected node is in a side panel.

- `Page(keys={"Delete": self.delete, "Mod+k": self.find})` sets keyboard shortcuts. Alt is the Option key on a Mac, where Option changes the letter that the browser reports, so dreamland then goes by the place of the key on the keyboard. They work in the page and in its frames, and do nothing while the user types in a text box. The shortcut goes to the app only: the page in the frame never sees that key. A frame that shows another website has no shortcuts, because the browser keeps its page apart. Each key has one use on a page: `Page` raises an error that names the key if two of its shortcuts, buttons and text boxes have the same one. The buttons of a `Question` do not count, because the keys of the page do nothing while it is open.
- `TextBox(key="e")` lets a key put the cursor in the box. Escape leaves the box again, so the whole editor works without a mouse.
- `Page(side=Section(...))` is the side panel. On a phone it is below the rest.
- `Page(over=...)` puts a `Question` or a `Search` over the page. A page has at most one of them, and the app decides when it is there. Until the answer, the rest of the page and its shortcuts do nothing. Escape cancels a `Search`, and also a `Question` to which the app gives `on_cancel`. A click beside a `Search` cancels it too, but a click beside a `Question` does nothing. The message of a `UserError` still shows on top.
- A `Search` gets the list of everything that can be found, and the web page searches in it, so it needs no Python at each key. It draws everything that it finds. On the Mac (2026-12-07), in headless Chromium and WebKit, a list of 1,000 shows a key after one frame of the screen, 16 ms. With 10,000, opening the list takes 130 ms in Chromium and 260 ms in WebKit, most keys take 30 ms, and the slowest one, which brings the whole list back, takes 125 ms. With Chromium slowed down four times, as a guess at a phone, 10,000 take 490 ms to open and about 100 ms at each key.

A question or a search that an app opens shows in all browser tabs that have the app open, because they show the same app.

### The quiz and bibliography examples

`examples/quiz.py` is a quiz about code, and in `examples/bibliography.py` the user goes through doubtful references. Both use made-up data, and the second one waits half a second on purpose where a real app would use the internet. For them, `Code` can make each line a button and mark lines in green or red, and `Table` can let the user choose a row. `Page("Title", (a, b))` puts the sections `a` and `b` side by side.

- In the bibliography example, the arrow keys move through the entries only while a row of the table has the keyboard's focus, which a click or the Tab key gives it. It keeps a typed text as it is.
- After "Approve as it is", the message has an Undo button, which marks the entry as unresolved again and selects it. Undo keeps a title or a DOI that the user changed after the approval. "Use this record" and "Check again" have no Undo.
- The quiz scrolls to the right line after each answer. If the user chose a wrong line far from it, the red mark on the wrong line is out of sight until the user scrolls.

### light-theme

Every app has the dark look and two light ones: Silver, a cool grey, and Ivory, a warm cream. The switch is one button at the top right of each app. It opens a menu with four positions: Same as the device (the light or dark appearance of macOS or iOS), Silver, Ivory and Dark. It starts at Same as the device, and the app remembers its position. An installed app keeps it in `UserDefaults`, because iOS may erase the page's own storage, and because on the Mac a `LocalApp` has a new port at each start, for which the page's storage is empty. The iPhone's launch screen always follows the device, because iOS draws it before the app runs. In a browser, the switch forgets its choice if `dreamland run` gives a `LocalApp` another port than the last time.

At Same as the device, a device that is set to light shows the light look that the user chose last in that app, or Silver if they never chose one. So the app remembers that look too.

If the switch is at Same as the device and the Mac changes from dark to light while the app is open, the app changes too. All text is readable in all three looks, and the colours of the dark look do not change. A page in a `Frame` changes its colours without loading again.

The same menu has the spacing, which is compact, normal or roomy, and compact at first. It sets the height of a button, the padding of a card, the space between its parts, the space between cards and the height of a table's rows ("Look" has the sizes). The menu stays open after a choice, so that the user can compare the three on the page. The app remembers the spacing as it does the look, and the menu itself does not change with it. On a phone, up to 700 pixels wide, a button, a text box and a row with a checkbox are at least 44 pixels high, whichever spacing is chosen. The user chose this on 2026-12-28 over buttons that shrink too, which are easier to miss, and over leaving the choice of spacing out of the menu on a phone.

Below the spacing, the menu has the size of the text, from 5 to 40 points with a step of 1, and 14 at first. A point is a CSS pixel, as on the Mac. The app remembers the size as it does the look. At 14, the text of a page has 14 pixels, or 15 on a phone, and everything else that is written grows or shrinks in proportion. What holds text grows with large letters, but does not shrink with small ones. The user wanted every size of text to follow this one (2026-12-09). Three things do not: the menu itself, so that its buttons stay under the pointer and stay readable, the page in a `Frame`, which has its own styles, and on a phone the text of buttons and fields, which never goes below 16 pixels.

Below the text size, the menu has the width of the page, from 50% to 200% with a step of 10, and 100% at first. A typed value goes to the nearest step, so that the minus and plus buttons stay on the steps. The app remembers it as it does the size. It multiplies the largest width that dreamland gives a page, which depends on what the page holds: 640 pixels for text and buttons, 860 with a `Section` or a table with a wide column, 1100 with a `Frame`, a `Pdf`, a `Tree` or a side panel, and 1280 with cards side by side in a row, with a `Plot`, or if the app asked for it with `wide=True` on the `Page`. A page with a plot and a side panel stays at 1100. The rule for 1280 is `main:has(.row)` in `web/src/look/1-page.css`, and it holds for a plot because the plot's closed menus have rows too. For a page whose only card is a plot, the user chose 1280 on 2026-12-29, which gives the plot more room. That replaces the rule of 860 pixels for such a page, which 09250e0 had brought in earlier that day. A line chart, at most 640 pixels wide, grows by the same factor. So at 130% a page of text may grow to 832 pixels and a page with a side panel to 1430. The user chose a percent over one width in pixels for every page (2026-12-17), so that a page of text stays narrower than a page of cards with plots. A page never gets wider than the window. A phone, up to 700 pixels wide, ignores the setting, so that a page there never gets narrower than the screen.

An app cannot set colours of its own yet. These were turned down: an almost white look, a row of three icons at the top right, the same row at the bottom of the sidebar, one look per app, set in its code, and one look for all apps.

### pypi

In an empty folder outside this repo, dreamland can be installed from PyPI, and the README's example then runs. The author publishes the release. It comes after the light theme, which changes how an app's colours are set, so that the first release already has both looks. A docs website is not part of it.

## Decisions

The first ones are from 2026-12-06 to 2026-12-08.

### Purpose

A Python library that makes it easy to build apps and libraries that have a UI,
all in one visual language, on the Mac, the iPhone and the web. element_51 may
later use it for its interface, and would stay a library of its own. The first app is a
to-do app. The web version runs on `localhost` for now.

### Messages of a frame

A change that the frame asked for and the app accepted does not come back as a new text, because the frame already
shows it. A redraw of a canvas such as element_51's would also drop the selection.

A page in a frame may post `{id, text}` in place of a bare text, and then gets `{id, accepted}` back. Before
2026-12-09 the answer was only `true` or `false`, so a page that sent several messages had to keep them in a queue and
match the answers by their order, as the graph example's stand-in did. A bare text still gets a bare answer, so pages
written before keep working. An object without a text id and a text string is left alone, like any other object.

The map from element_51's colour keys (such as `card_border`) to dreamland's CSS variables (such as `--dreamland-line`)
stays out of dreamland. dreamland never depends on element_51 (Rules that keep element_51's move possible), so it must
not know element_51's keys. element_51 does not use dreamland yet (checked 2026-12-09): its move is proposed. The map's home is element_51, which reads the `--dreamland-*`
variables that every frame gets.

The user agreed on 2026-12-09 that the test of element_51's real canvas inside a dreamland frame belongs in element_51's own repo. Once element_51 uses dreamland, that test fails there when a dreamland change breaks it. dreamland's own tests cover the frame from its side: the messages, the `--dreamland-*` variables and how a frame serves a page's files. Beyond that, dreamland is free to change, as long as element_51 can still use it.

### Bytes of Pictures

Added on 2026-12-25 (G0T85), so that an app can open a picture from the user's device, change it in Python, show the
result and save it. `OpenPictureButton` gives the app the name and the unchanged bytes of a PNG, JPEG or HEIC file.
`Picture`, which shows a picture, and `SaveButton` now take bytes as well as what they took before. dreamland never
decodes a picture. The web page checks how a picked file is built (`picked.ts`), so that one that is cut off is
refused before the app gets it. It also has the browser try to decode a PNG or JPEG file. That alone is not enough,
because WebKit takes half a file for a whole one (tried on 2026-12-25). Damage inside the pixels gets past WebKit, and
past both browsers in a HEIC file.

In the JSON that describes a page, a short key stands where bytes would be (`Drawing` in `parts/base.py` does this).
The web page asks for each key's bytes once: from `Session.held` with Python in the page, and by `GET /held/<key>`
from a `LocalApp`. Bytes that equal those of the page before keep their key, so a redraw does not send them again.
Python stores the hash of a `bytes` object, so an app that passes the same object again does not have it read again,
however large it is. A `LocalApp` keeps the bytes of its last two pages, and those of an older page for three seconds
after the next one, because a tab may still show it: while the user presses the mouse button, the tab waits up to a
second with new pages. The web server tells the browser not to store the bytes on the disk. `Picture` and `SaveButton` turn the bytes into a `blob:` address. The installed Mac app (`Shell.swift`)
already saves downloads from such addresses. The body of a `/send` request is the event as one line of JSON, then, for
a picked file, a line break and the file's bytes, so the first line break marks where the file starts.

The bytes are not part of the app's saved data. An app that wants to keep them declares a field for them, such as one
of pydantic's `Base64Bytes`. This does not work for a photo in an `App` that runs in a browser tab, whose data is in
the browser's `localStorage`: Chromium refused the 9 million characters of a 7 MB photo there. An attribute whose name
starts with `_` is not saved either.

Choices:

- A new part, `OpenPictureButton`, and not a setting of `OpenButton`, because its function gets other arguments:
  a file name and bytes, not a text.
- Only PNG, JPEG and HEIC (the format of an iPhone's camera), so that an app knows what it must decode. A `Picture`
  and the page show only PNG and JPEG bytes, because Chromium cannot decode HEIC, so an app must convert a HEIC file
  before it shows it. An app on a Mac can use `sips`. Python in the page has no converter. An iPhone may now hand over
  a photo as HEIC, which has not been tried.
- A JPEG may carry an EXIF tag that says how to turn it. The browser turns the picture when it shows it, but the bytes
  are not turned, so an app must do that itself before it changes the pixels.

`CropBox` (G0T88) shows a picture with a frame that the user drags. The page sends the four edges as whole pixels when
the user lets go, and not during the drag, so an app may do slow work with each answer. The app names the size that the
edges count in, because it may show a small copy of a large photo. The app also cuts the picture itself, because only
the app knows which file to cut.

On a phone, the handles at the corners and along the sides of the frame are 44 pixels deep (G0T146). The user chose 44
for the sides too on 2027-01-01, because a finger then hits a side as easily as a corner. Before, they were 24 deep,
which left more of the middle free to move the frame. In a small frame, a handle takes at most a third of the width and
height, so a part of the middle stays free.

`PaintBox` (G0T89) shows a picture that the user paints on. The paint is one byte for each pixel, which says which of the
app's colours is there. The app gives it as bytes and gets all of it back when the user lets go, in the same way as a
picked file, so an app can read it as it is, with numpy for example. The page draws each stroke itself, so that the paint
stays under the pointer while Python works. It fills the pixels itself too, and does not use the canvas's own lines, whose
soft edges mix two colours. The app draws the choice of colour, the eraser and the size of the brush with parts that
dreamland already has. On paint of 1200 x 900 pixels with a brush 200 pixels wide, one move of the mouse took 0.3 ms in
Chromium and 1 ms in WebKit, and at most 5 ms and 11 ms (200 moves each, on a Mac on 2026-12-26). The user cannot paint
with the keyboard.

A 6.9 MB JPEG of 4032 x 3024 pixels was measured on the Mac. With Python in the page, it appeared 0.4 s (Chromium) or
0.5 s (WebKit) after the pick, and the page froze for at most 0.04 s or 0.17 s. With a `LocalApp`, it appeared after
0.54 s and 0.56 s, and the page froze for at most 0.06 s or 0.14 s. A save took under 0.1 s, and a later redraw under
0.05 s. These are medians of three runs on 2026-12-25. The app did nothing with the pixels, and nothing was measured on
an iPhone.

A 32 MB JPEG of 8064 x 6048 pixels appeared in a `LocalApp` after 0.6 s in Chromium and 1.2 s in WebKit. With Python
in the page it took 5.3 s and 4.3 s. Why that is so much slower than with the smaller photo was not looked into. These
too are medians of three runs on 2026-12-25.

A picture of kind "normal", whether from bytes, a file or a web address, is never higher than the window less 190 pixels
(G0T86). Inside a `Question`, whose card has at most 76% of the window's height, it is never higher than that 76% less
190 pixels. Both limits are at least 160 pixels, and a text size above the default makes the 190 pixels larger. Below a
title of one line and a card's heading, the picture then fits without scrolling on a Mac. Its end can still be out of
sight below a longer title or more parts, in a very low window, in a table that scrolls, and on a phone, where the tab
bar takes some of the height.

### Pictures That Change Quickly

A page that changes by itself comes at most 25 times a second (`PAUSE` in `local.py`), so that an app can show 20 pictures a second. The pause is shorter than those 0.05 seconds, because drawing a page takes time too. On 2026-12-26, an app changed a PNG of 1,200 by 900 pixels (3.4 MB) 20 times a second on the Mac. With the pause of 0.1 seconds that dreamland had before, WebKit showed 9.5 of them a second and Chromium 9.8. With 0.04, both showed 20.

The page fetches the pictures of one `Picture` one at a time, and then the newest one, so it leaves some out if they come slowly (`web/src/picture.tsx`). Before, each new picture ended the wait for the one before. If each took longer to come than the time to the next one, the page showed none. With 0.1 seconds added to each fetch, it now shows about 9 a second.

An app that makes such pictures has little time for each. Writing that PNG took 41 to 51 milliseconds with Pillow, which is most of the 50 there are. `examples/film.py` writes a JPEG.

### The Place of a Picture

What stands below a picture would jump down when the picture arrives. So Python reads the width and the height from the first bytes of the file (`src/dreamland/shapes.py`), and the page keeps a place of that size until the picture is here or cannot be shown. After that, the picture sets its own size. A photo whose notes say that the camera was held on its side has its sides swapped, as in the browser.

The page keeps no place for a picture from the web, for a file of another kind, such as SVG, and for a file in the folder of an app whose Python runs in the page, because Python cannot read that folder there. A small `Picture` always has the same size and needs none.

The size is a guess that only the waiting page uses, so a wrong one does no harm. dreamland has no library that reads pictures, and Pillow would be a large one to add for this.

### Mistakes in an app's code during an install

`dreamland install` runs the app on the Mac to get its title. If the app's code has a mistake, the command shows
Python's whole error, because the app's author needs to see where the mistake is.

### Small files

The code is split, so that one feature can be changed with only a few files in view. A source file should have at most 400 lines and import at most five others. The tests, the built files, and the two scripts that other projects share (`tools/compress_images.py` and `tools/run_notebooks.py`) do not count. These files are longer: `plot.tsx`, whose menu, view and drawing change together, `parts.tsx`, which chooses the component of each part, `types.ts`, the one list of what Python sends, `app.py`, of which more than a third is docstrings, `Shell.swift`, the only Swift file that goes into the Xcode project, the script `tools/screens/capture.py`, and the examples `videos.py`, `look.py` and `gallery.py`, because an example is one Python file. These import more: `parts.tsx`, `main.tsx` and `page.tsx`, which put the page together, `plot.tsx`, and `install.py`, which runs all steps of an install.
`uv run python tools/measure.py` lists the files over these limits. Where possible, the code for one kind of part has the same file name in Python and in TypeScript. For example, the slider is in `inputs.py` and `inputs.tsx`.

The stylesheet is split too, and the build (CONTRIBUTING.md) joins its files. The price is that it must run after each change of the look.

### Running the tests

CONTRIBUTING.md has the quick run and the full run. Both use four processes (pytest-xdist). The quick run uses only Chromium of the three browsers. The full run, before a merge, also uses WebKit and Firefox and checks the coverage. The user chose a quick run without WebKit and a full run before a merge on 2026-12-08, to make the tests faster, and allowed pytest-xdist for it. On 2026-12-10 they chose to test in Firefox too. Leaving Firefox out of the quick run was Claude's choice, so that it stays as fast as before. Each process opens its own browsers, so on a busy Mac a test must not count on an answer within a second.

Before 2026-12-08, the tests took 10 to 14 minutes in one process, because most of them started a browser of their own. Shared browsers, web servers that stop at once and four processes brought them down. On 2026-12-09 all 524 tests took 3 minutes and 6 seconds to 3 minutes and 22 seconds with `uv run pytest -n 4`, at 100% coverage. On 2026-12-27, with Firefox, all 1,028 tests took 6 minutes and 50 seconds, on a Mac that was also doing other work.

Do not run the tests twice at once in the same folder. Both runs write the coverage file `.coverage` there, and delete each other's. Then every test passes, but one run ends with `sqlite3.OperationalError: no such table: meta`, or reports less than 100% coverage, as on 2026-12-09. If another run may start, give yours its own file: `COVERAGE_FILE=/tmp/mine.coverage uv run pytest -n 4`.

`tests/test_package.py` and `tests/test_install.py` install dreamland in new uv projects without a connection. Left alone, uv takes the newest release that its cache knows of, even if the cache does not hold that release's file, and then the install fails. On 2026-12-09 this happened with pydantic-core, and on 2026-12-29 with annotated-types ("Failed to download `annotated-types==0.9.0`"). So `tests/locked.py` holds these projects to the versions of `uv.lock`.

The tests can still fail when the cache lacks one of those versions, or the registry's list of releases, as on a new machine. CONTRIBUTING.md has the commands that fill the cache. `uv_build`, which builds the package, is not in `uv.lock`. If the cache knows of a newer `uv_build` but lacks its file, run `uv build --out-dir /tmp/built` once in this repo with a connection, which downloads the file.

### Test Files That Are Not in Git

pytest runs each test file in `tests/`, also one that somebody wrote to try something and then forgot. On 2026-12-28 a forgotten copy of `tests/test_look.py`, changed so that its tests fail, lay in the folder for more than two hours. It very likely caused the 3 failures that somebody saw there while working on another change. So when `tests/` holds test files that git does not know, `tests/conftest.py` now makes the run print a warning with their names, also of those that `.gitignore` hides. The user chose a warning that leaves the result of the run as it is. Otherwise each run would fail while somebody writes a new test.

The warning ends once the file is deleted or added with `git add`. It stands above the failures, because a program that shows only the first lines of a long output would cut it off at the end. Other files in `tests/` give no warning, such as a helper or a `conftest.py`. If git is not installed, or the folder is not a git repository, the run says so and goes on.

Coverage stops before pytest writes its summary, so code in the hook `pytest_terminal_summary` in `tests/conftest.py` never counts in a run. `test_summary` in `tests/test_stray_tests.py` calls the hook itself for that reason. Without it, the first full run on the Mac passed all tests and still ended at 99.98%.

`git ls-files` also names test files in folders that pytest never enters (its `norecursedirs`, such as `build` or a hidden folder), so an untracked `tests/build/test_x.py` would give a warning although it never runs. `tests/` has no such folder with tests, so we left it as it is.

### Task Numbers in Commit Titles

A commit title may end with the number of a task in `PLAN.md`, as in "(G0T8)". `PLAN.md` is in a private repository, so on 2026-12-26 nothing noticed that 61ea56a, the repair of a painting test, was pushed with the number of another task. `tools/task_numbers.py` now looks before each push, as a pre-commit hook. It stops a number that `PLAN.md` does not know, and a title that shares no word with the text of its task. A clone without `PLAN.md` skips the check, but a link to a missing `PLAN.md` stops the push. A title of common words only, such as "add more tests", goes through, because it says nothing about its task.

The second rule is a guess. On 2026-12-29 we tried it on the 211 numbers in the titles so far, each with the plan as it was at the time of the commit. It stopped 61ea56a, the one title that we know to be wrong, and 6 of the 210 others. When every title was paired with every other task, it caught 63% of the wrong pairs. So the check also prints the name of each task below its title, and whoever pushes can see a wrong pair that the rule missed. We also tried a rule that asks for two shared words and reads the body and the file names of the commit too, but it let 61ea56a through. A rule that stops a commit written before its task came into `PLAN.md` would stop 47 of the 211, because many tasks were noted down after the work.

When the check stops a right number, `SKIP=task-numbers git push`, with the rest of the command as before, leaves out this one hook. A closed task has only its number in `PLAN.md`, so the check reads its last text from the git history of that file. pre-commit looks at one branch per push, so a push of two branches at once checks only the first with new commits.

### Helpers for an app's tests

The module `dreamland.testing` is for the tests that the author of a `LocalApp` writes for their own app. It has two functions. `serving(app)` serves the app on a free port until the `with` block ends, and the value after `as` is the address that the test's browser opens. `start(app)` starts the work that the app gave to its methods `in_background` and `every`, with no browser and no web server, and returns a queue with the text of each error of that work. Nothing stops the rounds of `every`, so a test gives it a long wait after the rounds that it checks.

On 2026-12-09 two apps depended on dreamland, and each had written `serving` itself, from dreamland's modules `bundle`, `local` and `server`, which an app's author is not meant to import. One of them also called `attach`, a method that every `LocalApp` then had for dreamland's own use, to read the errors of its background work. `start` replaces the call of `attach`.

The module is part of the package and imports no test tool, so pydantic stays the package's only dependency, and a test opens the address with the browser tool that its project already has. Both functions take an app that the test already made, not its class, because a test often first gives the app a fake of a slow service or of one outside the computer. `start` returns a queue and not a list, because the work runs in other threads. `get(timeout=10)` waits for the next error, but a list could still be empty when the test reads it.

### Names that dreamland uses in an app

An app's class inherits properties and methods from `App`, such as the property `message`, so a field of the app can have the same name as one of them. On 2026-12-09 an app with the field `message: str = "hello"` read `self.message` as None, because Python found the property of `App` and not the field. pydantic only warned about it. dreamland now raises a `TypeError` when the class of such an app is defined. It does the same if a private attribute, a class variable or a method of the app has a name that dreamland already uses. The exceptions are the methods `page` and `pages` and the class variable `more_files`, which an app is meant to define.

To leave as many names as possible to the app, `LocalApp` has no methods that only dreamland calls. The app's lock, the number of open browser tabs and the background work that has not started yet are in a separate object of the class `Host`, one for each app. dreamland gets it with `host_of(app)`, which an app's own code never calls.

### Name

The library is called dreamland, after a nickname for Area 51, to go with
element_51. Its working name, construct, was dropped because PyPI has a well-known
package of that name. On 2026-12-07 PyPI had no package named dreamland.

### License

dreamland's own code is under Apache 2.0, which element_51 also has. The license
line in `pyproject.toml` also names the licenses of what the package bundles:
OFL-1.1 for the font, and MIT for React, React DOM, Scheduler and uPlot, which
are in `dreamland.js`. `dreamland.css` also has a few rules of uPlot's own CSS,
among the rules below the comment "A plot. uPlot draws on canvases". `license-files` puts the
license texts into the package, from the `*.LICENSE.txt` files in
`src/dreamland/web/`. `bundle.py` copies the same files next to the page of each
app, because somebody who passes on a built app passes on React, uPlot and the
font too.

A built app whose Python runs in the page also holds Pyodide, which contains the
Python interpreter. None of the files that dreamland downloads for Pyodide has
the text of Pyodide's license or of Python's. So `bundle.py` copies
`src/dreamland/pyodide.LICENSE.txt` into the folder of such an app's page.
Pyodide is under the Mozilla Public License 2.0, which asks whoever passes on
the built files to tell people how to get the source code (section 3.2).
Whoever passes on a changed Python must keep its license text and copyright line
with it and add a short summary of the changes (clauses 2 and 3 of its license).
The first lines of `pyodide.LICENSE.txt` hold the address of the source code and
that summary, and name the versions of Pyodide and Python. After an update of
Pyodide, check those lines and both license texts again. A test fails if the
version of Pyodide in `pyodide.LICENSE.txt` is not `VERSION` in `pyodide.py`.

The dreamland package itself holds `pyodide.LICENSE.txt` but not Pyodide. For
that reason the file is not in `web/`, where `license-files` would list it as a
license of the package, and the license line in `pyproject.toml` leaves out the
licenses of Pyodide and Python.

Pyodide's files also have other libraries built in, and most of their licenses
ask that a built copy carries their notice. After the license of Python,
`pyodide.LICENSE.txt` has a section for each of these libraries, which names the
file that the library is in. These sources show which libraries they are:

- The variable `MAIN_MODULE_LDFLAGS` in Pyodide's `Makefile.envs` lists the
  libraries that are linked into `pyodide.asm.wasm`. Pyodide's
  `cpython/Makefile` has the version or the commit of most of them. zlib and
  bzip2 come from Emscripten, which has their versions in `tools/ports/`.
- Emscripten adds its own system libraries, such as musl and libc++. Their
  license files are in `system/lib/` of Emscripten. Some files of musl have a
  notice only in their source, and the section on musl in `pyodide.LICENSE.txt`
  holds those notices too. The library MiniLZ4 is in `third_party/` of
  Emscripten.
- Python's page https://docs.python.org/3.14/license.html lists the third-party
  code inside Python. Pyodide's `cpython/Setup.local` and the file
  `_sysconfigdata__emscripten_wasm32-emscripten.py` in `python_stdlib.zip` show
  which parts of Python Pyodide does not build. So `pyodide.LICENSE.txt` has no
  text for OpenSSL, for the code of the Japanese WIDE Project in the module
  `socket`, or for kqueue. Three modules in `python_stdlib.zip`, `http.cookies`,
  `trace` and `xmlrpc.client`, each have their notice in their own source, so
  `pyodide.LICENSE.txt` does not repeat it.
- Some C files of Python have a notice that Python's page does not list. Search
  `Modules/`, `Objects/` and `Python/` of Python's source for "copyright" and
  "permission". The notices of `unicodeobject.c`, `_localemodule.c` and
  `getopt.c` must be in every copy, so each has a section.
- Pyodide's `src/js/vendor/` holds the JavaScript libraries that are copied into
  its code: ErrorStackParser and StackFrame. Other copied code has a comment
  such as "Adapted from" or "Vendored from". Search `src/js/`, `src/core/` and
  `src/py/` for them. This is how @arrowood.dev/socket, packaging and pip were
  found.

Python's page changes while a version of Python is in use: the section on the
Unicode Character Database is not in the page of 3.14.2, but it is in the one
online. So read the page online, not the one in the source of that version.

After an update of Pyodide, go through these sources again. No test compares
the list of libraries with Pyodide's files.

The user accepted the list of license texts on 2026-12-30. Nobody compared the texts of these word for word with their sources: HACL*, libmpdec, SQLite, liblzma, dlmalloc, hiwire, Mersenne Twister, SipHash24, dtoa, cfuhash, Global Unbounded Sequences, the Zstandard bindings, UUencode and uvloop. The text for mimalloc is that of its own license file, with the years 2018-2021, although its headers say 2018-2022. The license page of bzip2 on sourceware.org refuses automated reads.

### iPhone app

The iPhone app is a real app, which Xcode builds and installs.

### Stack

- App code and themes are Python. pydantic is the only package that the library
  needs. It accepts pydantic 2.12, which Pyodide has, and 2.14, which element_51 needs.
- The to-do app's Python runs inside the page (Pyodide), because the iPhone then
  needs no server.
- TypeScript and React draw the parts on screen. esbuild turns them into one file,
  which ships inside the Python package, so an app made with the library needs no Node.
- uPlot draws the `Plot`, the chart part for figures that go into a paper. It
  adds about 60 KB, minified and not gzipped, to `dreamland.js`, which was 263 KB
  before. It draws on a canvas, so a live plot of thousands of points stays fast, and
  it has log scales, bands, zoom by dragging and the values under the pointer. Plotly
  has these too, but its minified file is several megabytes, and matplotlib in Pyodide
  would only give still pictures. Our own SVG, as in `LineChart`, would need us to
  write log scales, bands, zoom and the hover readout ourselves.
- Saved tasks go in the browser's own storage first.
- Tests use pytest and Playwright. `pyproject.toml` names one exact version of Playwright,
  because each version downloads browsers of its own.
- `uv_build>=0.13.12,<0.14.0` in `pyproject.toml` and `tests/test_install.py` can stay as it is, because uv 0.14.0 gets a `uv_build` in that range by itself.

Rejected: our own code instead of React to update the page, because such code easily
loses the cursor while the user types.

How the other kinds of app work:

- An app that needs long jobs, git or files runs its Python on the Mac
  instead, behind a small web server (Specs, local-python). Such an app
  does not run on the iPhone, because an iPhone app cannot start a
  second process. element_51 is such an app: Pyodide has no pydantic 2.14, and
  cannot run element_51's web server (uvicorn).
- A small Swift program wraps the page as a Mac app and an iPhone app (Specs, installed-apps).

### Themes

A theme is a Python object, and element_51's theme
format need not be kept. The rest is proposed:

- Later, `Theme(background, text, accent, font, spacing, corners)` holds the few values
  that an app sets. All other colours are worked out from them. For now `Theme` lists every
  value of the built-in look, and an app cannot set it.
- The built-in look is the default theme, so a new project sets
  nothing.
- The library writes the theme as CSS variables at build time, so the colours
  show before Python has started. element_51's canvas reads the same variables.
- An app may add its own values, such as element_51's wire thickness, with
  defaults worked out from the theme.
- Keep element_51's check that text has enough contrast
  (`rust/element-51-core/src/contrast.rs` there).
- App code gives a part a purpose and never a colour: `Button("Add",
  kind="main")`, `kind="delete"`. The one exception is the line of a `Plot`, which may
  name one of the five accent colours of the look (purple, blue, emerald, gold and
  ruby), such as `colour="emerald"`, so that a series keeps its hue from one figure to
  the next. The theme still decides the exact shade of that hue. The user
  chose this on 2026-12-10.

### Look

There is a dark look, which the rest of this section describes, and there are two light ones: Silver, which is the
opposite of the dark one, and Ivory, which is the same in warm colours (Specs, light-theme). In the light
looks, `Theme.light` is a dark ink, because what is white on a dark page must be dark on a light one.
An app follows the device's light or dark
setting, unless the user chose a look with the switch at the top right. The switch stays there when the rest of the header needs more lines.

The built-in look is look 237 of `docs/looks.html`. Its CSS
classes are in the list `LOOKS` in that file. They are those of look 205, which gave the
accent colours and the font, and then `hx`, which overrides them. In this look:

- One light comes from the top left. The page is a dark blue-grey that fades from lighter
  at the top left to darker at the bottom right.
- A card that you use, such as a list or a form, has the colour of the page and grows out
  of it: it is drawn only by the light on its top left and the shadow on its bottom right.
- A card that you read, such as a number, a chart or a table, is a hollow in the page. So
  are text fields, labels, empty checkboxes and the selected tab. The selected sidebar item has a lighter, rounded background.
- A normal button has the colour of the page, stands out from it, also on a hollow card,
  and sinks when pressed. The main button is filled with a soft purple.
- The selected tab has a glowing marker. A selected row, such as one in a tree, has an accent outline.
- A large card has an outline in its accent colour that fades from light to dark and
  glows. The main line of a chart glows too, and the area under it fades out.
- Each card has one jewel colour as accent (blue, emerald, gold, ruby or purple). In the
  sidebar, only the link to the open page has a bar, in the page's accent.
- The app's name, the page title and the headings of cards are
  underlined with a thin line that fades to the right. A card's line has the card's accent
  colour, and the others are purple. On the Mac, the line of the page title runs under the
  whole header. Another line divides the sidebar from the page. A sidebar group has capitals above a plain grey line.
- A card's corners are 9px round. Buttons and fields are almost square (4px).
- A label, such as Passed or Waiting, has a straight coloured left edge.
- A progress bar has square corners and is cut into equal segments that match its target: 18 of 24 tasks
  is 24 segments, 18 of them filled. A target too large for that gets fewer
  segments that each stand for the same number, such as 6 segments of 47 steps
  for 282 steps. The last filled segment may then be part full.

Every app that is built with dreamland should follow these rules, which the user chose on 2026-12-09:

- Show rows of one kind, such as the tasks of a project, in a `Table`, so that their columns line up.
- Put parts of one kind whose number can change in a `Grid`, which gives them equally wide columns, such as five panels in a card, or seven cards on a page. Put a few parts that should together fill the row, such as two cards, in a tuple. The user chose on 2026-12-09 to have both.
- Split a long list into several `Fold`s. Each one starts closed, and its `count` shows how many rows are in it.
- Show the progress towards a goal in one place only. If the goal has a `Tree`, the edge of the tree's circle shows it, so do not add a `ProgressRing`. The ring and the charts stay in `examples/gallery.py` and `examples/look.py` on purpose, because these show every part.
- Keep the links of the sidebar in a fixed order. Use a link's `note` to show how many things there need attention.
- In a list of what waits for the user's answer, put the newest first, and remove an item once the user has answered it.
- Add a chart only if it helps the user to decide something.

Sizes follow one scale, because uneven borders and gaps are easy to notice. A line is 1px, a
large card's outline 2px, and a stripe or marker 3px. With compact spacing, which every app has at
first, a card has 16px of padding and 8px between its parts. Cards are 24px apart on the Mac and
16px apart on the iPhone.

These rules hold too: no green tint, not too dark, not one
colour only, no colour spots in the background, strong contrast, and some 3D effects
that are not too strong.

How the parts follow the look:

- A card gets its colour from its place on the page. The first card is purple, and the next ones are
  blue, gold, emerald and ruby. The sixth is purple again. Cards with one large number count
  apart: blue, emerald, gold, ruby and purple. The panel at the side is always blue. An app cannot choose the colour. If it adds
  a card at the top, the other cards change colour.
- An app does say what a card is for: `Section(kind="read")` is a hollow, and `kind="use"` is not.
- Among cards that are next to each other, only one with `wide=True` is large and has an outline.
- The main button and a normal label, such as Running, are purple in every card, because a gold "Running" would look like "Waiting". A ticked box, a chosen box of a choice and a slider have the colour of their card.
- On the iPhone, the sidebar is a bar of tabs at the bottom. In a narrow window on a computer, the user did not like that bar, and wanted a sidebar that folds into icons at any width, as in Firefox. There, a window of at most 900 pixels starts with the folded one, and the open one is drawn over the page. A press outside it, Escape or a link folds it again. `pointer: coarse` tells a phone from a narrow window.
- The counts in the sidebar have boxes of one width and are centred in them. Until 2026-12-09 they were on the right, so that the digits lined up, but the user wanted them centred, and larger.
- The button that changes the look is above the line of the header, also in a narrow window, where it once covered the line's end.
- The sidebar has icons that say what each link is about, and grey boxes around the counts. A link can also show a `picture`, such as a logo. The font and the colours of look 237 stayed. A coloured stripe at each link, which the sidebar had since look 237, made every link look selected, and a dot next to a group looked stray. So both are gone.
- A dark box inside a card that you use is for typing. A lighter one is a button.
- Green means done, amber waiting and red an error.
- Wires on element_51's canvas keep the colours of their data types.
- The font is Atkinson Hyperlegible Next, and that of the badges and of the counts in the sidebar is Monaco. The user chose both from pictures on 2026-12-09. Before, all of it was Verdana. Macs do not have Atkinson, so `src/dreamland/web/` has the file, under the SIL Open Font License. Code stays monospace.
- In the light looks, the coloured words, the comments and the line numbers in a block of code are 15% darker than the same colours elsewhere (`web/src/look/7-light.css`). A line that scrolls to the edge of its box lies in the box's inner shadow, and with the normal colours its contrast there fell to between 3.9 and 4.4 to 1, under the 4.5 that WCAG asks for. Claude chose this over darker colours in `theme.py`, which would darken all quiet text in every app. `test_contrast_code` in `tests/test_light.py` scrolls such a box and measures it. On a line that `Code` marks as good or error, the green or red tint makes the ground darker still, so comments and keywords there are mixed with 40% black, and strings and numbers with 35%. A red line in Silver needs the most. `test_contrast_marked_code` measures both tints.
- Badges have one height, and one width if their label has at most nine letters. Only a label wider than its card goes on in a second line.
- In a button, a link, a badge, the title of a field, a fold, an outline, an empty part and the legend of a line chart, a long word without spaces, such as a file name or an email address, goes on in the next line and does not reach out of its card. In an outline, a badge that would leave a long text less than 100 pixels goes below the text. In the folded sidebar, a note of more than three letters goes below the icon, on one line. One that is too wide ends in three dots, because half a number reads as another number.
- On the iPhone, anything to tap is at least 44 points wide and high.
- A `Plot` reads its colours from the look's CSS variables and draws itself again when
  the look changes. Its first line glows: a wider, faint copy of the line is drawn under it, on screen
  only. The user can
  change the scale, the bounds and the colours in its menu, where a colour can also be
  any colour of the browser's picker. The browser keeps these changes in `localStorage`,
  under the key `dreamland-plot:<app>:<label>`, where `<label>` is the plot's `label`,
  until the user presses Reset.
  The user chose this on 2026-12-10.
- A `Plot` keeps going when a run goes wrong, because a run whose loss turns into NaN
  is the moment the user most needs to watch. `PlotLine` turns NaN, inf and None into
  a missing value, which leaves a gap in the line with a red X at the height of the
  value before it, so that even a gap of one point is seen. The user chose this on
  2026-12-10, over the error that stopped the app before.
  A `Plot` with `filling=True` has no X after each line's last value, because values
  that are not measured yet looked like failed ones. The user chose a setting of the
  plot over leaving these X's out everywhere, so that a value that failed last is still
  marked, and over a setting of each line (2026-12-17). A value with no neighbour is
  drawn as a dot. Its band, if the line has one, is not drawn there. The chart's draw
  hook reads the newest values. Without this, the X's of the first values would stay,
  because a chart is only made again when its shape changes.
- The y axis has three scales: linear, log and symlog. Symlog is uPlot's inverse
  hyperbolic sine (`distr: 4`), which is linear near 0 and logarithmic further out, so
  it shows values of both signs. Where a value is 0 or below, the menu greys out Log
  and says why, and a plot that the app set to log shows linear once a value falls to
  0 or below. Python accepts `scale="log"` with such values, so that a live run whose
  values cross 0 keeps updating, which the user chose on 2026-12-10. A
  new scale clears only the y bounds that the user typed, so the app's `y_range` comes
  back, without an end at 0 or below on a log axis. A y bound at 0 or below that the
  user types on a log axis gets a red border and a note that the end follows the
  values and that Symlog can show it, because the plot silently ignored it before.
  The user chose these on 2026-12-10.
- `Plot` raises an error for an axis range whose start is not below its end, and for a
  shaded band whose low is above its high, because the plot was then empty, upside
  down or without part of its band, and nothing said why. If the user types such a
  range in the menu, the axis shows all values, with a red text below the fields. If
  only one end is set and no value has got past it yet, as in a run that has just
  begun, the axis also shows all values until one has, with a red text if the user
  typed that end. The user chose these on 2026-12-29 and 2026-12-30. Claude, not the user, chose to leave two cases as they were: a plot without lines shows an empty grid, and a range with both ends set and no value in it shows an empty plot. Claude also chose that the red text shows only for an end of the range that the user typed, not for one that the app set.
- A log axis labels 1, 2 and 5 times each power of 10. Where fewer than two of these
  fall inside the visible range, it has grid lines and numbers at even steps, such as
  2.5, 3 and 3.5, on the page and in the saved figure. The user chose this on
  2026-12-29.
- A linear axis of a `Plot` writes its numbers in full, such as 10,000.5, because uPlot
  puts its lines at round numbers. Rounding every number to four digits, as before,
  gave each line of an axis from 10,000 to 10,002 the same number. The legend shows the
  values of the data point nearest to the pointer, and these can have any number of
  digits. It never rounds the part before the decimal point. It rounds the decimals to
  four digits in all, or to a thousandth of the visible range if that is finer: on an
  axis from 10,000 to 10,002, it shows 10,000.123. A number with 15 zeros or more is
  short, such as 1E30, because a loss that explodes would otherwise leave no room for
  the line. The y axis is as wide as its longest number needs, where a fixed width used
  to cut off the start of 10,000, and the numbers of the x axis are as far apart as
  their length needs (2026-12-30). Claude, not the user, chose the short form and the rounding to a thousandth of the visible range, so 12,345.678 can show as 12,346.
- The glow and the band append two hex digits for the opacity to a colour's six, so
  `plot.tsx` first turns a colour that the look writes in another way, such as
  `oklch()`, into hex.
- A zoom by dragging is not kept: it lasts until a reload or a double click, so that a
  live plot shows its new points again after a reload. Only the bounds typed in the
  menu are kept. The user chose this on 2026-12-10, after a dragged zoom kept a live
  plot on old epochs.
- The bound fields are number fields, so that they keep their up and down arrows, and
  they refuse a key or a paste with a character that no number has, because Safari
  lets any word into a number field, and the plot then read it as empty. A text field
  that undid such keys lost the arrows, which the user wanted back. An Auto button beside each axis's fields empties both bounds of that axis,
  also an end that the app set, while Reset goes back to the app's settings. The user
  asked for both on 2026-12-10.
- If the changes that the browser kept for a plot cannot be read, the plot deletes them
  and says so in a message with a Dismiss button, and shows the app's settings. One
  bad entry in `localStorage` used to leave the whole page blank. The user chose this
  on 2026-12-10.
- If the browser blocks `localStorage`, reading it throws, which used to leave the
  page blank. Now the page keeps the user's settings only in memory, so a reload loses
  them, and says so in a message with a Dismiss button (user, 2026-12-30). An app
  whose Python runs in the page keeps its data in that storage too, so such an app
  does not start, and an error says what to change, because the app would otherwise
  lose the data.
- Save opens a menu that shows the figure for a paper before it downloads it, because
  the user wanted to see what they get and change it first (2026-12-10). The menu opens
  in the middle of the window over the dimmed page, because it is too big to sit by its
  button, with the figure on the left and its options on the right, so that all of them
  show without scrolling (2026-12-10). The figure
  is drawn at the width a journal prints it, one column (89 mm) or two (183 mm), with
  a height of 30 to 170 mm and text of 5 to 10 points, 7 at first. A typed value
  outside these ranges leaves the figure as it was and says so under the fields. Drawn at its final
  size, nothing in it is shrunk later. Its lines follow the thinnest that print
  reliably: 1 pt for data, 0.5 pt for axes and ticks, 0.25 pt for the grid. It is the
  same on every screen, because `figure.ts` draws it as SVG in points, with the ticks
  that uPlot chose, and the PNG is that SVG at 600 dpi, which the PNG records in a
  `pHYs` chunk so that it opens at its size in millimetres. The menu also saves the
  SVG itself, sized in millimetres, because Nature takes no PNG for a main figure and
  wants text that it can edit. It saves the values as CSV as well, for a user who
  makes the figure with another program: a column for x, one for each line, and a low
  and a high column for each band, with an empty cell for a missing value. A name that
  starts with =, +, - or @ gets a ' before it, so that a spreadsheet does not run it as a
  formula. The figure's
  text is Helvetica, or Arial where Helvetica is missing, the fonts that journals ask
  for. The figure is white, with
  the axis titles and the names of the lines above the plot, and no glow. A name and
  band too long for one row of the figure are cut short with an ellipsis. Its colours
  are Okabe and Ito's, the same in every look: purple is #CC79A7, gold #E69F00, ruby
  #D55E00, blue #0072B2 and emerald #009E73. The look's own colours came out almost
  black from a light look, and two of them looked alike to a reader without red-green
  vision. An accent that the user picked in the menu gets its printed colour too, but
  a colour that the user typed stays as typed. The menu keeps a picked accent by its
  name, so it follows a change of look. The X of a missing value is the ink of the
  axes, #222222, because a line in ruby would hide an X in ruby. Each line also has its own dash, by its place in
  the plot: solid, dashed, dotted, dash-dot and long dash, on the page, in its legend
  and on paper, because colour alone fails in grey print and for a reader who cannot
  tell two hues apart. A line with a band must say what the band shows, in
  `PlotLine(band=...)`, such as "min to max of 5 seeds", because a reader cannot tell a
  standard deviation from a range by its look. The user chose to make it required
  (2026-12-10). The footer under the plot shows it, and so does the figure's legend,
  after the line's name. The browser keeps the size for each plot, as it
  keeps the menu's other changes. Below the size, the save menu has the settings of the
  gear's menu too, the scale, the bounds and the colours, because the user wanted to
  set the figure in one place (2026-12-10). They are the same settings, so a change
  there changes the page as well. Its swatches show the printed colours.

### States and Sizes of the Parts

The user chose this on 2026-12-27, out of three styles, which Claude drew on a copy of the page of `examples/look.py`. Look 237 keeps its colours, fonts, outlines and raised cards. What changes is how a part reacts, and which sizes the CSS may use. The user also wants a button to show that its function still runs (G16T10).

Under the mouse, the edge of a button, dropdown, field, checkbox or table row lights up, as in the Mac app Raycast. The light has the card's accent colour, but the light of a main button is always purple. A delete button and a field with invalid input light up in the colour of errors. The change takes 0.1 seconds, and none at all if the user's device asks for less motion. A pressed part sinks into the page, as buttons already did. A pressed checkbox also shrinks to 92% of its size, but not if the device asks for less motion. A part that is turned off has an opacity of 45%, fields and checkboxes included. The outline of the part with the keyboard focus is 2px wide and 2px away from the part, so that it never touches letters. These rules are in `web/src/look/8-react.css`, except those for a pressed button or dropdown, for a button that is turned off and for the outline of the keyboard focus, which are in `5-inputs.css`. A row of a table lights up above and below, because a line at its side would touch the first letters. A touch screen shows no light, because it would stay on the part that was tapped last.

A button whose function still runs after 0.3 seconds has a line that moves along its bottom (`web/src/work.ts`). It stands still if the device asks for less motion. A second press during that time waits its turn, as before. The line follows the button's text, because an answer may put another button in its place. Only a `Button` has the line: a menu closes when the user chooses from it, and a text box, checkbox or dropdown already shows the new value. For an app whose Python runs in the page, the function holds up the page's own thread, so the page can draw nothing until it ends. The button is therefore marked and drawn first, and the function starts one picture of the screen later, about 1/60 of a second. If another event comes in that time, the function runs at once, before that event, as it did before. The browser moves the line by itself from then on, which it does only for changes of opacity and transform. WebKit starts no animation that has a delay while the page is held up, so the wait of 0.3 seconds is a part of the animation.

A message fades in and rises by 8px in 0.2 seconds, so that the eye finds it at the edge of the window. It appears at once if the device asks for less motion, and it always leaves at once. React knows a message by its kind and text, because by its place in the list a new message would take over the element of the old one and not fade in. On a phone the messages are as wide as the window, so they can cover the part with the keyboard focus. The page then scrolls until that part is above them (`MessagesView` in `web/src/page.tsx`), and the space below the last card, and in the side panel, grows with the messages, so that the last part can move that far too. The page does not scroll for a part that is beside the messages, for one that stays where it is, such as a button of an open menu, or for one that the user has scrolled out of the window. A very tall message can still cover a small side panel on a phone when an app fills the window, because the panel is at most 45% of the height.

The CSS takes its sizes from these values, each a CSS variable in `web/src/look/1-page.css` (`--space-1` to `--space-6`, and `--small`, `--text-size`, `--large`, `--title` and `--page-title`):

- Space: 4px inside a group, 8px between small parts, such as two badges, 12px at the sides of a field's text, 16px at the sides of a button's text and at the edge of the page on the iPhone, 24px at the edge of the page on the Mac, and 32px between cards with the spacing `normal`.
- Font sizes, when the user has the text size at 14: 12px for labels, the headings of a table and the letters in a chart, 14px for text, buttons and the small headings inside a card, 16px for the letters in the folded sidebar, 18px for the title of a card, and 28px for the title of a page and the number in a number card.
- Corners: 4px for buttons and fields (`--corner`) and 9px for cards (`--card-corner`), both from `theme.py`.
- Borders: a box that the user types in, such as a text box, number box or date box, has the same grey border as a checkbox, `line` from `theme.py`. The user chose it from pictures on 2026-12-29, over a see-through tint of `light`. WCAG asks for a contrast of 3 to 1 against what is outside the box and against the inside of the box beyond the shadow at its edge. The three looks reach that in a normal card, which the parts outside a section also share, and on the darker grounds: a `Panel`, a `Number` card, a card of the kind `read`, and a panel within a `read` card, which is the darkest of them. The user chose a darker `line` for Silver and Ivory on 2026-12-30 for this, because the border was between 2.4 and 2.9 to 1 on those grounds. They chose it from pictures that showed the grey 12% darker (#666c81 and #7b6e5c). Claude then made it about 14% darker (#646a7e in Silver and #786c5a in Ivory), because at 12% the contrast of a text box in a panel within a `read` card would stay just under 3 to 1, by an estimate from the contrast that was measured with the old grey. The question to the user named checkboxes and the lines of trees as what gets darker too, but not round choices, switches and `--dreamland-line`. The dark look has a contrast of 4.2 to 1 or more everywhere. Not measured are the inside of the text box right at its edge, where the shadow is, and a text box in the sidebar or in a table. In a `Question`, a reviewer measured a contrast of 3.02 to 3.06 with the old grey. The borders of checkboxes, round choices and switches, the lines of trees, and `--dreamland-line` in a frame use `line` too, so they became darker with it. `test_contrast_borders` in `tests/test_light.py` measures a box on each of these grounds. Buttons and dropdowns have no border, except the button of the kind `delete`, whose border is red. The boxes of a `Choice` of the kind `boxes` have a fainter one, `edge`. The search box in the header has a line of its own, which fades from light to dark.

The user chooses the spacing in the menu at the top right. `web/src/look/1-page.css` has the sizes for each spacing, and `6-phone.css` those that differ on a phone:

| Size | Compact | Normal | Roomy |
| --- | --- | --- | --- |
| Button and text box | 34px | 40px | 44px |
| Button and text box on a phone | 44px | 44px | 44px |
| Padding of a card | 16px | 20px | 26px |
| Between the parts of a card | 8px | 12px | 16px |
| Between cards | 24px | 32px | 40px |
| Between cards on a phone | 16px | 24px | 32px |
| Row of a table with a status in it | 32px | 39px | 44px |

The menu's own button is 40px high on the Mac and 44px on a phone with each spacing, so it has a CSS variable of its own, `--opener`. A button in the header of the page or of the sidebar is as high as that one, so that the lines under both headers meet. Compact is the default, because the user tried all three on 2026-12-27 and preferred it, and does not want to choose it in each app. The spaces between cards on a phone are Claude's choice: each is 8px less than on the Mac, the same difference as before the app had a choice of spacing. The green of the light looks is also Claude's choice: it became slightly darker with this change, because a green status on the shorter page had a contrast of 4.47, and the limit is 4.5.

### Text That Is Too Long

These rules are of 2026-12-28 and come from a test of the parts with long names and numbers. `tests/test_long_text.py` checks them.

- A number is never split over two lines, because "€12,345.9" with a 0 below it reads as another amount. Its letters get smaller until it fits the width of its card or line, but never smaller than `--large`.
- If a button would leave the text box beside it narrower than about 100px, the button goes below the box.
- In the bar of tabs on a phone, the end of a tab's name is cut when the name is wider than 60% of the screen. Two lines would make the whole bar taller.
- Each bar of a bar chart has room for the number above it and for a word of up to 10 letters below it. When the card is too narrow for all bars, they scroll sideways, and a shadow marks the side where more bars are out of sight, as in a table. The Tab key stops at a chart only if it scrolls.
- `web/src/letters.ts` estimates the width of a text from its letters, because a measurement would be wrong until the font is loaded. It counts a Chinese letter as almost two Latin ones.
- The text of a `Question` scrolls when it is taller than 40% of the window, so that the title and the buttons stay in sight. A shadow at its lower edge says that more text follows. If something else in the question is too long, such as a list, the whole question scrolls below its title.
- When a `Question` ends with a `TextBox` that has its own button (such as Save) and then exactly one `Button` (such as Cancel), the two buttons share the line below the text box, at the right (`web/src/look/4-window.css`). Save is the rightmost one, but the Tab key still goes from the text box to Save and then to Cancel. In any other `Question`, a text box keeps its button beside it.
- In a table, a text or a link wraps when it is wider than 240px, except in a column of the kind "wide".
- The page has a grid of 12 columns (see The page grid). In a window so narrow that the 11 gaps between them would not fit, the grid has 2 columns.

### Values as People Type Them

These rules were decided on 2026-12-28. `tests/test_odd_values.py` checks them.

- A slider and a number box round a number to 14 significant digits before they show it, unless it is a whole number. Python and JavaScript both give 0.30000000000000004 for 0.1 + 0.2, and a person expects 0.3.
- dreamland writes a count of 1,000 or more with commas in a `Choice`, a `Fold` and a `Tree`. An app writes the commas in its own texts, as in `f"{count:,}"`.
- The square beside a `Post` shows the author's name if the whole name fits, such as "You", and otherwise the first letter of the name. An emoji made of several code points counts as one letter, here and in a folded sidebar.
- An app passes `as_typed=True` to `Text` for a text that a user typed, or that comes from a file or another service, and to `Section` for such a title. Without it, both remove the backticks and show the words between them as code.
- A number in the circle of a `Tree` gets smaller letters when it is long, and may break only after a slash. A word keeps its size.
- The labels of a checkbox and a choice, the text of a bullet, and a text in a table show the line breaks that are in them.

### Numbers That the App Refuses

Claude chose the rule about the limits (G0T141) on 2027-01-01, and the user has not yet approved or rejected it. `tests/test_session.py` checks these rules.

- dreamland's Python code raises a ValueError for `nan` or an infinite number from a slider or a number box. An app saves such a number as `null`, because JSON cannot hold it, and then cannot read its data at the next start.
- It also raises a ValueError for a number outside the limits of a number box, as it does for a date outside the limits of a date box. The web page changes such a number to the nearest limit before it sends it, so only a page that somebody changed can send one.
- It does not check the limits of a slider. The browser rounds a slider's number to a step, and nobody has tested that the result never passes a limit by a tiny amount.
- `NumberBox` checks the limits in a field serializer, and not in a function that it puts around `on_change`. The session takes an error message of the app away once the function that gave it runs without an error. A function around `on_change` is a new one on each page, so the session would never see the same one again, and the message would stay.

### A Box for One Date

Claude chose these rules for `DateBox` (G0T108) on 2026-12-28, and the user has not judged them.

- The box is the browser's own, `<input type="date">`. So the calendar, the order of day and month and the words in it are the browser's, and dreamland needs no calendar of its own.
- A day picked in the calendar goes to the app at once. A typed one goes when the user presses Enter or leaves the box, because after the first digit of the year the browser already reports a whole date, such as 3 May 0002.
- A year below 1000 counts as one that is not fully typed. Someone who types 26 gets the year 26, and the message asks for all four digits.
- A date that is outside the limits, incomplete or not in the calendar stays in the box with a message below it, until the user corrects it or presses Dismiss, which brings the app's date back. Python checks the limits again, so not even a changed page can give the app a day outside them.
- When the app moves the limits while a refused day is in a box, the box checks that day again. If it is now allowed, the app gets it.
- When the user clears the box, it shows the app's date again, as a number box does. An app cannot let the user remove a date with this part alone.
- The app may not give a `value` outside the limits, because the box would then show a date that it refuses. In a form with the first and last day of a trip, the app moves the last day when the first one passes it.

### Showing a PDF

Claude chose these rules for `Pdf` (G0T109) on 2026-12-28, and the user has not judged them.

- The browser's own viewer shows the PDF, in an `<iframe>`. A library such as PDF.js would be a new dependency of several MB, and would only be better on an iPhone and in browsers without a viewer.
- The page fetches the PDF first and gives the viewer a `blob:` address. Bytes that an app made have no address of their own, and Playwright's WebKit shows a PDF only from such an address. The fetch also tells the page that a file is missing or is no PDF, which the viewer would show as an empty box. A PDF of any size is in the page's memory while it is on screen.
- The first page comes from `#page=2` in the address. When the app changes `page`, the page makes the viewer again, because nobody has tested whether a new `#page=` alone moves each viewer.
- While a PDF loads, the page already has all that it will have, with an empty place for the viewer and a faint save button, so nothing moves when the PDF arrives. A browser without a viewer gets no such place.
- A new PDF replaces the old one only once it is there, so nothing flashes. When the new one cannot be shown, the page removes the old one too, because the old one would otherwise be under the label of the new one.
- On 2026-12-28, a Mac's own web view (`WKWebView`) showed the page of an installed `LocalApp` with a PDF from `more_files` and one from bytes. Scrolling worked.
- When the pointer is over a PDF in an installed Mac app, WebKit shows four buttons (G0T110). Zoom out, zoom in and "Open in Preview" work by themselves. The save button does nothing unless the web view's `uiDelegate` has the method `_webView:saveDataToFile:suggestedFilename:mimeType:originatingURL:`, so the `Coordinator` in `Shell.swift` has it, and asks where the file goes, as for a `SaveButton`. With it, the button saved the PDF unchanged in a test app on macOS 27.0 on 2026-12-28. The method does not refuse a PDF in a `Frame` that shows another website, because the user still chooses in the dialog. Nobody has tried that case. Apple does not document this method. If a later macOS no longer calls it, the button does nothing again, and an app can offer a `SaveButton`.
- WebKit suggests the name "Unknown" for a PDF with a `blob:` address, so `Shell.swift` suggests the title of the app's page (`Page`). The copy that opens in Preview is still named "Unknown.pdf", because WebKit makes it by itself.
- Safari on an iPhone (iOS 27.0, in the simulator) shows only the first page, as a picture, whatever `#page=` says. The page says so there and on an iPad, and has a button that saves the PDF. That button is also in a browser that says, with `navigator.pdfViewerEnabled`, that it shows no PDFs.

### The page grid

Every card on a page covers whole columns of one grid, so that the left and right edges of cards line up from one row to the next (G0T82). The user chose this on 2026-12-17, after a page with a side panel showed the bottom of its last card about 55 pixels above the bottom of the panel. The page is cut into 12 columns of equal width that grow with the window, with the space between cards as the gap between columns. With a side panel, the panel covers the last 4 columns and the cards the first 8. Without one, the cards cover all 12. The user rejected rows of a fixed height: a card is as tall as its content needs.

An app still lists its cards in Python, one after the other, and `web/src/columns.ts` picks how many columns each card covers, from the width of the cards' part of the page as the browser measures it. A tuple of cards, which is one row, shares the columns as equally as whole columns allow, and the columns left over go to the first cards. For example, three cards on 12 columns get 4 each, and five cards on 12 get 3, 3, 2, 2 and 2. A `wide=True` card counts as 1.6 cards, the share of the row that it had before G0T82. So a wide card and a plain one get 7 and 5 of 12 columns (12 × 1.6 / 2.6 is 7.4).

A card must not get narrower than its minimum: 300 pixels for a `Section`, 440 for a wide one in a tuple, and 210 for a `Number`, all scaled with the text size, whose default is 14. When one card of a row would be narrower, the row splits into rows of two cards, each covering half the columns, and a card left alone at the end covers all of them. When even half is too narrow, each card covers all the columns, one card to a row. Beside a side panel, three cards would get 3, 3 and 2 of the 8 columns. But at the default page width and spacing, 2 columns there are at most about 155 pixels wide, so the first two cards cover 4 columns each and the third gets a row of its own across all 8. Three `Section` cards get the 3, 3, 2 split only once the user sets the page width to 180% or more and the window has room for the wider page. With the spacing `normal` or `roomy`, they need 190%. Three `Number` cards get the split from 130%, or from 140% with `normal` or `roomy`, because their minimum is smaller. The user chose to keep the minimums rather than squeeze the third card. For the same reason, a wide card and a plain one beside a side panel stand one under the other, as they did before G0T82, because the wide card needs more than 4 of the 8 columns.

A `Grid` of cards gives all its cards one width: the smallest number of columns that divides the row's columns (12 or 8) evenly and is still as wide as the widest minimum, or all the columns if none is. So a grid of numbers that showed 5 to a row before G0T82 now shows 4, at 3 columns each, because 5 does not divide 12.

Cards side by side share one row of the grid, so each is as tall as the tallest. On a page shorter than its side panel, the last card, or the last row of cards, grows down to the panel's bottom. When that last part is a `Grid` of cards, the extra height is shared among all of its rows, not given to the last one only.

On a phone, which here means a window at most 700 pixels wide, each `Section` covers the whole width, so the cards stand one under the next and the side panel comes below them. A `Number` in a tuple keeps a minimum of 140 pixels on a phone, so two small numbers can still share a row. On a wider window the side panel is sticky: it stays in view while the page scrolls.

`examples/grid.py` is an example app whose page shows the grid with a side panel, so that the grid can be seen in dreamland itself. On a window at least 1150 pixels wide, its first row has three `Number` cards: the first two share the row, and the third gets a row of its own across all 8 card columns while the page width setting is at its default of 100%. Below them, a card with one line of text and a card with three stand side by side and end level. The last card holds one line of text, so its content ends well above the side panel's bottom, and it grows down to that bottom. `uv run dreamland run examples/grid.py` serves the page and prints the address to open in a browser. `tests/test_page_grid.py` checks the columns and the heights on it.

### Times, durations and counts

Apps show a time, a length of time and a count the same way through three functions that dreamland exports. `clock(time, now)` gives "14:05" for a time of the same day as `now` and "2026-12-08 14:05" for another day, in the computer's time zone. Without `now` it compares with the present moment. A time without a zone counts as one of the computer's zone. A list of times reads more easily when today's have no date, and the date stays where it is needed. `duration(65)` gives "1:05", and hours appear only from one hour on, as in "1:00:00" or "25:00:00". A length below 0, or one that is not a number, raises a `ValueError`. `plural(1234, "token")` gives "1,234 tokens", and `plural(1, "token")` gives "1 token". The names are those of the apps' own helpers that they replace, so that an app changes only its import. They are functions and not parts, because the text goes into parts of every kind: a `Text`, a `Status`, a row of a `List`.

### Empty cards and quiet text

A `Section` or a `Panel` takes `empty`, a text that it shows, quietly, when it has no parts, as in `Section("Chats", *rows, empty="No chat yet.")`. Apps wrote the empty case by hand in several wordings, and each card had its own test of whether its list was empty. A `Table` has no `empty` of its own: a section shows its text in place of a table with no rows when the app writes `Table(...) if rows else None`, because a row that is None is left out. That settles the parked idea of `empty=` on a table without a second way of saying the same thing. `quiet(text)` is short for `Text(text, kind="quiet")`, which apps write more often than any other kind. It is a function and not a part, so that the page and `docs/parts.md` still have one `Text`.

### Errors that the user can copy

The error boxes that the browser code draws itself, such as "The app has stopped" or a file that cannot be read, also have a button "Copy", which copies the text of the box. Only the two boxes that say that a text was not copied have none, because they appear when a Copy button has just not helped.

`copyable(text)` gives an error and a button "Copy" beside it, as a tuple that is a row of its own or goes into a longer row, for an error that stays in a card, such as the reason why a download failed. `kind="warning"` makes it a warning. It is a function, like `quiet`, and not a part, because a `Text` and a `CopyButton` in a row already draw it. An empty text raises a ValueError, because the button would copy nothing. An app could not copy text from Python. G12T13 meant to add that, because one app ran `pbcopy` itself, but that app did so only because a message could not hold a `CopyButton`, which G12T9 changed. Copying from Python would also fail in Safari, which lets a page copy only while it handles the user's click, and the work of an `App` comes back from Pyodide later. On 2026-12-09 the user dropped copying without a tap for good: where an app needs an easy way to copy a text, it puts a `CopyButton` beside it.

### Ticks and crosses

`Link(..., mark="good")` ends a link with a green tick, and `mark="error"` with a red cross. `Bullets(..., mark=...)` puts the same mark in place of each dot, for the pros and the cons of a choice. The mark is drawn as a line in an SVG, because browsers do not centre an emoji such as ✅ in a label, and an emoji has no colour of the look. Before, a sidebar link with the note "✓" or "✅" turned into a tick. That rule went, so that a note is always the text that the app gave and a mark has one way of being said. One mark covers a whole list: pros and cons are two lists, and a list that mixes them would be harder to read.

### Rules that keep element_51's move possible (proposed)

- The library never depends on element_51.
- The messages between page and Python are the same whether Python runs in the
  page or on the computer.
- An app can bring its own parts, such as element_51's Rust and WebAssembly
  canvas. Nothing about themes or messages may assume that React draws a part.
- Dragging and typing stay in the browser, and Python hears of them afterwards.
- element_51 needs a new major version for the move, because its JSON themes
  stop working.

## Rejected approaches

- Notebooks that show the features step by step (2026-12-30): they would mostly repeat `docs/parts.md` and the tests, and they would run before every push. The user said no.
- Splitting `web/src/plot.tsx` into the chart and its menu (2026-12-30): both use the same settings and colours, almost half of the changes so far touched more than one region of the file, and `plot.tsx` would import seven files, more than the limit of five.
- Moving the table and the tree out of `web/src/parts.tsx` (2026-12-30): they draw other parts, so the new file and `parts.tsx` would import each other.
- Splitting `types.ts`, `app.py`, `Shell.swift` or `tools/screens/capture.py` only to get under 400 lines (2026-12-30): each holds one subject. A second file would add imports or, for `Shell.swift`, need a change in `project.py`.
- Widening a page by itself when its table does not fit (G0T111, 2026-12-28). The page's width would change when a row gets a longer text, and pages of apps that never asked would get wider. So the app asks with `wide=True` on the `Page`.
- Letting any text in the circle of a `Tree` break where the circle ends (2026-12-28). It broke "Complete" into "Complet" and "e", and a number cut in two reads as another number. So only the letters of a number get smaller.
- Only a limit on the height of the text of a `Question`, without a title that stays in place (2026-12-28). A long list, or two long texts, then still pushed the title out of view when the question opened.
- Parts that only get slightly lighter under the mouse, with quieter labels, as in the Mac app Linear. Also parts that rise a little, with more space in the cards, as in the to-do app Things 3. The user compared the three on 2026-12-27 and preferred the edge that lights up.
- A time limit of 5 minutes for each test, with pytest's `faulthandler_timeout` and `faulthandler_exit_on_timeout`. It would end the whole run and show where a test hangs, but it could also cut
  off a slow test on a busy Mac. On GitHub, every run ends after 45 minutes at the latest (`timeout-minutes` in `ci.yml`).
- Removing an app from `/Applications`, or stopping `dreamland install`, because the app's `Info.plist` cannot be read. The command leaves that app alone and names it. It stops only if that app is where the new one goes. macOS can read some
  files that Python's `plistlib` cannot, so the app may still work, and it may be another company's.
- Splitting the three examples of more than 400 lines, `examples/videos.py`, `examples/look.py` and `examples/gallery.py`: an example shows that an app is one Python file.
- Writing the TypeScript types of the parts with a script, from the Python classes: the browser tests already use every part, so they notice a field that differs, and the script would be one
  more thing to understand.
- Rust and WebAssembly for ordinary parts: the slow part is the browser updating
  the page.
- Drawing the whole UI as pixels, as some Python UI tools do.
- A picture's bytes as Base64 in the JSON of the page (G0T85): every redraw would send them again, to every tab, and
  a third larger.
- A hash such as SHA-256 as the key of a page's bytes (G0T85): Python would read all of them again at each redraw.
- SwiftUI with iCloud: an agent can check its work less quickly.
- Public web hosting, such as Cloudflare Pages: `localhost` is enough for now.
- A web page saved to the iPhone's home screen: it is free and never expires, but
  its files must be on a public web host.
- NiceGUI: it already does much of this, but element_51's examples ran into
  trouble with its themes and with mounting it (`ui.run_with` works once per
  process, mounted at `/`).
- Flet and BeeWare: considered and not chosen.
- Tauri to wrap the page as an app: it adds Rust code and downloads. On 2026-12-07 a Swift test program of 35 lines, which needs neither,
  ran the to-do app in a hidden web view on the Mac, and in two starts it was ready after 3.1 and 2.4 seconds.
- Building Python natively into the iPhone app: possible, but harder than
  Pyodide.
- Looks that imitate real materials (glass, metal, leather, wood).
- Stronger clay (a light and a dark edge inside each box): boxes grow
  out of the page instead.
- A bright, saturated violet for filled buttons: the colour is too strong.
- Lighter boxes.
- Other fonts for the built-in look, such as Futura, Optima, IBM Plex and Tahoma.
- Colour directions that were dropped: looks of one colour, sunset, gold accents,
  pastels, filled number cards, coloured top edges, and rainbow progress bars, titles
  and card edges, a ruby main button, tinted cards,
  looks in pink and cyan, a navy page, a pink main button, and one jewel per row.
- Small additions that no spec asks for:
    - Reloading the page by itself when the app's code changes: stopping and starting the command takes seconds.
    - Changing the order of the tasks by hand in the to-do app, which is only an example.

## Results

| Date | Goal | Result |
| --- | --- | --- |
| 2026-12-07 | phone-speed | Passed. Ten starts in Safari 26.5.2 on an iPhone: median 1.43 s, slowest 1.54 s, limit 5 s, none failed. App code for the phone stays Python. |
| 2026-12-07 | todo-browser | Passed. Tests in Chromium and WebKit check that tasks can be added, ticked, deleted and kept, that an empty task gives an error, and that the app's code names no colour or font. |
| 2026-12-07 | canvas | Passed. Tests in Chromium and WebKit check that the page shows two linked nodes, that the canvas takes the theme's colours, and that Python is told of each drag and new link. |
| 2026-12-07 | installed-apps | Passed. The app works on the Mac and on the iPhone. Ten starts on an iPhone took 1.22 s to 1.29 s, limit 5 s, none failed. |
| 2026-12-07 | local-python | Passed. The example app `examples/downloads.py` was tried on a Linux computer, through `ssh -L`, and as a Mac app. A pretend download went on while the window was closed, and the list was still there after a restart. No Python of the app ran on after it quit. |
| 2026-12-07 | data that cannot be read or saved | Passed. In the iPhone simulator, the to-do app shows an error and a "Try again" button each time: `docs/data_errors/`. |
| 2026-12-08 | restructure | Passed. Files over 400 lines went from 6 to 2, files that import more than five others from 2 to 0, and the most imports in one file from 9 to 5 (`uv run python tools/measure.py`). The code grew from 44 files with 10,979 lines to 65 with 11,387, and had no copied lines before or after. All 425 tests passed, and none of them changed. |
| 2026-12-27 | ui-design-pass, G16T1 | The spaces and letter sizes have names. Different values in the styles (`uv run python tools/styles.py`): 122 before, 92 after, with 12 letter sizes down to 5 and 26 spaces down to 5. All 43 screens changed by a few pixels, and none overflows. Accessibility mistakes 162 before and after, faint texts 4 before and after. Pictures: `~/.cache/dreamland/screens/baseline` and `g16t1` beside it. |
| 2026-12-27 | ui-design-pass, G16T2 | Accessibility mistakes: 162 before, 0 after. Faint texts: 4 before, 0 after. Only `quiz`, `gallery-files`, `gallery-texts` and `states-menu` had them, and only those changed. The numbered lines of code and the handles at the sides of a crop box are 24px high or wide, a button in a menu is called by the text that it shows, and the words on a marked line of code are darker in the light looks. Pictures: `~/.cache/dreamland/screens/g16t1` and `g16t2` beside it. |
| 2026-12-27 | ui-design-pass, G16T3 | Parts light up under the mouse, sink when pressed and are faint when turned off, and nothing moves for a user who wants less motion. New tests: 6, `under_the_mouse` in `tests/test_look.py`. Screens that changed: `states-hover`, `states-active`, `states-rows-hover`, `states-focus` and those with tabs. Accessibility mistakes 0 before and after. The CSS went from 60,242 to 63,684 bytes. Pictures: `~/.cache/dreamland/screens/baseline` and the folders `g16t3-*` beside it. |
| 2026-12-27 | ui-design-pass, G16T4 | Parts that look alike have one rule: the strip of buttons (`.strip`) in a page and in the menus of a plot, the heading of a group, the arrow of a dropdown, and the line under a title, which now fades as far in a card as at the top of a page. A chosen box has the colour of its card. Checkboxes and round choices are 40px apart, where they were 58px and 32px apart. Screens that changed: `states-controls`, `look`, every page with a card title, and the menus of a plot. Accessibility mistakes 0 before and after. Different raw values went from 103 to 101, and the CSS is 63,309 bytes. Pictures: `~/.cache/dreamland/screens/baseline` and `g16t4` beside it. |
| 2026-12-27 | ui-design-pass, G16T5 | The search box in the header of a page gets narrower, down to 120px, before a button goes to a second line. The labels in a row of number cards start at one height, where they started at 128 to 141px in `look-dark-1280`. The coloured square of a number card is 46px wide instead of 50px, and the picture in it has its first size again, 22px, after G16T1 had made it 18px. Screens that changed: `look`, `look-sidebar`, `look-message` and `look-question`. Accessibility mistakes 0 before and after. Pictures: `~/.cache/dreamland/screens/baseline` and `g16t5` beside it. |
| 2026-12-27 | ui-design-pass, G16T6 | Every screen with a line chart. Its letters are 12 pixels high in every window. Before, they grew with the chart, from about 9 pixels in `look-dark-375` to about 14 in `look-ivory-1920`. A mark under the chart that would touch the one before is left out. Accessibility mistakes in `look`, `progress` and `gallery-numbers`: 0 before and after. Pictures: `~/.cache/dreamland/screens/g16t5` and `g16t8`. |
| 2026-12-27 | ui-design-pass, G16T8 | Tables that are wider than their card have a shadow at each side where more columns wait. On the pictures: `progress` and `look` at 375 pixels. Accessibility mistakes 0 before and after. Pictures: `~/.cache/dreamland/screens/g16t5` and `g16t8`. |
| 2026-12-27 | ui-design-pass, G16T9 | In the folded sidebar, links without a picture that start with the same letter show a second one, the first in which they differ, so `reading_list` and `recipe_book` are "ra" and "rc". Only `progress` has such links. Accessibility mistakes 0 before and after. Pictures: `~/.cache/dreamland/screens/g16t5` and `g16t8`. |
| 2026-12-27 | ui-design-pass, G16T7 | The page keeps a place for a picture until it arrives, also in a `CropBox` and a `PaintBox`. Largest layout shift: `gallery-files` 0.44 before, 0 after, and `states-pictures` 0.64 before, 0 after. Accessibility mistakes 0 before and after. Once loaded, the pictures look the same. Pictures: `~/.cache/dreamland/screens/baseline` and `g16t7`. |
| 2026-12-27 | ui-design-pass, G16T10 | A `Button` has a line at its bottom while its function runs, from 0.3 seconds on, for an app in the page and on the computer. `tools/screens/states.py` has five such buttons on its page Waiting, so its pictures have one more card, and the screen `states-working` is new. The pictures of the to-do app and of `gallery-buttons` have not changed. Accessibility mistakes 0 before and after. Pictures: `~/.cache/dreamland/screens/g16t10-w`. |
| 2026-12-27 | ui-design-pass, G16 | All ten tasks together. Different raw values in the styles 122 before, 105 after: letter sizes 12 to 5, spaces 26 to 5, corners 5 to 5 and colours 31 to 31. Shadows went from 22 to 32, because each state under the mouse or pressed has one. Accessibility mistakes 162 to 0, faint texts 4 to 0, and the largest layout shift 0.64 to 0.07. `dreamland.js` grew from 353,566 to 356,066 bytes, which includes a fix of the number box from outside this goal, and `dreamland.css` from 57,415 to 65,235. The last pictures showed a fault that the tests had missed: a chosen box lost its colour while it was pressed. Pictures: `~/.cache/dreamland/screens/new`. |
| 2027-01-01 | restructure, G17 | The buttons, menus and error messages moved from `inputs.tsx` (617 lines) to `buttons.tsx`, and no function changed. Files over 400 lines went from 10 to 9, files that import more than five others from 6 to 5, and there were no copied lines before or after (`uv run --locked python tools/measure.py`, once, because the same code always gives the same numbers). Before is c85903e, after is 69e17bc. All 1,390 tests passed. |

## Gotchas

- At a page width of 50%, the side panel is about 151px wide with the default spacing. Nobody has judged how that looks.
- `end_program` has that name, and not `quit`, because `examples/videos.py` has its own `quit`.
- A test of pictures, live changes or painting can fail while another job keeps the Mac very busy (a load average of about 590 on 2026-12-26). Run it again alone before looking for a cause.
- When many Firefox tests fail close together on the Mac, look first for a crash report of Firefox in `~/Library/Logs/DiagnosticReports`. All tests of a pytest worker share one Firefox (`Shared` in `tests/browsers.py`), so after a crash each later Firefox test of that worker fails. On 2026-12-28 Firefox crashed on the day of a test run with more than 40 failures, but nobody has checked that it crashed during that run. A likely fix is to start the browser again when `is_connected()` is false. Reports named `ExcUserFault_com.apple.WebKit.Networking.Development` do not mean that a page failed.
- Firefox starts Python in the page slowly while other programs keep the Mac busy. On 2026-12-28 the to-do page took 3 to 6 seconds there, against 2 to 3 in the other browsers, but once 18.8. Up to 15 Firefox tests of `tests/test_frame.py` and `tests/test_todo.py` then failed in one run, because they waited at most 20 seconds. With a limit of 100 seconds, the same tests passed on `main` in each run, so the start is slow and does not hang. `TIMEOUT` in `tests/browsers.py` is 60 seconds since then (G0T104).
- The app counts a page's columns again one frame after the page gets a new width (`useArea` in `web/src/page.tsx`). A person never sees the old columns, but a test that measures the cards at once can. So wait for the new `span` in the card's `style` first, as `test_wider_page` does. A test that resizes the window waits for two frames after that, as `resize` in `tests/test_long_text.py` does. Without that wait, `test_number` failed in WebKit on Linux on 2026-12-28. There, after one change of the window, no frame came for at least 250 ms, so two cards still stood side by side in a window with room for one, and a number was .94 pixels too wide for its card.
- Two runs of `tools/screens/capture.py` without a change between them differ in about 3 of 360 pictures, because of a text cursor that blinks or a picture that still loads. The command always exits 0 when all pictures are taken, also when it counts mistakes, so read its numbers. On a busy Mac, the web server of a page can stop with "No buffer space available" while it sends a font. The tool then takes that picture again, and stops with an error after the third try.
- In a field of the type `str | bytes`, pydantic turns a text that the `str` side refuses into bytes. A wrong path of a
  `Picture` was then a picture of bytes, so `Content` in `parts/base.py` is strict.
- GitHub runs the tests on a Linux machine, without those that need a Mac and so without the coverage rule. This was chosen on 2026-12-07, because a Mac machine uses the free time about ten times as fast.
- On Linux, WebKit saves a file `my note.json` as `my_note.json`, and the font is narrower than on the Mac. `tests/test_files.py` and `tests/test_look.py` allow for this.
- GitHub's Linux lacks some fonts of the Mac, such as Monaco, and until 2026-12-09 the look's main font, so text can wrap differently there. The contrast tests in `tests/test_light.py` may then fail only on Linux, as it did for the note in a tree's circle. To see it on a Mac, set `--font` to Arial.
- On 2026-12-08 the simulator "iPhone 17" no longer showed its apps dark, for a reason that is not known, Apple's own Settings included, although `simctl ui <simulator> appearance` says `dark`. `testLook` in `tools/simulator/Tests.swift` failed there, and passed in a new simulator (`xcrun simctl create`).
- `ruff format` also formats the Python code in `docs/parts.md`. There the examples are indented less than in `examples/gallery.py`, so Ruff may join lines that it splits in `gallery.py`, and `test_parts_page.py` fails. A comma after the last argument of that call, in `gallery.py`, keeps the lines apart in both.
- The docs site builds with warnings as errors, so `docs/parts.md` and the docstrings must also suit Sphinx, not only GitHub. Code in backticks must not cross a line break in a docstring, and a link must not leave `docs/` (`../README.md` failed; the parts page links to the README on GitHub). The heading links such as `[Page](#page)` need `myst_heading_anchors`, and the `<img>` pictures need the MyST extension `html_image`, or Sphinx leaves them out of the site.
- Running the command in CONTRIBUTING.md that makes `docs/parts.md` again also draws the pictures again, and on 2026-12-10 four of them (Fold, Page, Question, Search) came out with other bytes although no part had changed. After a change in text only, put the committed pictures back with `git show HEAD:docs/gallery/<name>.png`.
- No automatic test covers the window of a `LocalApp`'s Mac app. After a change there, try it by hand: run `uv run dreamland install examples/downloads.py mac`, turn off any program that quits apps without windows (see the entry on it below), start a pretend download and close the window. No automatic test covers the look of a Mac window either. The look of the iPhone app was tested in a simulator.
  A click on the Dock icon must show the window again, with the download further on. After Command+Q, and after Force Quit, `pgrep -fl Downloads.app` must print nothing. The to-do app must still quit when its window is closed.
- To try a `LocalApp` on another computer, copy the repo to a temporary folder there and start the app. Then run `ssh -L 8051:localhost:8051 <the computer>` on the Mac and open `http://localhost:8051`.
- To learn whether a file holds a `LocalApp`, `dreamland run` imports it on the computer. So a mistake in the code of any app, the to-do app included, shows in the terminal instead of on the page, and the code at the top level of its file also runs outside the browser, as `dreamland install` already does.
- Some Mac programs quit an app soon after its last window closes. This also stops an app that inherits from `LocalApp`, unless that program has a list of exceptions and the app is on it. Hiding the window (`orderOut`) instead of closing it does not
  help, and neither does hiding the app (`NSApp.hide`), because a window manager may show it again at once.
- The Mac app of a `LocalApp` uses the standard library of the Python that uv installed under `~/.local/share/uv/python`. If that Python is uninstalled, the app cannot start, so install the app again.
- `uv sync` makes `bin/python` a link to a file outside the app, which makes `codesign --verify --strict` fail. So `install.py` copies the program itself.
- uv keeps a built copy of a package that is a folder on this computer, such as dreamland, and does not notice when its code changes. So `install.py` names each such package with `--reinstall-package`.
- For some damaged files, `plistlib.loads` raises `ExpatError`, `AttributeError`, `LookupError` or `RecursionError`, where its other errors are a `ValueError`. So `outside.py` turns all of them into a `ValueError`.
- In Python 3.13, `Path.exists()` raises `PermissionError` for a file in a folder that the user may not open. So `_is_unreadable` in `install.py` goes by the error of `read_bytes()` instead.
- Python stops with the app's window program, also after a crash or Force Quit, because `window.py` looks every half second whether it got a new parent process.
- A plot whose lines change gets a new uPlot chart, and between the old chart and the new one its box has no height. In WebKit, a page that is scrolled to its end then moves up by the plot's height (298 px in `test_new_line_keeps_scroll`), and it stays there. Chromium keeps its place. So `PlotView` in `web/src/plot.tsx` gives the box the old height as its `min-height` until the new chart is in. With `offsetHeight`, which drops the fraction of a pixel, the page still moved by 1 px.
- uPlot calls an axis's `values` formatter with `null` for a tick that should have no
  label, such as most of those on a log axis, although its types say `number`.
  Formatting `null` as a number printed 0 for each, a column of zeros. uPlot also
  turns each series' `stroke` into a function, so the legend cannot read the colour
  back, and `plot.tsx` copies the colours of the legend's marks before uPlot does that.
- uPlot lays out a chart after `new uPlot()` has returned. So the figure for a paper
  reads the chart in uPlot's `draw` hook. Read straight after `new uPlot()`, the
  canvas was 300 by 150 pixels, the size of one that has not been sized yet. The figure
  also reads the ticks from `_splits` and `_values`, fields of each axis that uPlot's
  types leave out, so a new version of uPlot may move them.
- A browser may draw an SVG picture at the size that the SVG gives and then stretch
  it. So the PNG is drawn from a copy of the SVG whose size is given in pixels, not in
  millimetres.
- A Playwright screenshot with `clip` leaves out what is below the window. So
  `tests/parts_page.py` passes `full_page=True` with its clip, for every part but
  `Frame`. The plot at the end of the Numbers card in `examples/gallery.py` needed it.
- A browser opens at most six connections to one server, and each live stream of a `LocalApp` is one. So `listen` in `web/src/computer.ts` closes the stream of a tab that
  nobody sees, and opens it again later. Without this, a seventh tab would never load.
- While a tab waits for the answer to a click, it holds back the pages that come by themselves (`runOnComputer` in `web/src/main.tsx`). Otherwise a `Frame` would get its own change back
  as a new text. If the app changed between the last page that the tab showed and a frame's message, the answer to the message holds two pages: the one before the message and the one after it.
  If the first has a new text for the frame, the frame gets the newest text once all its messages have their answers. The same holds if a click changes the text while the
  frame waits for an answer, and if the app refuses one of several messages. A text that came earlier would undo, in the frame, what its other messages ask for.
- While the user holds the mouse button down, for at most a second, a tab of a `LocalApp` draws no new page (`press` in `web/src/main.tsx`). A press on a button also leaves the text box that the user typed in.
  That sends the text to the app, whose answer could move the button before the user let go, and the browser then saw no click. This happened in an app that downloads videos. An app whose Python is in the page still draws at once, because its calls hold only for the newest page.
- A browser may draw a menu that has just opened before it calls `onToggle`. Firefox did so, and the menu of looks showed for a moment at the wrong place. So `PopupView` in `web/src/buttons.tsx` places a menu in `onBeforeToggle`, when the menu is still closed and has no size, and therefore displays it for as long as it measures it.
- When Tab moves the focus to a part that a message covers, Firefox and WebKit do not scroll, because the part is inside the window. So `MessagesView` scrolls to such a part itself when the focus moves. Firefox may also scroll to the focus a moment later, so a test that checks where the page is gives the focus with `preventScroll`.
- On the iPhone, the keyboard covers the bottom of the page, where the messages are, so an error and its Dismiss button were out of sight. The fix in
  `src/dreamland/shell/Shell.swift` is `ignoresSafeArea(.container)` instead of `ignoresSafeArea()`: the page then ends above the keyboard.
- An installed app's name is the title of its first page, and its identifier comes from the name of its Python file
  (`area51.dreamland.todo`). If that file is renamed, the app becomes a new app without the old data. A test
  must use a copy of the app's file under another name, because it would share the data of the installed app.
  If the title changes, the next install on the Mac stops until you delete the app with the old name from `/Applications`, because both would use the same data.
- `bundle.build` links to Pyodide's folder, and Xcode would copy the link into the app. So `install.prepare` copies the files.
- To time a start on the iPhone, run `xcrun devicectl device process launch --console --terminate-existing --device <its udid> area51.dreamland.todo`
  with the iPhone connected and unlocked. It prints `dreamland: started after <n> ms`, and goes on until Control+C.
- After a new sign-in in Xcode, `dreamland install FILE iphone` may still find no developer team. On 2026-12-07 Xcode's saved settings listed the team only some minutes later. Wait and run the command again.
- `dreamland install FILE iphone` fails while the iPhone is locked. Xcode then says "Timed out waiting for all destinations" and "needs to be unlocked" (2027-01-01). Unlock the iPhone and run the command again. `xcrun devicectl device info lockState --device <its udid>` says `passcodeRequired: true` while it is locked.
- An icon has no rounded corners and no see-through parts, because iOS and macOS cut the corners themselves.
- To see in the simulator what an app does when it cannot read or save its data, install a test copy there and ask `xcrun simctl get_app_container "iPhone 17" <the app's identifier> data` for its folder.
  The data is in `Library/Application Support/<the app's identifier>/data.json` there. Put half a JSON text in it, or delete it and make its folder read-only with `chmod 500`. Then start the app with `xcrun simctl launch`.
- The simulator keeps an app's data between runs, so `tools/simulator/test.py` uninstalls its app first.
- Until 2026-12-09, element_51's built canvas ran unchanged in a frame, with a script that replaced `window.WebSocket` inside it. How its messages look (`Snapshot`, `Ack`, `Reject`, `RunResult`) is in this file's Gotchas in the commit before the one that `git log --diff-filter=D -- examples/graph.py` finds, and belongs in element_51's repo once it uses dreamland.
- After a new version of Playwright, get its browsers with the command in CONTRIBUTING.md, which sets `PLAYWRIGHT_SKIP_BROWSER_GC=1`. All projects on the Mac keep their browsers in one folder. Without the variable, the command deletes
  the browsers of every project that did not run `playwright install` itself. That happened on 2026-12-08. A Linux machine needs Firefox too before it runs the tests outside the GitHub workflow, and `--with-deps` in the same command also installs the system libraries, which needs `sudo`.
- Playwright's Firefox opens no file picker for some clicks when a test picks several files in a row, and `expect_file_chooser` then waits until its time is up. On 2026-12-27 it also happened in a page without dreamland, in 10 of 61 pages with up to 20 quick picks each, while Chromium opened all of 1,048. The page did get the click. So a test opens the picker with the button once, and gives further files to the input with `set_input_files`.
- A test that passes in Playwright's Firefox does not prove that the user's own Firefox works. On 2026-12-10 the user's tab froze on CSV in a plot's save menu. A try in Playwright's Firefox 159 did not make it happen. The freeze went away once the save menu was built anew, and its cause was not found.
- The handle of a slider needs two rules in the stylesheet, `::-webkit-slider-thumb` for Chrome and Safari and `::-moz-range-thumb` for Firefox. A browser drops a whole rule if its selector holds a part that it does not know, so one rule cannot serve both.
- The fixtures `port` in `tests/test_start.py` and `note` in `tests/test_live.py` get a free port from `server.for_files(folder, 0)`, which looks for one that is free at both addresses of an app, 127.0.0.1 and ::1. A socket that looks only at 127.0.0.1 can return a port that another program has at ::1, and the app then fails with "Address already in use". `test_free_port[command]` failed with that error once on 2026-12-27, when the fixture `port` still looked only at 127.0.0.1. On 2026-12-28 a script took 20 ports at ::1 and asked for a free port at 127.0.0.1 until the ports began again. It was given each of the 20.
- A shell script makes a program that it starts with `&` ignore Control+C (SIGINT), and every program started from that one ignores it too. So when a script started the tests with `&`, `test_app` in `tests/test_package.py` sent SIGINT to its app, the app ignored it, and the test waited for ever (G0T76). The fixture `heeds_control_c` there gives the test process a handler for SIGINT. A program that is started while there is a handler does not ignore the signal. Nobody has shown that the hangs of `test_app` on 2026-12-11 had this cause too. In those, the test waited on `readline()` for the app's first line, before any Control+C, also when it ran alone, and each hang left a process `dreamland run pytest_hello.py` behind. The test now stops the app after 120 seconds and fails, a limit that Claude added.
- `test_two_apps` in `tests/test_start.py` hung on 2026-12-08, in a CI run. It runs two apps at once, each with the test helper `running`, which must stop the server of its own app. An app's server listens at 127.0.0.1 and at ::1 (`_Server` in `server.py`), and ::1 can answer first.
  The test took that answer as a sign that the first app had started. So the helper of the second app could get the first app's server, stop it, and wait for ever for its own. `running` now waits for its own server before the test goes on.
- In a test, a held request (Playwright's `page.route` with a handler that never answers) made Chromium fail in 3 of
  9 runs with "Failed to fetch dynamically imported module", for `pyodide.asm.mjs`. The cause is not known. A listening port that never
  answers holds a request without this: 20 of 20 runs passed (`test_early_message` in `tests/test_frame.py`).
- `test_typing[Note on b-webkit]` in `tests/test_live.py` failed once in a full run on 2026-12-07, while the Mac was busy. The cause is not known: it then passed 20 of 20 runs with 12 busy loops on 8 cores.
- `test_typing[webkit]` in `tests/test_keys.py` failed once in a full run on 2026-12-07, at `tab.goto(url)` in `tests/browsers.py`, so its page never loaded. The cause is not known: the full run before it passed, and so did the 26 tests of that file right after it.
- `test_box[chromium]` in `tests/test_keys.py` failed once in a full run on 2026-12-07, also at `tab.goto(url)`, with `ERR_CONNECTION_RESET`. The cause is not known, and it passed four times after that. The short queue of the web server (G0T50, below) does not explain it, because the page's own address is the first one that the browser asks a new server for.
- `test_example_downloads[webkit]` in `tests/test_download_page.py` failed twice on GitHub on 2026-12-07, waiting for the button Retry. The likely cause, which a click timed by hand reproduced on the Mac: after Resume, a button Pause appears and moves Cancel, and a click on Cancel at that moment is lost. The test now waits for Pause before it clicks Cancel. In the example itself, a person's click can still be lost this way.
- `test_example_presets[webkit]` in `tests/test_download_page.py` failed in two full runs on 2026-12-08, while the Mac was busy: after a click on "Rename it", the preset kept its old name. It passed 8 of 8 runs right after the first failure, and 12 of 12 after the second. The likely cause, shown on 2026-12-09 but not in the failing test itself: a text box learns of typing only from the event `input`. When the page drew an answer after the typing but before that event, `TextBoxView` in `web/src/inputs.tsx` put the app's old text back, so Python got the old text, and a person could lose what they typed too. `TextBoxView` now remembers the text that the box last showed or sent, and leaves the box alone while it holds another. `test_typed_before_its_event` in `tests/test_live.py` sets the box's text without the event, makes the app draw, and fails with the old code ("Old" in place of "Ours"). Until 2026-12-27 the number boxes, `NumberBoxView` and the ones in the menu of looks, had the same fault: React wrote the old number over the new one, then saw no change at the event and dropped it. In WebKit, a number typed while the answer to a stroke on a `PaintBox` arrived was lost in 3 of 886 tries. `useBoxText` in `web/src/inputs.tsx` now writes the number in place of React's `value`. `test_number_before_its_event` checks both kinds of box.
- A proposed bug did not show on 2026-12-09, and the user dropped it. The graph example's "Run" button in the Silver look was white on element_51's indigo (#5e6ad2) in Chromium, which reads well. That example was deleted later the same day.
- A short page beside a side panel had a gap under its header (fixed 2026-12-09, G0T56). It did not show in `docs/gallery/Page.png`, which is drawn at a height that fits the content, but it did on the gallery's Books page in a window 1400 by 800: about 210 pixels. A page with a sidebar is as tall as the window, and `main.beside` is a grid with two rows (the header, then the cards). Without `align-content: start` the browser stretched both rows to fill the window, so a short page got the space under its header. `test_short_page_beside` in `tests/test_side_panel.py` checks it.
- Two tests read the cards before the page had counted its columns again (see the entry on `useArea` above). In WebKit, `tests/test_grid.py` did so, while Chromium happened to pass. `test_example` in `tests/test_look.py` did so in both browsers until 2026-12-25, and failed only when the Mac was busy. Such a test waits for the new layout, as `ONE_COLUMN` there does. A run with `-k "not webkit"` hid this, so run the full suite before a merge.
- A new spacing makes the page count its columns again too, just as a new width does (see the entry before this one). `test_last_of_three` in `tests/test_odd_values.py` changed both and measured the last card at once, so it failed now and then while the Mac was busy. On 2027-01-01 the card was 352 pixels wide on a page of 328: the page still had its 12 columns, and their 11 gaps of 32 pixels are 352 pixels wide. Right after the page gets narrow, the card can also be too narrow, because the three cards still stand side by side as in the wide window. The test now waits for two frames (`DRAWN` in `tests/browsers.py`), and then repeats its measurement until the widths agree. Without the two frames, it could pass too early: in a window of 390 pixels the 12 columns still fit, so the last card already fills its row before the page counts again, and a count that then made it too narrow went unseen.
- A function that a test gives to Playwright's `wait_for_function` must not be `async`. On 2027-01-01 such a function ended the wait at once, whatever it returned, so the test passed on a broken page.
- `tests/test_theme.py` checks that the theme sets every CSS variable that the look reads with `var(--name)`. A variable that only the page's TypeScript sets, such as the `--columns` that the first version of the page grid put on `.cards`, fails it. Set such a value as a style property from TypeScript instead, as `page.tsx` does with `gridTemplateColumns`.
- Two more WebKit tests failed on the Mac on 2026-12-08, each once in a full run while the Mac was busy. `test_example_choices[webkit]` in `tests/test_download_page.py` waited 30 seconds for `--no-playlist` after typing in the search box. Alone, it failed in 1 of 5 rounds, and in none of 12 later ones. `test_frame_background[webkit]` in `tests/test_frame.py` showed "TypeError: Importing a module script failed." and passed 8 of 8 rounds alone. The cause of the failure of `test_example_choices` is not known. That of `test_frame_background` is very likely the short queue of the web server (G0T50, next entry). On 2026-12-09, `test_early_message[webkit]` in `tests/test_frame.py` and `test_damaged_data[webkit]` in `tests/test_todo.py` showed that same error in one full run, and in another one `test_missed_change[webkit]` in `tests/test_todo.py` waited 20 seconds for the page to load. All three passed alone.
- These tests failed in a full run on a busy Mac and passed alone afterwards, and nobody found a cause: `test_reconnect_damaged[webkit]` (2026-12-10) and `test_reconnect[chromium]` in `tests/test_live.py`, `test_keep[firefox]`, `test_start[firefox]` and `test_two_tabs[webkit]` in `tests/test_todo.py`, `test_installed[firefox]` in `tests/test_store.py`, `test_early_message[firefox]` in `tests/test_frame.py`, `test_photo_example[firefox]` in `tests/test_files.py`, `test_lines[firefox]` in `tests/test_choose.py` (all on 2026-12-28), and `test_quick_clicks[firefox]` in `tests/test_local.py` (2026-12-29). In most of them, the wait for a page ran out. The cause may be the short queue of the web server (G0T50), but nobody has shown that. `test_moved_app` in `tests/test_start.py` once found its port in use. In `test_double_click[firefox]` in `tests/test_todo.py` the second click once counted as a click of its own. With 600 ms between press and release, the test fails in the same way in all three browsers, so the likely cause is that Firefox took more than the 500 ms of `QUICK` in `web/src/rows.ts` between them.
- No test covers a press on Look up with an empty box while an earlier lookup still runs, which stops the loading sign in `examples/videos.py`.
- All copies of an app at one address share their settings and their data, because the browser keeps both by address and app name. On 2026-12-29 a to-do app from PyPI opened with very small letters at `http://localhost:8051`, very likely because the browser still had the text size of an earlier run. Nobody read the browser's storage to confirm it. A private window shows the defaults.
- Python's web servers let five new connections wait until the server takes them. While five wait, macOS resets each further connection at once. When Python starts in the page, the browser asks for more than five files at the same time. So a page could lack a file while the program behind it was busy, and it then showed "TypeError: Importing a module script failed." or "TypeError: Load failed" in WebKit, or "TypeError: error loading dynamically imported module" in Firefox, or it waited without end, because `loadPyodide` does not report every file that is missing. This is very likely why WebKit did not load a test's page in full runs since 2026-12-08 (G0T50). Nobody has seen a connection being reset in one of those runs. On 2026-12-29 the to-do page was loaded from a server that waited 5 ms before it took each connection. A busy thread of Python can hold up the other threads for that long. WebKit failed 6 times out of 6, Firefox 5 out of 6 and Chromium never, with the errors above. With `QUEUE = 128` in `server.py`, which is the most that macOS allows by default (`sysctl kern.ipc.somaxconn`), all three loaded it 10 times out of 10, also at 20 ms. `test_many_connections` in `tests/test_local.py` opens 20 connections before the server takes any. With one thread that only computes in the server's program, in place of the 5 ms, WebKit failed 6 times out of 8 with the queue of five, and Firefox 2 out of 8. With 128, both loaded it 8 times out of 8. An earlier try with both queue lengths, on 2026-12-09, found no difference. The likely reason is that nothing held up its server.
- `mkdir` with a mode leaves the mode of a folder that already exists, often 0755. So `start.hold` sets an app's data folder to 0700 each time it starts, and a folder made before G12T14 becomes private too (G0T52).
- The test browsers draw no scrollbar, so no test covers that a menu stays clear of it. `PopupView` in `web/src/buttons.tsx` places a menu within `document.documentElement.clientWidth`, which leaves the scrollbar out (G0T51). Check it by hand in a window that scrolls.
- A test that waits in a loop, and whose loop body runs only when the app is slower than the browser, makes the coverage depend on timing: one full run reached 99.96% (G0T57). Wait for a visible result with `expect(...).to_be_visible()` instead.
- A number box gives the app its number 300 ms after the user last let go of an arrow, and an arrow that is held goes on after 400 ms (`web/src/inputs.tsx`). A busy computer can take longer than that between two actions of a test, and the app then hears a number too many. So the tests of the number box stop the page's clock (`stop_clock` in `tests/browsers.py`) and move it with `run_for`. They move it by 200 ms between two presses, to check that each press starts the wait again. The page of an app whose Python runs on the computer shows no new content while the mouse or a finger is down, and a timer tells it that the press has ended (`letGo` in `web/src/main.tsx`). So after a click with the clock stopped, a test must call `run_for` or `resume` before it waits for what the app shows next. To see such a fault without a busy Mac, pass `slow_mo=350` to `launch` in `tests/browsers.py` for one run, which makes Playwright wait 350 ms at each step.
- A tab of a `LocalApp` holds new content back for at most a second while the mouse button is down, and a busy computer can stretch a short press of a test beyond that. The page then draws, the button moves away from under the mouse, and the browser gives the click to the nearest element that holds both the button and what is now under the mouse, so the button gets no click. `test_press[False-firefox]` in `tests/test_live.py` lost its press in two full test runs on the Mac, on 2026-12-28 and 2026-12-29, which logged no events. The same loss was then made to happen on Linux under load, with a log: in each lost press the page drew more than a second after the button went down and before it came up. So `test_press` stops the page's clock and moves it by 900 ms while it holds the button (G0T127). A user who holds a button for longer than a second while the page changes can still lose that press. `test_long_press` checks that the page waits no longer than that.
- The app drops a second Enter only within 500 ms of the first (`QUICK` in `web/src/rows.ts`), and a busy computer can take longer than that between two presses of a test. So the tests of a second Enter give the presses pretend times (`set_times` in `tests/test_look.py`): that time stands still, passes 400 ms before a quick press (`press_again`) and 600 ms in `hold`. So a computer of any speed gives the same result, and a `QUICK` below 400 still fails the tests.
- The page reads each picked file in the background (`open` in `web/src/buttons.tsx`), and a small one can be ready before a large one that the user picked first. So each file waits until those before it have reached the app or been refused (G0T114). A file that takes long to read therefore holds up the files that the user picks after it with the same button. A file is dropped if its button has left the page by the time that it is ready.
- No test presses a real Option key. The tests of shortcuts with Alt imitate what a Mac reports for it.
- The buttons that copy a text, and save and open a file, were never tried in an installed Mac app, only in browsers and the iPhone simulator. To try them, install `examples/note.py`.
- Left out of look 237, because no app needs them: a link inside a text, and bold coloured words in a message.
- A browser puts a white background behind a frame if the page is dark and the page inside the frame
  does not say that it is dark too. So the CSS gives every `iframe` the rule `color-scheme: normal`.
- A message that is posted to a frame before the page inside it listens is lost. So `Frame` sends its
  text each time that the frame has loaded, and the script inside must listen by then.
- Coverage loses count of the lines after a call to Playwright's sync API, and then reports
  tested lines as missed. Use the async API.
- A browser works only in the event loop that started it, and the tests share their browsers. So a browser test calls `shared.run` of `tests/browsers.py`, never `asyncio.run`.
- When the last route that a Playwright test set with `times=1` has run out, Playwright stops intercepting requests, and may do so only after the test has set the next route, which then never runs. In `tests/test_frame_messages.py` a route without `times` prevents this. Without it, `test_background[chromium]` failed in about 1 of 20 runs.
- Coverage misses the body of a loop that waits for something if the thing is there at once. So `first_reply` in `tests/test_start.py` and `ended` in `tests/test_live.py` wait without such a loop.
- The `.gitignore` ignores every folder named `parts`, `lib`,
  `build` or `dist`, so code in such a folder never reaches git. The exception is `src/dreamland/parts/`, which a line under `### DREAMLAND` lets through.
- The line of `.gitignore` that starts with `Icon[` has a carriage return between its brackets. Python's `read_text()` turns it into a line break, and after `write_text()` the line is broken in two. A script that changes this file must pass `newline=""` to both. No test checks this line, because a broken line does little harm.
- `loadPyodide` never finishes, and throws nothing, when Pyodide's `.wasm` file does
  not load. The error reaches the page's `unhandledrejection` event only sometimes: in
  WebKit, about half of the tries left the page blank. So the page also downloads that file
  itself, to notice a failure. `experiments/phone_speed` still relies on the event.
- A contrast check that reads a part's background colour misses buttons filled
  with a colour fade, so `tests/contrast.py` reads what is behind a text from two screenshots, with and without the text.
  It measures only text that is on the screen and not disabled, and not the text in a frame, a canvas or CSS `content`.
  The marks on ticked controls are not text either, so look at screenshots
  too. One look had a gold tick on gold.
- In CSS, a plain colour is allowed only in the last layer of `background`. So in
  `docs/looks.html`, the card and button fills `--pg` and `--bf` must be fades,
  even of one colour, or the whole rule is ignored.
- A large gap between the 12 grid columns of `docs/looks.html` makes the page too
  wide for the iPhone. Set it only on wider screens.
- The accent of a card that shows status labels must not look like the error or the
  waiting colour. A ruby accent made "Running" look like an error.
- When a part moves away from under a held mouse, the press then lies on what was below it. If that is an `<img>`, the
  browser starts to drag the picture itself (`dragstart`). On 2026-12-26 this crashed the page in Playwright's WebKit on
  Linux. The next mouse call of the test then waited forever, and no log named the test. So `CropBoxView` in
  `web/src/crop.tsx` cancels `dragstart`. To find such a test, run pytest with `-v` and look for a test that has no
  `PASSED` line.
- `to_have_js_property`, the check of a JavaScript property in Playwright, crashed the page in Playwright's Firefox each
  time that a test used it on the row of three spacing buttons in the menu (2026-12-28). The same check works on `<img>` elements in other
  tests, and the cause is unknown. `evaluate` reads the same property without a crash, so `test_spacing_phone` uses that.
- For a card that seems to grow out of the page, fill it with the colour of the page and move each shadow almost as far as it is
  blurred, so that the shadow is strongest at the card's edge. In the example
  picture (`docs/picture.html`), the light at the top left is about 15 of 255 steps brighter than the page, the dark at the
  bottom right takes away half of the page's brightness or more, and both fade within about 16px. Leave a gap in which both
  can fade: in one look, since dropped, the light ran into the next card's black shadow, which looked janky.
- An outline of 1.5px is drawn 1px wide on some sides of a card and 2px on others. Use whole pixels.
- A left border that is thicker than the other borders bends or slants at its ends. Draw
  a coloured stripe as a bar of its own.
- `localhost` on the iPhone is the iPhone itself. To open a page that the Mac
  serves, use the Mac's network address.
- element_51 turned down a JavaScript framework earlier, to avoid npm and a
  second language. Shipping the React parts ready-built is the answer to that.
- A date box with half a date in it has the value "", the same as an empty box, so React sees no change when a script empties it. WebKit also keeps the half when a script sets the value to "" again. So
  `DateBoxView` in `web/src/date.tsx` first sets another date. Firefox does not report that half a date is there: `validity.badInput` is false (2026-12-28).
- Safari on an iPhone gives a date box a width of its own when the CSS sets a width in percent, and adds the padding to it. Two fields side by side then overlap. A width in pixels turns this off, so `5-inputs.css`
  sets one (seen in the simulator with iOS 27.0, 2026-12-28). No test sees this, because Playwright's WebKit lays the box out as Safari on a Mac does.
- `dispatch_event("input")` of Playwright crashed the page in Playwright's Firefox each time on a date box whose value the test had set with the browser's own setter (2026-12-28). The same event sent
  with `evaluate` works, so `tests/test_dates.py` uses that.
- Playwright's Firefox, and the headless Chromium that the tests use, have no PDF viewer. So `tests/test_pdf.py` sets `navigator.pdfViewerEnabled` itself, and of these tests, only the one for WebKit on the Mac sees a drawn page of a PDF.
