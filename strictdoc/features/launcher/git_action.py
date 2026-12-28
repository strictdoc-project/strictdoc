import subprocess
import threading
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog
from typing import Any


def _ensure_git_workspace(self: Any) -> bool:
    if not self._ensure_workspace():
        return False

    assert self.workspace_dir is not None
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=self.workspace_dir,
            capture_output=True,
            text=True,
            check=False,
        )
    except Exception as exc:  # noqa: BLE001
        messagebox.showerror("Git error", str(exc))
        return False

    if completed.returncode != 0 or completed.stdout.strip().lower() != "true":
        messagebox.showerror(
            "Git repository missing",
            "The selected workspace is not a Git repository.",
        )
        return False

    return True


def _run_git_action(
    self: Any,
    action_name: str,
    git_args: list[str],
) -> None:
    """
    Run a Git command in the current workspace in the background.
    """

    if not _ensure_git_workspace(self):
        return

    assert self.workspace_dir is not None
    workspace_dir = self.workspace_dir
    git_command_text = "git " + " ".join(git_args)
    self.set_status(f"{action_name}...")
    self._append_log(f"[{action_name.upper()}] {git_command_text}\n")

    def run_git_action() -> None:
        try:
            completed = subprocess.run(
                ["git", *git_args],
                cwd=workspace_dir,
                capture_output=True,
                text=True,
                check=False,
            )
        except Exception as exc:  # noqa: BLE001
            error = exc

            def _handle_exc(error: Exception = error) -> None:
                self.set_status(f"{action_name} failed.")
                self._append_log(f"[{action_name.upper()} ERROR] {error}\n")
                messagebox.showerror(f"{action_name} error", str(error))

            self.after(0, _handle_exc)
            return

        def _handle_result() -> None:
            if completed.returncode == 0:
                self.set_status(f"{action_name} completed.")
                self._append_log(
                    f"[{action_name.upper()} OK] {git_command_text}\n"
                )
                if completed.stdout:
                    self._append_log(
                        f"[{action_name.upper()} STDOUT]\n"
                        + completed.stdout
                        + "\n"
                    )
                if completed.stderr:
                    self._append_log(
                        f"[{action_name.upper()} STDERR]\n"
                        + completed.stderr
                        + "\n"
                    )
                messagebox.showinfo(
                    action_name,
                    f"{action_name} completed successfully.",
                )
            elif "commit " in git_args:
                self.set_status(f"{action_name} completed.")
                self._append_log(
                    f"[{action_name.upper()}] Update from StrictDoc Launcher\n"
                )
                if completed.stdout:
                    self._append_log(
                        f"[{action_name.upper()} STDOUT]\n"
                        + completed.stdout
                        + "\n"
                    )
                if completed.stderr:
                    self._append_log(
                        f"[{action_name.upper()} STDERR]\n"
                        + completed.stderr
                        + "\n"
                    )
            else:
                self.set_status(f"{action_name} failed.")
                self._append_log(
                    f"[{action_name.upper()} FAILED] rc="
                    f"{completed.returncode}\n"
                )
                if completed.stdout:
                    self._append_log(
                        f"[{action_name.upper()} STDOUT]\n"
                        + completed.stdout
                        + "\n"
                    )
                if completed.stderr:
                    self._append_log(
                        f"[{action_name.upper()} STDERR]\n"
                        + completed.stderr
                        + "\n"
                    )
                messagebox.showerror(
                    f"{action_name} failed",
                    "Return code: "
                    f"{completed.returncode}\n\nSTDOUT:\n{completed.stdout}\n\nSTDERR:\n{completed.stderr}",
                )

        self.after(0, _handle_result)

    threading.Thread(target=run_git_action, daemon=True).start()


def _git_pull(self: Any) -> None:
    _run_git_action(self, "Git pull", ["pull"])


def _git_commit(self: Any) -> None:
    commit_message = simpledialog.askstring(
        "Git Commit",
        "Enter the commit message:",
        parent=self,
        initialvalue="Update from StrictDoc Launcher",
    )
    if commit_message is None:
        return

    commit_message = commit_message.strip()
    if not commit_message:
        messagebox.showwarning("Git Commit", "Commit message cannot be empty.")
        return

    _run_git_action(
        self,
        "Git commit",
        ["commit", "-a", "-m", commit_message],
    )


def _git_add(self: Any) -> None:
    """
    Ask the user for one file and stage it with git add.
    """

    if not _ensure_git_workspace(self):
        return

    assert self.workspace_dir is not None
    workspace_dir = self.workspace_dir
    selected = filedialog.askopenfilename(
        parent=self,
        title="Git Add",
        initialdir=workspace_dir,
    )
    # Cancel returns an empty string. Do nothing then.
    if not selected:
        return

    completed = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=workspace_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        messagebox.showerror("Git add failed", completed.stderr)
        return

    # Resolve symlinks, so a link inside the repository that points outside
    # it is rejected too.
    selected_path = Path(selected).resolve()
    repo_root = Path(completed.stdout.strip()).resolve()
    if not selected_path.is_relative_to(repo_root):
        messagebox.showwarning(
            "Git add",
            "The selected file is outside the Git repository of the "
            f"workspace:\n{selected}",
        )
        return

    _run_git_action(self, "Git add", ["add", "--", str(selected_path)])


def _git_push(self: Any) -> None:
    _run_git_action(self, "Git push", ["push"])
