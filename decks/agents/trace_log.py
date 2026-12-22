from datetime import datetime
from typing import Any

import structlog
from agents import (
    AgentSpanData,
    FunctionSpanData,
    GenerationSpanData,
    ResponseSpanData,
    Span,
    Trace,
    TracingProcessor,
)

logger = structlog.get_logger()

STEPS = AgentSpanData | FunctionSpanData | GenerationSpanData | ResponseSpanData


class TraceLog(TracingProcessor):
    """Log each agent, model and tool step of the SDK runs: its name, time, tokens and error.

    No content is logged, and nothing leaves the process.
    """

    def on_span_end(self, span: Span[Any]) -> None:
        data = span.span_data
        if not isinstance(data, STEPS) or not span.started_at or not span.ended_at:
            return
        took = datetime.fromisoformat(span.ended_at) - datetime.fromisoformat(span.started_at)
        model_call = isinstance(data, GenerationSpanData | ResponseSpanData)
        usage = (data.usage if model_call else None) or {}
        logger.info(
            "agent_step",
            trace_id=span.trace_id,
            kind=data.type,
            name=data.name if isinstance(data, AgentSpanData | FunctionSpanData) else None,
            ms=round(took.total_seconds() * 1000),
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            error=span.error["message"] if span.error else None,
        )

    def on_trace_start(self, trace: Trace) -> None:
        pass

    def on_trace_end(self, trace: Trace) -> None:
        pass

    def on_span_start(self, span: Span[Any]) -> None:
        pass

    def shutdown(self) -> None:
        pass

    def force_flush(self) -> None:
        pass
