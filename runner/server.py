"""Runs submitted Python code with limits and returns what it printed.

The container has no network (see docker-compose.runner.yml), so the PHP
validator talks to it through a Unix socket: one JSON object per connection.

Request:  {"code": "...", "input": "..."}
Response: {"status": "ok" | "timeout" | "memory" | "output" | "error",
           "stdout": "...", "stderr": "..."}

Each execution gets its own folder, which the code can read but not change, and
its own user while it runs, so two submissions cannot touch each other.
"""

import json
import os
import queue
import shutil
import signal
import socketserver
import subprocess
import tempfile

SOCKET_PATH = "/run/runner/runner.sock"
WORK_DIR = "/work"
WWW_DATA_GID = 33  # group of Apache in the php image

TIME_LIMIT_SECONDS = 5
MEMORY_LIMIT_BYTES = 256 * 1024 * 1024
OUTPUT_LIMIT_BYTES = 1024 * 1024
MAX_PROCESSES = 16
MAX_REQUEST_BYTES = 5 * 1024 * 1024

# One user per simultaneous execution. Other requests wait for a free one.
free_users = queue.Queue()
for uid in range(20001, 20005):
    free_users.put(uid)


def kill_all(uid):
    """Kills everything the user started, including detached processes."""
    subprocess.run(
        ["python3", "-I", "-c", "import os; os.kill(-1, 9)"],
        user=uid,
        group=uid,
        extra_groups=[],
        env={"PATH": os.environ["PATH"]},
        stderr=subprocess.DEVNULL,
    )


def write_file(path, content, gid):
    with open(path, "w", encoding="utf-8", newline="") as file:
        file.write(content)
    os.chown(path, 0, gid)
    os.chmod(path, 0o640)


def read_output(path):
    with open(path, "rb") as file:
        return file.read(OUTPUT_LIMIT_BYTES).decode("utf-8", "replace")


def execute(code, stdin, uid):
    folder = tempfile.mkdtemp(dir=WORK_DIR)
    try:
        os.chown(folder, 0, uid)
        os.chmod(folder, 0o750)
        script, input_file, stdout, stderr = (
            os.path.join(folder, name) for name in ("main.py", "in", "out", "err")
        )
        write_file(script, code, uid)
        write_file(input_file, stdin, uid)

        command = [
            "prlimit",
            f"--as={MEMORY_LIMIT_BYTES}",
            # Soft limit below the hard one: the kernel then sends SIGXCPU, and
            # not SIGKILL, which would look like the memory limit.
            f"--cpu={TIME_LIMIT_SECONDS}:{TIME_LIMIT_SECONDS + 1}",
            f"--fsize={OUTPUT_LIMIT_BYTES}",
            f"--nproc={MAX_PROCESSES}",
            "--msgqueue=0",
            "--core=0",
            "python3",
            script,
        ]
        timed_out = False
        with (
            open(input_file, "rb") as in_,
            open(stdout, "wb") as out,
            open(stderr, "wb") as err,
        ):
            process = subprocess.Popen(
                command,
                stdin=in_,
                stdout=out,
                stderr=err,
                cwd=folder,
                user=uid,
                group=uid,
                extra_groups=[],
                env={
                    "PATH": os.environ["PATH"],
                    "LANG": "C.UTF-8",
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
            )
            try:
                process.wait(TIME_LIMIT_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                kill_all(uid)
                process.wait()

        result = {"stdout": read_output(stdout), "stderr": read_output(stderr)}
        output_size = max(os.path.getsize(stdout), os.path.getsize(stderr))

        if timed_out or process.returncode == -signal.SIGXCPU:
            result["status"] = "timeout"
        elif output_size >= OUTPUT_LIMIT_BYTES:
            result["status"] = "output"
        elif process.returncode == -signal.SIGKILL or (
            process.returncode != 0 and "MemoryError" in result["stderr"]
        ):
            result["status"] = "memory"
        else:
            result["status"] = "ok" if process.returncode == 0 else "error"
        return result
    finally:
        shutil.rmtree(folder)


class Handler(socketserver.StreamRequestHandler):
    timeout = 10

    def handle(self):
        line = self.rfile.readline(MAX_REQUEST_BYTES)
        if not line.endswith(b"\n"):
            return
        request = json.loads(line)

        uid = free_users.get()
        try:
            result = execute(request["code"], request["input"], uid)
        finally:
            free_users.put(uid)

        self.wfile.write(json.dumps(result).encode() + b"\n")


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 64


if __name__ == "__main__":
    if os.path.exists(SOCKET_PATH):
        os.unlink(SOCKET_PATH)

    # Only root and the PHP container reach the socket, not the submissions.
    folder = os.path.dirname(SOCKET_PATH)
    os.chown(folder, 0, WWW_DATA_GID)
    os.chmod(folder, 0o750)

    with Server(SOCKET_PATH, Handler) as server:
        os.chown(SOCKET_PATH, 0, WWW_DATA_GID)
        os.chmod(SOCKET_PATH, 0o660)
        print("Runner ready", flush=True)
        server.serve_forever()
