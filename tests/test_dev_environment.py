from pathlib import Path
from typing import cast
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_yaml(relative_path: str) -> dict[str, object]:
    with (ROOT / relative_path).open(encoding="utf-8") as handle:
        value = yaml.safe_load(handle)
    if not isinstance(value, dict):
        raise TypeError(f"Expected a YAML mapping in {relative_path}")
    return cast(dict[str, object], value)


# Seqera Compute provisions its own work bucket in each Seqera instance, so the
# dev work directory is the one exception to "dev is staging with the dev workspace".
DEV_WORKDIR_OVERRIDES = {
    "seqera-compute": "s3://seqera-compute-fihawtpda",
}


class DevEnvironmentConfigTest(unittest.TestCase):
    def assert_dev_workspace_copy(
        self, dev_path: str, staging_path: str
    ) -> None:
        expected = load_yaml(staging_path)
        compute_environments = expected["compute-envs"]
        if not isinstance(compute_environments, list) or not all(
            isinstance(compute_environment, dict)
            for compute_environment in compute_environments
        ):
            raise TypeError(f"Expected compute-envs list in {staging_path}")
        expected_text = (ROOT / staging_path).read_text(encoding="utf-8").replace(
            'workspace: "14715071736572"',
            'workspace: "86340901303136"',
        )
        for compute_environment in compute_environments:
            compute_environment["workspace"] = "86340901303136"
            dev_workdir = DEV_WORKDIR_OVERRIDES.get(compute_environment["ref"])
            if dev_workdir is not None:
                expected_text = expected_text.replace(
                    f"workdir: {compute_environment['workdir']}",
                    f"workdir: {dev_workdir}",
                )
                compute_environment["workdir"] = dev_workdir

        self.assertTrue((ROOT / dev_path).is_file())
        self.assertEqual(load_yaml(dev_path), expected)
        self.assertEqual(
            (ROOT / dev_path).read_text(encoding="utf-8"), expected_text
        )

    def test_compute_environment_configs_match_staging_with_dev_workspace(
        self,
    ) -> None:
        compute_env_dir = ROOT / "compute-envs"
        staging_paths = sorted(compute_env_dir.glob("staging-*.yaml"))
        self.assertEqual(len(staging_paths), 11)
        expected_dev_names = {
            staging_path.name.replace("staging-", "dev-", 1)
            for staging_path in staging_paths
        }
        self.assertEqual(
            {dev_path.name for dev_path in compute_env_dir.glob("dev-*.yaml")},
            expected_dev_names,
        )

        for staging_path in staging_paths:
            dev_name = staging_path.name.replace("staging-", "dev-", 1)
            with self.subTest(dev_name=dev_name):
                self.assert_dev_workspace_copy(
                    f"compute-envs/{dev_name}",
                    f"compute-envs/{staging_path.name}",
                )

        self.assert_dev_workspace_copy(
            "compute-envs/sched-dev.yaml",
            "compute-envs/sched-staging.yaml",
        )

    def test_pipeline_configs_match_staging_without_suffix(self) -> None:
        # Dev pipelines are the staging ones without the "-staging" suffix on
        # the Launchpad name: the dev Platform instance already tells them
        # apart, and tf-seqera-showcase creates them without a suffix.
        path_pairs = {
            "pipelines/dev-hello.yaml": "pipelines/staging-hello.yaml",
            "pipelines/dev-nf-core-pipelines.yaml": "pipelines/staging-nf-core-pipelines.yaml",
        }
        for dev_path, staging_path in path_pairs.items():
            with self.subTest(dev_path=dev_path):
                self.assertTrue((ROOT / dev_path).is_file())
                expected = load_yaml(staging_path)
                pipelines = expected["pipelines"]
                if not isinstance(pipelines, list) or not all(
                    isinstance(pipeline, dict) for pipeline in pipelines
                ):
                    raise TypeError(f"Expected pipelines list in {staging_path}")
                for pipeline in pipelines:
                    url = pipeline["url"]
                    self.assertTrue(url.endswith("-staging"))
                    pipeline["url"] = url.removesuffix("-staging")
                self.assertEqual(load_yaml(dev_path), expected)

    def test_dev_workflow_matches_staging_with_approved_substitutions(
        self,
    ) -> None:
        staging_workflow = (
            ROOT / ".github/workflows/seqera-showcase-staging.yml"
        ).read_text(encoding="utf-8")
        dev_workflow_path = ROOT / ".github/workflows/seqera-showcase-dev.yml"

        replacements = (
            ("seqera-showcase-autotest-staging", "seqera-showcase-autotest-dev"),
            ("Seqera Platform Staging", "Seqera Platform Dev"),
            ("STAGING_TOWER_ACCESS_ENDPOINT", "DEV_TOWER_ACCESS_ENDPOINT"),
            ("STAGING_TOWER_ACCESS_TOKEN", "DEV_TOWER_ACCESS_TOKEN"),
            ("pipelines/staging*.yaml", "pipelines/dev*.yaml"),
            ("compute-envs/staging*.yaml", "compute-envs/dev*.yaml"),
        )
        expected = staging_workflow
        for staging_value, dev_value in replacements:
            self.assertIn(staging_value, expected)
            expected = expected.replace(staging_value, dev_value)

        # The scheduled compute environments are not launched in dev yet, so
        # the dev workflow drops the sched glob entirely.
        sched_line = "            compute-envs/sched-staging*.yaml \\\n"
        self.assertIn(sched_line, expected)
        expected = expected.replace(sched_line, "")

        self.assertTrue(dev_workflow_path.is_file())
        self.assertEqual(dev_workflow_path.read_text(encoding="utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
