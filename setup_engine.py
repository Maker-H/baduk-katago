"""Linux x86_64 AVX2용 CPU 엔진과 공개 학습 가중치를 설치한다."""

import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

runtime = Path(__file__).resolve().parent / ".runtime"
runtime.mkdir(exist_ok=True)
release = "https://github.com/lightvector/KataGo/releases/download/"
files = [
    (
        "v1.16.3/katago-v1.16.3-eigenavx2-linux-x64.zip",
        "engine.zip",
        "c14e4199318b33d2257bc7177fc65ac5081e9ce5a002bfbc00be1594f6f1f6ec",
    ),
    (
        "v1.4.5/g170e-b20c256x2-s5303129600-d1228401921.bin.gz",
        "model.bin.gz",
        "7c8a84ed9ee737e9c7e741a08bf242d63db37b648e7f64942f3a8b1b5101e7c2",
    ),
]
for source, name, digest in files:
    with tempfile.TemporaryDirectory(dir=runtime) as temp:
        target = Path(temp) / name
        urllib.request.urlretrieve(release + source, target)
        with target.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != digest:
                raise ValueError(f"{name} 체크섬이 일치하지 않습니다.")
        if name.endswith(".zip"):
            binary = Path(temp) / "katago"
            with (
                zipfile.ZipFile(target) as archive,
                archive.open("katago") as src,
                binary.open("wb") as dst,
            ):
                shutil.copyfileobj(src, dst)
            binary.chmod(0o755)
            binary.replace(runtime / "katago")
        else:
            target.replace(runtime / name)
