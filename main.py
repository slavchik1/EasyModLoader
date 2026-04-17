################################################
######### IMPORTS AND BASIC CONFIG #############
################################################

import subprocess
import json
import webbrowser
from pathlib import Path
import os
import shutil
import tkinter
from tkinter import filedialog
import textwrap
import platform
import tempfile
import zipfile
import sys
from multiprocessing import Process
import logging
from tkinter import messagebox

LOG_FILE_PATH = Path(__file__).with_name("easymodloader.log")

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(processName)s: %(message)s",
    force=True,
    handlers=[
        logging.FileHandler(LOG_FILE_PATH, encoding="utf-8"), # If that line is commented, there isn't any log in the file. ! The line can be commented for that purpose. /// The line is commented when making a single-file release
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)







################################################
################# RESOURCES ####################
################################################

# /// This lines would be changed to files' contents when making a single-file release
with open("texts.json", "r", encoding="utf-8") as f:
    TEXTS = json.load(f)
with open("planet.svg", "r", encoding="utf-8") as f:
    PLANET_SVG = f.read()
with open("question_mark.svg", "r", encoding="utf-8") as f:
    QUESTION_MARK_SVG = f.read()
with open("logo.svg", "r", encoding="utf-8") as f:
    LOGO_SVG = f.read()
with open("logo_installation_process/en.svg") as f_en:
    with open("logo_installation_process/uk.svg") as f_uk:
        LOGO_INSTALLATION_PROCESS_SVG = {
            "en": f_en.read(),
            "uk": f_uk.read()
        }











################################################
########### FUNCTIONS AND CLASSES ##############
################################################

# /// The line would be changed to BasicVibeCodedSVG2PNGConverter's contents when making a single-file release
from BasicVibeCodedSVG2PNGConverter import SVG2PNG


def clear_the_directory(path):
    shutil.rmtree(path)
    os.mkdir(path)


def copy_directory_content(source, destination):
    for f in os.listdir(source):
        src_path = os.path.join(source, f)
        dst_path = os.path.join(destination, f)

        if os.path.isfile(src_path):
            shutil.copy2(src_path, dst_path)


def choose_file(entry, filetypes=None):
    if filetypes is None:
        filetypes = []
    path = filedialog.askopenfilename(filetypes=filetypes)
    if path:
        entry.delete(0, tkinter.END)
        entry.insert(0, path)


def choose_directory(entry):
    path = filedialog.askdirectory()
    if path:
        entry.delete(0, tkinter.END)
        entry.insert(0, path)


def divide_text(text, max_chars_in_the_row):
   return "\n".join(textwrap.wrap(text, width=max_chars_in_the_row))


def get_minecraft_directory_path():
    OS = platform.system()
    if OS == "Windows":
        return os.path.expandvars(r"%APPDATA%\.minecraft")
    elif OS == "Darwin":
        return os.path.expanduser("~/Library/Application Support/minecraft")
    elif OS == "Linux":
        return os.path.expanduser("~/.minecraft")
    else:
        raise Exception(t("unknown os") + OS + ".")


class UnsafeZipError(Exception):
    pass


def safe_extract(zip_path, destination):
    destination = Path(destination).resolve()

    with zipfile.ZipFile(zip_path, "r") as z:
        for member in z.infolist():
            member_path = (destination / member.filename).resolve()

            try:
                member_path.relative_to(destination)
            except ValueError:
                raise UnsafeZipError(f"Unsafe path in archive: {member.filename}")

        z.extractall(destination)


def t(key):
    return TEXTS[key][LANG]


def info_window(text, title=None, exitcode=0):
    if title is None:
        title = t("eml info")
    tkinter.Tk().withdraw()

    iw = tkinter.Toplevel()
    iw.title(title)
    iw.geometry("400x100")

    tkinter.Label(iw, text=divide_text(text, 60)).pack(pady=10)
    ok_button = tkinter.Button(iw, text=t("ok"), command=lambda: sys.exit(exitcode))
    ok_button.pack(pady=5)

    iw.mainloop()
    sys.exit(exitcode)


