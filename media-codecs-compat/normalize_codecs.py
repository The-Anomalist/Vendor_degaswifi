#!/usr/bin/env python3
"""Normalize the exact legacy codec inventory for Nougat's strict name parser."""
import copy
import hashlib
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

SOURCE_SHA256 = "55633e8d4debc573773d330da8e3c01c48117635c170ee6a32794a8923e29429"


def inventory(root):
    """Compare semantic inventory independently of short vs. multi-type syntax."""
    result = {}
    for section in root:
        if section.tag not in ("Decoders", "Encoders"):
            raise ValueError("unexpected codec section")
        for codec in section:
            if codec.tag != "MediaCodec" or set(codec.attrib) - {"name", "type"}:
                raise ValueError("unexpected codec attributes")
            name = codec.attrib["name"]
            quirks = frozenset(c.attrib["name"] for c in codec if c.tag == "Quirk")
            types = {codec.attrib["type"]} if "type" in codec.attrib else set()
            for child in codec:
                if child.tag == "Type" and set(child.attrib) == {"name"} and not len(child):
                    types.add(child.attrib["name"])
                elif child.tag != "Quirk" or set(child.attrib) != {"name"} or len(child):
                    raise ValueError("unexpected codec child")
            for mime in types:
                key = (section.tag, name, mime)
                if key in result and result[key] != quirks:
                    raise ValueError("conflicting quirks")
                result[key] = quirks
    return result


def normalize(data, *, nougat=False):
    root = ET.fromstring(data)
    if root.tag != "MediaCodecs" or root.attrib:
        raise ValueError("unexpected codec root")
    before = inventory(root)
    all_names = set()
    for section in root:
        seen = {}
        for codec in list(section):
            name = codec.attrib["name"]
            if name not in seen:
                if name in all_names:
                    raise ValueError("codec declared in multiple sections")
                seen[name] = codec
                all_names.add(name)
                continue
            first = seen[name]
            q1 = {c.attrib["name"] for c in first if c.tag == "Quirk"}
            q2 = {c.attrib["name"] for c in codec if c.tag == "Quirk"}
            if q1 != q2:
                raise ValueError("cannot merge codec-level quirks")
            if "type" in first.attrib:
                first.insert(0, ET.Element("Type", name=first.attrib.pop("type")))
            types = {c.attrib["name"] for c in first if c.tag == "Type"}
            added = ([ET.Element("Type", name=codec.attrib["type"])]
                     if "type" in codec.attrib else [])
            added += [copy.deepcopy(c) for c in codec if c.tag == "Type"]
            for child in added:
                if child.attrib["name"] not in types:
                    first.append(child)
                    types.add(child.attrib["name"])
            section.remove(codec)
    if inventory(root) != before:
        raise ValueError("codec inventory changed")
    if nougat:
        decoders = root.find("Decoders")
        # Keep the vendor fallbacks, but prefer the Nougat software paths
        # for AVC output surfaces and AAC streams.
        for name in ("OMX.google.aac.decoder", "OMX.google.h264.decoder"):
            codec = decoders.find(f"MediaCodec[@name='{name}']")
            if codec is None:
                raise ValueError(f"missing software decoder: {name}")
            decoders.remove(codec)
            decoders.insert(0, codec)
        if "OMX.google.opus.decoder" in all_names:
            raise ValueError("duplicate Opus decoder")
        opus = ET.SubElement(decoders, "MediaCodec",
                             name="OMX.google.opus.decoder", type="audio/opus")
        # Match frameworks/av's media_codecs_google_audio.xml.
        ET.SubElement(opus, "Limit", name="channel-count", max="8")
        ET.SubElement(opus, "Limit", name="sample-rate", ranges="48000")
        ET.SubElement(opus, "Limit", name="bitrate", range="6000-510000")
    ET.indent(root, space="    ")
    notice = (b'<?xml version="1.0" encoding="utf-8"?>\n'
              b'<!-- Derived from the preserved vendor inventory for Degas.\n'
              b'     Copyright (C) 2012 The Android Open Source Project, Apache-2.0. -->\n')
    return notice + ET.tostring(root, encoding="utf-8") + b"\n"


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: normalize_codecs.py ORIGINAL OUTPUT")
    data = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise SystemExit("unrecognized vendor codec inventory; refusing transformation")
    result = normalize(data, nougat=True)
    target = Path(sys.argv[2])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(result)


if __name__ == "__main__":
    main()
