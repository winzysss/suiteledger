from pathlib import Path
from xml.parsers import expat

from .model import Case, InputError

MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_DEPTH = 128


def read_junit(path: Path) -> dict[Case, bool]:
    """Read test identities and skip outcomes from a JUnit-style XML file."""
    parser = expat.ParserCreate(namespace_separator="}")
    cases = {}
    elements = []
    suites = []
    case = None
    skipped = False
    failed = False
    completed = False

    def invalid(message: str) -> InputError:
        return InputError(f"{path}:{parser.CurrentLineNumber}: {message}")

    def reject_doctype(*_):
        raise invalid("DOCTYPE declarations are forbidden")

    def start(tag: str, attributes: dict[str, str]):
        nonlocal case, skipped, failed, completed

        tag = tag.rsplit("}", 1)[-1]
        parent = elements[-1] if elements else None
        elements.append(tag)
        if len(elements) > MAX_DEPTH:
            raise invalid(f"XML nesting exceeds {MAX_DEPTH} levels")
        if parent is None and tag not in {"testsuite", "testsuites"}:
            raise invalid("expected a testsuite or testsuites root element")
        if case is not None and tag in {"testcase", "testsuite", "testsuites"}:
            raise invalid("unexpected nested suite or case inside a testcase")
        if tag == "testsuite" and parent in {None, "testsuite", "testsuites"}:
            suites.append((len(elements), attributes.get("name", "")))
        if tag == "testcase":
            if parent != "testsuite" or not suites or suites[-1][0] != len(elements) - 1:
                raise invalid("testcase must be a direct child of a testsuite")
            name = attributes.get("name", "")
            if not name.strip():
                raise invalid("testcase has no name")
            classname = attributes.get("classname", "")
            suite = () if classname else tuple(name for _, name in suites)
            case = Case(classname, suite, name)
            status, result = attributes.get("status"), attributes.get("result")
            skipped = status == "notrun" and result in {None, "suppressed"}
            completed = status == "run" and result == "completed"
            failed = False
        elif parent == "testcase":
            skipped |= tag == "skipped"
            failed |= tag in {"failure", "error"}

    def end(_):
        nonlocal case

        if elements[-1] == "testcase":
            if case in cases:
                raise invalid(f"duplicate test identity {case!r}")
            # GoogleTest can record a skip after an assertion has already failed.
            if skipped and failed and not completed:
                raise invalid(f"conflicting outcomes for {case!r}")
            cases[case] = skipped and not failed
            case = None
        if suites and suites[-1][0] == len(elements):
            suites.pop()
        elements.pop()

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.StartDoctypeDeclHandler = reject_doctype

    try:
        with path.open("rb") as stream:
            consumed = 0
            while block := stream.read(64 * 1024):
                consumed += len(block)
                if consumed > MAX_FILE_BYTES:
                    raise invalid(f"report exceeds {MAX_FILE_BYTES // (1024 * 1024)} MiB")
                parser.Parse(block, False)
        parser.Parse(b"", True)
    except (OSError, expat.ExpatError, LookupError, ValueError) as exc:
        if isinstance(exc, InputError):
            raise
        raise InputError(f"{path}: {exc}") from exc
    finally:
        # The callbacks close over the parser through invalid().
        parser.StartElementHandler = None
        parser.EndElementHandler = None
        parser.StartDoctypeDeclHandler = None
    return cases
