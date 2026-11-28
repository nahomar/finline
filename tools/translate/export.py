"""Write messages.json for translate.py: every text with its blanks and where it is shown."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # the repository root
from finline import i18n  # noqa: E402

out = [{"key": k, "en": v["en"], "am": v.get("am", ""), "blanks": sorted(set(re.findall(r"{(\w+)}", v["en"]))),
        "kind": "screen" if k.startswith("menu.") else "sms" if k.startswith(("message.", "notice.")) else "page"}
       for k, v in i18n.TEXT.items()]
json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else "messages.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
