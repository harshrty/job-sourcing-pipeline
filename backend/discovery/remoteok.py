"""
RemoteOK job discovery — free public REST API, no key required.
https://remoteok.com/api

Returns remote jobs worldwide filtered by tech tags and posted in last 7 days.
"""
import asyncio
import time
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

import httpx

_API_URL = "https://remoteok.com/api"

# Map config tech stack terms to RemoteOK tag format
_TAG_MAP: dict[str, str] = {
    "react": "react",
    "fastapi": "python",
    "python": "python",
    "node": "node",
    "nodejs": "node",
    "mern": "node",
    "llm": "ai",
    "llms": "ai",
    "agentic ai": "ai",
    "langchain": "python",
    "typescript": "typescript",
    "javascript": "javascript",
    "fullstack": "fullstack",
    "full stack": "fullstack",
    "docker": "docker",
    "kubernetes": "kubernetes",
    "devops": "devops",
    "rust": "rust",
    "golang": "golang",
    "go": "golang",
    "vue": "vue",
    "angular": "angular",
    "nextjs": "nextjs",
    "next.js": "nextjs",
    "postgresql": "postgresql",
    "postgres": "postgresql",
    "aws": "aws",
    "django": "django",
    "flask": "python",
}

_ONE_WEEK_SECS = 7 * 24 * 3600


def _tech_to_tags(tech_stack: list[str]) -> list[str]:
    tags: set[str] = set()
    for tech in tech_stack:
        mapped = _TAG_MAP.get(tech.lower())
        if mapped:
            tags.add(mapped)
    return list(tags) or ["react", "python"]


async def scrape_remoteok(
    config: "AppConfig",
    max_results: int = 15,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    tags = _tech_to_tags(config.tech_stack)
    seen: dict[str, dict] = {}
    now = time.time()

    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "JobSourcingPipeline/2.0"}) as client:
        for tag in tags:
            if len(seen) >= max_results:
                break
            logs.append(f"[RemoteOK] Fetching tag: {tag}")
            try:
                r = await client.get(_API_URL, params={"tags": tag})
                if r.status_code != 200:
                    logs.append(f"[RemoteOK] HTTP {r.status_code} for tag={tag}")
                    continue

                jobs = r.json()
                if isinstance(jobs, list) and jobs and isinstance(jobs[0], dict) and "legal" in jobs[0]:
                    jobs = jobs[1:]  # skip the first "legal" notice object

                found = 0
                for job in jobs:
                    if not isinstance(job, dict):
                        continue
                    # Filter to last 7 days
                    epoch = job.get("epoch", 0)
                    if epoch and (now - epoch) > _ONE_WEEK_SECS:
                        continue

                    url = job.get("url") or job.get("apply_url", "")
                    if not url or url in seen:
                        continue

                    title = job.get("position", "")
                    company = job.get("company", "")
                    description = job.get("description", "")[:300]
                    tags_str = ", ".join(job.get("tags", []))

                    seen[url] = {
                        "url": url,
                        "title": f"{title} at {company} - RemoteOK" if company else title,
                        "snippet": f"{description}\nTags: {tags_str}",
                    }
                    found += 1
                    if len(seen) >= max_results:
                        break

                logs.append(f"[RemoteOK] {found} recent jobs for tag={tag}, total: {len(seen)}")

            except Exception as exc:
                logs.append(f"[RemoteOK] Error for tag={tag}: {exc}")

            await asyncio.sleep(1.0)  # RemoteOK rate policy

    result = list(seen.values())[:max_results]
    logs.append(f"[RemoteOK] Done — {len(result)} unique remote jobs collected")
    return result
