# docker verbs: every action that changes something or opens a terminal. `docker --act <verb> <args>` runs here;
# check() validates each argument first, docker gets a subprocess argv list (never a shell).
import re
import syslog

import containers as K
import core as C

ID_RE = re.compile(r"sha256:[0-9a-fA-F]{64}|[0-9a-fA-F]{12,64}")
PROJECT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
CNAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


def printable(s, limit=255): return isinstance(s, str) and s.isprintable() and len(s) <= limit
def docker(*args, timeout=C.ACTION_TIMEOUT): return C.run(C.DOCKER, *args, timeout=timeout)
def toast_failed(title, done, fallback): C.notify(title, C.first_line(done.err) or fallback)


# ═══ container lifecycle (1:1: Stop/Restart/Start/Remove/Stop+Remove)
def do_container_start(cid, name):
    done = docker("start", cid)
    if done.rc: toast_failed("Start Failed", done, f"Could not start {name}")
def do_container_stop(cid, name):
    done = docker("stop", cid)
    if done.rc: toast_failed("Stop Failed", done, f"Could not stop {name}")
def do_container_restart(cid, name):
    done = docker("restart", cid)
    if done.rc: toast_failed("Restart Failed", done, f"Could not restart {name}")
def do_container_remove(cid, name):
    done = docker("rm", cid)
    if done.rc: toast_failed("Remove Failed", done, f"Could not remove {name}")
def do_container_stopremove(cid, name):
    stopped = docker("stop", cid)
    if stopped.rc: return toast_failed("Stop Failed", stopped, f"Could not stop {name}")
    removed = docker("rm", cid)
    if removed.rc: toast_failed("Remove Failed", removed, f"Could not remove {name}")


# ═══ improvements: View Logs / Open Shell, a plain terminal — never block on the daemon
def do_container_logs(cid, name):
    try: C.run_in_terminal(f"logs:{name}", C.DOCKER, "logs", "-f", "--tail", "200", cid)
    except C.Err as e: C.notify("Logs Failed", str(e))
def do_container_shell(cid, name):
    try: C.run_in_terminal(f"shell:{name}", C.DOCKER, "exec", "-it", cid, "sh", "-c", "exec bash 2>/dev/null || exec sh")
    except C.Err as e: C.notify("Shell Failed", str(e))


# ═══ compose projects: re-fetch membership at the moment of the action, never trust the view's stale list
def project_members(name):
    all_containers, err = K.fetch_all()
    if err: return None, err
    return [c for c in all_containers if K.project_of(c) == name], ""
def do_project_start(name):
    members, err = project_members(name)
    if err: return C.notify("Start Failed", err)
    stopped = [c["Id"] for c in members if not K.running(c)]
    if not stopped: return
    done = docker("start", *stopped)
    if done.rc: toast_failed("Start Failed", done, f"Could not start every container of {name}")
def do_project_stop(name):
    members, err = project_members(name)
    if err: return C.notify("Stop Failed", err)
    live = [c["Id"] for c in members if K.running(c)]
    if not live: return
    done = docker("stop", *live)
    if done.rc: toast_failed("Stop Failed", done, f"Could not stop every container of {name}")


# ═══ images: Remove, Create Container (ports default to the image's own ExposedPorts, host == container port —
# the one place this plugin deliberately improves on the Raycast source, whose own default binds a "port/tcp"
# string as the host port, which Docker rejects)
def do_image_remove(image_id, title):
    done = docker("rmi", image_id)
    if done.rc: toast_failed("Remove Failed", done, f"Could not remove {title}")
def default_port_specs(image_id):
    found, err = C.inspect("image", [image_id])
    if err or not found: return []
    exposed = sorted((found[0].get("Config") or {}).get("ExposedPorts") or {})
    return [f"{p.split('/')[0]}:{p.split('/')[0]}" for p in exposed]
def do_image_create(image_id, name, ports, volumes, envs):
    args = ["run", "-d"]
    if name: args += ["--name", name]
    port_specs = [p.strip() for p in ports.split(",") if p.strip()] or default_port_specs(image_id)
    for p in port_specs: args += ["-p", p]
    for v in (x.strip() for x in volumes.split(",") if x.strip()): args += ["-v", v]
    for e in (x.strip() for x in envs.split(",") if x.strip()): args += ["-e", e]
    args.append(image_id)
    done = docker(*args, timeout=C.ACTION_TIMEOUT)
    if done.rc: return toast_failed("Container Creation Failed", done, "Could not create the container")
    C.notify("Container Created", "The container was created successfully")


# ═══ argument validation (one checker per verb, the whole args list at once)
def container_ok(args): return len(args) == 2 and bool(ID_RE.fullmatch(args[0])) and printable(args[1])
def project_ok(args): return len(args) == 1 and bool(PROJECT_RE.fullmatch(args[0]))
def image_remove_ok(args): return len(args) == 2 and bool(ID_RE.fullmatch(args[0])) and printable(args[1])
def image_create_ok(args):
    if len(args) != 5: return False
    image_id, name, ports, volumes, envs = args
    if not ID_RE.fullmatch(image_id): return False
    if name and not CNAME_RE.fullmatch(name): return False
    return all(printable(x) for x in (ports, volumes, envs))

VERBS = {"container-start": (do_container_start, container_ok), "container-stop": (do_container_stop, container_ok),
         "container-restart": (do_container_restart, container_ok), "container-remove": (do_container_remove, container_ok),
         "container-stopremove": (do_container_stopremove, container_ok), "container-logs": (do_container_logs, container_ok),
         "container-shell": (do_container_shell, container_ok), "project-start": (do_project_start, project_ok),
         "project-stop": (do_project_stop, project_ok), "image-remove": (do_image_remove, image_remove_ok),
         "image-create": (do_image_create, image_create_ok)}
# image-create's 5th arg (envs) can carry a typed secret (e.g. "API_KEY=..."); never let a bad name/port/volume
# in the OTHER fields drag it into the syslog line below.
NEVER_LOGGED = {"image-create": (4,)}
def redacted(verb, args): return ["<redacted>" if i in NEVER_LOGGED.get(verb, ()) else C.text(a) for i, a in enumerate(args)]
def check(verb, args): return verb in VERBS and VERBS[verb][1](args)
def run(argv):
    verb, args = (argv[0], argv[1:]) if argv else ("", [])
    if not check(verb, args):
        syslog.syslog(f"docker: bad action {C.text(verb)} {redacted(verb, args)}"[:500])
        return C.notify("Docker", f"bad action: {C.text(verb)[:40] or '(none)'}")
    try: VERBS[verb][0](*args)
    except Exception as e: C.fail("Docker", e)
