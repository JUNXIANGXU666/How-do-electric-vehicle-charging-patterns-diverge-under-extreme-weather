"""Obtain the two measured-data workbooks for MP-EVData version 3."""

from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.error import URLError
from urllib.request import Request, urlopen

WORKBOOKS = {
    "charging session.xlsx": (
        57103445,
        19709887,
        "6034a14eb30d9454fb91fdfacaa7ecd22b6c9f1e1597a741d8d6c3a743c99f2c",
    ),
    "price.xlsx": (
        57103421,
        32754,
        "01507693ca17ffade73fe5ebc4450873fd858410c8b3a490d8c7ff815dd832c8",
    ),
}
ARCHIVE = "https://doi.org/10.6084/m9.figshare.29882366.v3"
HOSTS = ("https://ndownloader.figshare.com/files/", "https://figshare.com/ndownloader/files/")


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for piece in iter(lambda: f.read(1024 * 1024), b""):
            h.update(piece)
    return h.hexdigest()


def fetch(path, file_id, size, expected):
    problems = []
    for url in HOSTS:
        part = None
        try:
            request = Request(
                url + str(file_id), headers={"User-Agent": "MP-EVData-replication/1.0"}
            )
            with urlopen(request, timeout=120) as remote:
                if not remote.geturl().startswith("https://"):
                    raise ValueError("Unencrypted redirect")
                with NamedTemporaryFile(dir=path.parent, delete=False) as f:
                    part = Path(f.name)
                    for block in iter(lambda: remote.read(1024 * 1024), b""):
                        f.write(block)
                        if f.tell() > size:
                            raise ValueError("Unexpected file size")
            if part.stat().st_size != size or digest(part) != expected:
                raise ValueError("File does not match version 3")
            part.replace(path)
            return
        except (OSError, URLError, ValueError) as exc:
            problems.append(str(exc))
            sleep(1)
        finally:
            if part is not None:
                part.unlink(missing_ok=True)
    raise RuntimeError(
        f"Could not verify {path.name}. Download it from {ARCHIVE} into work/source/. "
        + " | ".join(problems)
    )


def ensure_workbooks(directory, offline):
    directory.mkdir(parents=True, exist_ok=True)
    for name, (identifier, size, expected) in WORKBOOKS.items():
        path = directory / name
        if not path.exists():
            if offline:
                raise FileNotFoundError(
                    f"Place {name} from {ARCHIVE} in work/source/ before running offline."
                )
            print(f"Downloading {name} from Figshare", flush=True)
            fetch(path, identifier, size, expected)
        if not path.is_file() or path.stat().st_size != size or digest(path) != expected:
            raise ValueError(
                f"Checksum mismatch for {name}. Replace the local copy with the version from {ARCHIVE}."
            )
        print(f"Verified {name} (SHA-256)", flush=True)
