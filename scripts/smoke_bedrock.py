"""Opt-in real deployment check: at most one live model request."""
import argparse
import getpass
import json
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    """Do not forward reviewer credentials to a redirected endpoint."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def call(base, path, payload=None, access=None):
    headers = {"Content-Type": "application/json"}
    if access:
        headers["X-Recall-Access"] = access
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(base + path, data=data, headers=headers)
    with build_opener(NoRedirect()).open(req, timeout=35) as response:
        return json.load(response)


def run(base, access):
    public = call(base, "/api/demo")
    if public.get("bedrock_authorized"):
        raise RuntimeError("Anonymous access is unexpectedly enabled")
    if not public.get("bedrock_configured"):
        raise RuntimeError("Bedrock is not configured on this deployment")
    authorized = call(base, "/api/demo", access=access)
    if not authorized.get("bedrock_authorized"):
        raise RuntimeError("Reviewer access was not accepted")
    result = call(base, "/api/tutor", {
        "learner": "sara", "action": "ask", "lesson": "P01",
        "text": "What did I say about wait times?",
    }, access=access)
    if not result.get("engine", "").startswith("Bedrock /"):
        raise RuntimeError("Live generation was unavailable; guided mode returned")
    if "S02" not in result.get("sources", []) or not result.get("followup"):
        raise RuntimeError("Expected a grounded, validated follow-up")
    return {k: result[k] for k in ("engine", "sources", "followup")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Trusted HTTPS deployment URL")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    parsed = urlsplit(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        parser.error("Use a trusted HTTPS deployment URL")
    print(json.dumps(run(base, getpass.getpass("Private reviewer code: ")), indent=2))


if __name__ == "__main__":
    main()
