"""Fetch a single public IRS XML member from a known official archive.
Validates header, compression, size, CRC; never extracts other members or publishes data.
"""
import argparse
import os
import re
import struct
import urllib.request
import zlib
from pathlib import Path
from remotezip import RemoteZip
from inflate64 import Inflater

def fetch(url, member, target):
    if not re.fullmatch(r"https://apps\.irs\.gov/pub/epostcard/990/xml/[0-9]{4}/[A-Za-z0-9_]+\.zip",url):
        raise ValueError("requires exact official IRS archive HTTPS URL")
    if not re.fullmatch(r"[0-9]{18}_public\.xml",member):
        raise ValueError("requires exact IRS XML filename")
    with RemoteZip(url,timeout=30,verify=os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("PIP_CERT") or True) as z:
        hits=[i for i in z.infolist() if i.filename==member]
        if len(hits)!=1:
            raise ValueError("exact member not uniquely found in archive")
        item=hits[0]
        if item.file_size>25_000_000 or item.compress_size>25_000_000:
            raise ValueError("member too large")
        if item.compress_type!=9:
            data=z.read(item)
        else:
            if item.flag_bits & 9:
                raise ValueError("encrypted or deferred header unsupported")
            start=item.header_offset
            end=start+30+len(member)+65535+item.compress_size-1
            req=urllib.request.Request(url,headers={"Range":f"bytes={start}-{end}"})
            with urllib.request.urlopen(req,timeout=30) as r:
                if r.status!=206 or not r.headers.get("Content-Range","").startswith(f"bytes {start}-"):
                    raise ValueError("range not honored")
                b=r.read(end-start+1)
            sig,_,flags,method,_,_,crc,csize,size,n,x=struct.unpack("<4s5H3I2H",b[:30])
            if (sig,method,crc,csize,size)!=(b"PK\x03\x04",9,item.CRC,item.compress_size,item.file_size) or flags&9:
                raise ValueError("local header conflicts with central directory")
            if b[30:30+n]!=member.encode("ascii"):
                raise ValueError("member name mismatch")
            offset=30+n+x
            payload=b[offset:offset+csize]
            if len(payload)!=csize:
                raise ValueError("truncated compressed member")
            decoder=Inflater()
            data=decoder.inflate(payload)
            if not decoder.eof:
                raise ValueError("incomplete compressed stream")
        if len(data)!=item.file_size or zlib.crc32(data)!=item.CRC:
            raise ValueError("member checksum or size mismatch")
    with Path(target).open("xb") as f:
        f.write(data)
    return len(data)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive");p.add_argument("member");p.add_argument("output")
    a=p.parse_args()
    print("Verified XML bytes:",fetch(a.archive,a.member,a.output))
