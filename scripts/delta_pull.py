#!/usr/bin/env python3
"""A live feed on your own subjects: new papers (Europe PMC and OpenAlex) for each topic in
config [delta] topics, written to a dated CSV in delta.out_dir. Free public APIs, no key, no model.
The two API addresses were not tested while building the kit: check the first run's CSV.
Use: delta_pull.py [--days 7] [--dry-run]
"""
import csv
import datetime
import json
import pathlib
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C, privacy  # noqa: E402


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "mai-starter-kit"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def papers(topic, since):
    q = '(%s) AND FIRST_PDATE:[%s TO 3000-01-01]' % (topic, since)
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": q, "format": "json", "pageSize": 25, "resultType": "lite"})
    for r in get(url).get("resultList", {}).get("result", []):
        yield ("paper", topic, r.get("title", ""), r.get("firstPublicationDate", ""), r.get("doi", ""))


def works(topic, since):
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode({"search": topic, "filter": "from_publication_date:" + since, "per-page": 25, "sort": "publication_date:desc"})
    for w in get(url).get("results", []):
        yield ("work", topic, w.get("title") or "", w.get("publication_date", ""), w.get("doi") or w.get("id", ""))


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("--days", type=int, default=7)
    args, cfg = cli.start(p, "delta_pull", argv)
    topics = cfg["delta"]["topics"]
    if not topics:
        print("no topics in [delta] topics")
        return 0
    for tp in topics:                      # topics go to public web services: run the privacy gate first
        try:
            privacy.gate(cfg, tp, "delta topic", log=not args.dry_run)
        except privacy.PrivacyBlock as e:
            print("topic held back, nothing sent:", e)
            return 3
    since = (datetime.date.today() - datetime.timedelta(days=args.days)).isoformat()
    print("topics:", ", ".join(topics), "since", since)
    if args.dry_run:
        print("[dry-run] no network calls")
        return 0
    rows = []
    for t in topics:
        for fn in (papers, works):
            try:
                rows += list(fn(t, since))
            except Exception as e:
                print("  %s failed for %r: %s" % (fn.__name__, t, e))
    out = pathlib.Path(C.expand(cfg["delta"]["out_dir"])) / ("delta %s.csv" % datetime.date.today().isoformat())
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():  # a second run the same day adds to the first, never replaces it
        with open(out, newline="", encoding="utf-8") as f:
            old = [r for r in list(csv.reader(f))[1:] if r]
        seen = {tuple(r) for r in rows}
        rows = [r for r in old if tuple(r) not in seen] + rows
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["kind", "topic", "title", "date", "id"])
        w.writerows(rows)
    print("%d rows -> %s" % (len(rows), out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
