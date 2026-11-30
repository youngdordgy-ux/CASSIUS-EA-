
"""
CASSIUS FX / hpFX Bootstrap
---------------------------
Prepares MetaTrader 4 terminal directories and shared-folder junctions.

Requirements:
- Windows
- Python 3.8+
- Existing project configuration
- MetaTrader 4 installed and configured
"""

import os
import sys
import shutil
import subprocess
import logging
from pathlib import Path

# Resolve project paths independently of the launch directory.
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

sys.path.insert(0, str(PROJECT_ROOT))

from src import GlobalConfig


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)


def ensure_windows():
    if os.name != "nt":
        raise RuntimeError(
            "This bootstrap script requires Windows."
        )


def ensure_directory(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def copy_terminal_executable(source, destination):
    source = Path(source)
    destination = Path(destination)

    if not source.is_file():
        raise FileNotFoundError(
            "MetaTrader executable not found: {}".format(source)
        )

    ensure_directory(destination.parent)

    if source.resolve() == destination.resolve():
        logging.info("Terminal executable already has the correct name.")
        return

    logging.info("Copying terminal executable:")
    logging.info("%s -> %s", source, destination)

    try:
        shutil.copy2(source, destination)
    except PermissionError as exc:
        raise PermissionError(
            "Cannot copy the terminal executable. "
            "Check folder permissions or run the script "
            "with appropriate Windows permissions."
        ) from exc


def create_junction(target, link):
    target = Path(target)
    link = Path(link)

    ensure_directory(target)
    ensure_directory(link.parent)

    if os.path.lexists(str(link)):
        try:
            if os.path.normcase(os.path.realpath(link)) == \
                    os.path.normcase(os.path.realpath(target)):
                logging.info("Junction already configured: %s", link)
                return
        except OSError:
            pass

        backup = Path(str(link) + ".BAK")

        if os.path.lexists(str(backup)):
            raise FileExistsError(
                "Backup already exists: {}. "
                "Inspect it before continuing.".format(backup)
            )

        logging.info("Backing up existing directory: %s", link)
        os.rename(str(link), str(backup))

    try:
        logging.info("Creating junction: %s -> %s", link, target)

        subprocess.run(
            [
                "cmd.exe",
                "/c",
                "mklink",
                "/J",
                str(link),
                str(target)
            ],
            check=True,
            capture_output=True,
            text=True
        )

    except (subprocess.CalledProcessError, OSError) as exc:
        backup = Path(str(link) + ".BAK")

        if os.path.lexists(str(backup)) and not os.path.lexists(str(link)):
            os.rename(str(backup), str(link))

        raise RuntimeError(
            "Failed to create junction: {}".format(link)
        ) from exc


def build_directory_map(global_conf, terminal):
    shared = Path(global_conf.global_shared_folder)
    data = Path(terminal.data_folder)

    return {
        shared / "templates":
            data / "templates",

        shared / "MQL4" / "Indicators":
            data / "MQL4" / "Indicators",

        shared / "MQL4" / "Experts":
            data / "MQL4" / "Experts",

        shared / "MQL4" / "Scripts":
            data / "MQL4" / "Scripts",

        Path(global_conf.global_history_folder):
            data / "history",

        Path(global_conf.global_tester_history_folder):
            data / "tester" / "history",

        shared / "tester" / global_conf.mt4_results_folder:
            data / "tester" / global_conf.mt4_results_folder,

        shared / "tester" / "files":
            data / "tester" / "files"
    }


def configure_terminal(global_conf, terminal):
    logging.info("Configuring terminal: %s", terminal.name)

    terminal.print()

    old_exe = Path(terminal.path) / "terminal.exe"
    new_exe = Path(terminal.path) / terminal.exe

    copy_terminal_executable(old_exe, new_exe)

    directory_map = build_directory_map(
        global_conf,
        terminal
    )

    for target, link in directory_map.items():
        create_junction(target, link)

    logging.info(
        "Successfully configured terminal: %s",
        terminal.name
    )


def main():
    ensure_windows()

    # The existing configuration uses paths relative to bin/.
    os.chdir(SCRIPT_DIR)

    logging.info("Starting CASSIUS FX bootstrap.")

    global_conf = GlobalConfig()
    global_conf.ingest_global_config()

    logging.info(
        "Global shared folder: %s",
        global_conf.global_shared_folder
    )

    logging.info(
        "MT4 results folder: %s",
        global_conf.mt4_results_folder
    )

    if not global_conf.terminals:
        raise RuntimeError(
            "No MetaTrader terminals were configured."
        )

    for terminal in global_conf.terminals:
        configure_terminal(global_conf, terminal)

    logging.info("Bootstrap completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logging.exception("Bootstrap failed: %s", exc)
        sys.exit(1)
