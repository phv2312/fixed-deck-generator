"""Every cap of the application, with the reason for its value.

A constant that bounds work, cost, time or size lives here and nowhere else. ``Settings`` can
change some of them; their value here is the default. ``decks/audit.py`` lists them.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Cap[T: (int, float)]:
    value: T
    reason: str


# One chat turn and its history
TURN_MODEL_CALLS = Cap(20, "a turn that needs more model calls is going in circles")
TURN_SHUTDOWN_SECONDS = Cap(10, "time for a cancelled turn to store its usage and history")
HISTORY_ITEMS = Cap(20, "older chat items cost tokens in every call and rarely matter")
OLD_TOOL_OUTPUT_CHARS = Cap(1_000, "a tool output of an earlier turn is only context")
PLAN_CHECKS = Cap(3, "the first final_check and two revisions; more does not end")

# One answer of a model
SINGLE_ANSWER_TURNS = Cap(1, "a writer, reviewer, element or picture call is one answer")
ELEMENT_ATTEMPTS = Cap(2, "the first try and one retry; the user waits for this edit")
ERROR_DETAIL_CHARS = Cap(120, "enough of an error to know it, without a model reply in it")
DESCRIBE_SECONDS = Cap(20.0, "an upload must not wait longer for its description")
DECISION_SECONDS = Cap(15.0, "a decision that is slower than this is not worth its wait")
DECISION_TEXT_CHARS = Cap(4_000, "a decision needs the start of a text, not all of it")

# Writers and runs
WRITER_ATTEMPTS = Cap(3, "content errors that remain after three tries rarely go away")
ESCALATIONS = Cap(2, "there are two stronger levels at most, inside the writer attempts")
WRITER_CONCURRENCY = Cap(4, "more slides at once hit the rate limit of the model service")
RUN_TOKENS = Cap(512_000, "one run must not use more than a new project has")
TASK_TOKENS = Cap(150_000, "about ten times a normal slide: only a loop reaches it")
PROVIDER_RETRY_SECONDS = Cap(1800.0, "a model service that fails for 30 minutes is down")
FIRST_RETRY_SECONDS = Cap(2.0, "the first backoff after a transient error")
MAX_RETRY_SECONDS = Cap(60.0, "rate limits are counted by the minute")
CRASH_STARTS = Cap(3, "a slide that stops the process twice more is the cause of it")
SAME_ERRORS = Cap(3, "the same errors three times in a row will not change")
SILENCE_SECONDS = Cap(120.0, "no model call or render takes this long when it works")
TICK_SECONDS = Cap(10.0, "how late a silent writer can be found")
ORCHESTRATOR_WAKES = Cap(3, "turns without the user must not run on for ever")
FAILED_SAME_CALLS = Cap(3, "a call that failed three times fails for a reason")
DONE_SAME_CALLS = Cap(10, "ten equal calls that work still change nothing")

# Programs of the researcher
PROGRAM_CALLS = Cap(20, "a program that needs more task() and ask() calls asks the user first")
PROGRAM_CALLS_AT_ONCE = Cap(4, "the same rate limit as for the writers")
PROGRAM_CALL_ATTEMPTS = Cap(2, "one retry for a reply that does not fit the schema")
PROGRAM_PROMPT_CHARS = Cap(50_000, "a prompt of a script goes into a model call")
PROGRAM_SCRIPT_CHARS = Cap(20_000, "a program is a short script")
PROGRAM_TASK_TURNS = Cap(6, "a task fetches a few pages and then answers")
PROGRAM_AUTHOR_TURNS = Cap(4, "the author reads a skill or two and then writes the script")
PROGRAM_CPU_SECONDS = Cap(10, "a script only passes text around")
PROGRAM_SILENT_SECONDS = Cap(30.0, "a script that waits for no call and says nothing hangs")
PROGRAM_OPEN_FILES = Cap(32, "Python imports its library; a script opens nothing else")
PROGRAM_OUTPUT_BYTES = Cap(2_000_000, "all that a script may send to the server")
PROGRAM_MEMORY_BYTES = Cap(512 * 1024 * 1024, "a script must not use up the memory")
PROGRAM_WATCH_SECONDS = Cap(0.5, "how long a script can be over its memory or CPU time")
FETCH_BYTES = Cap(1_000_000, "a text page is far smaller than this")
FETCH_TEXT_CHARS = Cap(20_000, "a fetched page goes into the prompt of a task")
FETCH_SECONDS = Cap(20.0, "a page that needs longer is not worth the wait")
FETCH_REDIRECTS = Cap(5, "more redirects are a loop")

# Projects and their content
TOKEN_BUDGET = Cap(512_000, "enough for several decks; the user can raise it")
MAX_TOKEN_BUDGET = Cap(1_000_000_000, "a typing error must not remove the budget")
UPLOAD_BYTES = Cap(10 * 1024 * 1024, "a photo of a phone fits")
UPLOAD_COUNT = Cap(20, "each picture is listed in the prompts")
UPLOAD_PIXELS = Cap(40_000_000, "a decoded picture above this can use up the memory")
UPLOAD_SIDE = Cap(1920, "a slide is 1280 px wide: more pixels only cost space")
ALT_CHARS = Cap(300, "the description of a picture goes into prompts")
NAME_CHARS = Cap(100, "the name of a picture goes into prompts")
DIRECTIVES = Cap(20, "standing directives go to every writer call")
DIRECTIVE_CHARS = Cap(300, "a directive is one rule, not a document")
KNOWLEDGE_ENTRIES = Cap(500, "one JSON file that is read for each search")
KNOWLEDGE_CHARS = Cap(2_000, "an entry is one fact; a search returns several")
SOURCE_CHARS = Cap(300, "a source is a name or a link")
KNOWLEDGE_RESULTS = Cap(5, "a search result goes into the history of the deck agent")
AI_SLIDE_TITLE_CHARS = Cap(60, "a plan title is one short line")

# Requests of the HTTP API
PAGE_SIZE = Cap(100, "a list response stays small")
PROJECT_NAME_CHARS = Cap(120, "a name fits in the header")
MESSAGE_CHARS = Cap(8_000, "a chat message or an answer goes into prompts")
INSTRUCTION_CHARS = Cap(20_000, "an instruction for a slide goes into prompts")
SLIDE_HTML_CHARS = Cap(200_000, "a slide is far smaller than this")
ELEMENT_HTML_CHARS = Cap(50_000, "one element of a slide goes into a prompt")

# Chrome and storage
CHROME_SECONDS = Cap(40.0, "a page that loads longer is broken")
CHROME_PROCESSES = Cap(2, "each Chrome uses much memory")
REVIEWS_AT_ONCE = Cap(4, "the same rate limit as for the writers")
LAYOUTS_KEPT = Cap(64, "several decks of pages, a few MB of issues at most")
STORAGE_KEY_BYTES = Cap(1024, "the key limit of S3, so that a move to it stays possible")
