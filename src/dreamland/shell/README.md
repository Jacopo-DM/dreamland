# The window of an installed app

`Shell.swift` is the program that runs when the user opens an app that `dreamland install` put on the Mac or the iPhone. It shows the app's web page in a window and keeps the app's data in a file. For a `LocalApp`, which is an app whose Python runs on the Mac and not inside the web page, it also starts Python, and then Python keeps the data.

The program assumes that `install.py` has put the web page, or the Python code of a `LocalApp`, into the app. The section "Where languages and programs meet" of `CODEMAP.md`, in the root of the repo, lists what it exchanges with the web page and with Python. `project.py`, which writes the files of the Xcode project, copies only `Shell.swift`. So a second Swift file needs a change in `project.py`.

The program must never depend on one particular app, because all apps share it. It uses only Apple's own frameworks, and no other Swift package.
