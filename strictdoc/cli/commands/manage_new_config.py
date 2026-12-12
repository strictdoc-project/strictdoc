import os
from pathlib import Path
from typing import Optional

from strictdoc.cli.base_command import CLIValidationError


class ManageNewCLICommandConfig:
    def __init__(
        self,
        *,
        debug: bool,
        development: bool = False,
        command: str,
        subcommand: str,
        project_root_path: str,
        document_path: Optional[str],
        parent_uid_or_mid: Optional[str],
        node_type: Optional[str],
        config: Optional[str],
    ) -> None:
        self.debug: bool = debug
        self.development: bool = development
        self.command: str = command
        self.subcommand: str = subcommand
        self.project_root_path: str = project_root_path
        self.document_path: Optional[str] = document_path
        self.parent_uid_or_mid: Optional[str] = parent_uid_or_mid
        self.node_type: Optional[str] = node_type
        self._config_path: Optional[str] = config

    def get_path_to_config(self) -> str:
        path_to_input_dir: str = self.project_root_path
        if Path(path_to_input_dir).is_file():
            path_to_input_dir = os.path.dirname(path_to_input_dir)
        return (
            self._config_path
            if self._config_path is not None
            else path_to_input_dir
        )

    def validate(self) -> None:
        if (
            len(self.project_root_path) == 0
            or not Path(self.project_root_path).exists()
        ):
            msg = (
                "Provided project root path does not exist: "
                f"{self.project_root_path}"
            )
            raise CLIValidationError(msg)
        if self._config_path is not None and (
            len(self._config_path) == 0 or not Path(self._config_path).exists()
        ):
            msg = (
                "Provided path to a configuration file does not exist: "
                f"{self._config_path}"
            )
            raise CLIValidationError(msg)
        if self.document_path is not None and (
            len(self.document_path) == 0
            or not Path(self.document_path).exists()
        ):
            msg = (
                f"Provided --document-path does not exist: {self.document_path}"
            )
            raise CLIValidationError(msg)
        if (
            self.parent_uid_or_mid is not None
            and len(self.parent_uid_or_mid.strip()) == 0
        ):
            msg = "The --parent-uid-or-mid value must not be empty."
            raise CLIValidationError(msg)
