# What every board sender must do: find an open ticket, or create a new one
import os


class TicketSender:
    # Board name shown in messages
    name = ""
    # Env vars (or .env lines) this board needs
    required_settings = []

    def __init__(self):
        # Read the settings now, so a missing one stops the run before any scanning work is lost
        missing = [key for key in self.required_settings if not os.environ.get(key)]
        if missing:
            raise ValueError(
                f"{self.name}: missing settings {', '.join(missing)}. "
                f"Set them as env vars or in a .env file (see .env.example)"
            )
        self.settings = {key: os.environ[key] for key in self.required_settings}

    def find_open(self, draft):
        # Link or key of an open ticket with the same title, or None
        raise NotImplementedError

    def create(self, draft):
        # Creates the ticket and returns its link or key
        raise NotImplementedError
