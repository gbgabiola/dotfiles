"""Check that the editor and terminal reference settings load as their apps expect."""

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
VSCODE_SETTINGS = ROOT / "vscode/User/settings.json"
VSCODE_SNIPPETS = sorted((ROOT / "vscode/User/snippets").glob("*.json"))
TERMINAL_SETTINGS = ROOT / "windows-terminal/settings.json"


def reject_duplicates(pairs):
    keys = [key for key, _ in pairs]
    duplicates = sorted({key for key in keys if keys.count(key) > 1})
    if duplicates:
        raise ValueError(f"duplicate keys: {', '.join(duplicates)}")
    return dict(pairs)


def load_jsonc(text):
    """Parse JSON with comments and trailing commas, as VS Code and Windows Terminal do."""
    output = []
    index = 0
    while index < len(text):
        character = text[index]
        if character == '"':
            end = index + 1
            while text[end] != '"':
                end += 2 if text[end] == "\\" else 1
            output.append(text[index:end + 1])
            index = end + 1
        elif text.startswith("//", index):
            end = text.find("\n", index)
            index = len(text) if end < 0 else end
        elif text.startswith("/*", index):
            index = text.index("*/", index + 2) + 2
        else:
            output.append(character)
            index += 1

    # Drop commas that only precede a closing bracket once comments are gone.
    cleaned = []
    for token in output:
        if token.startswith('"'):
            cleaned.append(token)
        elif token in "}]" and cleaned:
            position = len(cleaned) - 1
            while position >= 0 and cleaned[position].isspace():
                position -= 1
            if position >= 0 and cleaned[position] == ",":
                del cleaned[position]
            cleaned.append(token)
        else:
            cleaned.append(token)
    return json.loads("".join(cleaned), object_pairs_hook=reject_duplicates)


def load(path):
    return load_jsonc(path.read_text(encoding="utf-8"))


class JsoncLoaderTests(unittest.TestCase):
    def test_keeps_comment_markers_inside_strings(self):
        self.assertEqual(
            load_jsonc('{"url": "https://example.invalid/*x*/", // note\n}'),
            {"url": "https://example.invalid/*x*/"},
        )

    def test_rejects_duplicate_keys(self):
        with self.assertRaisesRegex(ValueError, "duplicate keys: a"):
            load_jsonc('{"a": 1, /* again */ "a": 2}')


class EditorSettingsTests(unittest.TestCase):
    def test_vscode_settings_load_without_duplicate_keys(self):
        settings = load(VSCODE_SETTINGS)
        self.assertEqual(settings["workbench.colorTheme"], "Dracula")

    def test_vscode_snippets_define_prefix_and_body(self):
        self.assertTrue(VSCODE_SNIPPETS)
        for path in VSCODE_SNIPPETS:
            for name, snippet in load(path).items():
                with self.subTest(file=path.name, snippet=name):
                    self.assertIsInstance(snippet.get("prefix"), (str, list))
                    self.assertIsInstance(snippet.get("body"), (str, list))

    def test_windows_terminal_references_defined_entries(self):
        settings = load(TERMINAL_SETTINGS)
        profiles = {profile["guid"] for profile in settings["profiles"]["list"]}
        self.assertIn(settings["defaultProfile"], profiles)
        actions = {action["id"] for action in settings["actions"]}
        for binding in settings["keybindings"]:
            with self.subTest(keys=binding["keys"]):
                self.assertIn(binding["id"], actions)


if __name__ == "__main__":
    unittest.main()
