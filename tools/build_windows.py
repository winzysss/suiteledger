"""Build the standalone Windows x64 bundle."""

import platform
import struct
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = "SuiteLedger-windows-x64"


def main():
    if (
        sys.platform != "win32"
        or platform.machine().upper() not in {"AMD64", "X86_64"}
        or struct.calcsize("P") != 8
    ):
        raise SystemExit("The Windows bundle requires Windows and x64 Python.")

    installer = distribution("pyinstaller")
    installer_license = next(
        entry for entry in installer.files or () if entry.name.casefold() == "copying.txt"
    )
    licenses = {
        "LICENSE-SuiteLedger.txt": ROOT / "LICENSE",
        "LICENSE-Python.txt": Path(sys.base_prefix) / "LICENSE.txt",
        "LICENSE-PyInstaller.txt": installer.locate_file(installer_license),
    }

    output = ROOT / "dist"
    work = ROOT / "build" / "windows"
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--onefile", "--noupx", "--noconfirm",
            "--name", NAME,
            "--paths", str(ROOT / "src"),
            "--distpath", str(output),
            "--workpath", str(work),
            "--specpath", str(work),
            str(ROOT / "tools" / "windows_entry.py"),
        ],
        cwd=ROOT,
        check=True,
    )

    binary = output / f"{NAME}.exe"
    with ZipFile(output / f"{NAME}.zip", "w", compression=ZIP_DEFLATED) as bundle:
        bundle.write(binary, binary.name)
        for name, path in licenses.items():
            bundle.write(path, name)


if __name__ == "__main__":
    main()
