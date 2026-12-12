import os
from pathlib import Path
from typing import Optional

from strictdoc.cli.base_command import CLIValidationError
from strictdoc.helpers.auto_described import auto_described
from strictdoc.helpers.net import is_valid_host


@auto_described
class ServerCLICommandConfig:
    def __init__(
        self,
        *,
        debug: bool,
        development: bool = False,
        command: str,
        input_path: str,
        output_path: Optional[str],
        config: Optional[str],
        reload: bool,
        host: Optional[str],
        port: Optional[int],
        watch: bool = False,
    ) -> None:
        self.debug: bool = debug
        self.development: bool = development
        self.command: str = command
        self._input_path: str = input_path
        self.output_path: Optional[str] = output_path
        self._config_path: Optional[str] = config
        self.reload: bool = reload
        self.host: Optional[str] = host
        self.port: Optional[int] = port
        self.watch: bool = watch

    def get_full_input_path(self) -> str:
        return os.path.abspath(self._input_path)

    def get_path_to_config(self) -> str:
        return (
            self._config_path
            if self._config_path is not None
            else self._input_path
        )

    def validate(self) -> None:
        if len(self._input_path) == 0 or not Path(self._input_path).exists():
            msg = f"Provided input path does not exist: {self._input_path}"
            raise CLIValidationError(msg)

        if self._config_path is not None and (
            len(self._config_path) == 0 or not Path(self._config_path).exists()
        ):
            msg = (
                "Provided path to a configuration file does not exist: "
                f"{self._config_path}"
            )
            raise CLIValidationError(msg)

        if (host_ := self.host) is not None:
            if not is_valid_host(host_):
                msg = f"Provided 'host' argument is not a valid host: {host_}"
                raise CLIValidationError(msg)
