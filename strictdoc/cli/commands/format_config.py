import os
from pathlib import Path
from typing import Optional

from strictdoc.cli.base_command import CLIValidationError


class FormatCLICommandConfig:
    def __init__(
        self,
        *,
        debug: bool,
        development: bool = False,
        command: str,
        input_path: str,
        config: Optional[str],
    ) -> None:
        self.debug: bool = debug
        self.development: bool = development
        self.command: str = command
        self.input_path: str = input_path
        self._config_path: Optional[str] = config

    def get_path_to_config(self) -> str:
        path_to_input_dir: str = self.input_path
        if Path(path_to_input_dir).is_file():
            path_to_input_dir = os.path.dirname(path_to_input_dir)
        return (
            self._config_path
            if self._config_path is not None
            else path_to_input_dir
        )

    def validate(self) -> None:
        if self._config_path is not None and (
            len(self._config_path) == 0 or not Path(self._config_path).exists()
        ):
            msg = (
                "Provided path to a configuration file does not exist: "
                f"{self._config_path}"
            )
            raise CLIValidationError(msg)
