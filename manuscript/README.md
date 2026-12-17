# Beyond Panchanga Calculation — IEEE Access manuscript source

[`main.tex`](main.tex) and the four figures it references come from `Beyond_Panchanga_source.zip`. [`main.pdf`](main.pdf) is the supplied 18-page `Beyond_Panchanga_Final_Clean.pdf`. The author order in this revision is Nischitha S K (corresponding author), Chirag H, Mayur Kumar K, and Manoj.

## Compile

1. Extract the May 2026 IEEE Access LaTeX template (`ACCESS_latex_template_20260513-1-1 (1).zip`). The template provides `ieeeaccess.cls`, logos, and font assets.
2. Copy `main.tex` and `figures/` to the template directory containing `ieeeaccess.cls`. The tables and bibliography are in `main.tex`.
3. Run `pdflatex main.tex` twice, or run `latexmk -pdf main.tex`. In Overleaf, select `main.tex` as the main document and pdfLaTeX as the compiler.
