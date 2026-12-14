"""Command line entry point. Wires adapters to services (the only place that knows about both).

  python -m connected_histories propose whs-602 --out runs/bukhara.json  # needs HF_TOKEN (or CH_PROVIDER=anthropic)
  python -m connected_histories verify runs/petra.json --out runs/petra.verified.json
  python -m connected_histories eval                                    # structured cases, offline
  python -m connected_histories run whs-602 whs-114 whs-356               # propose + verify each, one file per site
  python -m connected_histories eval --live                             # adds relation cases (needs a model)
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from .adapters.json_repo import JsonPlaceRepository
from .adapters.serialize import connection_from_dict, connection_to_dict, verified_to_dict
from .adapters.wikipedia import WikipediaSummaries
from .adapters.colonial import load_colonial_rule
from .adapters.map_names import load_map_names
from .adapters.story_data import load_story_data
from .adapters.cases import load_cases
from .services.evaluate import run_eval
from .services.propose import ProposeConnections
from .services.verify import Verifier

ROOT = Path(__file__).resolve().parents[2]
PLACES = ROOT / "data" / "places.json"


def _write(obj, out: str | None):
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text, encoding="utf-8")
    print(text)


def main(argv=None):
    from .adapters.llm import ModelUnavailable
    try:
        _main(argv)
    except ModelUnavailable as e:
        raise SystemExit(f"Model unavailable: {e}")


def _main(argv=None):
    ap = argparse.ArgumentParser(prog="connected_histories")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("propose"); p.add_argument("anchor"); p.add_argument("--out"); p.add_argument("-k", type=int, default=12)
    v = sub.add_parser("verify"); v.add_argument("file"); v.add_argument("--out")
    r = sub.add_parser("run"); r.add_argument("anchors", nargs="+"); r.add_argument("-k", type=int, default=12)
    e = sub.add_parser("eval"); e.add_argument("--live", action="store_true"); e.add_argument("--out")
    e.add_argument("--second-judge", action="store_true", help="with --live: a panel of two judges that must agree")
    n = sub.add_parser("narrate", help="the agent writes each chapter's captions; every sentence is checked")
    n.add_argument("--chapters", nargs="*", help="chapter ids (default: all)")
    n.add_argument("--out", default=str(ROOT / "runs" / "story.verified.json"))
    n.add_argument("--recheck", action="store_true", help="check the sentences already in --out again, without writing new ones")
    n.add_argument("--second-judge", action="store_true", help="context sentences go to a panel of two judges that must agree")
    pl = sub.add_parser("planted", help="plant known errors in sentences the checker passed; report how many are caught")
    pl.add_argument("--out", default=str(ROOT / "runs" / "planted.json"))
    sc = sub.add_parser("scorecard", help="what each agent run produced and why its claims failed, from saved runs")
    sc.add_argument("--out", default=str(ROOT / "runs" / "scorecard.json"))
    i = sub.add_parser("ideas", help="the agent reads each idea's Wikipedia article: origin, spread, events that shaped it and that it shaped; every item is checked")
    i.add_argument("--ideas", nargs="*", help="idea names (default: all 40)")
    i.add_argument("--out", default=str(ROOT / "runs" / "ideas.verified.json"))
    rl = sub.add_parser("religions", help="the agent reads Wikipedia articles on how each religion spread: place, year, how; every step is checked")
    rl.add_argument("--religions", nargs="*", help="religion names (default: all)")
    rl.add_argument("--out", default=str(ROOT / "runs" / "religions.verified.json"))
    a = ap.parse_args(argv)
    repo = JsonPlaceRepository(PLACES)

    if a.cmd == "propose":
        from .adapters.llm import LLMProposer
        conns = ProposeConnections(repo, LLMProposer()).run(a.anchor, k=a.k)
        _write([connection_to_dict(c) for c in conns], a.out)

    elif a.cmd == "verify":
        from .adapters.llm import LLMJudge
        verifier = Verifier(repo, WikipediaSummaries(ROOT / ".cache" / "wikipedia-text"), LLMJudge(), load_colonial_rule(ROOT / "data" / "colonial_rule.json"), load_map_names(ROOT / "data" / "borders.json", ROOT / "data" / "polities.json"))
        conns = [connection_from_dict(d) for d in json.loads(Path(a.file).read_text(encoding="utf-8"))]
        _write([verified_to_dict(verifier.verify(c)) for c in conns], a.out)

    elif a.cmd == "run":

        from .adapters.llm import LLMJudge, LLMProposer, MODEL, PROVIDER
        proposer, verifier = ProposeConnections(repo, LLMProposer()), Verifier(repo, WikipediaSummaries(ROOT / ".cache" / "wikipedia-text"), LLMJudge(), load_colonial_rule(ROOT / "data" / "colonial_rule.json"), load_map_names(ROOT / "data" / "borders.json", ROOT / "data" / "polities.json"))
        print(f"provider {PROVIDER}, model {MODEL}")
        for anchor in a.anchors:
            out = ROOT / "runs" / f"{anchor}.verified.json"
            out.parent.mkdir(exist_ok=True)
            try:
                conns = proposer.run(anchor, k=a.k)
                verified = [verifier.verify(c) for c in conns]
            except Exception as e:  # one site failing must not stop the others; the error is kept next to the runs
                import traceback
                (ROOT / "runs" / f"{anchor}.error.txt").write_text(traceback.format_exc(), encoding="utf-8")
                print(f"{anchor}: failed ({type(e).__name__}: {e}); details in runs/{anchor}.error.txt")
                continue
            out.write_text(json.dumps([verified_to_dict(v) for v in verified], ensure_ascii=False, indent=2), encoding="utf-8")
            verdicts = dict(Counter(v.verdict.value for v in verified))
            print(f"{anchor}: {len(conns)} connections, verdicts {verdicts} -> {out.relative_to(ROOT)}")
            # which model produced which run, kept for the Evaluation tab
            with open(ROOT / "runs" / "run_log.jsonl", "a", encoding="utf-8") as log:
                log.write(json.dumps({"anchor": anchor, "provider": PROVIDER, "model": MODEL, "k": a.k,
                                      "finished": _now(), "connections": len(conns), "verdicts": verdicts}) + "\n")

    elif a.cmd == "ideas":
        from .adapters import llm
        from .adapters.geocode import Geocoder
        from .services.ideas import read_ideas
        ID = json.loads((ROOT / "data" / "ideas.json").read_text(encoding="utf-8"))
        chosen = [x for x in ID["ideas"] if not a.ideas or x["name"].casefold() in {n.casefold() for n in a.ideas}]
        events = {}
        for e in json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8")):
            if e.get("from") is not None:
                events.setdefault(e["name"].casefold(), e)
        rows = read_ideas(chosen, llm.LLMIdeaReader(), WikipediaSummaries(ROOT / ".cache" / "wikipedia-text"), events,
                          Geocoder(ID["gazetteer"], ROOT / ".cache" / "geocode"))
        old = json.loads(Path(a.out).read_text(encoding="utf-8")).get("ideas", []) if a.ideas and Path(a.out).exists() else []
        new_ids = {r["id"] for r in rows}
        result = {"meta": {"provider": llm.PROVIDER, "model": llm.MODEL, "finished": _now()},
                  "ideas": [r for r in old if r["id"] not in new_ids] + rows}
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        for r in rows:
            items = [x for sec in ("origin", "spread", "shaped_by", "shaped") for x in r.get(sec, [])]
            print(r["name"], dict(Counter(x["verdict"] for x in items)), r.get("error", ""))
        print("wrote", a.out)
    elif a.cmd == "religions":
        from .adapters import llm
        from .adapters.geocode import Geocoder
        from .services.religions import RELIGIONS, read_religions
        chosen = {k: v for k, v in RELIGIONS.items() if not a.religions or k.casefold() in {n.casefold() for n in a.religions}}
        gaz = json.loads((ROOT / "data" / "ideas.json").read_text(encoding="utf-8"))["gazetteer"]
        rows = read_religions(chosen, llm.LLMReligionReader(), WikipediaSummaries(ROOT / ".cache" / "wikipedia-text"),
                              Geocoder(gaz, ROOT / ".cache" / "geocode"))
        old = json.loads(Path(a.out).read_text(encoding="utf-8")).get("religions", []) if a.religions and Path(a.out).exists() else []
        new = {r["religion"] for r in rows}
        result = {"meta": {"provider": llm.PROVIDER, "model": llm.MODEL, "finished": _now()},
                  "religions": [r for r in old if r["religion"] not in new] + rows}
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        for r in rows:
            print(r["religion"], dict(Counter(x["verdict"] for x in r["steps"])), r.get("error", ""))
        print("wrote", a.out)
    elif a.cmd == "narrate":
        from .adapters.llm import MODEL, PROVIDER, LLMJudge, LLMStoryWriter
        from .services.narrate import StoryVerifier, narrate, recheck
        story = json.loads((ROOT / "data" / "story.json").read_text(encoding="utf-8"))
        chapters = [c for c in story["chapters"] if not a.chapters or c["id"] in a.chapters]
        panel = _panel() if a.second_judge else None
        verifier = StoryVerifier(load_story_data(ROOT / "data"), WikipediaSummaries(ROOT / ".cache" / "wikipedia-text"),
                                 panel or LLMJudge())
        if a.recheck:  # same sentences, current checks; the writer's model and time are kept
            old = json.loads(Path(a.out).read_text(encoding="utf-8"))
            result = {"meta": {**old.get("meta", {}), "rechecked": _now()}, "chapters": recheck(old, story["chapters"], verifier)}
        else:
            result = {"meta": {"provider": PROVIDER, "model": MODEL, "finished": _now()},
                      "chapters": narrate(chapters, LLMStoryWriter(), verifier)}
            if a.chapters and Path(a.out).exists():  # writing some chapters keeps the others already in the file
                old = json.loads(Path(a.out).read_text(encoding="utf-8"))
                new = {c["id"]: c for c in result["chapters"]}
                order = [c["id"] for c in story["chapters"]]
                kept = {c["id"]: c for c in old.get("chapters", []) if c["id"] not in new}
                result["chapters"] = [x for x in ({**kept, **new}.get(i) for i in order) if x]
        if panel:
            from .services.panel import panel_report
            result["meta"]["second_judge"] = panel.names[1]
            result["panel"] = panel_report(panel.records, panel.names)
        Path(a.out).parent.mkdir(exist_ok=True)
        Path(a.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        for c in result["chapters"]:
            print(c["id"], dict(Counter(x.get("verdict") for x in c["sentences"])), c.get("error", ""))
        print("->", a.out)
    elif a.cmd == "scorecard":
        from .services.scorecard import score
        runs, rows = ROOT / "runs", []
        read = lambda f: json.loads((runs / f).read_text(encoding="utf-8")) if (runs / f).exists() else None
        if (story := read("story.verified.json")):
            m = story.get("meta", {})
            rows.append(score("Story captions (narrate)", m.get("model"), m.get("rechecked") or m.get("finished"),
                              [s for c in story["chapters"] for s in c["sentences"]], "sentences"))
        if (rel := read("religions.verified.json")):
            m = rel.get("meta", {})
            rows.append(score("How religions spread (religions)", m.get("model"), m.get("finished"),
                              [{**s, "kind": "spread_step"} for r in rel["religions"] for s in r["steps"]], "steps"))
        log = [json.loads(x) for x in (runs / "run_log.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        logged = {x["anchor"] for x in log}  # only runs whose model is on record
        sites = [c for f in sorted(runs.glob("whs-*.verified.json")) if f.name.split(".")[0] in logged
                 for c in json.loads(f.read_text(encoding="utf-8"))]
        if sites:
            row = score("Links between World Heritage sites (run)", log[-1]["model"] if log else None,
                        log[-1]["finished"] if log else None,
                        [{"kind": r["claim"]["kind"], "verdict": r["verdict"], "reason": r["reason"]}
                         for c in sites for r in c["results"]])
            row["connections"] = len(sites)
            row["connections_supported"] = sum(c["verdict"] == "supported" for c in sites)
            row["sites"] = len({c["source_id"] for c in sites})
            rows.append(row)
        report = {"meta": {"finished": _now()}, "tasks": rows}
        Path(a.out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        for r in rows:
            print(f"{r['task']}: {r['items']} {r['unit']}, {r['supported']} supported, {r['wrong']} wrong, "
                  f"{r['uncertain']} uncertain; {r['failure_modes']}")
        print("->", a.out)
    elif a.cmd == "planted":
        from .domain.story_checks import check_story
        from .services.planted import run_planted
        data = load_story_data(ROOT / "data")
        story = json.loads((ROOT / "runs" / "story.verified.json").read_text(encoding="utf-8"))
        base = [{**s, "origin": f"agent:{c['id']}"} for c in story["chapters"] for s in c["sentences"]
                if s["verdict"] == "supported" and isinstance(s.get("value"), dict)]
        base += [{**c["claim"], "origin": f"case:{c['id']}"} for c in load_cases(ROOT / "evals" / "story_cases.jsonl")
                 if c["reviewed"] and c["expected"] == "supported" and isinstance(c["claim"].get("value"), dict)]
        report = run_planted(base, lambda claim: check_story(claim, data))
        report["meta"] = {"finished": _now(), "story_run_model": story.get("meta", {}).get("model")}
        Path(a.out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        for k, s in report["summary"].items():
            print(f"{k:17} {s['caught']}/{s['mutants']} caught  {s['verdicts']}")
        print("->", a.out)
    elif a.cmd == "eval":
        cases = load_cases(ROOT / "evals" / "structured_cases.jsonl") + load_cases(ROOT / "evals" / "story_cases.jsonl")
        judge = panel = None
        if a.live:
            from .adapters.llm import LLMJudge
            cases += load_cases(ROOT / "evals" / "relation_cases.jsonl")
            judge = panel = _panel() if a.second_judge else None
            judge = judge or LLMJudge()
        report = run_eval(cases, repo, WikipediaSummaries(ROOT / ".cache" / "wikipedia-text"), judge,
                          load_colonial_rule(ROOT / "data" / "colonial_rule.json"),
                          load_map_names(ROOT / "data" / "borders.json", ROOT / "data" / "polities.json"),
                          load_story_data(ROOT / "data"))
        if a.live:
            from .adapters.llm import MODEL, PROVIDER
            report["meta"] = {"provider": PROVIDER, "model": MODEL, "finished": _now(), "live": True}
            if panel:
                from .services.panel import panel_report
                expected = {c["claim"]["text"]: c["expected"] for c in cases if c["set"] == "relation" and c.get("reviewed")}
                report["panel"] = panel_report(panel.records, panel.names, expected)
                report["meta"]["second_judge"] = panel.names[1]
        else:
            report["meta"] = {"finished": _now(), "live": False}
        _write(report, a.out)


def _panel():
    """The first judge (CH_PROVIDER, CH_MODEL) and a second from another model family (CH_JUDGE2_*)."""
    from .adapters.llm import JUDGE2_MODEL, JUDGE2_PROVIDER, MODEL, LLMJudge, chat_with
    from .services.panel import PanelJudge
    names = (MODEL.split("/")[-1], JUDGE2_MODEL.split("/")[-1])
    return PanelJudge(LLMJudge(name=names[0]), LLMJudge(chat_with(JUDGE2_PROVIDER, JUDGE2_MODEL), name=names[1]), names)


def _now() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


if __name__ == "__main__":
    main()
