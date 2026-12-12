import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
RESOLVER_SCRIPT_PATH = REPO_ROOT / "scripts" / "agent_model_profiles.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


RESOLVER = load_module("agent_model_profiles", RESOLVER_SCRIPT_PATH)


def write_json(directory: Path, name: str, payload: dict) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def profile_payload(
    models: dict, runtime: str = "neutral", recovery_ceiling_tiers: dict | None = None
) -> dict:
    payload = {
        "name": "test-profile",
        "runtime": runtime,
        "models": models,
    }
    if recovery_ceiling_tiers is not None:
        payload["recovery_ceiling_tiers"] = recovery_ceiling_tiers
    return payload


def codex_tiers() -> dict:
    return {
        "mini": {"model": "gpt-5.6-luna"},
        "standard": {"model": "gpt-5.6-terra"},
        "strong": {"model": "gpt-5.6-sol"},
    }


def model_set_payload(runtime: str, tiers: dict) -> dict:
    return {
        "name": "test-model-set",
        "runtime": runtime,
        "tiers": tiers,
    }


class AgentModelProfilesTest(unittest.TestCase):
    def test_builtin_profile_tiers_preserve_cost_quality_boundaries(self) -> None:
        profiles_dir = REPO_ROOT / "tools" / "agent-profiles"
        frugal = RESOLVER.load_profile("frugal", profiles_dir, "codex")
        balanced = RESOLVER.load_profile("balanced", profiles_dir, "codex")
        premium = RESOLVER.load_profile("premium", profiles_dir, "codex")

        self.assertEqual(
            {
                tier: list(frugal.models.values()).count(tier)
                for tier in RESOLVER.REQUIRED_TIERS
            },
            {"mini": 15, "standard": 27, "strong": 5},
        )
        self.assertEqual(
            {
                tier: list(balanced.models.values()).count(tier)
                for tier in RESOLVER.REQUIRED_TIERS
            },
            {"mini": 9, "standard": 28, "strong": 10},
        )
        self.assertEqual(
            {
                tier: list(premium.models.values()).count(tier)
                for tier in RESOLVER.REQUIRED_TIERS
            },
            {"mini": 9, "standard": 16, "strong": 22},
        )

        for role in (
            "art-director",
            "committee-product",
            "ux-copy-trust",
            "ux-novice",
            "ux-visual-hierarchy",
        ):
            self.assertEqual(frugal.models[role], "mini")
            self.assertEqual(balanced.models[role], "standard")

        for role in (
            "committee-kiss",
            "handoff-writer",
            "session-guide-writer",
            "test-runner",
        ):
            self.assertEqual(premium.models[role], "mini")
        self.assertEqual(premium.models["executor"], "standard")
        self.assertEqual(premium.recovery_ceiling_tiers["executor"], "strong")

        for profile in (frugal, balanced, premium):
            self.assertEqual(profile.models["executor-strong"], "strong")
        for role in (
            "analysis-correctness",
            "analysis-numerics",
            "analysis-robustness",
        ):
            self.assertEqual(frugal.models[role], "standard")
            self.assertEqual(balanced.models[role], "strong")
            self.assertEqual(premium.models[role], "strong")

    def test_premium_strong_changes_only_four_premium_role_tiers(self) -> None:
        profiles_dir = REPO_ROOT / "tools" / "agent-profiles"
        expected = json.loads((profiles_dir / "premium.json").read_text(encoding="utf-8"))
        actual = json.loads((profiles_dir / "premium-strong.json").read_text(encoding="utf-8"))
        expected["name"] = "premium-strong"
        expected["description"] = actual["description"]
        for role in ("executor", "generalist", "art-director", "ui-ux-designer"):
            self.assertEqual(expected["models"][role], "standard")
            expected["models"][role] = "strong"
        self.assertEqual(actual, expected)

    def test_opencode_fixed_catalog_raises_selected_sol_roles_by_profile(self) -> None:
        profiles_dir = REPO_ROOT / "tools" / "agent-profiles"
        catalog_dir = REPO_ROOT / "runtimes" / "opencode" / "model-sets"
        fixed = RESOLVER.load_model_set("openai-fixed", catalog_dir, "opencode")
        standard = RESOLVER.load_model_set("openai", catalog_dir, "opencode")
        raised = {"committee-qa", "executor", "ux-task-flow"}

        for name, expected in (
            ("frugal", set()),
            ("balanced", raised | {"analysis-complexity"}),
            ("premium", raised),
            ("premium-strong", raised - {"executor"}),
        ):
            with self.subTest(profile=name):
                profile = RESOLVER.load_profile(name, profiles_dir, "opencode")
                settings = RESOLVER.resolve_agent_model_settings(list(profile.models), profile, fixed)
                self.assertEqual(
                    {role for role, model in settings.items() if model == "openai/gpt-6.2-sol#high"},
                    expected,
                )
                if name in ("premium", "premium-strong"):
                    self.assertEqual(settings["analysis-complexity"], "openai/gpt-6.3-astra#high")
                plain = RESOLVER.resolve_agent_model_settings(list(profile.models), profile, standard)
                if name == "premium-strong":
                    self.assertEqual(plain["executor"], "openai/gpt-6.3-astra")
                    self.assertEqual(settings["executor"], "openai/gpt-6.3-astra#high")
                else:
                    self.assertEqual(plain["executor"], "openai/gpt-6.2-sol")
                self.assertEqual(plain["reviewer"], "openai/gpt-6.3-astra")
                self.assertEqual(settings["reviewer"], "openai/gpt-6.3-astra#high")

    def test_active_openai_binds_existing_profile_tiers_to_gpt6(self) -> None:
        profiles_dir = REPO_ROOT / "tools" / "agent-profiles"
        model_set = RESOLVER.load_model_set(
            "openai", REPO_ROOT / "runtimes/codex/model-sets", "codex"
        )
        expected = {
            "frugal": ("standard", "gpt-6.2-sol"),
            "balanced": ("strong", "gpt-6.3-astra"),
            "premium": ("strong", "gpt-6.3-astra"),
        }
        for name, (debugger_tier, debugger_model) in expected.items():
            with self.subTest(profile=name):
                profile = RESOLVER.load_profile(name, profiles_dir, "codex")
                configurations = RESOLVER.resolve_workspace_configurations(
                    ["peon", "executor", "reviewer", "debugger", "executor-strong"],
                    profile, model_set,
                )
                self.assertEqual(configurations["debugger"]["role_binding"]["model_tier"], debugger_tier)
                self.assertEqual(configurations["debugger"]["role_binding"]["model"], debugger_model)
                self.assertEqual(configurations["executor-strong"]["role_binding"]["model"], "gpt-6.3-astra")
                self.assertEqual(configurations["executor"]["role_binding"]["model"], "gpt-6.2-sol")
                self.assertEqual(configurations["peon"]["role_binding"]["model"], "gpt-6-luna")
                self.assertEqual(configurations["reviewer"]["role_binding"]["model"], "gpt-6.3-astra")
                self.assertEqual(configurations["reviewer"]["reasoning_projection"]["id"], "openai-gpt6-v1")
                self.assertEqual(configurations["reviewer"]["model_set"]["version"], "7")
                self.assertEqual(configurations["reviewer"]["reasoning_projection"]["version"], "4")

    def test_builtin_recovery_ceiling_mappings(self) -> None:
        profiles_dir = REPO_ROOT / "tools" / "agent-profiles"
        expected = {
            "frugal": {"executor": "standard", "generalist": "standard"},
            "balanced": {"executor": "strong", "generalist": "strong"},
            "premium": {"executor": "strong", "generalist": "strong"},
            "premium-strong": {"executor": "strong", "generalist": "strong"},
        }
        for name, ceilings in expected.items():
            with self.subTest(profile=name):
                profile = RESOLVER.load_profile(name, profiles_dir, "codex")
                self.assertEqual(profile.recovery_ceiling_tiers, ceilings)

    def test_only_one_active_projection_is_digest_bound(self) -> None:
        registry = json.loads((REPO_ROOT / "protocols/reasoning-projections.json").read_text(encoding="utf-8"))
        self.assertEqual([p["id"] for p in registry["projections"]], ["openai-gpt6-v1"])
        projection = registry["projections"][0]
        self.assertEqual(projection["version"], "4")
        self.assertEqual(projection["policy_version"], "3")
        self.assertEqual(projection["recovery_strategy"]["id"], "lsa-qualified-execution-v2")
        self.assertEqual(projection["recovery_strategy"]["next_efforts"], {"medium": "high", "high": "max", "max": None})
        self.assertEqual(projection["digest"], RESOLVER._sha256_digest({k: v for k, v in projection.items() if k != "digest"}))
        model_set = RESOLVER.load_model_set("openai", REPO_ROOT / "runtimes/codex/model-sets", "codex")
        RESOLVER.validate_model_set_projection(model_set)
        self.assertEqual(projection["model_sets"], [RESOLVER.model_mapping_snapshot(model_set)])

    def test_astra63_mapping_preserves_effort_and_recovery_policy(self) -> None:
        current = json.loads((REPO_ROOT / "protocols/reasoning-projections.json").read_text(encoding="utf-8"))["projections"][0]
        retired = json.loads((REPO_ROOT / "tests/fixtures/retired-reasoning-projections.json").read_text(encoding="utf-8"))
        previous = next(p for p in retired["projections"] if p["id"] == "openai-gpt6-v1" and p["version"] == "3")
        self.assertEqual(previous["model_sets"][0]["version"], "6")
        self.assertEqual(previous["model_sets"][0]["tiers"]["strong"], "gpt-6.2-astra")
        self.assertEqual(
            current["model_sets"][0]["tiers"],
            {**previous["model_sets"][0]["tiers"], "strong": "gpt-6.3-astra"},
        )
        self.assertEqual(previous["digest"], RESOLVER._sha256_digest({k: v for k, v in previous.items() if k != "digest"}))
        identity_keys = {"version", "digest", "model_sets"}
        self.assertEqual(
            {k: v for k, v in current.items() if k not in identity_keys},
            {k: v for k, v in previous.items() if k not in identity_keys},
        )
        self.assertNotEqual(current["digest"], previous["digest"])

    def test_installed_resolver_accepts_updater_catalog_from_custom_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            support_root = root / "installed-support"
            resolver_path = support_root / "scripts" / "agent_model_profiles.py"
            registry_path = support_root / "protocols" / "reasoning-projections.json"
            profiles_dir = support_root / "tools" / "agent-profiles"
            catalog_dir = root / "custom-catalog"
            resolver_path.parent.mkdir(parents=True)
            registry_path.parent.mkdir(parents=True)
            profiles_dir.mkdir(parents=True)
            shutil.copy2(RESOLVER_SCRIPT_PATH, resolver_path)
            shutil.copy2(REPO_ROOT / "protocols" / "reasoning-projections.json", registry_path)
            shutil.copy2(REPO_ROOT / "tools" / "agent-profiles" / "balanced.json", profiles_dir)
            subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "scripts" / "update-agent-model-sets.py"),
                    "--provider",
                    "codex",
                    "--model-set-dir",
                    str(catalog_dir),
                ],
                check=True,
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
            )

            previous_cwd = Path.cwd()
            try:
                os.chdir(root)
                installed_resolver = load_module(
                    "installed_agent_model_profiles", resolver_path
                )
                profile = installed_resolver.load_profile("balanced", profiles_dir, "codex")
                model_set = installed_resolver.load_model_set("openai", catalog_dir, "codex")
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    settings = installed_resolver.resolve_agent_model_settings(
                        ["reviewer", "executor"], profile, model_set
                    )
            finally:
                os.chdir(previous_cwd)

            self.assertEqual(
                settings,
                {
                    "reviewer": {"model": "gpt-6.3-astra", "model_provider": "openai"},
                    "executor": {"model": "gpt-6.2-sol", "model_provider": "openai"},
                },
            )

    def test_invalid_or_inapplicable_reviewer_override_fails_before_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            write_json(profile_dir, "missing-reviewer", profile_payload({"executor": "standard"}))
            profile = RESOLVER.load_profile("missing-reviewer", profile_dir, "codex")
            model_set = RESOLVER.load_model_set(
                "openai", REPO_ROOT / "runtimes/codex/model-sets", "codex"
            )
            self.assertEqual(
                RESOLVER.resolve_agent_model_settings(["executor"], profile, model_set),
                {"executor": {"model": "gpt-6.2-sol", "model_provider": "openai"}},
            )

            invalid = model_set_payload("codex", codex_tiers())
            invalid.update(
                {
                    "version": "1",
                    "mapping_digest": "sha256:" + "0" * 64,
                    "reasoning_projection": {
                        "id": "example",
                        "version": "1",
                        "policy_version": "3",
                        "digest": "sha256:" + "0" * 64,
                    },
                    "role_overrides": {
                        "reviewer": {"expected_tier": "strong", "model": "not valid"}
                    },
                }
            )
            write_json(model_set_dir, "invalid", invalid)
            with self.assertRaisesRegex(ValueError, "bounded model identifier"):
                RESOLVER.load_model_set("invalid", model_set_dir, "codex")

    def test_unknown_tier_fails_during_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            write_json(profile_dir, "profile", profile_payload({"executor": "max"}))
            write_json(model_set_dir, "openai", model_set_payload("codex", codex_tiers()))

            profile = RESOLVER.load_profile("profile", profile_dir, "codex")
            model_set = RESOLVER.load_model_set("openai", model_set_dir, "codex")

            with self.assertRaisesRegex(ValueError, "unknown tier 'max'"):
                RESOLVER.resolve_agent_model_settings(["executor"], profile, model_set)

    def test_missing_required_tiers_fail_model_set_load(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            model_set_dir = Path(temp_dir_name)
            tiers = {
                "mini": {"model": "gpt-5.6-luna"},
                "standard": {"model": "gpt-5.6-terra"},
            }
            write_json(model_set_dir, "openai", model_set_payload("codex", tiers))

            with self.assertRaisesRegex(ValueError, "missing required tier"):
                RESOLVER.load_model_set("openai", model_set_dir, "codex")

    def test_runtime_mismatch_fails_but_neutral_profile_is_shared(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            write_json(profile_dir, "shared", profile_payload({"executor": "standard"}))
            write_json(profile_dir, "copilot-only", profile_payload({"executor": "standard"}, runtime="copilot"))
            write_json(model_set_dir, "copilot", model_set_payload("copilot", {
                "mini": "GPT-5 mini",
                "standard": "GPT-5.5",
                "strong": ["GPT-5.5", "Claude Opus 4.8"],
            }))

            shared = RESOLVER.load_profile("shared", profile_dir, "codex")
            self.assertEqual(shared.runtime, "codex")
            self.assertEqual(shared.source_runtime, "neutral")

            with self.assertRaisesRegex(ValueError, "incompatible with requested runtime 'claude'"):
                RESOLVER.load_profile("copilot-only", profile_dir, "claude")
            with self.assertRaisesRegex(ValueError, "does not match requested runtime 'codex'"):
                RESOLVER.load_model_set("copilot", model_set_dir, "codex")

    def test_unsafe_agent_name_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            profile_dir = Path(temp_dir_name)
            write_json(profile_dir, "profile", profile_payload({"../executor": "standard"}))

            with self.assertRaisesRegex(ValueError, "safe generated agent name"):
                RESOLVER.load_profile("profile", profile_dir, "codex")

            with self.assertRaisesRegex(ValueError, "safe generated agent name"):
                RESOLVER.resolve_agent_model_settings(["bad/name"], None, None)

    def test_invalid_codex_dict_key_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            model_set_dir = Path(temp_dir_name)
            tiers = codex_tiers()
            tiers["mini"] = {"model": "gpt-5.6-luna", "model_reasoning_effort": "low"}
            write_json(model_set_dir, "openai", model_set_payload("codex", tiers))

            with self.assertRaisesRegex(ValueError, "unsupported key.*model_reasoning_effort"):
                RESOLVER.load_model_set("openai", model_set_dir, "codex")

    def test_invalid_copilot_list_value_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            model_set_dir = Path(temp_dir_name)
            tiers = {
                "mini": "GPT-5 mini",
                "standard": ["GPT-5.5", "bad\nmodel"],
                "strong": ["GPT-5.5", "Claude Opus 4.8"],
            }
            write_json(model_set_dir, "default", model_set_payload("copilot", tiers))

            with self.assertRaisesRegex(ValueError, "single-line string"):
                RESOLVER.load_model_set("default", model_set_dir, "copilot")

    def test_invalid_claude_alias_and_versioned_id_fail(self) -> None:
        cases = {
            "bad-alias": "banana",
            "versioned": "claude-sonnet-5",
        }
        for case_name, standard_value in cases.items():
            with self.subTest(case_name=case_name):
                with tempfile.TemporaryDirectory() as temp_dir_name:
                    model_set_dir = Path(temp_dir_name)
                    tiers = {
                        "mini": "haiku",
                        "standard": standard_value,
                        "strong": "opus",
                    }
                    write_json(model_set_dir, "default", model_set_payload("claude", tiers))

                    with self.assertRaisesRegex(ValueError, "Claude"):
                        RESOLVER.load_model_set("default", model_set_dir, "claude")

    def test_uniform_model_behavior_is_runtime_specific(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            codex_dir = root / "codex"
            copilot_dir = root / "copilot"
            claude_dir = root / "claude"
            write_json(codex_dir, "openai", model_set_payload("codex", codex_tiers()))
            write_json(copilot_dir, "default", model_set_payload("copilot", {
                "mini": "GPT-5 mini",
                "standard": "GPT-5.5",
                "strong": ["GPT-5.5", "Claude Opus 4.8"],
            }))
            write_json(claude_dir, "default", model_set_payload("claude", {
                "mini": "haiku",
                "standard": "sonnet",
                "strong": "opus",
            }))

            codex = RESOLVER.load_model_set("openai", codex_dir, "codex")
            copilot = RESOLVER.load_model_set("default", copilot_dir, "copilot")
            claude = RESOLVER.load_model_set("default", claude_dir, "claude")

            self.assertEqual(
                RESOLVER.resolve_agent_model_settings(
                    ["executor", "reviewer"], None, codex, uniform_model="gpt-5.6-sol"
                ),
                {"executor": {"model": "gpt-5.6-sol"}, "reviewer": {"model": "gpt-5.6-sol"}},
            )
            self.assertEqual(
                RESOLVER.resolve_agent_model_settings(
                    ["executor"], None, copilot, uniform_model="GPT-5.5"
                ),
                {"executor": "GPT-5.5"},
            )
            self.assertEqual(
                RESOLVER.resolve_agent_model_settings(
                    ["executor"], None, claude, uniform_model="sonnet"
                ),
                {"executor": "sonnet"},
            )
            with self.assertRaisesRegex(ValueError, "versioned model IDs"):
                RESOLVER.resolve_agent_model_settings(
                    ["executor"], None, claude, uniform_model="claude-sonnet-5"
                )

    def test_no_flags_returns_empty_mapping(self) -> None:
        self.assertEqual(
            RESOLVER.resolve_agent_model_settings(["executor", "reviewer"], None, None),
            {},
        )

    def test_extra_profile_agents_warn_and_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            profile_path = write_json(
                profile_dir,
                "profile",
                profile_payload({"executor": "standard", "missing-agent": "mini"}),
            )
            write_json(model_set_dir, "openai", model_set_payload("codex", codex_tiers()))
            profile = RESOLVER.load_profile("profile", profile_dir, "codex")
            model_set = RESOLVER.load_model_set("openai", model_set_dir, "codex")

            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                resolved = RESOLVER.resolve_agent_model_settings(
                    ["executor", "reviewer"], profile, model_set
                )

            self.assertEqual(resolved, {"executor": {"model": "gpt-5.6-terra"}})
            self.assertEqual(len(captured), 1)
            self.assertIn(profile_path.as_posix(), str(captured[0].message))
            self.assertIn("missing-agent", str(captured[0].message))

    def test_recovery_model_setting_returns_copied_bounded_setting(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            write_json(
                profile_dir,
                "profile",
                profile_payload(
                    {"executor": "standard", "generalist": "standard"},
                    recovery_ceiling_tiers={"executor": "strong", "generalist": "strong"},
                ),
            )
            write_json(model_set_dir, "openai", model_set_payload("codex", codex_tiers()))
            profile = RESOLVER.load_profile("profile", profile_dir, "codex")
            model_set = RESOLVER.load_model_set("openai", model_set_dir, "codex")

            resolved = RESOLVER.resolve_recovery_model_setting(
                "executor", "strong", profile, model_set
            )

            self.assertEqual(
                resolved,
                {
                    "model_setting": {"model": "gpt-5.6-sol"},
                    "base_tier": "standard",
                    "requested_tier": "strong",
                    "ceiling_tier": "strong",
                },
            )
            resolved["model_setting"]["model"] = "changed"
            self.assertEqual(model_set.tiers["strong"], {"model": "gpt-5.6-sol"})

    def test_recovery_model_setting_requires_configured_supported_role(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            write_json(
                profile_dir,
                "profile",
                profile_payload({"executor": "standard"}),
            )
            write_json(model_set_dir, "openai", model_set_payload("codex", codex_tiers()))
            profile = RESOLVER.load_profile("profile", profile_dir, "codex")
            model_set = RESOLVER.load_model_set("openai", model_set_dir, "codex")

            with self.assertRaisesRegex(ValueError, "not configured"):
                RESOLVER.resolve_recovery_model_setting(
                    "executor", "strong", profile, model_set
                )
            with self.assertRaisesRegex(ValueError, "must be one of"):
                RESOLVER.resolve_recovery_model_setting(
                    "reviewer", "strong", profile, model_set
                )

    def test_recovery_model_setting_requires_tier_above_base(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            write_json(
                profile_dir,
                "profile",
                profile_payload(
                    {"executor": "standard"},
                    recovery_ceiling_tiers={"executor": "strong"},
                ),
            )
            write_json(model_set_dir, "openai", model_set_payload("codex", codex_tiers()))
            profile = RESOLVER.load_profile("profile", profile_dir, "codex")
            model_set = RESOLVER.load_model_set("openai", model_set_dir, "codex")

            for requested_tier in ("mini", "standard"):
                with self.subTest(requested_tier=requested_tier):
                    with self.assertRaisesRegex(ValueError, "must be above base tier"):
                        RESOLVER.resolve_recovery_model_setting(
                            "executor", requested_tier, profile, model_set
                        )

    def test_recovery_model_setting_rejects_tier_above_ceiling(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            root = Path(temp_dir_name)
            profile_dir = root / "profiles"
            model_set_dir = root / "model-sets"
            write_json(
                profile_dir,
                "profile",
                profile_payload(
                    {"executor": "mini"},
                    recovery_ceiling_tiers={"executor": "standard"},
                ),
            )
            write_json(model_set_dir, "openai", model_set_payload("codex", codex_tiers()))
            profile = RESOLVER.load_profile("profile", profile_dir, "codex")
            model_set = RESOLVER.load_model_set("openai", model_set_dir, "codex")

            with self.assertRaisesRegex(ValueError, "exceeds ceiling tier"):
                RESOLVER.resolve_recovery_model_setting(
                    "executor", "strong", profile, model_set
                )

    def test_invalid_recovery_ceiling_profile_fails_load(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir_name:
            profile_dir = Path(temp_dir_name)
            cases = {
                "below-base": (
                    {"executor": "standard"},
                    {"executor": "mini"},
                    "cannot be below base tier",
                ),
                "unknown-tier": (
                    {"executor": "standard"},
                    {"executor": "max"},
                    "must be one of",
                ),
                "unlisted-role": (
                    {"reviewer": "standard"},
                    {"reviewer": "strong"},
                    "must be one of",
                ),
            }
            for name, (models, ceilings, message) in cases.items():
                with self.subTest(profile=name):
                    write_json(
                        profile_dir,
                        "profile",
                        profile_payload(models, recovery_ceiling_tiers=ceilings),
                    )
                    with self.assertRaisesRegex(ValueError, message):
                        RESOLVER.load_profile("profile", profile_dir, "codex")


if __name__ == "__main__":
    unittest.main()
