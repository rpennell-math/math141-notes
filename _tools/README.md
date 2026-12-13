# Web versions of the lecture notes

The chapter-N.html pages are generated from the LaTeX source of the notes. GitHub Pages does not publish this folder (its name starts with an underscore).

To rebuild after the notes change:

1. Compile the LaTeX source (main.tex plus ch1.tex to ch6.tex) so the .aux files exist.
2. For each chapter N: `python3 convert.py SRC_DIR N ../MATH141-Lecture-Notes.pdf ../chapter-N.html`
3. New TikZ figures need an SVG in ../fig/ and a description in figures.py.

The script checks every numbered item against the .aux labels and stops if anything is out of step with the PDF.
