# docker router: `docker` bare overview, `docker container|project|image [filter]`, `docker create <image> [...]`.
import core as C
import compose
import containers
import images
import ui


def counts():
    all_containers, cerr = containers.fetch_all()
    all_images, ierr = images.fetch_all()
    if cerr or ierr: return None
    running_n = sum(1 for c in all_containers if containers.running(c))
    return len(all_containers), running_n, len(all_images)
def bare():
    n = counts()
    sub = f"{n[1]} running of {n[0]} containers · {n[2]} images" if n else "docker is not answering"
    return [ui.R("Docker", sub, {"fill": "docker container "}, "", C.G_DOCKER),
            ui.R("Containers", "", {"fill": "docker container "}, "docker container", C.G_RUN_ICON),
            ui.R("Compose Projects", "", {"fill": "docker project "}, "docker project", C.G_PROJECT),
            ui.R("Images", "", {"fill": "docker image "}, "docker image", C.G_IMAGE)]
def first_token(rest): return rest.strip().split(" ", 1)[0] if rest.strip() else ""
def build(raw):
    words = raw.strip().split()
    kw = words[0].lower() if words else ""
    rest = " ".join(raw.split()[1:])
    if not kw: return bare()
    if kw == "container":
        token = first_token(rest)
        return containers.detail(token) if token and C.looks_like_id(token) else containers.view(rest)
    if kw == "project": return compose.view(rest)
    if kw == "image":
        token = first_token(rest)
        return images.detail(token) if token and C.looks_like_id(token) else images.view(rest)
    if kw == "create": return images.create_view(rest)
    return [ui.R(f'No docker command matches "{kw}"', "", {"fill": "docker "}, "", C.G_DOCKER)]
