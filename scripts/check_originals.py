"""Optional independent check of the ten local HWP5 volumes. Requires olefile."""
from pathlib import Path
import argparse
from collections import defaultdict
import hashlib
import re
import struct
import zlib

from review import DATA, FIELDS, ROOT, key, read_csv


def paragraphs(path):
    import olefile
    with olefile.OleFileIO(str(path)) as doc:
        compressed = doc.openstream("FileHeader").read()[36] & 1
        sections = [s for s in doc.listdir() if s[0]=="BodyText" and s[1].startswith("Section")]
        for sec in sorted(sections,key=lambda s:int(s[1][7:])):
            buf=doc.openstream(sec).read()
            if compressed:
                buf=zlib.decompress(buf,-15)
            i=0
            while i<len(buf):
                word=struct.unpack_from("<I",buf,i)[0]
                i+=4
                size=word>>20
                if size==4095:
                    size=struct.unpack_from("<I",buf,i)[0]
                    i+=4
                if i+size>len(buf):
                    raise ValueError("잘린 HWP 레코드")
                if word&1023==67:
                    text=buf[i:i+size].decode("utf-16-le",errors="replace")
                    yield re.sub(r"[\x01-\x09\x0b\x0c\x0e-\x17].{7}"," ",text,flags=re.S).strip()
                i+=size


def verify(folder):
    cases = defaultdict(list)
    numeric = defaultdict(list)
    for row in read_csv(DATA/"cases.csv"):
        cases[row["source"]].append(row)
    for stage,columns in FIELDS.items():
        for row in read_csv(ROOT/"examples"/(stage+".csv")):
            numeric[row["source"]].append(([row[k] for k in columns],stage))
    errors=[]
    count=0
    for item in read_csv(DATA/"editions.csv"):
        code=item["source"]
        path=folder/(code+".hwp")
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item["sha256"]:
            raise ValueError(f"{code} 판본 불일치 · 파일 해시를 확인하세요")
        texts=list(paragraphs(path))
        normalized="".join(key(s) for s in texts)
        for case in cases[code]:
            if normalized.count(key(case["subject"]))<2:
                errors.append((code,case["page"],"표제 재등장 확인 필요"))
        values=[s.replace(" ","") for s in texts if s]
        for expected,stage in numeric[code]:
            offsets=(0,2,3,4) if stage=="budget" else (0,1,2,3)
            if not any(all(values[i+o]==v for o,v in zip(offsets,expected))
                       for i in range(len(values)-offsets[-1]) if values[i]==expected[0]):
                errors.append((code,expected))
            count+=1
        print(code,len(numeric[code]),"행",len(cases[code]),"개 색인")
    if errors or count!=38:
        raise ValueError(f"원문 대조 실패 {errors}")
    print("원본 수치열 38행 대조 완료. 표제 재등장 확인. 소관·쪽·회계 범위는 별도로 대조하세요.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    verify(parser.parse_args().folder)
