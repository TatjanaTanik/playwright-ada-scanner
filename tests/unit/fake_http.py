# Fake requests.Session for the board tests: records each call, answers from a list
import requests


class FakeResponse:
    def __init__(self, body=None, status=200):
        self.body = body if body is not None else {}
        self.status_code = status

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, *responses):
        # Answers in the order the sender asks
        self.responses = list(responses)
        # (method, url, keyword arguments) for each request
        self.calls = []
        self.headers = {}
        self.auth = None

    def answer(self, method, url, kwargs):
        self.calls.append((method, url, kwargs))
        return self.responses.pop(0)

    def get(self, url, **kwargs):
        return self.answer("GET", url, kwargs)

    def post(self, url, **kwargs):
        return self.answer("POST", url, kwargs)