def error_window(text, title=None, exitcode=1):
    if title is None:
        title = t("eml error")
    logger.error("error window shown: %s", text)

    info_window(text, title, exitcode)


def reverse_dict(dictionary):
    return {v: k for k, v in dictionary.items()}










################################################
################ MAIN CODE #####################
################################################


def install(Emld_path):
    logger.info("installation worker started for path: %s", Emld_path)

    def continue_installation(emld_path):
        emld_path = Path(emld_path)
        mods_directory_path = Path(MINECRAFT_DIRECTORY_PATH) / "mods"

        with open(emld_path / "info.json", "r", encoding="utf-8") as file:
            info = json.load(file)

        mods_directory_path.mkdir(parents=True, exist_ok=True)

        if any(mods_directory_path.iterdir()):
            if messagebox.askyesno("EasyModLoader", t("mods dir not empty question")):
                copy_directory_content(emld_path / "mods", mods_directory_path)
            else:
                raise Exception(t("mods dir not empty error"))
        else:
            copy_directory_content(emld_path / "mods", mods_directory_path)

        installer_command = ["java", "-jar", str(emld_path / "installer.jar")] + info["ADDITIONAL_INSTALLER_ARGUMENTS"]

        try:
            installer_command_process = subprocess.run(installer_command, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

            logger.info("installer output:\n%s", installer_command_process.stdout)
            logger.info("installer finished successfully")
        except FileNotFoundError:
            logger.exception("java not found")
            raise Exception(t("java not found"))
        except subprocess.CalledProcessError as e:
            logger.error("installer failed")
            logger.error("installer output:\n%s", e.stdout or "")
            raise Exception(t("installer unknown error") + t("exit code") + str(e.returncode) + t("full error:") + str(e))

    try:
        Emld_path_class = Path(Emld_path)
        if Emld_path_class.exists():

            def check_structure_correctness(path):
                path = Path(path)

                required_elements = [
                    ("installer.jar", "file"),
                    ("mods", "dir"),
                    ("info.json", "file"),
                ]

                for name, expected_type in required_elements:
                    element_path = path / name
                    if not element_path.exists():
                        error_window(t("structure error") + t(f"structure error continuation for {expected_type}s #1") + name + t(f"structure error continuation for {expected_type}s #2"))
                    if expected_type == "file" and not element_path.is_file():
                        error_window(t("structure error") + f" '{name}' exists, but it is not a file.")
                    if expected_type == "dir" and not element_path.is_dir():
                        error_window(t("structure error") + f" '{name}' exists, but it is not a directory.")

            if Emld_path_class.is_dir():
                check_structure_correctness(Emld_path_class)
                continue_installation(Emld_path)
            elif Emld_path_class.is_file():
                if Emld_path_class.suffix.lower() == ".emld":
                    if zipfile.is_zipfile(Emld_path):
                        try:
                            with tempfile.TemporaryDirectory(prefix="easymodloader_") as temp_dir:
                                safe_extract(Emld_path_class, temp_dir)
                                check_structure_correctness(temp_dir)
                                continue_installation(temp_dir)
                        except zipfile.BadZipfile:
                            error_window(t("invalid or corrupted archive"))
                        except PermissionError:
                            error_window(t("emld permission denied"))
                        except UnsafeZipError:
                            error_window(t("unsafe archive"))
                        except OSError as e:
                            error_window(t("unzipping error: ") + str(e))
                    else:
                        error_window(t("not an archive"))
                else:
                    error_window(t("not an emld"))
            else:
                error_window(t("not a file or dir"))
        else:
            error_window(t("not existing"))
    except Exception as e:
        logger.exception("installation crashed")
        error_window(str(e))


def check_process():
    if install_process.is_alive():
        root.after(100, check_process)
    else:
        emld_path_entry.config(state="normal")
        choose_file_button.config(state="normal")
        choose_dir_button.config(state="normal")
        install_button.config(state="normal")
        logger.info("installation process ended")
        if install_process.exitcode == 0:
            logger.info("installation completed successfully")
            info_window("install complete success")
        else:
            logger.error("installation failed. Process exit code: %s", install_process.exitcode)



def start_installation():
    global install_process
    logger.info("starting installation from ui with path: %s", emld_path_entry.get())
    emld_path_entry.config(state="readonly")
    choose_file_button.config(state="disabled")
    choose_dir_button.config(state="disabled")
    install_button.config(state="disabled")

    install_process = (Process(target=install, args=(emld_path_entry.get(),)))
    install_process.start()
    check_process()


LANG = "en" # ! The parameter could be changed
MINECRAFT_DIRECTORY_PATH = get_minecraft_directory_path()

logger.info("logging initialized. log file: %s", LOG_FILE_PATH)

if __name__ == "__main__":
    logger.info("application startup")

    DEFAULT_EMLD_PATH = "./test.emld" # ! The parameter could be changed

    root = tkinter.Tk()
    root.title("EasyModLoader")
    root.geometry("500x350")

    LOGO_PNG = SVG2PNG(LOGO_SVG, 256, True, root)
    root.iconphoto(True, LOGO_PNG)

    welcome_label = tkinter.Label(root)
    welcome_label.pack(pady=10)

    emld_path_entry = tkinter.Entry(root, width=40)
    emld_path_entry.pack(pady=5)
    emld_path_entry.insert(0, DEFAULT_EMLD_PATH)

    buttons_frame = tkinter.Frame(root)
    buttons_frame.pack()
    choose_file_button = tkinter.Button(buttons_frame)
    choose_file_button.pack(side="left", pady=5)
    or_label = tkinter.Label(buttons_frame)
    or_label.pack(side="left")
    choose_dir_button = tkinter.Button(buttons_frame, command=lambda: choose_directory(entry=emld_path_entry))
    choose_dir_button.pack(side="left", pady=5)

    install_button = tkinter.Button(root, command=start_installation)
    install_button.pack(pady=60)

    bottom_frame = tkinter.Frame()
    bottom_frame.pack()

    PLANET_PNG = SVG2PNG(PLANET_SVG, 30, True, root)
    planet_img = tkinter.Label(bottom_frame, image=PLANET_PNG)
    planet_img.pack(side="left")

    LANGS = {
        "English": "en",
        "Українська": "uk"
    }

    tkinter.Frame(bottom_frame, width=3).pack(side="left")

    def change_lang(new_lang):
        global LANG
        LANG = new_lang
        update_texts()

    lang_from_dropdown_list = tkinter.StringVar(value=list(LANGS.keys())[0])
    lang_dropdown_list = tkinter.OptionMenu(bottom_frame, lang_from_dropdown_list, *LANGS.keys(), command=lambda selected_val: change_lang(LANGS[selected_val]))
    lang_dropdown_list.config(width=8)
    lang_dropdown_list.pack(side="left")

    tkinter.Frame(bottom_frame, width=275).pack()

    QUESTION_MARK_PNG = SVG2PNG(QUESTION_MARK_SVG, 30, True, root)
    question_mark_img = tkinter.Label(bottom_frame, image=QUESTION_MARK_PNG)
    question_mark_img.pack(side="right")

    question_mark_img.bind("<Button-1>", lambda event: webbrowser.open(f"https://slavchik.net/s/eml?lang={LANG}"))


    def update_texts():
        global LANG

        welcome_label.config(text=divide_text(t("welcome"), 64))
        choose_file_button.config(text=t("choose emld file"), command=lambda: choose_file(entry=emld_path_entry, filetypes=[(t("emld files"), "*.emld")]))
        or_label.config(text=t("or"))
        choose_dir_button.config(text=t("choose spec dir"))
        install_button.config(text="Install")




    update_texts()

    root.mainloop()
