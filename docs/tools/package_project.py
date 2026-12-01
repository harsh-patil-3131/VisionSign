"""Create a clean copy or zip of the project for another computer (no virtual environments, packages, database or secrets).

    python visionsign/docs/tools/package_project.py zip  visionsign_transfer.zip
    python visionsign/docs/tools/package_project.py copy C:/somewhere/clean_copy
    python visionsign/docs/tools/package_project.py zip  visionsign_transfer.zip --with-models

--with-models also includes the trained recogniser (backend/models/sign_lstm.onnx + labels.json), the offline
hand-tracking models (frontend/public/models/*.task) and the recorded training data (ml/data).

Run from the folder that CONTAINS the 'visionsign' folder.
"""
import os
import shutil
import sys
import zipfile

ROOT = "visionsign"
# directory names skipped anywhere
SKIP_ANYWHERE = {".venv", "node_modules", "dist", "__pycache__", ".pytest_cache"}
# runtime folders skipped only at these exact paths (NOT app/seed/data, which holds vocabulary.csv)
SKIP_PATHS = {os.path.normpath(p) for p in ("visionsign/backend/data", "visionsign/backend/media", "visionsign/ml/data", "visionsign/ml/.venv")}
SKIP_FILES = {".env", "visionsign.db", "uv.log"}
SKIP_EXT = (".pyc", ".onnx", ".task")


MODEL_DIRS = {os.path.normpath(p) for p in ("visionsign/backend/models", "visionsign/frontend/public/models")}


def files(with_models: bool = False):
    skip_paths = SKIP_PATHS - {os.path.normpath("visionsign/ml/data")} if with_models else SKIP_PATHS
    for d, dirs, names in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_ANYWHERE and os.path.normpath(os.path.join(d, x)) not in skip_paths]
        model_dir = with_models and os.path.normpath(d) in MODEL_DIRS
        for n in names:
            if n in SKIP_FILES or (n.endswith(SKIP_EXT) and not model_dir) or n.endswith(".pyc"):
                continue
            yield os.path.join(d, n)


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--with-models"]
    if len(args) != 2 or args[0] not in ("zip", "copy"):
        raise SystemExit(__doc__)
    mode, target = args
    paths = list(files("--with-models" in sys.argv))
    required = os.path.normpath("visionsign/backend/app/seed/data/vocabulary.csv")
    if required not in {os.path.normpath(p) for p in paths}:
        raise SystemExit("vocabulary.csv missing from package - aborting")
    if mode == "zip":
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            for p in paths:
                z.write(p)
    else:
        for p in paths:
            out = os.path.join(target, p)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copy2(p, out)
    print(f"{mode}: {len(paths)} files -> {target}")


if __name__ == "__main__":
    main()
