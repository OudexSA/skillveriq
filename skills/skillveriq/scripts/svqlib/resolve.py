"""Static lookup only. Never import the analyzed package."""
import ast


def resolve(tree, at, corpus, rep, other):
    index = {}
    for item in getattr(corpus, "api", ()):
        if item["at"].split(":")[0].endswith(".py"):
            index.setdefault((item.get("owner"), item["name"]), []).append(item)

    def find(owner, name, seen):
        matches = index.get((owner, name), [])
        if matches:
            return matches[0] if len(matches) == 1 else None
        classes = index.get((None, owner), [])
        if owner in seen or len(classes) != 1:
            return None
        cls = classes[0]
        uncertain = cls.get("dynamic", False)
        for parent in cls.get("bases", []):
            if parent == "object":
                continue
            hit = find(parent, name, seen | {owner})
            if hit:
                return hit
            uncertain |= hit is None
        return None if uncertain else False

    def outside(owner, seen=frozenset()):
        """A base class that the repository does not define, so its methods cannot be listed."""
        classes = [c for c in index.get((None, owner), []) if "bases" in c]
        if not classes:
            return owner
        for cls in classes:
            for parent in cls["bases"]:
                if parent in {"object", "ABC", "Generic", "Protocol"} | seen:
                    continue
                parts = [parent]
                if (None, parent) not in index:
                    parts = cls.get("built", {}).get(parent, [])
                    known = [i for p in parts for i in index.get((None, p), [])]
                    if any((None, p) not in index for p in parts) or not any("bases" in i for i in known):
                        return parent
                    parts = [p for p in parts if any("bases" in i for i in index[None, p])]
                for part in parts:
                    hit = outside(part, seen | {owner, parent})
                    if hit:
                        return hit
        return None

    handled, aliases, types = set(), {}, {}

    def infer(expr):
        if isinstance(expr, ast.Name):
            return types.get(expr.id)
        if isinstance(expr, ast.Call):
            name = getattr(expr.func, "id", getattr(expr.func, "attr", None))
            name = aliases.get(name, name)
            if any("bases" in i for i in index.get((None, name), [])):
                return name
        return None

    def unresolved(where, name):
        rep.area = "signatures"
        rep.count("signatures", True)
        rep.add("warning", where, f"unresolved: {name}")

    def unknown(where, owner, name):
        """The class forwards unknown names or has a base that cannot be read."""
        label = f"{owner}.{name}"
        owners = sorted({o for o, key in index if o and key == name})
        base = None if owners else outside(owner)
        if name in getattr(corpus, "allowed", ()):
            rep.count("signatures", True)
        elif owners:
            unresolved(where, f"{label} (defined in {', '.join(owners[:3])})")
        elif base:
            unresolved(where, f"{label} (may come from `{base}`, outside the repository)")
        elif name in corpus.code:
            unresolved(where, f"{label} (no definition found; the word occurs in the code)")
        else:
            rep.count("signatures", True)
            rep.claim_name(corpus, name, where, f"method `{label}`")

    def validate(node, item, where):
        sig = item.get("signature")
        name = item["name"]
        if not sig or any(isinstance(x, ast.Starred) for x in node.args) or any(
                k.arg is None for k in node.keywords):
            unresolved(where, name)
            return
        pos = sig["positional"]
        count = len(node.args)
        supplied = set(pos[:count])
        issues = []
        if count > len(pos) and not sig["varargs"]:
            issues.append(f"expected at most {len(pos)} positional arguments, got {count}")
        names = set(pos[sig["positional_only"]:] + sig["keyword_only"])
        for keyword in node.keywords:
            arg = keyword.arg
            if arg in names:
                if arg in supplied:
                    issues.append(f"duplicate {arg}")
                supplied.add(arg)
            elif not sig["kwargs"]:
                issues.append(f"unexpected {arg}")
        missing = set(pos[:sig["required"]] + sig["mandatory"]) - supplied
        if missing:
            issues.append("missing " + ", ".join(sorted(missing)))
        rep.claim(not issues, where, "signature " + name + " " + ", ".join(issues))

    def unique_method(name):
        found = [i for (owner, key), items in index.items() if owner and key == name for i in items]
        return found[0] if len(found) == 1 else None

    class Calls(ast.NodeVisitor):
        def visit_ImportFrom(self, node):
            for alias in node.names:
                aliases[alias.asname or alias.name] = alias.name

        def visit_Assign(self, node):
            self.visit(node.value)
            for target in node.targets:
                if isinstance(target, ast.Name):
                    types[target.id] = infer(node.value)

        def visit_With(self, node):
            for item in node.items:
                self.visit(item.context_expr)
                if isinstance(item.optional_vars, ast.Name):
                    types[item.optional_vars.id] = infer(item.context_expr)
            for statement in node.body:
                self.visit(statement)

        def visit_FunctionDef(self, node):
            saved = types.copy()
            for arg in ast.walk(node.args):
                if isinstance(arg, ast.arg):
                    types[arg.arg] = getattr(arg.annotation, "id", None)
            self.generic_visit(node)
            types.clear()
            types.update(saved)

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Call(self, node):
            self.generic_visit(node)
            f = node.func
            where = at(node.lineno - 1)
            if isinstance(f, ast.Name) and f.id not in other:
                name = aliases.get(f.id, f.id)
                found = index.get((None, name), [])
                target = found[0] if len(found) == 1 else unique_method(name) if not found else None
                if target and target.get("signature"):
                    validate(node, target, where)
            if not isinstance(f, ast.Attribute):
                return
            owner = infer(f.value)
            if not owner:
                if isinstance(f.value, ast.Name) and f.value.id in types:
                    unresolved(where, f.attr)
                    candidate = unique_method(f.attr)
                    if candidate:
                        validate(node, candidate, where)
                return
            handled.update((id(node), id(f)))
            method = find(owner, f.attr, set())
            label = f"{owner}.{f.attr}"
            if method is None:
                unknown(where, owner, f.attr)
                candidate = unique_method(f.attr)
                if candidate:
                    validate(node, candidate, where)
            elif not method:
                rep.claim(False, where, f"Unknown method {label}")
            else:
                rep.claim(True, where, label)
                validate(node, method, where)

    Calls().visit(tree)
    return handled
