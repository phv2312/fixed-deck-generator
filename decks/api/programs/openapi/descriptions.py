from typing import ClassVar

from decks.api.openapi import RouteDoc


class ProgramDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the latest program",
        "Return the latest program of the project, or null. Read it again while its `status` is "
        "`writing` or `running`.",
    )
    START: ClassVar[RouteDoc] = RouteDoc(
        "Start a program",
        "An agent writes a script for the goal, and the script gives work to model agents. It "
        "runs in the background in a sandbox. A project has one program at a time. A server "
        "without a sandbox refuses it.",
    )
    CANCEL: ClassVar[RouteDoc] = RouteDoc(
        "Cancel the program",
        "Stop the program, its model calls and its open question. A program that ended keeps "
        "its status.",
    )
