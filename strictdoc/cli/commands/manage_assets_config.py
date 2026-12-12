import os
from pathlib import Path
from typing import Optional

from strictdoc.cli.base_command import CLIValidationError


class ManageAssetsCLICommandConfig:
    def __init__(
        self,
        *,
        debug: bool,
        development: bool = False,
        command: str,
        subcommand: str,
        input_path: str,
        config: Optional[str],
        clean_unused_images: bool,
    ) -> None:
        self.debug: bool = debug
        self.development: bool = development
        self.command: str = command
        self.subcommand: str = subcommand
        self.input_path: str = input_path
        self._config_path: Optional[str] = config
        self.clean_unused_images: bool = clean_unused_images

    def validate(self) -> None:
        if len(self.input_path) == 0 or not Path(self.input_path).exists():
            msg = f"Provided input path does not exist: {self.input_path}"
            raise CLIValidationError(msg)

    def get_path_to_config(self) -> str:
        path_to_input_dir: str = self.input_path
        if Path(path_to_input_dir).is_file():
            path_to_input_dir = os.path.dirname(path_to_input_dir)
        path_to_config = (
            self._config_path
            if self._config_path is not None
            else path_to_input_dir
        )
        return path_to_config
