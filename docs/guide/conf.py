"""Sphinx configuration of the docs, served at docs.mtp-lang.org: the guides for the people who
make figures with mtp and for the authors who place them on a page. just docs serves it while it
is being written. It shares the extension, the theme and the styles of the spec in docs/."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_ext"))

project = "mathterpiece"
author = "Leo Torres"
copyright = "2026, Leo Torres"

extensions = ["myst_parser", "sphinx.ext.intersphinx", "mtp_sphinx"]
myst_enable_extensions = ["colon_fence", "deflist"]
myst_heading_anchors = 3

# A guide links to a rule of the spec by its label, as {ref}`spec:name-lookup`.
intersphinx_mapping = {"spec": ("https://spec.mtp-lang.org/", None)}

highlight_language = "mtp"
html_theme = "pydata_sphinx_theme"
html_title = "mathterpiece docs"
html_static_path = ["../_static", "_static"]
# The Aris fonts, as on mtp-lang.org.
FONTS = (
    "https://fonts.googleapis.com/css2?family=Crimson+Pro:wght@400;500"
    "&family=Source+Code+Pro:wght@400;500&family=Source+Sans+3:wght@300;400;600&display=swap"
)
html_css_files = [FONTS, "mtp.css", "guide.css"]
# There are two pages, both in the header, so there is nothing for the sidebar to list.
html_sidebars = {"**": []}
html_context = {"default_mode": "auto"}
html_theme_options = {
    "logo": {
        "image_light": "_static/mtp-logo-light.svg",
        "image_dark": "_static/mtp-logo-dark.svg",
        "text": "docs",
    },
    "external_links": [{"name": "Specification", "url": "https://spec.mtp-lang.org"}, {"name": "mtp-lang.org", "url": "https://mtp-lang.org"}],
}
exclude_patterns = ["_build", "conf.py"]
