# latexmk configuration for the Remenuts book line.
# Engine: LuaLaTeX (Unicode-native, loads XCharter/DejaVu via fontspec).
# Outputs land in build/; cls/ is on the input path so masters can \documentclass{remenuts}.

$pdf_mode = 4;                 # LuaLaTeX
$lualatex = 'lualatex --interaction=nonstopmode --halt-on-error --shell-escape %O %S';
$out_dir  = 'build';
$aux_dir  = 'build';

# Let TeX find the class, tokens and .sty under cls/, and content fragments.
ensure_path('TEXINPUTS', './cls//', './content//', './');
