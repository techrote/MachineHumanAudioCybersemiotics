"""Select a real installed Boost SDK and expose its exact header identity."""
from __future__ import annotations
import os
from pathlib import Path
import re
from common import canonical_hash, hash_tree, require

candidates = [Path(value) for key, value in os.environ.items() if key.upper().startswith("BOOST_ROOT")]
candidates += list(Path("C:/local").glob("boost_*"))
found = []
for path in candidates:
    for root in (path, path / "include"):
        version = root / "boost/version.hpp"
        if version.is_file():
            match = re.search(r"#define\s+BOOST_VERSION\s+(\d+)", version.read_text())
            if match and int(match.group(1)) >= 107400:
                found.append((int(match.group(1)), root.resolve()))
require(bool(found), "Runner has no installed Boost >= 1.74 headers; no unpinned download fallback")
version, root = sorted(found)[-1]
identity = canonical_hash(hash_tree(root / "boost"))
require(bool(os.environ.get("GITHUB_ENV")), "This helper is for GitHub Actions; local users set Boost_ROOT explicitly")
with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as output:
    output.write(f"Boost_ROOT={root}\nBOOST_ROOT={root}\nMHAC_BOOST_VERSION={version}\nMHAC_BOOST_HEADERS_SHA256={identity}\n")
print(f"Boost {version} headers {identity}")
