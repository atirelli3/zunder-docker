# docker core: paths, glyphs, running programs, docker CLI JSON helpers, hostile-text cleaning, notifications,
# the reopen/verb command strings, and the terminal helper behind View Logs / Open Shell.
import collections, json, os, re, shlex, shutil, subprocess, sys, syslog, traceback, unicodedata

SELF = os.path.realpath(sys.argv[0])
ZUNDER = shutil.which("zunder") or os.path.expanduser("~/.cache/zunder-trial/zunder-0.3.6/zunder")
TERMINAL = "ghostty"
DOCKER = "docker"
TIMEOUT, ACTION_TIMEOUT = 8, 30
NO_CHARS = {"Cc", "Cf", "Zl", "Zp", "Cs", "Co", "Cn"}
ID12 = re.compile(r"[0-9a-f]{12}")
G_DOCKER, G_RUN_ICON, G_STOP_ICON, G_START, G_STOP, G_RESTART, G_TRASH, G_SHELL, G_LOGS, G_PROJECT, G_IMAGE, G_INFO, G_CREATE = map(
    chr, (0xF0868, 0xF03D6, 0xF03D7, 0xF040A, 0xF04DB, 0xF0709, 0xF0A79, 0xEA85, 0xF09ED, 0xF0328, 0xF01A7, 0xF02FC, 0xF0416))

class Err(Exception): pass
Result = collections.namedtuple("Result", "rc out err")


# ═══ running programs
def run(*argv, timeout=TIMEOUT):
    try:
        done = subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, env={**os.environ, "LC_ALL": "C.UTF-8"})
    except OSError: return Result(-1, "", f"{argv[0]} is not available")
    except subprocess.TimeoutExpired: return Result(-1, "", f"{argv[0]} timed out")
    return Result(done.returncode, done.stdout, done.stderr)
def first_line(text): return next((l.strip() for l in text.splitlines() if l.strip()), "")
def short(container_or_image_id): return container_or_image_id.removeprefix("sha256:")[:12]
def looks_like_id(token): return bool(ID12.fullmatch(token.lower()))


# ═══ docker CLI: a bare ID list (`ps -aq`, `images -q`) or a JSON array (`inspect`)
def ids_(*args, timeout=TIMEOUT):
    done = run(DOCKER, *args, timeout=timeout)
    if done.rc: return None, first_line(done.err) or f"docker exited {done.rc}"
    return [l.strip() for l in done.out.splitlines() if l.strip()], ""
def inspect(kind, id_list, timeout=TIMEOUT):
    if not id_list: return [], ""
    done = run(DOCKER, kind, "inspect", *id_list, timeout=timeout)
    try: data = json.loads(done.out) if done.out.strip() else []
    except ValueError: data = None
    if not isinstance(data, list): return None, first_line(done.err) or f"docker exited {done.rc}"
    return data, ""


# ═══ hostile text
def text(s): return "".join(" " if unicodedata.category(c) in NO_CHARS else c for c in str(s)).strip()


# ═══ notifications and the command strings a row runs
def notify(title, body=""):
    esc = lambda s: text(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if run("notify-send", "-a", "Docker", "--", esc(title), esc(body)).rc: print(f"{text(title)}: {text(body)}", file=sys.stderr)
def fail(title, exc):
    syslog.syslog(text(traceback.format_exc())[:2000])
    notify(title, f"{type(exc).__name__}: {first_line(str(exc)) or str(exc)}")
def reopen(query): return f"; {shlex.quote(ZUNDER)} show {shlex.quote(query)}"
def me(*args): return " ".join([shlex.quote(SELF)] + [shlex.quote(a) for a in args])
def act(verb, *args, then=None): return {"run": me("--act", verb, *args) + (reopen(then) if then is not None else "")}
def act_entry(title, glyph, verb, *args, then=None): return {"title": title, "glyph": glyph, **act(verb, *args, then=then)}


# ═══ View Logs / Open Shell: a plain terminal
def launch(cmd):
    try: p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as e: raise Err(f"cannot start {cmd[0]}: {e.strerror}")
    try: rc = p.wait(timeout=0.6)
    except subprocess.TimeoutExpired: return
    if rc: raise Err(f"{cmd[0]} exited with status {rc}")
def run_in_terminal(title, *argv):
    cmd_str = " ".join(shlex.quote(a) for a in argv)
    script = f'{cmd_str} || {{ printf "\\n(exit %s) Press Enter to close. " "$?"; read -r _; }}'
    launch([TERMINAL, "-e", "sh", "-c", script])
