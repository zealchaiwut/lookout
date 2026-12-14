from pathlib import Path
here = Path(__file__).parent
p = Path("site/assets/lookout.css")
s = p.read_text()
m = "/* ux:screens */\n"
part = here / "screens.css.part"
s = s.replace(m, m + part.read_text(), 1)
p.write_text(s)
part.unlink()
