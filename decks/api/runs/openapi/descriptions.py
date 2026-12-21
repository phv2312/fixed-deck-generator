from typing import ClassVar

from decks.api.openapi import RouteDoc


class RunDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the latest run",
        "Return the latest generation of the deck, or null. A run goes on in the background: "
        "read it again while its `status` is `running`.",
    )
    CANCEL: ClassVar[RouteDoc] = RouteDoc(
        "Cancel the run",
        "Stop the running generation and its model calls, and drop the reports and questions "
        "that wait. A run that is not running keeps its status.",
    )
    RETRY: ClassVar[RouteDoc] = RouteDoc(
        "Retry the held slides",
        "Write the held slides of the latest run again. The other slides stay as the deck has "
        "them. A run without held slides stays as is.",
    )
    QUESTIONS: ClassVar[RouteDoc] = RouteDoc(
        "List the open questions",
        "Return the questions that the deck agent or a writer has for the user. They wait until "
        "they are answered.",
    )
    ANSWER: ClassVar[RouteDoc] = RouteDoc(
        "Answer a question",
        "Keep the answer and wake the deck agent, which acts on it. Return the questions that "
        "are still open. A question that was answered stays as it is.",
    )
