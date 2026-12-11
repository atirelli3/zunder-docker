# docker containers: `docker container [filter]` list + `docker container <id>` inspect, 1:1 ported from Raycast's
# container_list.tsx / container_detail.tsx, plus the two improvements (View Logs, Open Shell).
import core as C
import ui

STATE_ORDER = ("running", "restarting", "paused", "created", "exited", "dead", "removing")
PROJECT_LABEL = "com.docker.compose.project"


def cname(c): return (c.get("Name") or "").lstrip("/") or C.short(c.get("Id", ""))
def running(c): return bool((c.get("State") or {}).get("Running"))
def state_label(c): return (c.get("State") or {}).get("Status") or "?"
def image_of(c): return (c.get("Config") or {}).get("Image", "")
def labels_of(c): return (c.get("Config") or {}).get("Labels") or {}
def project_of(c): return labels_of(c).get(PROJECT_LABEL, "")


def fetch_all():
    ids_, err = C.ids_("ps", "-aq")
    if err: return None, err
    if not ids_: return [], ""
    return C.inspect("container", ids_)


# ═══ rows + actions (ordered 1:1 like Raycast's ContainerItem/ContainerDetail ActionPanel; Logs/Shell trail it)
def actions_of(c, list_then, detail=False):
    cid, nm, sid = c["Id"], cname(c), C.short(c["Id"])
    stay, back = (f"docker container {sid} " if detail else list_then), list_then
    inspect_entry = {"title": "Inspect", "glyph": C.G_INFO, "fill": f"docker container {sid} "}
    logs_entry = C.act_entry("View Logs", C.G_LOGS, "container-logs", cid, nm)
    if running(c):
        entries = [C.act_entry("Stop Container", C.G_STOP, "container-stop", cid, nm, then=stay),
                   C.act_entry("Restart Container", C.G_RESTART, "container-restart", cid, nm, then=stay),
                   ui.copy_entry("Copy Container Id", cid)]
        if not detail: entries.append(inspect_entry)
        entries += [C.act_entry("Stop and Remove Container", C.G_TRASH, "container-stopremove", cid, nm, then=back),
                    logs_entry, C.act_entry("Open Shell", C.G_SHELL, "container-shell", cid, nm)]
    else:
        entries = [C.act_entry("Start Container", C.G_START, "container-start", cid, nm, then=stay)]
        if not detail: entries.append(inspect_entry)
        entries += [C.act_entry("Remove Container", C.G_TRASH, "container-remove", cid, nm, then=back), logs_entry]
    return entries
def row(c, list_then="docker container "):
    entries = actions_of(c, list_then)
    glyph = C.G_RUN_ICON if running(c) else C.G_STOP_ICON
    return ui.R(cname(c), image_of(c), {"run": entries[0]["run"]}, state_label(c), glyph, entries)
def view(filt):
    containers, err = fetch_all()
    if err: return [ui.R("Docker is not answering", err, {"fill": "docker "}, "", C.G_DOCKER)]
    f = filt.lower()
    matched = [c for c in containers if f in cname(c).lower() or f in image_of(c).lower() or f in project_of(c).lower() or c["Id"].startswith(f)]
    order = {k: i for i, k in enumerate(STATE_ORDER)}
    matched.sort(key=lambda c: (order.get(state_label(c).lower(), len(STATE_ORDER)), cname(c).lower()))
    if not matched: return [ui.R(f'No container matches "{filt}"' if filt else "No containers", "", {"fill": "docker container "}, "", C.G_DOCKER)]
    return [row(c) for c in matched]


# ═══ `docker container <id>` (Inspect)
def ports_of(c):
    exposed = sorted((c.get("Config") or {}).get("ExposedPorts") or {})
    host = (c.get("NetworkSettings") or {}).get("Ports") or {}
    host_ports = [", ".join(b.get("HostPort", "") for b in (host.get(p) or [])) or "none" for p in exposed]
    return exposed, host_ports
def detail(short_id):
    found, err = C.inspect("container", [short_id])
    if err or not found: return [ui.R("Container not found", err or short_id, {"fill": "docker container "}, "", C.G_DOCKER)]
    c = found[0]
    entries = actions_of(c, "docker container ", detail=True)
    header = ui.R(cname(c), image_of(c), {"run": entries[0]["run"]}, state_label(c), C.G_RUN_ICON if running(c) else C.G_STOP_ICON, entries)
    exposed, host_ports = ports_of(c)
    cmd = " ".join((c.get("Config") or {}).get("Cmd") or [])
    env = "\n".join((c.get("Config") or {}).get("Env") or [])
    info_rows = ui.info_page(C.G_INFO,
                             [("Command", cmd)],
                             [("Port", p) for p in exposed],
                             [("Host Port", hp) for hp in host_ports],
                             [("Created", c.get("Created", "")), ("Env", env)],
                             preview=False, split=True)
    return [header] + info_rows
