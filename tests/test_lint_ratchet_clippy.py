import json
from pathlib import Path
import runpy
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools"
CORE = runpy.run_path(str(TOOLS / "lint-ratchet.py"))
PARSE = runpy.run_path(str(TOOLS / "lint_ratchet_clippy.py"))["parse"]
CALLBACKS = {name: CORE[name] for name in ("read_json", "report_path", "diagnostic", "require")}
ROOT = "/checkout"
MANIFEST = "crates/probe/Cargo.toml"
SOURCE = "crates/probe/src/lib.rs"
SUPPORT = "crates/probe/src/support.rs"
PACKAGE_ID = f"path+file://{ROOT}/crates/probe#app-pkg@0.1.0"
FINISHED = {"reason": "build-finished", "success": True}


def artifact(**overrides):
    return {"reason": "compiler-artifact", "package_id": PACKAGE_ID,
            "manifest_path": f"{ROOT}/{MANIFEST}",
            "target": {"name": "app_core", "kind": ["lib"], "src_path": f"{ROOT}/{SOURCE}"},
            "features": [], "fresh": False, **overrides}


def warning(**overrides):
    return {"level": "warning", "code": {"code": "clippy::needless_bool"},
            "message": "this if-then-else expression returns a bool literal",
            "children": [{"level": "help", "children": []}],
            "spans": [{"is_primary": True, "file_name": "src/lib.rs", "expansion": None,
                       "line_start": 1, "column_start": 2, "line_end": 1, "column_end": 4}],
            **overrides}


def compiler_message(message=None, **overrides):
    unit = artifact()
    return {"reason": "compiler-message", "package_id": unit["package_id"], "manifest_path": "Cargo.toml",
            "target": {**unit["target"], "src_path": "src/lib.rs"},
            "message": warning() if message is None else message, **overrides}


def json_lines(*records):
    return b"".join(json.dumps(record).encode("utf-8") + b"\n" for record in records)


