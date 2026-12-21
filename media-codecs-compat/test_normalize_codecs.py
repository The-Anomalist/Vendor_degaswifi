#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("normalize_codecs", HERE / "normalize_codecs.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
SOURCE = HERE.parent / "proprietary/system/etc/media_codecs.xml"


class CodecNormalization(unittest.TestCase):
    def test_inventory_and_unique_names(self):
        original = ET.fromstring(SOURCE.read_bytes())
        fixed = ET.fromstring(module.normalize(SOURCE.read_bytes()))
        self.assertEqual(module.inventory(original), module.inventory(fixed))
        names = [c.attrib["name"] for s in fixed for c in s]
        self.assertEqual(len(names), len(set(names)))
        mp3 = next(c for s in fixed for c in s if c.get("name") == "OMX.SEC.mp3.dec")
        self.assertEqual({t.get("name") for t in mp3 if t.tag == "Type"},
                         {"audio/mpeg", "audio/mpeg-L1", "audio/mpeg-L2"})
        for old, new in zip(original, fixed):
            # First declaration wins priority, not alphabetic codec sorting.
            expected = list(dict.fromkeys(c.attrib["name"] for c in old))
            self.assertEqual(expected, [c.attrib["name"] for c in new])

    def test_alternate_preserved_vendor_configuration(self):
        alternate = HERE.parent / "proprietary/media_codecs.xml"
        original = ET.fromstring(alternate.read_bytes())
        fixed = ET.fromstring(module.normalize(alternate.read_bytes()))
        self.assertEqual(module.inventory(original), module.inventory(fixed))
        self.assertEqual(len([c for s in fixed for c in s]),
                         len({c.attrib["name"] for s in fixed for c in s}))

    def test_limits_and_features_are_never_silently_discarded(self):
        # The hash-guarded source contains none. Any future extension must be
        # reviewed and explicitly supported, rather than stripped by this tool.
        for child in (b'<Limit name="size" max="1"/>', b'<Feature name="x"/>'):
            with self.assertRaises(ValueError):
                module.normalize(b'<MediaCodecs><Decoders><MediaCodec name="x" type="a">'
                                 + child + b'</MediaCodec></Decoders></MediaCodecs>')

    def test_conflicting_quirks_rejected(self):
        data = b"""<MediaCodecs><Decoders>
        <MediaCodec name="x" type="a"><Quirk name="one"/></MediaCodec>
        <MediaCodec name="x" type="b"><Quirk name="two"/></MediaCodec>
        </Decoders></MediaCodecs>"""
        with self.assertRaises(ValueError):
            module.normalize(data)

    def test_unknown_child_rejected(self):
        with self.assertRaises(ValueError):
            module.normalize(b'<MediaCodecs><Decoders><MediaCodec name="x">'
                             b'<Unknown/></MediaCodec></Decoders></MediaCodecs>')

    def test_hash_guard_and_determinism(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            output = directory / "fixed.xml"
            subprocess.run([sys.executable, str(HERE / "normalize_codecs.py"),
                            str(SOURCE), str(output)], check=True)
            self.assertEqual(output.read_bytes(), module.normalize(SOURCE.read_bytes(), nougat=True))
            root = ET.parse(output).getroot()
            decoders = root.find("Decoders")
            names = [c.get("name") for c in decoders]
            self.assertEqual(names[:2], ["OMX.google.h264.decoder", "OMX.google.aac.decoder"])
            self.assertEqual(names.count("OMX.google.opus.decoder"), 1)
            opus = decoders.find("MediaCodec[@name='OMX.google.opus.decoder']")
            self.assertEqual(opus.get("type"), "audio/opus")
            self.assertEqual(opus.find("Limit[@name='sample-rate']").get("ranges"), "48000")
            decoders.remove(opus)
            self.assertEqual(module.inventory(root), module.inventory(ET.parse(SOURCE).getroot()))
            bad = directory / "changed.xml"
            bad.write_bytes(SOURCE.read_bytes() + b"\n")
            output.unlink()
            run = subprocess.run([sys.executable, str(HERE / "normalize_codecs.py"),
                                  str(bad), str(output)], capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn(b"unrecognized vendor", run.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
