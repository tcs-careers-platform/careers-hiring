"""Limited-lifetime parser. No service or database secrets in its environment."""

import io
import json
import re
import resource
import sys
import zipfile
from xml.etree import ElementTree

from .seed import catalog


def parse(raw, filename):
    try:
        if filename.lower().endswith(".pdf"):
            from pypdf import PdfReader

            pdf = PdfReader(io.BytesIO(raw))
            text = "\n".join(p.extract_text() for p in pdf.pages[:6])
        elif filename.lower().endswith(".docx"):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if z.getinfo("word/document.xml").file_size > 4000000:
                    raise ValueError()
                tree = ElementTree.fromstring(z.read("word/document.xml"))
                text = " ".join(
                    n.text or "" for n in tree.iter() if n.tag.endswith("}t")
                )
        else:
            text = raw.decode()
    except Exception:
        raise ValueError("Invalid document")
    skills = {
        v for _, jobs in catalog.values() for _, tags in jobs for v in tags.split(", ")
    }
    email = re.search(r"[\w.+-]+@[\w.-]+", text)
    return dict(
        skills=", ".join(
            sorted(
                s
                for s in skills
                if re.search(r"\b" + re.escape(s) + r"\b", text, re.IGNORECASE)
            )
        ),
        email=email[0] if email else "",
        bio=text[:350],
    )


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    resource.setrlimit(resource.RLIMIT_AS, (210000000, 210000000))
    print(json.dumps(parse(sys.stdin.buffer.read(), sys.argv[1])))
