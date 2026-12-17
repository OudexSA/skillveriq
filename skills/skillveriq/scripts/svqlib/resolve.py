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
        rep.add("warning", where, f"غير محسوم (unresolved): {name}")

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
            if not isinstance(f, ast.Attribute):
                return
            owner = infer(f.value)
            if not owner:
                if isinstance(f.value, ast.Name) and f.value.id in types:
                    unresolved(where, f.attr)
                return
            handled.update((id(node), id(f)))
            method = find(owner, f.attr, set())
            label = f"{owner}.{f.attr}"
            if method is None:
                unresolved(where, label)
            elif not method:
                rep.claim(False, where, f"Unknown method {label}")
            else:
                rep.claim(True, where, label)
                for key in node.keywords:
                    if key.arg:
                        rep.claim_name(corpus, key.arg, where, "argument")

    Calls().visit(tree)
    return handled
