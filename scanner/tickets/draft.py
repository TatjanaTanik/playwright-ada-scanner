# One ticket's content, the same for every board: senders only change how it's sent
from dataclasses import dataclass, field
from pathlib import Path

from scanner.constants import *


@dataclass
class TicketDraft:
    # Scan and rule this ticket is about
    scan_name: str
    rule_id: str
    # Same text on every run, so it's also how we find a ticket that's already open
    title: str
    # Markdown text for the ticket body
    description: str
    # Critical / High / Medium / Low, from SEVERITY_BY_IMPACT
    priority: str
    labels: list
    # Full paths of the screenshots to attach
    screenshots: list = field(default_factory=list)


def ticket_title(rule_id, scan_name):
    # For example "[ADA] image-alt: W3C bad demo home"
    return f"{TICKET_TITLE_PREFIX} {rule_id}: {scan_name}"


def describe(violation, result, screenshot_paths):
    # Ticket body in Markdown: what's wrong, where, and how to fix it
    nodes = violation["nodes"]
    scanned = "open modal" if result.target == "modal" else "whole page"
    lines = [
        f"**Rule:** `{violation['id']}`: {violation.get('help', '')}",
        f"**Severity:** {SEVERITY_BY_IMPACT[violation['impact']]} (axe impact: {violation['impact']})",
        f"**WCAG tags:** {', '.join(violation['tags'])}",
        f"**Page:** {result.url}",
        f"**Scanned:** {scanned} (scan name: {result.name})",
        f"**How to fix:** {violation.get('helpUrl', '')}",
        "",
        f"### Failing elements ({len(nodes)})",
    ]
    # Only the first few elements; the rest are in results.json
    for number, node in enumerate(nodes[:MAX_ELEMENTS_PER_TICKET], start=1):
        lines.append(f"{number}. `{node.get('target', [''])[0]}`")
        summary = node.get("failureSummary")
        if summary:
            # Indent so it stays inside the numbered item
            lines += [f"   {line}" for line in summary.splitlines()]
    if len(nodes) > MAX_ELEMENTS_PER_TICKET:
        lines.append(f"...and {len(nodes) - MAX_ELEMENTS_PER_TICKET} more.")

    lines.append("")
    if result.report_path:
        lines.append(f"Full scan results: `{result.report_path}`")
    if screenshot_paths:
        lines.append(
            "Screenshots: " + ", ".join(f"`{path.name}`" for path in screenshot_paths)
        )
    return "\n".join(lines)


def build_drafts(result, screenshots=None):
    # One draft per blocking rule; warnings never become tickets
    # screenshots: what take_screenshots() returned, {rule_id: ["screenshots/x.png", ...]}
    screenshots = screenshots or {}
    folder = result.report_path.parent if result.report_path else Path(".")

    drafts = []
    for violation in result.blocking:
        rule_id = violation["id"]
        screenshot_paths = [folder / path for path in screenshots.get(rule_id, [])]
        drafts.append(
            TicketDraft(
                scan_name=result.name,
                rule_id=rule_id,
                title=ticket_title(rule_id, result.name),
                description=describe(violation, result, screenshot_paths),
                priority=SEVERITY_BY_IMPACT[violation["impact"]],
                labels=TICKET_LABELS + [rule_id],
                screenshots=screenshot_paths,
            )
        )
    return drafts
