"""Phase 3 visuals: the router plans painted shots for compose and writes scenes.ass (overlays, and
the flat sets as the fallback) as libass events.

Imports point one way: router to overlays and sets; those to ass_kit; ass_kit to art. Text is drawn
only through ASS, never FFmpeg drawtext.
"""
