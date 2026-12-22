"""A stand-in for a newer engine: `due --order recent` marks long-overdue
items `stale` and lists them last, reports exam dates, and `graph` and
`unit all` flag on-request modules. Only the fields the app reads. With
FAKE_ENGINE_OLD set, `due` is the older one that knows no `--order`."""
import json
import os
import sys

args = sys.argv[1:]
if args[:1] == ["where"]:
    print(json.dumps({"root": os.getcwd(), "frontend": "plain", "library": None, "courses": ["AA101", "BB102"]}))
elif args[:1] == ["graph"]:
    print(json.dumps({"course": args[1], "nodes": [
        {"name": "Fresh", "type": "definition", "unit": 1, "on_request": False, "state": {"mastery": "learning"}},
        {"name": "Old", "type": "definition", "unit": 1, "on_request": False, "state": {"mastery": "secure"}},
        {"name": "Extra", "type": "definition", "unit": 2, "on_request": True, "state": {"mastery": "unseen"}},
        {"name": "Side", "type": "theorem", "unit": 3, "on_request": True, "state": {"mastery": "unseen"}},
        {"name": "Main", "type": "theorem", "unit": 3, "on_request": False, "state": {"mastery": "unseen"}},
    ]}))
elif args[:2] == ["unit", "AA101"] or args[:2] == ["unit", "BB102"]:
    print(json.dumps({"course": args[1], "units": [
        {"unit": 1, "name": "Lecture 1", "title": "One", "nodes": 2, "on_request": False, "started": True, "primer": None},
        {"unit": 2, "name": "Lecture 2", "title": "Optional", "nodes": 1, "on_request": True, "started": False, "primer": None},
        {"unit": 3, "name": "Lecture 3", "title": "Mixed", "nodes": 2, "on_request": False, "on_request_nodes": 1,
         "started": False, "primer": None},
    ]}))
elif args[:1] == ["due"] and os.environ.get("FAKE_ENGINE_OLD"):     # an engine from before `--order`
    if "--order" in args:
        sys.stderr.write("usage: engine: error: unrecognized arguments: --order recent\n")
        sys.exit(2)
    print(json.dumps({"date": "2030-01-10", "due": [
        {"course": "AA101", "name": "Fresh", "overdue_days": 1, "state": {"mastery": "learning"}},
        {"course": "AA101", "name": "Old", "overdue_days": 60, "state": {"mastery": "secure"}},
    ], "due_total": 2, "redos": []}))
elif args[:1] == ["due"]:
    if args[2:4] != ["--order", "recent"]:
        sys.stderr.write("this stand-in expects due mixed --order recent\n")
        sys.exit(2)
    print(json.dumps({"date": "2030-01-10", "due": [
        {"course": "AA101", "name": "Fresh", "overdue_days": 1, "stale": False, "last_result": "pass",
         "state": {"mastery": "learning"}},
        {"course": "AA101", "name": "Old", "overdue_days": 60, "stale": True, "last_result": "fail",
         "state": {"mastery": "secure"}},
        {"course": "BB102", "name": "Old", "overdue_days": 45, "stale": True, "state": {"mastery": "secure"}},
    ], "due_total": 3, "stale_total": 2, "redos": [{"course": "AA101", "node": "Fresh", "redo": "2030-01-09"}],
        "exams": [{"course": "AA101", "exam": "2030-01-30", "days_to_go": 20, "revision": True},
                  {"course": "BB102", "exam": "not a date"}]}))
else:
    sys.stderr.write(f"usage: engine: invalid choice: '{args[0] if args else ''}'\n")
    sys.exit(2)
