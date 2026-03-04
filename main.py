"""
PATK — PFC Agent Token Killer (RapidAPI Edition)
REST API for terminal output filtering and compression.

Endpoints:
  POST /filter   — Filter & compress terminal output (main endpoint)
  GET  /health   — Health check / status
"""

import os
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional
from filter import filter_pipeline

# ── App ─────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="PFC Agent Token Killer (PATK)",
    description=(
        "Filter and compress AI agent terminal output by 40–85%. "
        "Removes ANSI codes, progress bars, duplicate lines, and low-entropy noise. "
        "Keeps errors, warnings, and important output."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# RapidAPI sends this header so only requests routed through RapidAPI are accepted.
# Set RAPIDAPI_PROXY_SECRET in Railway environment variables.
RAPIDAPI_PROXY_SECRET = os.environ.get("RAPIDAPI_PROXY_SECRET", "")


# ── Auth helper ──────────────────────────────────────────────────────────────
def verify_rapidapi(x_rapidapi_proxy_secret: Optional[str]) -> None:
    """Validate the RapidAPI proxy secret header (if configured)."""
    if not RAPIDAPI_PROXY_SECRET:
        # Secret not configured — open access (useful during dev/testing)
        return
    if x_rapidapi_proxy_secret != RAPIDAPI_PROXY_SECRET:
        raise HTTPException(status_code=403, detail="Forbidden: invalid proxy secret")


# ── Request / Response models ────────────────────────────────────────────────
class FilterRequest(BaseModel):
    text: str = Field(
        ...,
        description="Raw terminal output to filter (max ~200KB)",
        max_length=200_000,
    )
    max_lines: int = Field(
        default=50,
        ge=1,
        le=500,
        description="Maximum output lines to keep after filtering (1–500). Default: 50",
    )


class FilterResponse(BaseModel):
    filtered_text: str = Field(description="Filtered and compressed output")
    original_lines: int = Field(description="Number of lines in original input")
    filtered_lines: int = Field(description="Number of lines in filtered output")
    original_chars: int = Field(description="Characters in original input")
    filtered_chars: int = Field(description="Characters in filtered output")
    reduction_pct: float = Field(description="Context reduction percentage (0–100)")
    stats_line: str = Field(description="Human-readable stats summary")


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


# ── Endpoints ────────────────────────────────────────────────────────────────
@app.post(
    "/filter",
    response_model=FilterResponse,
    summary="Filter terminal output",
    description=(
        "Filters and compresses raw terminal/shell output to reduce AI context usage. "
        "Typical reduction: 40–85%.\n\n"
        "**What gets removed:**\n"
        "- ANSI color codes and escape sequences\n"
        "- Progress bars and loading indicators\n"
        "- Duplicate lines (compressed to summary)\n"
        "- Low-entropy noise lines\n"
        "- Timestamp log clusters\n\n"
        "**What gets kept:**\n"
        "- Errors, exceptions, tracebacks\n"
        "- Warnings and deprecation notices\n"
        "- Success/completion messages\n"
        "- Version numbers and URLs\n"
        "- Important status lines"
    ),
    tags=["Filter"],
)
async def filter_output(
    body: FilterRequest,
    x_rapidapi_proxy_secret: Optional[str] = Header(default=None),
) -> FilterResponse:
    verify_rapidapi(x_rapidapi_proxy_secret)

    result = filter_pipeline(body.text, max_lines=body.max_lines)

    stats_line = (
        f"✂️ {result['reduction_pct']}% reduction  |  "
        f"{result['original_lines']} → {result['filtered_lines']} lines  |  "
        f"~{(result['original_chars'] - result['filtered_chars']) // 4} tokens saved"
    )

    return FilterResponse(**result, stats_line=stats_line)


@app.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    tags=["Status"],
)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="PFC Agent Token Killer (PATK)",
        version="1.0.0",
    )


# ── Entrypoint ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
