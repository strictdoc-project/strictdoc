import argparse
from abc import ABC, abstractmethod

from strictdoc.helpers.parallelizer import Parallelizer


class CLIValidationError(Exception):
    pass


class BaseCLICommand(ABC):
    """
    Abstract base class for all StrictDoc CLI commands.
    """

    @classmethod
    @abstractmethod
    def add_arguments(cls, parser: argparse.ArgumentParser) -> None:
        """
        Add command-specific arguments to the parser.
        """

    @abstractmethod
    def run(self, parallelizer: Parallelizer) -> None:
        """
        Execute the command.
        """
