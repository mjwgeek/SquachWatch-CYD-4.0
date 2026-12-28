"""Offline tests with throwaway keys and synthetic images, never shipping firmware."""
import importlib.util
import json
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("pack",ROOT/"tools/package_cyd40_updater_release.py")
pack=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)

class ReleasePackaging(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.key=self.root/"ephemeral.pem"
        subprocess.run(["openssl","ecparam","-name","prime256v1","-genkey","-noout","-out",str(self.key)],check=True)
        der=subprocess.check_output(["openssl","ec","-in",str(self.key),"-pubout","-outform","DER"],stderr=subprocess.DEVNULL)
        (self.root/"include").mkdir()
        (self.root/"include/ota_pubkey.h").write_text("#define OTA_PUBKEY_IS_TEST 0\n"+",".join(f"0x{x:02x}" for x in der[-65:]))
        (self.root/"tools").mkdir()
        shutil.copy2(ROOT/"tools/sign_firmware.py",self.root/"tools/sign_firmware.py")
        (self.root/"webflasher").mkdir()
        (self.root/"webflasher/index.html").write_text("test page")
        self.ota=self.root/"boot_app0.bin"
        self.ota.write_bytes(bytes(0x2000))
        for name in ("cyd40","cyd40-fast"):
            for kind,env,table in (("build",name,pack.LEGACY),("build",name+"-next",pack.NEXT),("updater",name+"-next",pack.NEXT)):
                p=self.root/".pio"/kind/env
                p.mkdir(parents=True)
                data=b"".join(struct.pack("<HBBII16sI",0x50aa,0,0,off,size,n.encode(),0) for n,(off,size) in table.items())
                (p/"partitions.bin").write_bytes(data+b"\xff"*32)
                (p/"firmware.bin").write_bytes(b"\xe9"+env.encode()+kind.encode())
                (p/"bootloader.bin").write_bytes(b"\xe9boot")
    def test_layout_and_signed_identities(self):
        dest=self.root/"site"
        pack.package(self.root,dest,self.key,"2.0.123",self.ota)
        for name in ("cyd40","cyd40-fast"):
            nxt=name+"-next"
            for file in (name+"-firmware",nxt+"-firmware",nxt+"-updater"):
                self.assertTrue((dest/(file+".sig")).is_file())
            m=json.loads((dest/"firmware"/name/"manifest.json").read_text())
            self.assertEqual({p["offset"]:p["path"] for p in m["builds"][0]["parts"]},{
                0x1000:"bootloader.bin",0x8000:"partitions.bin",0xe000:"boot_app0.bin",
                0x10000:"updater.bin",0x110000:"firmware.bin"})
            for env in (name,nxt):
                self.assertEqual(json.loads((dest/("manifest-"+env+".json")).read_text())["version"],"2.0.123")
            public=self.root/"public.pem"
            subprocess.run(["openssl","pkey","-in",str(self.key),"-pubout","-out",str(public)],check=True)
            msg=self.root/"msg"
            image=(dest/(nxt+"-updater.bin")).read_bytes()
            msg.write_bytes(b"SQWOTA1\n"+(nxt+":updater").encode()+b"\n"+image)
            self.assertEqual(subprocess.run(["openssl","dgst","-sha256","-verify",str(public),"-signature",str(dest/(nxt+"-updater.sig")),str(msg)],capture_output=True).returncode,0)
            msg.write_bytes(b"SQWOTA1\n"+name.encode()+b"\n"+image)
            self.assertNotEqual(subprocess.run(["openssl","dgst","-sha256","-verify",str(public),"-signature",str(dest/(nxt+"-updater.sig")),str(msg)],capture_output=True).returncode,0)
    def test_oversize_refused_before_output(self):
        p=self.root/".pio/updater/cyd40-next/firmware.bin"
        with p.open("wb") as f:
            f.write(b"\xe9")
            f.truncate(0x100001)
        dest=self.root/"site"
        with self.assertRaises(ValueError):
            pack.package(self.root,dest,self.key,"2.0.123",self.ota)
        self.assertFalse(dest.exists())
    def test_wrong_key_refused(self):
        other=self.root/"other.pem"
        subprocess.run(["openssl","ecparam","-name","prime256v1","-genkey","-noout","-out",str(other)],check=True)
        with self.assertRaises(ValueError):
            pack.package(self.root,self.root/"site",other,"2.0.123",self.ota)
        self.assertFalse((self.root/"site").exists())
if __name__=="__main__":
    unittest.main()
