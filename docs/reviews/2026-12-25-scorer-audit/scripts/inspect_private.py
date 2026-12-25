"""PRIVATE hand-inspection helper: prints reference text to the terminal. Never redirect its output into the repo."""
import json, sys, os, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
model, lang, mode = sys.argv[1], sys.argv[2], sys.argv[3]
n = int(sys.argv[4]) if len(sys.argv) > 4 else 10
res = json.load(open(f"{ROOT}/out/real_{model}_twasr_results.json", encoding="utf-8"))
us = [u for u in res["utterances"] if u["language"] == lang]
err = lambda u: u["substitutions"] + u["deletions"] + u["insertions"]
if mode == "top": us.sort(key=lambda u: -err(u))
elif mode == "rate": us.sort(key=lambda u: -err(u) / max(1, u["reference_length"]))
elif mode.startswith("block:"): us = [u for u in us if u["block"] == mode[6:]]; us.sort(key=lambda u: -err(u))
elif mode.startswith("id:"): us = [u for u in us if u["id"] == mode[3:]]
elif mode.startswith("grep:"):
    key = mode[5:]; us = [u for u in us if any(a["op"] != "match" and key in ((a["ref"] or "") + (a["hyp"] or "")) for a in u["alignment"])]
def render(u):
    out = []
    for a in u["alignment"]:
        if a["op"] == "match": out.append(a["ref"])
        elif a["op"] == "substitution": out.append(f"[{a['ref']}>{a['hyp']}]")
        elif a["op"] == "deletion": out.append(f"[-{a['ref']}]")
        else: out.append(f"[+{a['hyp']}]")
    return "".join(out)
for u in us[:n]:
    print(f"{u['id']} S{u['substitutions']} D{u['deletions']} I{u['insertions']} N{u['reference_length']}\n   {render(u)}")
