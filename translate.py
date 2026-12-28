#!/usr/bin/env python3
"""Build a Persian copy of the Django UI using the installed Argos model."""

from __future__ import annotations

import json
import re
import shutil
import ast
from collections import Counter
from pathlib import Path
from typing import Any
from html.parser import HTMLParser

from bs4 import BeautifulSoup, Comment, Doctype, NavigableString, Tag


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "English_web_application"
OUTPUT = ROOT / "fa"
APP_OUTPUT = OUTPUT
CACHE_PATH = OUTPUT / ".translation_cache.json"
OVERRIDES_PATH = OUTPUT / "overrides.json"
GLOSSARY_PATH = ROOT / "glossary.json"

VISIBLE_ATTRIBUTES = {"title", "alt", "placeholder", "aria-label"}
TEMPLATE_TOKEN = re.compile(r"({%.*?%}|{{.*?}}|{#.*?#})", re.DOTALL)
TEMPLATE_PLACEHOLDER = re.compile(r"ZXQHTMLTPL\d{5}XQZ")
SKIP_TEXT_TAGS = {"script", "style", "code", "pre", "svg", "math", "textarea"}
PROTECTED_TOKEN = re.compile(
    r"(\$\$.*?\$\$|\$[^$\r\n]+\$|\\\(.*?\\\)|\\\[.*?\\\)|`[^`\r\n]+`)",
    re.DOTALL,
)
JS_INTERPOLATION = re.compile(r"\$\{[^{}]*\}")
LATIN_WORD = re.compile(r"\b[A-Za-z]{3,}\b")
PERSIAN_LETTER = re.compile(r"[\u0600-\u06ff]")
FORMULA_PATTERN = re.compile(
    r"\$\$.*?\$\$|\$[^$\r\n]+\$|\\\(.*?\\\)|\\\[.*?\\\]", re.DOTALL
)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as file:
        return json.load(file)


class BuildTimeSentencizer:
    def split_sentences(self, text: str) -> list[str]:
        return [text]


