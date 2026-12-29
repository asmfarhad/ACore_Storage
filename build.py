"""Rebuild the portable plugin without secrets or merchant code."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from hashlib import sha256
import stat
root=Path(__file__).resolve().parent
out=root/"dist/Checkout-Inspector-1.0.0.zip"
out.parent.mkdir(exist_ok=True)
folder=root/"checkout-inspector"
skill="skills/inspect-checkout/"
with ZipFile(out,"w") as z:
    for name in sorted(["plugin.json","README.md","assets/icon.png",skill+"SKILL.md",skill+"references/routes.md",skill+"scripts/check.py"]):
        f=folder/name
        if not f.resolve().is_relative_to(folder.resolve()) or f.is_symlink():
            raise ValueError("unsafe input")
        meta=ZipInfo(name,date_time=(2026,12,29,0,0,0))
        meta.external_attr=(stat.S_IFREG|0o644)<<16
        z.writestr(meta,f.read_bytes(),compress_type=ZIP_DEFLATED)
print(sha256(out.read_bytes()).hexdigest(),out.name)
