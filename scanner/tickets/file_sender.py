# "Board" that writes tickets as Markdown files: dry runs, and boards without an API
from scanner.report import report_folder
from scanner.tickets.base import TicketSender


class FileSender(TicketSender):
    name = "File"

    def path_for(self, draft):
        # reports/<scan name>/tickets/<rule id>.md
        return report_folder(draft.scan_name) / "tickets" / f"{draft.rule_id}.md"

    def find_open(self, draft):
        # The file already there counts as an open ticket (delete it to file again)
        path = self.path_for(draft)
        return str(path) if path.exists() else None

    def create(self, draft):
        path = self.path_for(draft)
        path.parent.mkdir(parents=True, exist_ok=True)
        text = (
            f"# {draft.title}\n\n"
            f"**Priority:** {draft.priority}  \n"
            f"**Labels:** {', '.join(draft.labels)}\n\n"
            f"{draft.description}\n"
        )
        path.write_text(text, encoding="utf-8")
        return str(path)