class TemplateAttributeProtector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.tags: list[tuple[int, int, str, str]] = []
        self.line_offsets = [0]

    def protect(self, source: str) -> tuple[str, dict[str, str]]:
        self.line_offsets.extend(
            offset + 1 for offset, char in enumerate(source) if char == "\n"
        )
        self.feed(source)
        edits: list[tuple[int, int, str]] = []
        protected: dict[str, str] = {}
        for index, (start, end, tag_name, raw_tag) in enumerate(self.tags):
            if not TEMPLATE_TOKEN.search(raw_tag):
                continue
            marker = f"ZXQTAG{index:05d}XQZ"
            protected[marker] = raw_tag
            slash = " /" if raw_tag.rstrip().endswith("/>") else ""
            proxy = f'<{tag_name} data-fa-tag="{marker}"{slash}>'
            edits.append((start, end, proxy))
        for start, end, proxy in reversed(edits):
            source = source[:start] + proxy + source[end:]
        return source, protected

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record_tag(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record_tag(tag)

    def _record_tag(self, tag: str) -> None:
        line, column = self.getpos()
        start = self.line_offsets[line - 1] + column
        raw_tag = self.get_starttag_text()
        self.tags.append((start, start + len(raw_tag), tag, raw_tag))


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(value, file, ensure_ascii=False, indent=2, sort_keys=True)
        file.write("\n")


def protect_matches(
    text: str, pattern: re.Pattern[str], protected: dict[str, str], prefix: str
) -> str:
    marker_type = "G" if prefix.startswith("G") else "P"

    def replace(match: re.Match[str]) -> str:
        marker = f"<{marker_type}{len(protected):02d}>"
        protected[marker] = match.group(0)
        return marker

    return pattern.sub(replace, text)


def translate_unit(
    source: str,
    translator: Any,
    cache: dict[str, str],
    overrides: dict[str, str],
    glossary: dict[str, str],
    failures: list[dict[str, str]],
    untranslated: list[dict[str, str]],
    translated_strings: list[tuple[str, str]],
    template_values: dict[str, str] | None = None,
) -> str:
    if not source.strip():
        return source

    leading = source[: len(source) - len(source.lstrip())]
    trailing = source[len(source.rstrip()) :]
    content = source.strip()
    if PERSIAN_LETTER.search(content):
        if LATIN_WORD.search(content):
            untranslated.append(
                {"source": content, "reason": "Latin text remains beside Persian text"}
            )
        return source
    canonical = content
    reverse_template_values: dict[str, str] = {}
    if template_values:
        for marker, original in template_values.items():
            canonical = canonical.replace(marker, original)
            reverse_template_values[original] = marker
    if canonical in overrides:
        output = overrides[canonical]
        for original, marker in reverse_template_values.items():
            output = output.replace(original, marker)
        translated_strings.append((canonical, output))
        record_untranslated(canonical, output, untranslated)
        return leading + output + trailing
    if not LATIN_WORD.search(content):
        return source
    if not TEMPLATE_PLACEHOLDER.sub("", content).strip():
        return source

    cache_key = json.dumps([content, glossary], ensure_ascii=False, sort_keys=True)
    if cache_key in cache:
        output = cache[cache_key]
        translated_strings.append((content, output))
        record_untranslated(content, output, untranslated)
        return leading + output + trailing

    protected: dict[str, str] = {}
    glossary_markers: dict[str, str] = {}
    safe = protect_matches(content, TEMPLATE_PLACEHOLDER, protected, "TPL")
    safe = protect_matches(safe, PROTECTED_TOKEN, protected, "KEEP")
    safe = protect_matches(safe, JS_INTERPOLATION, protected, "JS")

    ordered_terms = sorted(glossary, key=len, reverse=True)
    for index, term in enumerate(ordered_terms):
        term_pattern = re.compile(
            rf"(?<![A-Za-z]){re.escape(term)}(?![A-Za-z])", re.IGNORECASE
        )
        prior_markers = set(protected)
        safe = protect_matches(safe, term_pattern, protected, f"G{index:02d}")
        for marker in set(protected) - prior_markers:
            glossary_markers[marker] = term

    try:
        output = translator.translate(safe)
    except Exception as error:
        failures.append({"source": content, "reason": f"Argos error: {error}"})
        untranslated.append({"source": content, "reason": "Argos translation failed"})
        return source

    missing = [marker for marker in protected if output.count(marker) != 1]
    if missing:
        failures.append(
            {
                "source": content,
                "reason": "Placeholder mismatch: " + ", ".join(missing),
            }
        )
        untranslated.append({"source": content, "reason": "Placeholder mismatch"})
        return source

    for marker, original in protected.items():
        if marker in glossary_markers:
            output = output.replace(marker, glossary[glossary_markers[marker]])
        else:
            output = output.replace(marker, original)

    cache[cache_key] = output
    translated_strings.append((content, output))
    record_untranslated(content, output, untranslated)
    return leading + output + trailing


def record_untranslated(
    source: str, output: str, untranslated: list[dict[str, str]]
) -> None:
    visible = JS_INTERPOLATION.sub("", output)
    if LATIN_WORD.search(visible) and not PERSIAN_LETTER.search(visible):
        untranslated.append({"source": source, "reason": "No Persian text in output"})
    elif LATIN_WORD.search(visible):
        untranslated.append(
            {"source": source, "reason": "Latin text remains; check if intentional"}
        )


def translate_js(
    source: str,
    translator: Any,
    cache: dict[str, str],
    overrides: dict[str, str],
    glossary: dict[str, str],
    failures: list[dict[str, str]],
    untranslated: list[dict[str, str]],
    translated_strings: list[tuple[str, str]],
    template_values: dict[str, str] | None = None,
) -> str:
    edits: list[tuple[int, int, str]] = []
    index = 0
    length = len(source)

    while index < length:
        if source.startswith("//", index):
            newline = source.find("\n", index + 2)
            index = length if newline == -1 else newline + 1
            continue
        if source.startswith("/*", index):
            end_comment = source.find("*/", index + 2)
            index = length if end_comment == -1 else end_comment + 2
            continue

        quote = source[index]
        if quote not in {"'", '"', "`"}:
            index += 1
            continue

        start = index
        index += 1
        content_start = index
        escaped = False
        while index < length:
            char = source[index]
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                break
            index += 1
        if index >= length:
            continue

        raw_content = source[content_start:index]
        after = index + 1
        index = after
        context = source[max(0, start - 100) : start]
        is_ui_string = bool(
            re.search(
                r"(?:message|textContent|innerText|title|placeholder|ariaLabel)\s*[:=]\s*$",
                context,
            )
            or re.search(r"(?:showToast|showNotification|alert|confirm|prompt)\s*\(\s*$", context)
            or re.search(
                r"setAttribute\(\s*['\"](?:aria-label|title|placeholder)['\"]\s*,\s*$",
                context,
            )
        )
        if re.search(r"\bstyle\.(?:cssText|textContent)\s*=\s*$", context):
            is_ui_string = False
        if not is_ui_string or not LATIN_WORD.search(raw_content):
            continue

        decoded = raw_content.replace(r"\'", "'").replace(r"\"", '"')
        translated = translate_unit(
            decoded,
            translator,
            cache,
            overrides,
            glossary,
            failures,
            untranslated,
            translated_strings,
            template_values,
        )
        encoded = translated.replace("\\", "\\\\")
        if quote == "'":
            encoded = encoded.replace("'", r"\'")
        elif quote == '"':
            encoded = encoded.replace('"', r'\"')
        else:
            encoded = encoded.replace("`", r"\`")
        edits.append((content_start, after - 1, encoded))

    for start, end, value in reversed(edits):
        source = source[:start] + value + source[end:]
    return source


def translate_html(
    source: str,
    translator: Any,
    cache: dict[str, str],
    overrides: dict[str, str],
    glossary: dict[str, str],
    failures: list[dict[str, str]],
    untranslated: list[dict[str, str]],
    translated_strings: list[tuple[str, str]],
    runtime_strings: dict[str, dict[str, str]],
) -> tuple[str, Counter[str], int, Counter[str], int]:
    protected_source, protected_tags = TemplateAttributeProtector().protect(source)
    template_values: dict[str, str] = {}

    def preserve_template(match: re.Match[str]) -> str:
        marker = f"ZXQHTMLTPL{len(template_values):05d}XQZ"
        template_values[marker] = match.group(0)
        return marker

    protected_source = TEMPLATE_TOKEN.sub(preserve_template, protected_source)
    soup = BeautifulSoup(protected_source, "html.parser")
    source_tags = Counter(tag.name for tag in soup.find_all(True))
    source_formulas = count_formulas(soup)
    for element in soup.find_all(True):
        if element.name == "html":
            element["lang"] = "fa"
            element["dir"] = "rtl"
        for attribute in VISIBLE_ATTRIBUTES:
            if attribute in element.attrs:
                value = element.attrs[attribute]
                if isinstance(value, str):
                    element.attrs[attribute] = translate_unit(
                        value,
                        translator,
                        cache,
                        overrides,
                        glossary,
                        failures,
                        untranslated,
                        translated_strings,
                    )
        if (
            element.name == "meta"
            and (
                element.get("name", "").lower() in {"description", "twitter:title", "twitter:description"}
                or element.get("property", "").lower() in {"og:title", "og:description"}
            )
            and element.get("content")
        ):
            element["content"] = translate_unit(
                element["content"],
                translator,
                cache,
                overrides,
                glossary,
                failures,
                untranslated,
                translated_strings,
            )
        if element.name == "input" and element.get("type") in {"submit", "button", "reset"}:
            if element.get("value"):
                element["value"] = translate_unit(
                    element["value"],
                    translator,
                    cache,
                    overrides,
                    glossary,
                    failures,
                    untranslated,
                    translated_strings,
                )

    for node in list(soup.find_all(string=True)):
        if isinstance(node, (Comment, Doctype)):
            continue
        if any(
            parent.name in SKIP_TEXT_TAGS - {"script"}
            for parent in node.parents
            if isinstance(parent, Tag)
        ):
            continue
        if not isinstance(node, NavigableString):
            continue
        dynamic_value = str(node).strip()
        dynamic_marker = next(
            (
                (marker, value)
                for marker, value in template_values.items()
                if marker == dynamic_value
            ),
            None,
        )
        if dynamic_marker:
            variable_match = re.fullmatch(
                r"{{\s*(error|title|message)\s*}}", dynamic_marker[1]
            )
            if variable_match and runtime_strings.get(variable_match[1]):
                variable = variable_match[1]
                cases = runtime_strings[variable]
                parts = []
                for index, (source_value, translated_value) in enumerate(cases.items()):
                    quote = '"' if "'" in source_value and '"' not in source_value else "'"
                    if quote in source_value:
                        failures.append(
                            {
                                "source": source_value,
                                "reason": "Could not safely quote dynamic template value",
                            }
                        )
                        continue
                    condition = "if" if index == 0 else "elif"
                    parts.append(
                        f"{{% {condition} {variable} == {quote}{source_value}{quote} %}}"
                        f"{translated_value}"
                    )
                parts.append(f"{{% else %}}{{{{ {variable} }}}}{{% endif %}}")
                original_text = str(node)
                leading = original_text[: len(original_text) - len(original_text.lstrip())]
                trailing = original_text[len(original_text.rstrip()) :]
                node.replace_with(leading + "".join(parts) + trailing)
                continue
        if node.parent and node.parent.name == "script":
            node.replace_with(
                translate_js(
                    str(node),
                    translator,
                    cache,
                    overrides,
                    glossary,
                    failures,
                    untranslated,
                    translated_strings,
                    template_values,
                )
            )
        else:
            node.replace_with(
                translate_unit(
                    str(node),
                    translator,
                    cache,
                    overrides,
                    glossary,
                    failures,
                    untranslated,
                    translated_strings,
                    template_values,
                )
            )

    html = soup.find("html")
    if html:
        if "{% load static %}" not in source:
            load_tag = NavigableString("{% load static %}")
            insert_at = 1 if soup.contents and isinstance(soup.contents[0], Doctype) else 0
            soup.insert(insert_at, load_tag)
        head = html.find("head")
        if head is None:
            head = soup.new_tag("head", attrs={"data-fa-rtl-head": ""})
            html.insert(0, head)
        rtl_link = soup.new_tag(
            "link",
            rel="stylesheet",
            href="{% static 'CSS/fa-rtl.css' %}",
            attrs={"data-fa-rtl": ""},
        )
        head.append(rtl_link)

    tag_counts = Counter(
    tag.name
    for tag in soup.find_all(True)
    if not tag.has_attr("data-fa-rtl") and not tag.has_attr("data-fa-rtl-head")
    )
    formulas = count_formulas(soup)
    output = str(soup)
    for marker, original in template_values.items():
        output = output.replace(marker, original)
    for marker, original in protected_tags.items():
        proxy = f'data-fa-tag="{marker}"'
        position = output.find(proxy)
        if position == -1:
            failures.append(
                {"source": original, "reason": "Protected template attribute tag was lost"}
            )
            continue
        start = output.rfind("<", 0, position)
        end = output.find(">", position) + 1
        output = output[:start] + original + output[end:]
    return output, source_tags, source_formulas, tag_counts, formulas


def collect_runtime_strings() -> dict[str, set[str]]:
    strings: dict[str, set[str]] = {"error": set(), "title": set(), "message": set()}

    def literal_string(node: ast.AST) -> str | None:
        try:
            value = ast.literal_eval(node)
        except (ValueError, TypeError, SyntaxError):
            return None
        return value if isinstance(value, str) else None

    for path in SOURCE.rglob("views.py"):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as error:
            raise RuntimeError(f"Cannot inspect user-facing view strings in {path}: {error}") from error
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and key.value in strings:
                        text = literal_string(value)
                        if text:
                            strings[key.value].add(text)
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                value_node = node.value
                for target in targets:
                    if (
                        isinstance(target, ast.Subscript)
                        and isinstance(target.slice, ast.Constant)
                        and target.slice.value in strings
                    ):
                        text = literal_string(value_node)
                        if text:
                            strings[target.slice.value].add(text)
    return strings


def translate_runtime_strings(
    source_strings: dict[str, set[str]],
    translator: Any,
    cache: dict[str, str],
    overrides: dict[str, str],
    glossary: dict[str, str],
    failures: list[dict[str, str]],
    untranslated: list[dict[str, str]],
    translated_strings: list[tuple[str, str]],
) -> dict[str, dict[str, str]]:
    translations: dict[str, dict[str, str]] = {}
    for variable, values in source_strings.items():
        translations[variable] = {}
        for source in sorted(values):
            translations[variable][source] = translate_unit(
                source,
                translator,
                cache,
                overrides,
                glossary,
                failures,
                untranslated,
                translated_strings,
            ).strip()
    return translations


def count_formulas(soup: BeautifulSoup) -> int:
    count = len(soup.find_all(["math", "mjx-container"]))
    count += len(soup.select(".MathJax, .katex, .math"))
    count += sum(len(FORMULA_PATTERN.findall(str(node))) for node in soup.find_all(string=True))
    return count


def write_review(
    failures: list[dict[str, str]],
    untranslated: list[dict[str, str]],
    translated_strings: list[tuple[str, str]],
    structure_checks: list[dict[str, int | str]],
) -> None:
    unique_untranslated = {
        (item["source"], item["reason"]) for item in untranslated
    }
    lines = [
        "# Translation review",
        "",
        "Generated with the local Argos Translate `en -> fa` model. Machine output has "
        "not been independently quality-checked; a fluent Persian reviewer should review "
        "all translated sentences before release.",
        "",
        f"- Translated text units: {len(translated_strings)}",
        f"- Placeholder failures: {len(failures)}",
        f"- Untranslated or Latin-containing units: {len(unique_untranslated)}",
        "",
        "## Untranslated strings and remaining Latin text",
        "",
    ]
    if unique_untranslated:
        for text, reason in sorted(unique_untranslated):
            lines.extend((f"- **{reason}:** `{text}`",))
    else:
        lines.append("- None detected by the basic Latin-script check.")

    lines.extend(("", "## Placeholder failures", ""))
    if failures:
        for item in failures:
            lines.append(f"- `{item['source']}` — {item['reason']}")
    else:
        lines.append("- None. Every protected placeholder found in the translated output.")

    lines.extend(("", "## HTML element and formula counts", ""))
    lines.append(f"- Templates checked: {len(structure_checks)}")
    lines.append(
        "- Total HTML elements (English / Persian): "
        f"{sum(int(item['source_elements']) for item in structure_checks)} / "
        f"{sum(int(item['output_elements']) for item in structure_checks)}"
    )
    lines.append(
        "- Total formulas (English / Persian): "
        f"{sum(int(item['source_formulas']) for item in structure_checks)} / "
        f"{sum(int(item['output_formulas']) for item in structure_checks)}"
    )
    for item in structure_checks:
        lines.append(
            f"- `{item['file']}`: elements {item['source_elements']} / "
            f"{item['output_elements']}; formulas {item['source_formulas']} / "
            f"{item['output_formulas']}"
        )

    lines.extend(("", "## Sentences for human review", ""))
    if translated_strings:
        for source, output in translated_strings:
            lines.append(f"- EN: {source}")
            lines.append(f"  FA: {output}")
    else:
        lines.append("- No text was translated.")

    lines.extend(
        (
            "",
            "## Known coverage notes",
            "",
            "- Python view error/title/message strings are embedded as build-time Django "
            "conditions. Arbitrary user/database-provided values are not translated.",
            "- The installed Argos en-fa package includes a legacy Stanza tokenizer "
            "checkpoint rejected by its current restricted PyTorch loader. This build "
            "feeds each complete text unit directly through Argos instead of loading "
            "that checkpoint; translation itself remains Argos and runs locally.",
            "- Terms left in Latin script may be product names, abbreviations, or "
            "untranslated content; each occurrence is listed above for review.",
            "",
        )
    )
    (OUTPUT / "review.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not SOURCE.is_dir():
        raise SystemExit(f"Source Django project not found: {SOURCE}")

    try:
        import argostranslate.translate as argos_translate
    except ImportError as error:
        raise SystemExit(
            "argostranslate is missing. Install it into the project .venv before building."
        ) from error

    languages = argos_translate.get_installed_languages()
    english = next((language for language in languages if language.code == "en"), None)
    persian = next((language for language in languages if language.code == "fa"), None)
    if not english or not persian or not english.get_translation(persian):
        raise SystemExit("The Argos en -> fa model is not installed; refusing to switch tools.")

    translator = english.get_translation(persian)
    underlying = getattr(translator, "underlying", translator)
    if not hasattr(underlying, "sentencizer"):
        raise SystemExit("The installed Argos translation has no sentence-boundary interface.")
    underlying.sentencizer = BuildTimeSentencizer()
    cache = load_json(CACHE_PATH, {})
    overrides = load_json(OVERRIDES_PATH, {})
    glossary = load_json(GLOSSARY_PATH, {})
    failures: list[dict[str, str]] = []
    untranslated: list[dict[str, str]] = []
    translated_strings: list[tuple[str, str]] = []
    structure_checks: list[dict[str, int | str]] = []
    runtime_strings = translate_runtime_strings(
        collect_runtime_strings(),
        translator,
        cache,
        overrides,
        glossary,
        failures,
        untranslated,
        translated_strings,
    )
    save_json(OUTPUT / "runtime_strings.json", runtime_strings)

    APP_OUTPUT.mkdir(parents=True, exist_ok=True)

    template_files = sorted(SOURCE.rglob("*.html"))
    for path in template_files:
        relative = path.relative_to(SOURCE)
        output_path = APP_OUTPUT / relative
        original = path.read_text(encoding="utf-8")
        translated, original_tags, original_formulas, output_tags, output_formulas = translate_html(
            original,
            translator,
            cache,
            overrides,
            glossary,
            failures,
            untranslated,
            translated_strings,
            runtime_strings,
        )
        structure_checks.append(
            {
                "file": str(relative),
                "source_elements": sum(original_tags.values()),
                "output_elements": sum(output_tags.values()),
                "source_formulas": original_formulas,
                "output_formulas": output_formulas,
            }
        )
        if original_tags != output_tags or original_formulas != output_formulas:
            failures.append(
                {
                    "source": str(relative),
                    "reason": "HTML element or formula count changed "
                    f"(elements {sum(original_tags.values())}->{sum(output_tags.values())}; "
                    f"formulas {original_formulas}->{output_formulas})",
                }
            )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(translated, encoding="utf-8")

    static_source = SOURCE / "static"
    if static_source.is_dir():
        for path in static_source.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(static_source)
            output_path = APP_OUTPUT / "static" / relative
            if path.suffix.lower() == ".js":
                content = translate_js(
                    path.read_text(encoding="utf-8"),
                    translator,
                    cache,
                    overrides,
                    glossary,
                    failures,
                    untranslated,
                    translated_strings,
                )
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(content, encoding="utf-8")
            else:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, output_path)

    rtl_css = APP_OUTPUT / "static" / "CSS" / "fa-rtl.css"
    rtl_css.parent.mkdir(parents=True, exist_ok=True)
    rtl_css.write_text(
        """html[lang="fa"], html[lang="fa"] body {
  direction: rtl;
  text-align: right;
  font-family: "Vazirmatn", "Noto Naskh Arabic", Tahoma, Arial, sans-serif;
}

html[lang="fa"] body,
html[lang="fa"] button,
html[lang="fa"] input,
html[lang="fa"] select,
html[lang="fa"] textarea {
  font-family: "Vazirmatn", "Noto Naskh Arabic", Tahoma, Arial, sans-serif;
}

html[lang="fa"] .sidebar-nav,
html[lang="fa"] .nav-links,
html[lang="fa"] .footer-links,
html[lang="fa"] .form-options,
html[lang="fa"] .language-row,
html[lang="fa"] .action-row {
  direction: rtl;
}

html[lang="fa"] ul,
html[lang="fa"] ol {
  padding-inline-start: 1.5em;
  padding-inline-end: 0;
}

html[lang="fa"] .sidebar,
html[lang="fa"] .login-card,
html[lang="fa"] .dashboard-main,
html[lang="fa"] .translator-card,
html[lang="fa"] .skill-copy,
html[lang="fa"] .welcome-text {
  text-align: right;
}

html[lang="fa"] input,
html[lang="fa"] textarea,
html[lang="fa"] select {
  direction: rtl;
  text-align: right;
}

html[lang="fa"] code,
html[lang="fa"] pre,
html[lang="fa"] math,
html[lang="fa"] .MathJax,
html[lang="fa"] .mjx-container,
html[lang="fa"] .katex,
html[lang="fa"] [dir="ltr"] {
  direction: ltr;
  text-align: left;
  unicode-bidi: isolate;
}
""",
        encoding="utf-8",
    )

    save_json(CACHE_PATH, cache)
    write_review(failures, untranslated, translated_strings, structure_checks)
    print(
        f"Built {len(template_files)} translated templates and "
        f"{len(list((APP_OUTPUT / 'static').rglob('*.js')))} JavaScript files under {OUTPUT}"
    )
    print(
        f"Review: {OUTPUT / 'review.md'}; placeholder/structure issues: {len(failures)}"
    )


if __name__ == "__main__":
    main()
