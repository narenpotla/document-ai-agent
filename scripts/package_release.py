"""Produce a reproducible source archive from a reviewed list of release inputs."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FILES = """
.dockerignore .env.example .gitignore Dockerfile compose.yaml
CODE_REVIEW.md DEPLOYMENT.md README.md requirements.txt constraints.txt
deploy/nginx.conf
scripts/benchmark.py scripts/benchmark_io.py scripts/local_db.py scripts/indexes.py scripts/package_release.py
src/access.py src/ai_engine.py src/api.py src/database.py src/main.py src/output_handler.py
src/patient_export.py src/patients.py src/processor.py src/schemas.py
tests/test_age.py tests/test_api.py tests/test_file_selection.py tests/test_patients.py tests/test_release.py
frontend/.gitignore frontend/.oxlintrc.json frontend/README.md frontend/package-lock.json frontend/package.json
frontend/index.html frontend/tsconfig.app.json frontend/tsconfig.json frontend/tsconfig.node.json
frontend/vite.config.ts frontend/src/App.tsx frontend/src/Filters.tsx frontend/src/index.css
frontend/src/main.tsx frontend/src/patients.ts
""".split()


def package():
    destination = ROOT / "release" / "happy-hospitals.zip"
    destination.parent.mkdir(exist_ok=True)
    with ZipFile(destination, "w") as archive:
        for name in sorted(FILES):
            path = ROOT / name
            if not path.is_file() or not path.resolve().is_relative_to(ROOT) or path.is_symlink():
                raise ValueError(f"Invalid release input {name}")
            archive.writestr(ZipInfo(name), path.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(destination) as archive:
        if archive.testzip() or sorted(archive.namelist()) != sorted(FILES):
            raise RuntimeError("Release verification failed")
    digest = sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix(".zip.sha256").write_text(
        f"{digest}  {destination.name}\n", encoding="ascii"
    )
    print(f"{len(FILES)} verified files, SHA-256 {digest}")


if __name__ == "__main__":
    package()
