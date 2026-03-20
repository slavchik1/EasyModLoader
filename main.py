################################################
################# IMPORTS ######################
################################################

import subprocess
import json
from pathlib import Path
import os
import shutil
import tkinter
from tkinter import filedialog
import textwrap
import platform
import tempfile
import zipfile
from multiprocessing import Process
import sys










################################################
################## TEXTS #######################
################################################

with open("texts.json", "r", encoding="utf-8") as f:
    TEXTS = json.load(f)











################################################
########### FUNCTIONS AND CLASSES ##############
################################################

def clear_the_directory(path):
    shutil.rmtree(path)
    os.mkdir(path)


def copy_directory_content(source, destination):
    for f in os.listdir(source):
        src_path = os.path.join(source, f)
        dst_path = os.path.join(destination, f)

        if os.path.isfile(src_path):
            shutil.copy(src_path, dst_path)


def choose_file(entry, filetypes=[]):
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
            member_path = destination / member.filename

            if not member_path.resolve().startswith(destination):
                raise UnsafeZipError

            z.extract(member, destination)


def t(key):
    return TEXTS[key][LANG]


def error_window(text):
    ew = tkinter.Tk()
    ew.title("EasyModLoader error!")
    ew.geometry("400x100")

    tkinter.Label(ew, text=divide_text(t("installation interrupted") + text, 60)).pack(pady=10)
    ok_button = tkinter.Button(ew, text=t("ok"), command=lambda: sys.exit(1))
    ok_button.pack(pady=5)

    ew.mainloop()
    sys.exit(1)










################################################
################ MAIN CODE #####################
################################################


def install(Emld_path):
    def continue_installation(emld_path):
        mods_directory_path = Path(MINECRAFT_DIRECTORY_PATH + "/mods")
        with open(f"{Emld_path}/info.json", "r", encoding="utf-8") as file:
            INFO = json.load(file)

        if mods_directory_path.exists():
            if os.listdir(mods_directory_path):
                if True:#input(t("mods dir not empty question")).upper() == "Y":
                    clear_the_directory(mods_directory_path)
                    copy_directory_content(f"{Emld_path}/mods", f"{MINECRAFT_DIRECTORY_PATH}/mods")
                else:
                    raise Exception(t("mods dit not empty error"))
        else:
            os.mkdir("mods")

        installer_command = ["java", "-jar", f"./{Emld_path}/installer.jar"] + INFO["ADDITIONAL_INSTALLER_ARGUMENTS"]

        try:
            subprocess.run(installer_command)
        except FileNotFoundError:
            raise Exception(t("java not found"))
        except subprocess.CalledProcessError as e:
            raise Exception(t("installer unknown error") + str(e))


    Emld_path_class = Path(Emld_path)
    if Emld_path_class.exists():

        def check_structure_correctness(path):
            def check_element_existence_in_emld(element):
                if not Path(f"{path}/{element[0]}").exists():
                    error_window(t("structure error") + t(f"structure error continuation for {element[1]}s #1") + element[0] + t(f"structure error continuation for {element[1]}s #2"))

            elements = [
                ["installer.jar", "file"],
                ["mods", "dir"],
                ["info.json", "file"]
            ]
            for el in elements:
                check_element_existence_in_emld(el)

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
                            Emld_path = temp_dir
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


def check_process():
    if install_process.is_alive():
        root.after(100, check_process)
    else:
        emld_path_entry.config(state="normal")
        choose_file_button.config(state="normal")
        choose_dir_button.config(state="normal")
        install_button.config(state="normal")
        print("Installation process had ended")


def start_installation():
    global install_process
    emld_path_entry.config(state="readonly")
    choose_file_button.config(state="disabled")
    choose_dir_button.config(state="disabled")
    install_button.config(state="disabled")

    install_process = Process(target=install, args=(emld_path_entry.get(),))
    install_process.start()
    check_process()


LANG = "en" # ! The parameter could be changed when giving the program
MINECRAFT_DIRECTORY_PATH = get_minecraft_directory_path()

if __name__ == "__main__":

    DEFAULT_EMLD_PATH = "./test.emld" # ! The parameter could be changed when giving the program

    root = tkinter.Tk()
    root.title("EasyModLoader")
    root.geometry("500x350")

    tkinter.Label(root, text=divide_text(t("welcome"), 60)).pack(pady=10)

    emld_path_entry = tkinter.Entry(root, width=40)
    emld_path_entry.pack(pady=5)
    emld_path_entry.insert(0, DEFAULT_EMLD_PATH)

    buttons_frame = tkinter.Frame(root)
    buttons_frame.pack()
    choose_file_button = tkinter.Button(buttons_frame, text=t("choose emld file"), command=lambda: choose_file(entry=emld_path_entry, filetypes=[(t("emld files"), "*.emld")]))
    choose_file_button.pack(side="left", pady=5)
    tkinter.Label(buttons_frame, text=t("or")).pack(side="left")
    choose_dir_button = tkinter.Button(buttons_frame, text=t("choose spec dir"), command=lambda: choose_directory(entry=emld_path_entry))
    choose_dir_button.pack(side="left", pady=5)

    install_button = tkinter.Button(root, text="Install", command=start_installation)
    install_button.pack(pady=80)

    root.mainloop()
