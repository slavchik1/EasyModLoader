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












################################################
################ MAIN CODE #####################
################################################

EAML_DIRECTORY_PATH = "./test.eaml"
MINECRAFT_DIRECTORY_PATH = "/Users/slavka/Library/Application Support/minecraft"
with open(f"{EAML_DIRECTORY_PATH}/info.json", "r", encoding="utf-8") as file:
    INFO = json.load(file)

root = tkinter.Tk()
root.title("EasyModLoader")
root.geometry("500x350")

tkinter.Label(root, text=divide_text("Welcome to EasyModLoader. Please choose a specialised directory or an EAML file to install mods fastly and easily.", 60)).pack(pady=10)

minecraft_path_entry = tkinter.Entry(root, width=40)
minecraft_path_entry.pack(pady=5)

buttons_frame = tkinter.Frame(root)
buttons_frame.pack()
tkinter.Button(buttons_frame, text="Choose an EAML file", command=lambda: choose_file(entry=minecraft_path_entry, filetypes=[("EAML files", "*.eaml")])).pack(side="left", pady=5)
tkinter.Button(buttons_frame, text="Choose an specialised directory", command=lambda: choose_directory(entry=minecraft_path_entry)).pack(side="left", pady=5)

tkinter.Button(root, text="Install", command=print).pack(pady=40)


root.mainloop()


mods_directory_path = Path(MINECRAFT_DIRECTORY_PATH + "/mods")

if mods_directory_path.exists():
    if os.listdir(mods_directory_path):
        if input("Mods directory is not empty. For installation its contentneed to be cleaned. Do you want to clean its content [Y=Yes/N=No]: ").upper() == "Y":
            clear_the_directory(mods_directory_path)
            copy_directory_content(f"{EAML_DIRECTORY_PATH}/mods", f"{MINECRAFT_DIRECTORY_PATH}/mods")
        else:
            raise Exception("Mods directory is not empty!")
else:
    os.mkdir("mods")

installer_command = ["java", "-jar", f"./{EAML_DIRECTORY_PATH}/installer.jar"] + INFO["ADDITIONAL_INSTALLER_ARGUMENTS"]

try:
    subprocess.run(installer_command)
except FileNotFoundError:
    raise Exception("Java not found")
except subprocess.CalledProcessError as e:
    raise Exception("Unknown error" + str(e))
