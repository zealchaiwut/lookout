p = "site/assets/lookout.css"
s = open(p).read()
c = open("ux-pass/lookout/wiki/css.txt").read()
s = s.replace("/* ux:wiki */\n", "/* ux:wiki */\n" + c, 1)
open(p, "w").write(s)
