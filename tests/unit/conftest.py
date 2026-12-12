import os
import sys
from pathlib import Path

import pytest

from strictdoc.core.project_config import ProjectConfig

strictdoc_root_path = os.path.abspath(os.path.join(__file__, "../../.."))
assert Path(strictdoc_root_path).exists(), (
    f"does not exist: {strictdoc_root_path}"
)
sys.path.append(strictdoc_root_path)


@pytest.fixture
def default_project_config() -> ProjectConfig:
    return ProjectConfig.default_config()
