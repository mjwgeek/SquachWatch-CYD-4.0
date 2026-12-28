"""Prepare an offline, signed CYD40 release site; never deploys.

Build both legacy stepping stones, both -next apps and their updaters first.
The old OTA identities are distinct from the new app and updater identities.
"""
import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

LEGACY = {"nvs": (0x9000, 0x5000), "otadata": (0xe000, 0x2000),
          "app0": (0x10000, 0x1e0000), "app1": (0x1f0000, 0x1e0000),
          "coredump": (0x3f0000, 0x10000)}
NEXT = {"nvs": (0x9000, 0x5000), "otadata": (0xe000, 0x2000),
        "updater": (0x10000, 0x100000), "app0": (0x110000, 0x2c0000),
        "coredump": (0x3f0000, 0x10000)}

def partition_table(path):
    data = path.read_bytes()
    parts = {}
    for offset in range(0, len(data)-31, 32):
        magic, _, _, start, size, label, _ = struct.unpack_from("<HBBII16sI", data, offset)
        if magic != 0x50aa:
            break
        parts[label.split(b"\0", 1)[0].decode()] = (start, size)
    return parts

def validate_image(path, maximum):
    size = path.stat().st_size
    with path.open("rb") as stream:
        magic = stream.read(1)
    if magic != b"\xe9" or not 0 < size <= maximum:
        raise ValueError(f"{path}: invalid magic or size {size} / {maximum}")
    return size

def valid_layout(path, expected):
    parts = partition_table(path)
    if any(parts.get(name) != value for name, value in expected.items()):
        raise ValueError(f"{path}: unexpected layout {parts}")
    if any(off + size > 0x400000 for off, size in parts.values()):
        raise ValueError("Partition exceeds the 4 MiB flash")
    if parts != expected:
        raise ValueError("Unexpected partition")

def package(root, dest, key, version, boot_app0):
    if dest.exists():
        raise ValueError(f"Destination must not already exist: {dest}")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Use a three-component production version")
    if boot_app0.stat().st_size != 0x2000:
        raise ValueError("Unexpected OTA data reset image size")
    header = (root/"include/ota_pubkey.h").read_text()
    expected_key = bytes(int(x,16) for x in re.findall(r"0x([0-9A-Fa-f]{2})",header))
    if "#define OTA_PUBKEY_IS_TEST 0" not in header or len(expected_key) != 65:
        raise ValueError("Not the production fork public key")
    key_der = subprocess.check_output(["openssl","ec","-in",str(key),"-pubout","-outform","DER"],stderr=subprocess.DEVNULL)
    if key_der[-65:] != expected_key:
        raise ValueError("Signing key does not match the fork's public key")

    # Validate every needed image before creating any output.
    for legacy in ("cyd40","cyd40-fast"):
        nxt = legacy + "-next"
        old_dir = root/".pio/build"/legacy
        app = root/".pio/build"/nxt
        updater = root/".pio/updater"/nxt
        valid_layout(old_dir/"partitions.bin", LEGACY)
        valid_layout(app/"partitions.bin", NEXT)
        valid_layout(updater/"partitions.bin", NEXT)
        validate_image(old_dir/"firmware.bin", LEGACY["app0"][1])
        validate_image(app/"firmware.bin", NEXT["app0"][1])
        validate_image(updater/"firmware.bin", NEXT["updater"][1])
        validate_image(app/"bootloader.bin", 0x7000)

    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".cyd40-package-") as temporary:
        stage=Path(temporary)/"site"
        stage.mkdir()
        pub=Path(temporary)/"pub.pem"
        subprocess.run(["openssl","pkey","-in",str(key),"-pubout","-out",str(pub)],check=True)
        shutil.copy2(root/"webflasher/index.html",stage/"index.html")
        def sign(image, env, basename):
            target=stage/(basename+".bin")
            shutil.copy2(image,target)
            subprocess.run([sys.executable,str(root/"tools/sign_firmware.py"),"--key",str(key),
                            "--pub",str(pub),"--env",env,"--bin",str(target),
                            "--out",str(stage/(basename+".sig"))],check=True)
        for legacy in ("cyd40","cyd40-fast"):
            nxt=legacy+"-next"
            app=root/".pio/build"/nxt
            updater=root/".pio/updater"/nxt
            sign(root/".pio/build"/legacy/"firmware.bin",legacy,legacy+"-firmware")
            sign(app/"firmware.bin",nxt,nxt+"-firmware")
            sign(updater/"firmware.bin",nxt+":updater",nxt+"-updater")
            # Legacy manifest is used by devices before the migration bridge.
            # The new manifest is the subsequent OTA identity.
            for env in (legacy,nxt):
                (stage/("manifest-"+env+".json")).write_text(json.dumps({"version":version})+"\n")
            # Keep existing URLs in our web flasher, but install the new map.
            usb=stage/"firmware"/legacy
            usb.mkdir(parents=True)
            for source,name in [(app/"bootloader.bin","bootloader.bin"),(app/"partitions.bin","partitions.bin"),
                                (boot_app0,"boot_app0.bin"),(updater/"firmware.bin","updater.bin"),
                                (app/"firmware.bin","firmware.bin")]:
                shutil.copy2(source,usb/name)
            manifest={"name":"SquachWatch Hosyond 4.0 ("+legacy+")","version":version,
                      "new_install_prompt_erase":True,"builds":[{"chipFamily":"ESP32","parts":[
                          {"path":"bootloader.bin","offset":0x1000},
                          {"path":"partitions.bin","offset":0x8000},
                          {"path":"boot_app0.bin","offset":0xe000},
                          {"path":"updater.bin","offset":0x10000},
                          {"path":"firmware.bin","offset":0x110000}]}]}
            (usb/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        stage.rename(dest)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dest",type=Path,required=True)
    parser.add_argument("--key",type=Path,required=True)
    parser.add_argument("--version",required=True)
    parser.add_argument("--boot-app0",type=Path,required=True)
    args=parser.parse_args()
    package(args.root.resolve(),args.dest.resolve(),args.key.resolve(),args.version,args.boot_app0.resolve())

if __name__=="__main__":
    main()
