"""教学用短生命周期 Docker 后端，限定小文件和短命令。"""

import subprocess
from contextlib import contextmanager
from uuid import uuid4

from deepagents.backends.protocol import ExecuteResponse, FileDownloadResponse, FileUploadResponse
from deepagents.backends.sandbox import BaseSandbox

IMAGE = "python:3.12-slim"


class DockerSandbox(BaseSandbox):
    def __init__(self, name):
        self.name = name

    @property
    def id(self):
        return self.name

    def _exec(self, *argv, data=b"", timeout=10):
        return subprocess.run(
            ["docker", "exec", "-i", self.name, *argv], input=data,
            capture_output=True, timeout=timeout, check=False,
        )

    def execute(self, command, *, timeout=None):
        result = self._exec("sh", "-c", command, timeout=min(timeout or 10, 10))
        output = (result.stdout + result.stderr).decode(errors="replace")
        return ExecuteResponse(output=output[:8000], exit_code=result.returncode,
                               truncated=len(output) > 8000)

    def upload_files(self, files):
        responses = []
        for path, data in files:
            code = ("import pathlib,sys; p=pathlib.Path(sys.argv[1]); "
                    "p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(sys.stdin.buffer.read())")
            result = self._exec("python3", "-c", code, path, data=data)
            error = "上传失败" if result.returncode else None
            responses.append(FileUploadResponse(path=path, error=error))
        return responses

    def download_files(self, paths):
        responses = []
        for path in paths:
            result = self._exec("cat", "--", path)
            if result.returncode:
                responses.append(FileDownloadResponse(path=path, error="下载失败"))
            else:
                responses.append(FileDownloadResponse(path=path, content=result.stdout))
        return responses


@contextmanager
def sandbox():
    name = "trip-" + uuid4().hex
    command = [
        "docker", "run", "--pull=never", "--rm", "-d", "--name", name,
        "--network=none", "--read-only", "--user=65534:65534",
        "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--memory=256m", "--cpus=1", "--pids-limit=48",
        "--tmpfs=/work:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=8m,mode=1777",
        "--workdir=/work", IMAGE, "sleep", "300",
    ]
    try:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, timeout=30)
        yield DockerSandbox(name)
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
