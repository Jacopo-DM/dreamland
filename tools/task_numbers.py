"""Check the task numbers at the end of commit titles, before a push.

pre-commit runs it. By hand: uv run python tools/task_numbers.py

A title such as "fix the slider (G0T8)" names a task of PLAN.md. That file is
not in this repository, so a clone without it has nothing to check. A push
stops when PLAN.md does not know the number, or when the title shares no word
with the text of the task. The second is a guess: it misses about 4 in 10
wrong numbers, so the check also prints the name of each task.
"""

import os
import re
import sys
from pathlib import Path
from subprocess import (  # ruff: ignore[suspicious-subprocess-import]
    PIPE,
    run,
)

from pydantic import BaseModel, ConfigDict, Field
from rich.console import Console
from rich.traceback import install

install(show_locals=False)
console = Console(highlight=False, markup=False, soft_wrap=True)
print = console.print  # ruff: ignore[builtin-variable-shadowing]

TITLE = re.compile(r"(.*)\((G\d+T\d+(?:, G\d+T\d+)*)\)")
TASK = re.compile(r"^- (G\d+T\d+) (.*(?:\n  .*)*)", re.MULTILINE)
CLOSED = re.compile(r"\bclosed\s+((?:G\d+[ST]\d+|to|and|[,\s])+)")
RANGE = re.compile(r"(G\d+T)(\d+)(?:\s+to\s+\1(\d+))?")
# Words that say nothing about which task a text belongs to.
COMMON = set(
    re.findall(
        r"\w+",
        "about add after all also and any approved are been before but can"
        " check checks cost does done each file files first fix for from"
        " guess has have hour hours into its keep line lines make makes more"
        " new not note now one only other out priority proposed risk same"
        " say set show so status task tasks test tests than that the them"
        " then they this two use user uses wait was when which while who why"
        " will with",
    )
)


class Push(BaseModel):
    """What pre-commit says about a push, among all environment variables."""

    # extra="ignore" because the environment holds many variables that a push
    # does not name.
    model_config = ConfigDict(frozen=True, extra="ignore")

    start: str | None = Field(default=None, alias="PRE_COMMIT_FROM_REF")
    end: str = Field(default="HEAD", alias="PRE_COMMIT_TO_REF")


def git(folder: Path, *command: str) -> str:
    # git gives a hook variables that point at the repository of the push, and
    # they would also win in the folder of PLAN.md.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    done = run(  # ruff: ignore[subprocess-without-shell-equals-true]
        ["git", *command],  # ruff: ignore[start-process-with-partial-path]
        cwd=folder,
        env=env,
        check=True,
        stdout=PIPE,
        encoding="utf-8",
    )
    return done.stdout


def words(text: str) -> set[str]:
    # Find the words that can tell two tasks apart, without their endings.
    found = set(re.findall(r"[a-z]{3,}", text.lower())) - COMMON
    short = {re.sub(r"(?<=...)(?:ing|ed|es|e|s)$", "", w) for w in found}
    return short - COMMON


def closed(plan: str) -> set[str]:
    # List the tasks of which the plan keeps only the number.
    return {
        f"{goal}{number}"
        for numbers in CLOSED.findall(plan)
        for goal, first, last in RANGE.findall(numbers)
        for number in range(int(first), int(last or first) + 1)
    }


def tasks_in(plan: str) -> dict[str, str]:
    # Find the text of each task, by its number.
    return dict(TASK.findall(plan))


def old_text(plan: Path, task: str) -> str:
    # Find the last text of a closed task, or "" if git never held it.
    last = git(
        plan.parent,
        "log",
        "-1",
        "--format=%H %P",
        f"-G^- {task} ",
        "--",
        plan.name,
    )
    # The commit that took the text out no longer has it, but its parent does.
    for commit in last.split():
        text = git(plan.parent, "show", f"{commit}:./{plan.name}")
        if about := tasks_in(text).get(task):
            return about
    return ""


def pushed_titles() -> list[str]:
    # List the ID and the title of each commit that no remote has yet.
    # pre-commit names no commits when a push sends the first commit too.
    push = Push.model_validate(dict(os.environ))
    commits = [push.end, f"^{push.start}"] if push.start else [push.end]
    log = git(
        Path.cwd(), "log", "--format=%h %s", *commits, "--not", "--remotes"
    )
    return log.splitlines()


def judge(title: str, about: str | None) -> tuple[bool, str]:
    # Say if a title fits the text of its task, and what to print.
    if about is None:
        return False, "PLAN.md has no such task."
    name = about.partition("\n")[0]
    if not name:
        return True, "(PLAN.md has only its number, and git not its text)"
    # A title of common words only, such as "add more tests", tells nothing.
    if not (said := words(title)) or said & words(about):
        return True, name
    return False, f"the title shares no word with the task: {name}"


def main() -> int:
    shared = git(
        Path.cwd(), "rev-parse", "--path-format=absolute", "--git-common-dir"
    )
    link = Path(shared.strip()).parent / "PLAN.md"
    if not (link.exists() or link.is_symlink()):
        print("There is no PLAN.md here, so no task number was checked.")
        return 0
    plan = link.resolve(strict=True)
    text = plan.read_text(encoding="utf-8")
    tasks = tasks_in(text)
    old = closed(text)
    stopped = False
    for line in pushed_titles():
        if not (match := TITLE.fullmatch(line.partition(" ")[2])):
            continue
        for task in match[2].split(", "):
            if task in old and task not in tasks:
                tasks[task] = old_text(plan, task)
            fits, reason = judge(match[1], tasks.get(task))
            print(f"{'' if fits else 'WRONG? '}{line}\n    {task}: {reason}")
            stopped = stopped or not fits
    if stopped:
        print(
            "\nThe push was stopped. Correct the number in the title, or add"
            " the task to PLAN.md.\nIf each number is right, push again with"
            " SKIP=task-numbers before the command."
        )
    return int(stopped)


if __name__ == "__main__":
    sys.exit(main())
