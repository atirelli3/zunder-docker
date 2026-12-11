# docker compose projects: `docker project [filter]`, grouped client-side from containers' own
# com.docker.compose.project label — 1:1 ported from Raycast's compose.ts (containersToProjects) + projects_list.tsx.
import core as C
import containers as K
import ui


def group():
    all_containers, err = K.fetch_all()
    if err: return None, err
    projects = {}
    for c in all_containers:
        name = K.project_of(c)
        if name: projects.setdefault(name, []).append(c)
    return projects, ""
def project_row(name, members):
    running_n = sum(1 for c in members if K.running(c))
    stopped_n = len(members) - running_n
    entries = [{"title": "Show Containers", "glyph": C.G_RUN_ICON, "fill": f"docker container {name} "},
               C.act_entry("Start All Containers", C.G_START, "project-start", name, then="docker project "),
               C.act_entry("Stop All Containers", C.G_STOP, "project-stop", name, then="docker project ")]
    return ui.R(name, f"{running_n} Running, {stopped_n} Stopped", {"fill": f"docker container {name} "}, "", C.G_PROJECT, entries)
def view(filt):
    projects, err = group()
    if err: return [ui.R("Docker is not answering", err, {"fill": "docker "}, "", C.G_DOCKER)]
    f = filt.lower()
    matched = sorted(n for n in projects if f in n.lower())
    if not matched: return [ui.R(f'No project matches "{filt}"' if filt else "No Compose projects", "", {"fill": "docker "}, "", C.G_DOCKER)]
    return [project_row(n, projects[n]) for n in matched]
