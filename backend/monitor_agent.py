#!/usr/bin/env python3
"""
Pipeline Monitor Agent
─────────────────────
Runs as a background process alongside the FastAPI server.

Every 30 seconds it polls GET /api/logs for new errors.
When it finds one it sends the error to Groq (free) and prints
a plain-English fix suggestion in the terminal.

The "main agent" in this context is the human (you) reading the terminal —
the monitor surfaces exactly what broke and exactly what to change.
"""

import asyncio
import os
import sys
from datetime import datetime

from dotenv import load_dotenv
import httpx
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

API_BASE  = "http://localhost:8000"
POLL_SEC  = 30        # how often to check for new errors
MAX_WAIT  = 60        # seconds to wait for backend to come online before giving up

# ── ANSI colours ──────────────────────────────────────────────────────────────
R  = "\033[91m"   # red
G  = "\033[92m"   # green
Y  = "\033[93m"   # yellow
C  = "\033[96m"   # cyan
B  = "\033[1m"    # bold
X  = "\033[0m"    # reset

DIVIDER = f"{R}{B}{'━' * 62}{X}"

# ── Groq analyser prompt ──────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are a senior Python/FastAPI debugging assistant for a
LangGraph job-sourcing pipeline. The stack is:
  Node 1 – Playwright scraper
  Node 2 – Groq llama-3.1-8b-instant (Gatekeeper)
  Node 3 – Google Gemini 1.5 Flash (CV Strategist)
  Node 4 – Tavily + Gemini 1.5 Flash (Copywriter)
  Node 5 – openpyxl persistence

When given an error log entry, reply in this EXACT format (no extra text):

SEVERITY: critical | warning | info
ROOT CAUSE: <one sentence>
FILE & LINE: <filename>:<approx line> — <what to change>
QUICK FIX: <the exact code change or command to run>"""


def _ts() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _banner(label: str, colour: str) -> None:
    print(f"\n{DIVIDER}")
    print(f"{colour}{B} {label}{X}")
    print(DIVIDER)


async def _wait_for_backend(client: httpx.AsyncClient) -> bool:
    print(f"{C}[{_ts()}] Waiting for backend on {API_BASE}…{X}")
    for _ in range(MAX_WAIT // 3):
        try:
            r = await client.get(f"{API_BASE}/health", timeout=3)
            if r.status_code == 200:
                print(f"{G}[{_ts()}] Backend is up.{X}")
                return True
        except httpx.ConnectError:
            pass
        await asyncio.sleep(3)
    print(f"{R}[{_ts()}] Backend did not start in {MAX_WAIT}s — monitor exiting.{X}")
    return False


async def _analyse(error: dict) -> str:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_key:
        return f"{Y}(GROQ_API_KEY not set — cannot analyse error){X}"

    text = (
        f"Source: {error.get('source', 'unknown')}\n"
        f"Timestamp: {error.get('timestamp', '')}\n"
        f"Message:\n{error.get('message', '')}"
    )
    try:
        llm = ChatGroq(api_key=groq_key, model="llama-3.1-8b-instant", temperature=0)
        result = await llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=text),
        ])
        return result.content.strip()
    except Exception as exc:
        return f"{Y}(Groq analysis failed: {exc}){X}"


async def monitor() -> None:
    print(f"\n{C}{B}{'━'*62}{X}")
    print(f"{C}{B}  Job Pipeline — Monitor Agent{X}")
    print(f"{C}  Polling every {POLL_SEC}s · errors analysed by Groq{X}")
    print(f"{C}{B}{'━'*62}{X}\n")

    seen_ids: set[str] = set()

    async with httpx.AsyncClient(timeout=10) as client:
        # Wait until FastAPI is ready
        if not await _wait_for_backend(client):
            sys.exit(1)

        while True:
            try:
                resp = await client.get(f"{API_BASE}/api/logs")
                resp.raise_for_status()
                errors: list[dict] = resp.json().get("errors", [])

                fresh = [e for e in errors if e.get("id") not in seen_ids]

                if fresh:
                    for error in fresh:
                        seen_ids.add(error["id"])

                        _banner(
                            f"⚠  ERROR DETECTED  [{error.get('timestamp','')}]  "
                            f"source={error.get('source','')}",
                            R,
                        )
                        print(f"{R}{error.get('message','')}{X}\n")
                        print(f"{Y}Sending to Groq for analysis…{X}")

                        analysis = await _analyse(error)

                        _banner("🔧  FIX SUGGESTION  (from Monitor Agent)", G)
                        print(f"{G}{analysis}{X}")
                        print(f"{DIVIDER}\n")
                else:
                    print(f"{G}[{_ts()}] ✓ No new errors{X}")

            except httpx.ConnectError:
                print(f"{Y}[{_ts()}] Backend offline — retrying in {POLL_SEC}s{X}")
            except httpx.HTTPStatusError as exc:
                print(f"{R}[{_ts()}] HTTP {exc.response.status_code} from /api/logs{X}")
            except Exception as exc:
                print(f"{R}[{_ts()}] Monitor internal error: {exc}{X}")

            await asyncio.sleep(POLL_SEC)


if __name__ == "__main__":
    try:
        asyncio.run(monitor())
    except KeyboardInterrupt:
        print(f"\n{C}Monitor Agent stopped.{X}")
