"""The little language the question files are written in.

q(track, question, right, [wrong, wrong, wrong], plain, tech, example, src, code)
t(track, question, [accepted answers], plain, tech, example, src, code)
order(track, question, [steps in the right order], plain, tech, src)
explain(track, prompt, [points a good answer has], model answer, src)

src is "file|text": trainer/build.py looks the text up in that file, turns it
into file:line, and fails if it is no longer there.  `code` in text is
shown as code.
"""
ITEMS = []
TRACKS = ("lang", "ops", "comp", "asm", "sys", "os", "bio")

def _add(kind, track, **k):
    assert track in TRACKS, track
    ITEMS.append(dict(kind=kind, track=track, **k))

def q(track, question, right, wrong, plain, tech, example="", src="", code=""):
    assert len(wrong) == 3, question
    assert len({right, *wrong}) == 4, question
    _add("mc", track, q=question, a=[right, *wrong], plain=plain, tech=tech, ex=example, src=src, code=code)

def t(track, question, answers, plain, tech, example="", src="", code=""):
    _add("type", track, q=question, a=[str(x) for x in answers], plain=plain, tech=tech, ex=example, src=src, code=code)

def order(track, question, steps, plain, tech, src=""):
    assert 3 <= len(steps) <= 8, question
    _add("order", track, q=question, a=steps, plain=plain, tech=tech, ex="", src=src, code="")

def explain(track, prompt, points, model, src=""):
    _add("explain", track, q=prompt, a=points, plain=model, tech="", ex="", src=src, code="")
