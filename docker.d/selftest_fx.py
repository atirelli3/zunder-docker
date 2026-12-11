# docker selftest fixture: eq/ok/bad asserts, and fake_run() — monkeypatches core.run so every test drives the
# plugin's own logic against scripted `docker`/subprocess results, never a real daemon (same technique net.d's
# t_slow_programs_get_long_timeouts uses on C.run, generalized into a reusable fixture here).
import contextlib
import json

import core as C

SEARXNG_CONTAINER = {
    "Id": "dd9864ddbdc9308f6b944911bac73ecbcc36f18cdd22d7d918d7f49768d3aa5d", "Name": "/searxng",
    "Created": "2026-11-19T08:59:07.981839188Z",
    "State": {"Status": "running", "Running": True},
    "Config": {"Image": "docker.io/searxng/searxng:latest", "Cmd": None, "Entrypoint": ["/usr/local/searxng/entrypoint.sh"],
               "ExposedPorts": {"8080/tcp": {}}, "Env": ["PATH=/usr/bin"],
               "Labels": {"com.docker.compose.project": "searxng", "com.docker.compose.project.config_files": "/home/t/docker-compose.yml",
                          "com.docker.compose.project.working_dir": "/home/t", "com.docker.compose.service": "searxng"}},
    "NetworkSettings": {"Ports": {"8080/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8888"}]}},
}
STOPPED_CONTAINER = {
    "Id": "aabbccddeeff00112233445566778899aabbccddeeff00112233445566778899", "Name": "/old-app",
    "Created": "2026-10-01T00:00:00.000000000Z",
    "State": {"Status": "exited", "Running": False},  # verified against a real stopped container's .State.Status on the X1
    "Config": {"Image": "nginx:latest", "Cmd": ["nginx", "-g", "daemon off;"], "Entrypoint": None, "ExposedPorts": {}, "Env": [], "Labels": {}},
    "NetworkSettings": {"Ports": {}},
}
IMAGE = {"Id": "sha256:85b212359139ad8a8fc24734ba0d9f4cfdf4c93d2080ad1076111c07b402f63c", "RepoTags": ["searxng/searxng:latest"],
         "RepoDigests": [], "Size": 264819668, "Os": "linux", "Architecture": "amd64", "Created": "2026-10-24T08:50:50.772559477Z",
         "Config": {"Cmd": None, "Entrypoint": ["/usr/local/searxng/entrypoint.sh"], "Env": ["X=1"], "ExposedPorts": {"8080/tcp": {}}}}


class FakeRun:
    def __init__(self): self.calls = []
    def __call__(self, *argv, timeout=None):
        self.calls.append(argv)
        return self.script(argv)
    def script(self, argv): return C.Result(0, "", "")


@contextlib.contextmanager
def fake_run(handler):
    fk = FakeRun()
    fk.script = handler
    keep, keep_notify = C.run, C.notify
    notifications = []
    C.run, C.notify = fk, lambda title, body="": notifications.append(f"{title}|{body}")
    try: yield fk, notifications
    finally: C.run, C.notify = keep, keep_notify


def eq(a, b, msg=""):
    assert a == b, f"{msg}\n  got:      {a!r}\n  expected: {b!r}" if msg else f"{a!r} != {b!r}"
def ok(out=""): return lambda argv: C.Result(0, out, "")
def bad(err="boom", rc=1): return lambda argv: C.Result(rc, "", err)


# ═══ a generic `docker` fake: `ps -aq` / `images -q --no-trunc` / `container inspect …` / `image inspect …`
def dedup_by_id(items):
    seen, out = set(), []
    for i in items:
        if i["Id"] not in seen: seen.add(i["Id"]); out.append(i)
    return out
def handler_for(containers_list=(), images_list=(), fail_ps=False, fail_images=False, fail_inspect=False):
    def h(argv):
        cmd = argv[1:]
        if cmd == ("ps", "-aq"):
            if fail_ps: return C.Result(1, "", "Cannot connect to the Docker daemon")
            return C.Result(0, "\n".join(c["Id"] for c in containers_list), "")
        if cmd == ("images", "-q", "--no-trunc"):
            if fail_images: return C.Result(1, "", "Cannot connect to the Docker daemon")
            return C.Result(0, "\n".join(i["Id"] for i in images_list), "")
        if cmd[:2] == ("container", "inspect"):
            if fail_inspect: return C.Result(1, "", "no such container")
            ids = cmd[2:]
            found = dedup_by_id(c for c in containers_list if c["Id"] in ids or any(c["Id"].startswith(i) for i in ids))
            return C.Result(0, json.dumps(found), "")
        if cmd[:2] == ("image", "inspect"):
            if fail_inspect: return C.Result(1, "", "no such image")
            ids = cmd[2:]
            found = dedup_by_id(i for i in images_list if i["Id"] in ids or any(i["Id"].startswith(x) or i["Id"].removeprefix("sha256:").startswith(x) for x in ids))
            return C.Result(0, json.dumps(found), "")
        return C.Result(0, "", "")
    return h
