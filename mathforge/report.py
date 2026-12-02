"""Human-readable views over the same persisted records used for recovery."""
import json


def status(s):
    m = s["mission"]
    root = next(c for c in s["claims"] if c["id"] == m["root"])
    state = root["status"]
    if state == "open":
        if m["stopped"]:
            state = "paused"
        elif m["spent"] >= m["budget"]:
            state = "budget_exhausted"
        elif s["events"][-1]["kind"] == "checkpoint":
            state = "checkpoint"
    return {"id": m["id"], "title": m["title"], "state": state, "claim": root["status"],
            "adapter": m["adapter"], "spent": m["spent"], "budget": m["budget"],
            "completed": sum(t["status"] == "completed" for t in s["tasks"])}


def graph(s):
    lines = ["flowchart TD"]
    for c in s["claims"]:
        lines.append(f'  C{c["id"]}["{c["expr"]} ({c["status"]})"]')
    for r in s["routes"]:
        lines.append(f'  C{r["parent"]} --> R{r["id"]}{{"{r["kind"]} ({r["status"]})"}}')
        lines += [f'  R{r["id"]} --> C{i}' for i in r["children"]]
    return "\n".join(lines)


def markdown(s):
    info = status(s)
    lines = ["# "+info["title"], "", f"Mission `{info['id']}` · {info['state']} · "
             f"{info['adapter']} · tasks {info['spent']}/{info['budget']}", "",
             "## Research graph", "", "```mermaid", graph(s), "```", "", "## Certificates", ""]
    for c in s["claims"]:
        if c["cert"]:
            v = c["cert"]
            lines += [f"- `{v['target']}` · {v['status']} · `{v['source_hash']}` · "
                      f"axioms {v['axioms']} · proof `{json.dumps(v['proof'])}`"]
    lines += ["", "## Event log", ""]
    lines += [f"- {e['seq']} · {e['kind']} · `{e['payload']}`" for e in s["events"]]
    return "\n".join(lines)
