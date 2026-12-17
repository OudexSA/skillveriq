"""Optional local grammars. No downloads or builds during source analysis."""
import importlib
from functools import lru_cache

GRAMMARS = {
    "JavaScript": ("javascript", "language"), "TypeScript": ("typescript", "language_typescript"),
    "Go": ("go", "language"), "Rust": ("rust", "language"), "Java": ("java", "language"),
    "C#": ("c_sharp", "language"), "PHP": ("php", "language_php"), "TSX": ("typescript", "language_tsx"),
}
DECLS = {"function_declaration", "function_definition", "method_declaration", "method_definition",
         "function_item", "function_signature_item", "method_signature", "constructor_declaration"}
OWNERS = {"class_declaration", "interface_declaration", "class_definition", "struct_declaration",
          "trait_item", "impl_item", "interface_definition"}


@lru_cache(None)
def parser(lang):
    from tree_sitter import Language, Parser
    module, fn = GRAMMARS[lang]
    grammar = getattr(importlib.import_module("tree_sitter_" + module), fn)()
    return Parser(Language(grammar))


def extract(lang, text, path):
    if lang not in GRAMMARS:
        return None
    try:
        engine = parser("TSX" if path.endswith(".tsx") else lang)
    except (ImportError, AttributeError, TypeError, ValueError):
        return None
    tree = engine.parse(text.encode())
    if tree.root_node.has_error:
        return None
    result = []
    pending = [(tree.root_node, None)]
    while pending:
        node, owner = pending.pop()
        name = node.child_by_field_name("name")
        if node.type == "impl_item":
            name = node.child_by_field_name("type")
        if node.type in OWNERS and name:
            owner = name.text.decode()
        if node.type == "variable_declarator":
            value = node.child_by_field_name("value")
            if value and value.type in ("arrow_function", "function_expression"):
                node = value
        if node.type in DECLS | {"arrow_function", "function_expression"} and name:
            args = node.child_by_field_name("parameters") or node.child_by_field_name("parameter")
            receiver = node.child_by_field_name("receiver")
            owner = receiver.text.decode() if receiver else owner
            body = node.child_by_field_name("body")
            head = node.text[:body.start_byte-node.start_byte] if body else node.text
            result.append(dict(name=name.text.decode(), at=f"{path}:{node.start_point[0]+1}",
                               sig=" ".join(head.decode().split())[:300], doc="", parser="tree-sitter",
                               signature=dict(parameters=args.text.decode() if args else "",
                                              header=" ".join(head.decode().split())),
                               **({"owner": owner} if owner else {})))
            continue
        pending.extend((child, owner) for child in reversed(node.named_children))
    return result
