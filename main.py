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












################################################
################ MAIN CODE #####################
################################################

DEFAULT_EAML_PATH = "./test.eaml" # ! The parameter could be changed when giving the program
MINECRAFT_DIRECTORY_PATH = get_minecraft_directory_path()
with open(f"{DEFAULT_EAML_PATH}/info.json", "r", encoding="utf-8") as file:
    INFO = json.load(file)

root = tkinter.Tk()
root.title("EasyModLoader")
root.geometry("500x350")

tkinter.Label(root, text=divide_text("Welcome to EasyModLoader. Please choose a specialised directory or an EAML file to install mods fastly and easily. Than wait until the program says that it's done", 60)).pack(pady=10)

minecraft_path_entry = tkinter.Entry(root, width=40)
minecraft_path_entry.pack(pady=5)
minecraft_path_entry.insert(0, DEFAULT_EAML_PATH)

buttons_frame = tkinter.Frame(root)
buttons_frame.pack()
tkinter.Button(buttons_frame, text="Choose an EAML file", command=lambda: choose_file(entry=minecraft_path_entry, filetypes=[("EAML files", "*.eaml")])).pack(side="left", pady=5)
tkinter.Label(buttons_frame, text="or").pack(side="left")
tkinter.Button(buttons_frame, text="Choose an specialised directory", command=lambda: choose_directory(entry=minecraft_path_entry)).pack(side="left", pady=5)


def install(Eaml_path, Minecraft_directory_path):
    def continue_installation(eaml_path, minecraft_directory_path):
        mods_directory_path = Path(Minecraft_directory_path + "/mods")

        if mods_directory_path.exists():
            if os.listdir(mods_directory_path):
                if input(
                        "Mods directory is not empty. For installation its contentneed to be cleaned. Do you want to clean its content [Y=Yes/N=No]: ").upper() == "Y":
                    clear_the_directory(mods_directory_path)
                    copy_directory_content(f"{Eaml_path}/mods", f"{Minecraft_directory_path}/mods")
                else:
                    raise Exception("Mods directory is not empty!")
        else:
            os.mkdir("mods")

        installer_command = ["java", "-jar", f"./{Eaml_path}/installer.jar"] + INFO[
            "ADDITIONAL_INSTALLER_ARGUMENTS"]

        try:
            subprocess.run(installer_command)
        except FileNotFoundError:
            raise Exception("Java not found")
        except subprocess.CalledProcessError as e:
            raise Exception("Unknown error" + str(e))


    Eaml_path_class = Path(Eaml_path)
    if Eaml_path_class.exists():

        def check_structure_correctness(path):
            def check_element_existence_in_eaml(element):
                if not Path(f"{path}/{element}").exists():
                    raise Exception("EAML file/specialised directory struture error." + element + "is missing.")

            elements = ["installer.jar", "mods", "info.json"]
            for el in elements:
                check_element_existence_in_eaml(el)

        if Eaml_path_class.is_dir():
            check_structure_correctness(Eaml_path_class)
            continue_installation(Eaml_path, Minecraft_directory_path)
        elif Eaml_path_class.is_file():
            if Eaml_path_class.suffix.lower() == ".eaml":
                if zipfile.is_zipfile(Eaml_path):
                    try:
                        with tempfile.TemporaryDirectory(prefix="easymodloader_") as temp_dir:
                            safe_extract(Eaml_path_class, temp_dir)
                            check_structure_correctness(temp_dir)
                            Eaml_path = temp_dir
                            continue_installation(temp_dir, Minecraft_directory_path)
                    except zipfile.BadZipfile():
                        raise Exception("EAML file archive is invalid or corrupted.")
                    except PermissionError:
                        raise Exception("Permission denied")
                    except Exception("Unsafe zip file (Zip Slip detected)."):
                        raise Exception("Unsafe zip file (Zip Slip detected).")
                    except OSError as e:
                        raise Exception("An error occured while trying to unzip the EAML file: " + str(e))
                else:
                    raise Exception("EAML file is not a ZIP archive inside.")
            else:
                raise Exception("Chosen file is not EAML")
        else:
            raise Exception("An object in chosen path exists. But its not a file nor a directory.")
    else:
        raise Exception("EAML file/specialised directory does not exist.")

tkinter.Button(root, text="Install", command=lambda: install(minecraft_path_entry.get(), MINECRAFT_DIRECTORY_PATH)).pack(pady=80)

root.mainloop()
