import unittest

from seqerakit import seqeraplatform

from launch_pipelines import ComputeEnvironment, LaunchConfig, Pipeline


class MissingComputeEnvSeqera:
    dryrun = False

    def launch(self, *args, to_json: bool = False) -> dict:
        raise seqeraplatform.ResourceNotFoundError(
            "Resource not found: 'ERROR: Compute environment 'gone' not found at 1 workspace'"
        )


class LaunchErrorsTest(unittest.TestCase):
    def test_missing_compute_env_fails_only_its_launch(self) -> None:
        config = LaunchConfig(
            pipeline=Pipeline(name="hello", url="hello", latest=False, profiles=[]),
            compute_environment=ComputeEnvironment(
                ref="gone", name="gone", workdir="s3://bucket", workspace="1"
            ),
        )

        result = config.launch_pipeline(MissingComputeEnvSeqera())

        self.assertFalse(result["launchSuccess"])
        self.assertIn("not found", result["error"])


if __name__ == "__main__":
    unittest.main()
