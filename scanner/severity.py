# Turns the severity words from a Gherkin step into axe impact levels
from scanner.constants import *


def parse_severities(text):
    # "Critical, High" -> ["critical", "serious"]; "all" -> all four impacts
    words = [word.strip().lower() for word in text.split(",") if word.strip()]
    # Nothing given would mean nothing can ever fail: stop instead of passing silently
    if not words:
        raise ValueError(
            'No severity given. Use for example "critical, serious" or "all"'
        )
    if words == ["all"]:
        return list(ALLOWED_IMPACTS)

    # The team's names (Critical/High/Medium/Low) back to axe's names
    impact_by_severity = {
        severity.lower(): impact for impact, severity in SEVERITY_BY_IMPACT.items()
    }

    impacts = []
    for word in words:
        impact = impact_by_severity.get(word, word)
        if impact not in ALLOWED_IMPACTS:
            # dict.fromkeys drops the repeat ("critical" is in both lists)
            words_allowed = (
                ALLOWED_IMPACTS
                + [s.lower() for s in SEVERITY_BY_IMPACT.values()]
                + ["all"]
            )
            allowed = ", ".join(dict.fromkeys(words_allowed))
            raise ValueError(f"Unknown severity '{word}'. Use: {allowed}")
        # The same level written twice ("critical, Critical") counts once
        if impact not in impacts:
            impacts.append(impact)
    return impacts
