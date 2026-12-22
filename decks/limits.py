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
SCHEMA_ANSWER_TURNS = Cap(4, "Claude fills a schema with a tool call, and may correct it")
ELEMENT_ATTEMPTS = Cap(2, "the first try and one retry; the user waits for this edit")
ERROR_DETAIL_CHARS = Cap(120, "enough of an error to know it, without a model reply in it")
DESCRIBE_SECONDS = Cap(20.0, "an upload must not wait longer for its description")
DECISION_SECONDS = Cap(15.0, "a decision that is slower than this is not worth its wait")
DECISION_TEXT_CHARS = Cap(4_000, "a decision needs the start of a text, not all of it")

# Claude through Pydantic AI
CLAUDE_TOOL_OUTPUT_CHARS = Cap(45_000, "Claude Code loses a tool output of 50,000 characters")
CLAUDE_OUTPUT_TOKENS = Cap(32_000, "a slide or a turn must not be cut off; the default is 16,384")
CLAUDE_SHORT_CACHE_SECONDS = Cap(300.0, "Pydantic AI asks Claude for a cache of five minutes")

# Pictures for the reviewer
REVIEW_PICTURE_WIDTH = Cap(960, "a slide of 1280 px stays readable, and the picture costs less")

# Writers and runs
CLAUDE_CACHE_SECONDS = Cap(3600.0, "Claude keeps a cached prompt for one hour after its last use")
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
STORAGE_KEY_BYTES = Cap(1024, "the key limit of S3, so that a move to it stays possible")
