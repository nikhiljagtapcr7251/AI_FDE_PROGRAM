import os
import subprocess
import sys


def main() -> int:
    environment = os.environ.copy()
    environment["CI_FAILURE_DEMO"] = "1"
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    environment["PYTHONPATH"] = project_root

    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-v",
            "tests/test_app.py",
            "-k",
            "controlled_ci_failure",
        ],
        cwd=project_root,
        env=environment,
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
