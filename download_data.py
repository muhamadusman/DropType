"""Download the ABO-BTI photos (17 MB, CC BY 4.0) from Zenodo into data/.

    python download_data.py
"""
import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

URL = "https://zenodo.org/api/records/16971046/files/ABO-BTI%20ABO%20Blood%20Typing.zip/content"
MD5 = "ebacf029d53035d63df655f57c394a61"
OUT = Path("data/abo_bti")

if __name__ == "__main__":
    with urllib.request.urlopen(URL, timeout=120) as r:
        raw = r.read()
    if hashlib.md5(raw).hexdigest() != MD5:
        raise SystemExit("the download does not match the checksum on Zenodo, please try again")
    outer = zipfile.ZipFile(io.BytesIO(raw))
    inner = zipfile.ZipFile(io.BytesIO(outer.read("ABO-BTI_Images.zip")))
    OUT.mkdir(parents=True, exist_ok=True)
    inner.extractall(OUT)
    print(f"{len(list(OUT.rglob('*.jpg')))} files in {OUT}")