class ClippyAdapterTests(unittest.TestCase):
    def setUp(self):
        self.sources = {
            path: {"sha256": CORE["digest"](text.encode("utf-8")),
                   "lines": [[CORE["digest"](text.encode("utf-8")), len(text)]]}
            for path, text in ((SOURCE, "🍊ab"), (SUPPORT, "clean source"))
        }
        self.facts = {
            "tool": "clippy", "exit_status": 0, "report_root": ROOT,
            "working_directory": "crates/probe", "scope": "crates/probe/src",
            "coverage": {"complete": True, "proof": "Reviewed full source inventory",
                         "files": {path: evidence["sha256"] for path, evidence in self.sources.items()}},
            "compilation": {"complete": True, "proof": "Reviewed isolated compilation and report",
                            "unit": {"manifest": MANIFEST, "package": "app-pkg", "target_name": "app_core",
                                     "target_kind": ["lib"], "features": [], "target_triple": "host",
                                     "profile": "dev"}},
        }

    def parse(self, *records):
        return self.parse_bytes(json_lines(*records))

    def parse_bytes(self, data):
        return PARSE(data, self.facts, self.sources, **CALLBACKS)

    def test_warning_has_codepoint_range_and_normalized_identity(self):
        self.assertNotIn(MANIFEST, self.sources)
        result = self.parse(compiler_message(), artifact(), FINISHED)
        self.assertEqual(result, [{
            "path": SOURCE, "rule": "clippy::needless_bool", "severity": 1, "start": [1, 2], "end": [1, 4],
            "identity": CORE["diagnostic"](SOURCE, "clippy::needless_bool", warning()["message"], 1,
                                           None, [1, 2], [1, 4], self.sources)["identity"],
        }])

    def test_clean_unit_with_dependency_artifact_and_build_script(self):
        dep_id = "registry+https://example.test/index#dep@1.0.0"
        dep = artifact(package_id=dep_id, manifest_path="/cargo/dep/Cargo.toml",
                       target={"name": "dep", "kind": ["lib"], "src_path": "/cargo/dep/src/lib.rs"})
        build_script = {"reason": "build-script-executed", "package_id": dep_id}
        self.assertEqual(self.parse(dep, build_script, artifact(), FINISHED), [])

    def test_verified_cache_and_opaque_id(self):
        self.facts["compilation"]["proof"] = "Reviewed equivalent cached compiler inputs and diagnostic replay"
        package_id = "opaque cargo metadata id"
        report = json_lines(compiler_message(package_id=package_id), artifact(package_id=package_id, fresh=True),
                            FINISHED)
        self.assertEqual(len(self.parse_bytes(report.rstrip(b"\n"))), 1)

    def test_matching_features_do_not_depend_on_artifact_order(self):
        self.facts["compilation"]["unit"]["features"] = ["first", "second"]
        self.assertEqual(self.parse(artifact(features=["second", "first"]), FINISHED), [])

    def test_incompatible_or_ambiguous_artifacts(self):
        target = artifact()["target"]
        cases = [
            (),
            (artifact(manifest_path="/checkout/other/Cargo.toml"),),
            (artifact(package_id="path+file:///checkout/crates/probe#wrong-package@0.1.0"),),
            (artifact(target={**target, "name": "other"}),),
            (artifact(target={**target, "kind": ["bin"]}),),
            (artifact(features=["unexpected"]),),
            (artifact(fresh=1),),
            (artifact(), artifact()),
            (artifact(), artifact(target={**target, "kind": ["custom-build"]})),
            (artifact(), artifact(manifest_path="/checkout/other/Cargo.toml")),
            (artifact(), {"reason": "build-script-executed", "package_id": PACKAGE_ID}),
        ]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(CORE["Unavailable"]):
                self.parse(*case, FINISHED)

    def test_compiler_messages_must_match_reviewed_artifact(self):
        target = compiler_message()["target"]
        cases = [
            compiler_message(package_id="another opaque id"),
            compiler_message(manifest_path="/checkout/crates/other/Cargo.toml"),
            compiler_message(target={**target, "name": "another_target"}),
            compiler_message(target={**target, "kind": ["bin"]}),
            compiler_message(target={**target, "src_path": "src/support.rs"}),
        ]
        for record in cases:
            with self.subTest(record=record), self.assertRaises(CORE["Unavailable"]):
                self.parse(record, artifact(), FINISHED)

    def test_missing_failed_or_nonterminal_build_finished(self):
        cases = [(artifact(),), (artifact(), {**FINISHED, "success": False}),
                 (artifact(), {**FINISHED, "success": 1}), (FINISHED, artifact()),
                 (artifact(), FINISHED, FINISHED)]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(CORE["Unavailable"]):
                self.parse(*case)

    def test_malformed_truncated_or_unknown_records(self):
        cases = [b'{"reason":"build-finished","success":tru',
                 b'{"reason":"build-finished","success":false,"success":true}\n',
                 b"[]\n" + json_lines(FINISHED), b"\n" + json_lines(FINISHED),
                 json_lines({"reason": "other"}, FINISHED),
                 json_lines({"reason": "build-script-executed", "package_id": "dep", "success": False}, FINISHED)]
        for suffix in cases:
            with self.subTest(suffix=suffix), self.assertRaises(CORE["Unavailable"]):
                self.parse_bytes(json_lines(artifact()) + suffix)

    def test_failing_or_unidentified_diagnostics_are_unavailable(self):
        for message in (warning(level="error"), warning(code=None), warning(code={"code": ""}),
                        warning(children=[{"level": "failure-note"}])):
            with self.subTest(message=message), self.assertRaises(CORE["Unavailable"]):
                self.parse(compiler_message(message), artifact(), FINISHED)

    def test_unproven_primary_span_is_unavailable(self):
        primary = warning()["spans"][0]
        cases = [[], [primary, primary], [{**primary, "is_primary": 1}],
                 [{**primary, "expansion": {}}], [{**primary, "column_start": True}],
                 [{**primary, "column_end": 5}], [{**primary, "column_end": 1}],
                 [{**primary, "line_end": 2}], [{**primary, "file_name": "../src/lib.rs"}],
                 [{**primary, "file_name": "/outside/src/lib.rs"}],
                 [{**primary, "file_name": "src/uncovered.rs"}]]
        for spans in cases:
            with self.subTest(spans=spans), self.assertRaises(CORE["Unavailable"]):
                self.parse(compiler_message(warning(spans=spans)), artifact(), FINISHED)


if __name__ == "__main__":
    unittest.main()
