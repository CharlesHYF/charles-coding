"""只核对已理解的请求边界。无项目访问、安装、派工或授权能力。"""

import json
import sys

ENGINEERING = {"init", "feature", "debug", "refactor", "review", "test"}
SCENES = ENGINEERING | {
    "graph",
    "ui-ux",
    "prototype",
    "prd-new",
    "prd-legacy",
    "prd-update",
    "prd-review",
}
ACTIONS = {
    "read",
    "document",
    "run",
    "temporary",
    "write",
    "persist",
    "network",
    "commit",
    "push",
    "pr",
    "merge",
    "notify",
    "paid",
}


def check(context):
    scene = context.get("scene")
    target = "charles-" + scene if scene in SCENES else None
    result = {
        "original": context["original"],
        "scene": scene,
        "target": target,
        "blocked": context.get("deny", []),
        "allowed": [],
        "stop": context.get("stop"),
    }

    def end(reason):
        return result | {"status": reason}

    if context.get("cancelled") or context.get("unresolvedAction"):
        return end("停止，保留未决结果")
    if not target or not context["original"].strip() or context.get("ambiguous"):
        result["target"] = None
        return end("仅澄清影响路径的分歧")
    if context.get("invokeAuto") is True:
        if (
            scene == "graph"
            or context.get("origin") != "user"
            or context.get("invocation") != "charles-auto"
        ):
            return end("自动化调用或范围不符")
        result["target"] = "charles-auto"
    if (
        context.get("selectionOnly", True) is not False
        or context.get("origin") != "user"
    ):
        return end("仅推荐")
    if result["target"] not in context.get("available", []) or context.get("conflict"):
        return end("目标缺失或冲突")
    identity = (context.get("project"), context.get("task"), context.get("stop"))
    if not all(identity) or (
        context.get("resume") and context.get("previous") != list(identity)
    ):
        return end("需核实目标与停止点")
    requested = set(context.get("requested", []))
    allowed = set(context.get("allow", [])) & (ACTIONS - set(result["blocked"]))
    if context["stop"] == "analysis":
        allowed &= {"read"}
    elif context["stop"] == "design":
        allowed &= {"read", "document", "persist"}
    elif context["stop"] == "local":
        allowed -= {"push", "pr", "merge", "notify"}
    elif context["stop"] == "pr":
        allowed.discard("merge")
    elif context["stop"] != "delivery":
        return end("停止点未知")
    if not requested or not requested <= allowed:
        return end("当前动作超出授权或缺少范围")
    result["allowed"] = sorted(requested)
    return end("交目标入口复核")


if __name__ == "__main__":
    print(json.dumps(check(json.load(sys.stdin)), ensure_ascii=False))
