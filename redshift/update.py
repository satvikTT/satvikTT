"""Fetch only the public profile metrics needed to render the README."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

QUERY = """
query Profile($login: String!, $after: String, $start: DateTime!, $end: DateTime!, $initial: Boolean!) {
  user(login: $login) {
    contributionsCollection(from: $start, to: $end) @include(if: $initial) {
      totalCommitContributions
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
    repositories(first: 100, after: $after, ownerAffiliations: [OWNER], privacy: PUBLIC) {
      totalCount
      nodes { primaryLanguage { name } }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""

LEVELS = {"NONE":0, "FIRST_QUARTILE":1, "SECOND_QUARTILE":2,
          "THIRD_QUARTILE":3, "FOURTH_QUARTILE":4}


def call(variables):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("Use GitHub Actions to refresh, or run without --refresh for an offline build.")
    req = Request("https://api.github.com/graphql",
                  data=json.dumps({"query":QUERY, "variables":variables}).encode(),
                  headers={"Authorization":"Bearer "+token, "Content-Type":"application/json",
                           "User-Agent":"satvikTT-profile"})
    for i in range(3):
        try:
            with urlopen(req, timeout=30) as response:
                payload = json.load(response)
            break
        except HTTPError as err:
            if err.code not in {429,500,502,503,504} or i==2:
                raise
        except (TimeoutError, URLError):
            if i==2:
                raise
        time.sleep(3*(i+1))
    if payload.get("errors"):
        raise RuntimeError("GitHub API: "+str(payload["errors"][0]["message"])[:240])
    return payload["data"]["user"]


def fetch(username, request=call, now=None):
    now = now or datetime.now(timezone.utc)
    start = now.date()-timedelta(days=364)
    variables = {"login":username, "start":start.isoformat()+"T00:00:00Z",
                 "end":now.strftime("%Y-%m-%dT%H:%M:%SZ"), "initial":True, "after":None}
    languages = Counter()
    total = 0
    seen = set()
    while True:
        user = request(variables)
        if variables["initial"]:
            contributions = user["contributionsCollection"]
            count = user["repositories"]["totalCount"]
        repos = user["repositories"]
        total += len(repos["nodes"])
        for item in repos["nodes"]:
            if item["primaryLanguage"]:
                languages[item["primaryLanguage"]["name"]] += 1
        page = repos["pageInfo"]
        if not page["hasNextPage"]:
            break
        cursor = page["endCursor"]
        if not cursor or cursor in seen:
            raise RuntimeError("Incomplete repository list. Keeping the existing profile.")
        seen.add(cursor)
        variables.update(initial=False, after=cursor)
    if total != count:
        raise RuntimeError("Repository list changed during refresh. Run the workflow again.")
    days = {}
    weeks = contributions["contributionCalendar"]["weeks"]
    if not weeks:
        raise RuntimeError("GitHub returned an empty calendar. Keeping the existing profile.")
    for week in weeks:
        for d in week["contributionDays"]:
            if start.isoformat() <= d["date"] <= now.date().isoformat() and d["contributionCount"]>0:
                days[d["date"]] = [d["contributionCount"], LEVELS[d["contributionLevel"]]]
    return {"as_of":now.date().isoformat(), "commits":contributions["totalCommitContributions"],
            "repos":total,"languages":dict(languages),"days":days}
