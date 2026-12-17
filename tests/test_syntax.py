import unittest
from unittest.mock import patch
from test_svq import svq
from svqlib import syntax


class Syntax(unittest.TestCase):
    def test_no_grammar(self):
        with patch.object(syntax, "parser", side_effect=ImportError):
            self.assertIsNone(syntax.extract("Java", "", "A.java"))

    def test_grammars(self):
        samples = {"JavaScript": "function demo(x) {}", "TypeScript": "function demo(x: number) {}",
                   "Go": "package main\nfunc demo(x int) {}\n", "Rust": "pub fn demo(x: i32) {}",
                   "Java": "class A { void demo(int x) {} }", "C#": "class A { void demo(int x) {} }",
                   "PHP": "<?php function demo($x) {}"}
        try:
            import tree_sitter
        except ImportError:
            self.skipTest("optional grammars")
        for lang, code in samples.items():
            with self.subTest(lang=lang):
                self.assertEqual(syntax.extract(lang, code, "demo")[0]["name"], "demo")
