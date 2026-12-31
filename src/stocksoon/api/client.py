"""Dashboard transport. All credentials stay on the Streamlit server."""

import os

import httpx
from dotenv import load_dotenv

load_dotenv()


class Client:
    def __init__(self, transport=None):
        self.http = transport or httpx.Client(
            trust_env=False,
            base_url=os.getenv("API_URL", "http://127.0.0.1:8000"),
            timeout=120,
            headers={"X-Admin-Key": os.getenv("ADMIN_KEY", "")},
        )

    def call(self, method, path, **kwargs):
        response = self.http.request(method, "/api/v1/" + path, **kwargs)
        if not response.is_success:
            try:
                msg = response.json()["detail"]
            except Exception:
                msg = "API unavailable"
            raise ValueError(str(msg))
        return response.json()

    def get(self, path, **params):
        return self.call("GET", path, params={k: v for k, v in params.items() if v is not None})

    def post(self, path, **body):
        return self.call("POST", path, json=body)
