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










################################################
################## TEXTS #######################
################################################

TEXTS = json.load(open("texts.json", "r", encoding="utf-8"))











################################################
################ FUNCTIONS #####################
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
        raise Exception("Unknown OS. EasyModLoader does not support " + OS + ".")


def safe_extract(zip_path, destination):
    destination = Path(destination).resolve()

    with zipfile.ZipFile(zip_path, "r") as z:
        for member in z.infolist():
            member_path = destination / member.filename

            # перевірка Zip Slip
            if not member_path.resolve().startswith(destination):
                raise Exception("Unsafe zip file (Zip Slip detected).")

            z.extract(member, destination)

def t(key):
    return TEXTS[key][LANG]











################################################
################ MAIN CODE #####################
################################################

DEFAULT_EAML_PATH = "./test.eaml" # ! The parameter could be changed when giving the program
LANG = "en" # ! The parameter could be changed when giving the program
MINECRAFT_DIRECTORY_PATH = get_minecraft_directory_path()
with open(f"{DEFAULT_EAML_PATH}/info.json", "r", encoding="utf-8") as file:
    INFO = json.load(file)

root = tkinter.Tk()
root.title("EasyModLoader")
root.geometry("500x350")

tkinter.Label(root, text=divide_text(t("WELCOME"), 60)).pack(pady=10)

minecraft_path_entry = tkinter.Entry(root, width=40)
minecraft_path_entry.pack(pady=5)
minecraft_path_entry.insert(0, DEFAULT_EAML_PATH)

buttons_frame = tkinter.Frame(root)
buttons_frame.pack()
tkinter.Button(buttons_frame, text=t("choose eaml file"), command=lambda: choose_file(entry=minecraft_path_entry, filetypes=[("EAML files", "*.eaml")])).pack(side="left", pady=5)
tkinter.Label(buttons_frame, text=t("or")).pack(side="left")
tkinter.Button(buttons_frame, text=t("choose spec dir"), command=lambda: choose_directory(entry=minecraft_path_entry)).pack(side="left", pady=5)


def install(Eaml_path):
    def continue_installation(eaml_path):
        mods_directory_path = Path(MINECRAFT_DIRECTORY_PATH + "/mods")

        if mods_directory_path.exists():
            if os.listdir(mods_directory_path):
                if input(t("mods dir not empty question")).upper() == "Y":
                    clear_the_directory(mods_directory_path)
                    copy_directory_content(f"{Eaml_path}/mods", f"{MINECRAFT_DIRECTORY_PATH}/mods")
                else:
                    raise Exception(t("mods dit not empty error"))
        else:
            os.mkdir("mods")

        installer_command = ["java", "-jar", f"./{Eaml_path}/installer.jar"] + INFO["ADDITIONAL_INSTALLER_ARGUMENTS"]

        try:
            subprocess.run(installer_command)
        except FileNotFoundError:
            raise Exception(t("java not found"))
        except subprocess.CalledProcessError as e:
            raise Exception(t("installer unknown error") + str(e))


    Eaml_path_class = Path(Eaml_path)
    if Eaml_path_class.exists():

        def check_structure_correctness(path):
            def check_element_existence_in_eaml(element):
                if not Path(f"{path}/{element[0]}").exists():
                    raise Exception(t("structure error") + t(f"structure error continuation for {element[1]}s #1") + element[0] + t(f"structure error continuation for {element[1]}s #2"))

            elements = [
                ["installer.jar", "file"],
                ["mods", "dir"],
                ["info.json", "file"]
            ]
            for el in elements:
                check_element_existence_in_eaml(el)

        if Eaml_path_class.is_dir():
            check_structure_correctness(Eaml_path_class)
            continue_installation(Eaml_path)
        elif Eaml_path_class.is_file():
            if Eaml_path_class.suffix.lower() == ".eaml":
                if zipfile.is_zipfile(Eaml_path):
                    try:
                        with tempfile.TemporaryDirectory(prefix="easymodloader_") as temp_dir:
                            safe_extract(Eaml_path_class, temp_dir)
                            check_structure_correctness(temp_dir)
                            Eaml_path = temp_dir
                            continue_installation(temp_dir)
                    except zipfile.BadZipfile():
                        raise Exception(t("invalid or corrupted archive"))
                    except PermissionError:
                        raise Exception(t("eaml permission denied"))
                    except Exception("Unsafe zip file (Zip Slip detected)."):
                        raise Exception(t("unsafe archive"))
                    except OSError as e:
                        raise Exception(t("unzipping error: ") + str(e))
                else:
                    raise Exception(t("not an archive"))
            else:
                raise Exception(t("not an eaml"))
        else:
            raise Exception("not a file or dir")
    else:
        raise Exception(t("not existing"))

tkinter.Button(root, text="Install", command=lambda: install(minecraft_path_entry.get())).pack(pady=80)

root.mainloop()
