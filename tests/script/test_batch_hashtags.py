"""Owner decision 2026-12-07: the approval PR body shows each script's ready-to-paste hashtag line
(task p5-hashtags), last in the fenced block of published fields, so the owner sees what YouTube
will show and can paste it on TikTok. The capped-body tests (test_batch.py, test_batch_visuals.py,
test_batch_diagram.py, test_batch_hook.py, test_statement_check.py) keep a full batch of
SCRIPTS_PER_BATCH scripts under PR_BODY_MAX_CHARS with it.
"""

from pipeline import constants
from pipeline.schema import Flag
from pipeline.script import batch
from tests.script.scripts import make_script, make_source
from tests.script.test_batch import capped_script, capped_source


def test_published_block_ends_with_the_hashtag_line() -> None:
    script = make_script(tags=["ocean mysteries", "rock & roll", "🌊 deep sea", "science"])
    body = batch.pr_body([(script, make_source(100, "The Bloop"))], [], [], exhausted=False)
    assert body.rstrip("\n").endswith(
        "```\n"
        "Title: The ocean sound nobody could explain, solved\n"
        "Description: Source: NOAA National Ocean Service, Ocean Facts.\n#mystery #ocean\n"
        "Tags: ocean mysteries, rock & roll, 🌊 deep sea, science\n"
        "Hashtags: #Shorts #OceanMysteries #RockRoll #DeepSea\n"
        "```")


def test_a_backtick_run_still_cannot_close_the_block() -> None:
    script = make_script(description="Run ```` here.", tags=["science"])
    body = batch.pr_body([(script, make_source(100, "The Bloop"))], [], [], exhausted=False)
    assert body.rstrip("\n").endswith("`````\nTitle: The ocean sound nobody could explain, solved\n"
                                      "Description: Run ```` here.\nTags: science\n"
                                      "Hashtags: #Shorts #Science\n`````")


def test_acceptance() -> None:
    """Every capped script shows its line, and a full batch at every cap still fits."""
    written = [(capped_script(n, src), src) for n in range(1, constants.SCRIPTS_PER_BATCH + 1)
               for src in [capped_source(n)]]
    reason = "r" * constants.REASON_MAX_CHARS
    flags = [Flag(script_id=s.id, scene=i, reason=reason)
             for s, _ in written for i in range(constants.SCENES_MAX)]
    flags += [Flag(script_id=s.id, scene=None, reason=reason) for s, _ in written]
    body = batch.pr_body(written, flags, [], exhausted=False)
    assert len(body) <= constants.PR_BODY_MAX_CHARS
    tail = "g" * (constants.TAG_MAX_CHARS - 1)
    assert body.count(f"\nHashtags: #Shorts #0{tail} #1{tail} #2{tail}\n") == len(written)
