from pathlib import Path

from tests.end2end import server as server_helpers


def test_close_after_server_process_exits(tmp_path: Path) -> None:
    with server_helpers.SDocTestServer(input_path=str(tmp_path)) as server:
        assert server.process is not None
        log_thread = server.test_stderr_log_thread
        assert log_thread is not None
        assert server.log_file_err is not None
        server.process.terminate()
        server.process.wait(timeout=10)

    try:
        assert not log_thread.is_alive()
        assert server.log_file_err.closed
    finally:
        # A cleanup regression would leave the log thread alive after the
        # assertion fails. Stop the thread so pytest can exit.
        if log_thread.is_alive():
            server.stderr_queue.put(
                server_helpers.TestStderrLogThread.STOP_MARKER
            )
            log_thread.join(timeout=5)
        server.exit_stack.close()
