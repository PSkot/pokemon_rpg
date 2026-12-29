"""tools/check.py's section for the Pokémon League's reactive battles
(`check_reactive`). `check` is tools/check.py (it sets it), for its
helpers."""

check = None


def _play(enemy: str, answer: str, seed: int = 1):
    """A reactive battle of two Lv70s against a Lv70 `enemy`, answered by
    `answer`: "perfect" (every attack parried if it can be, else dodged,
    every strike on the beat), "dodge" (dodges only), "late" (everything
    0.3 s late) or "none". Returns the battle and the outcomes seen."""
    import random
    from collections import Counter
    import pygame
    from game.engine.scene import Scene
    from game.mechanics.items import Bag
    from game.mechanics.pokemon import Monster
    from game.scenes.battle import BattleScene
    from game.scenes import reactive as R
    random.seed(seed)
    party = [Monster.create("charizard", 70), Monster.create("blastoise", 70)]
    b = BattleScene(Scene(), party, [Monster.create(enemy, 70)], Bag(), reactive=True)
    seen: Counter = Counter()

    def key(k):
        b.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k))

    for _ in range(30 * 300):
        if b.menu in ("command", "target", "skills"):
            if b.focus >= R.FOCUS_MAX and not b.resonance and b.menu == "command":
                key(pygame.K_f)
            key(pygame.K_RETURN)
        r = b.reaction
        if r and not r.pressed and answer != "none" and r.t - r.beat >= (0.3 if answer == "late" else 0.0):
            if r.kind == "strike":
                key(pygame.K_SPACE)
            else:
                key(pygame.K_UP if r.parry and answer != "dodge" else pygame.K_DOWN)
        if r and r.settled and not getattr(r, "counted", False):
            r.counted = True
            seen[(r.kind, r.outcome)] += 1
        b.update(check.DT)
        if b.menu == "end":
            break
    return b, seen


def check_reactive() -> int:
    """Reactive battles: the windows (parry, dodge, graze, too late; wider
    for a faster answerer); only contact moves can be parried; perfect
    answers take no damage (parries and clean strikes seen); dodging alone
    does too; late or no answers take the hits; a frame draws."""
    import pygame
    from game.mechanics.moves import MOVES
    from game.scenes import reactive as R
    n = 0
    try:
        assert R.parryable(MOVES["Karate Chop"]) and not R.parryable(MOVES["Ice Beam"]), "contact moves only"
        from dataclasses import replace
        assert not R.parryable(replace(MOVES["Karate Chop"], spread=True)), "spread moves can't be parried"
        r = R.Reaction("defend", None, [], 1.0, 1.0, True)
        r.t = 1.0 - 0.03
        r.press("parry")
        assert r.outcome == "parry" and r.share == 0
        r = R.Reaction("defend", None, [], 1.0, 1.0, False)
        r.t = 1.0 + 0.03
        r.press("parry")
        assert r.outcome == "hit", "a beam can't be parried"
        r = R.Reaction("defend", None, [], 1.0, 1.5, True)
        r.t = 1.0 - 0.3
        r.press("dodge")
        assert r.outcome == "graze" and r.share == R.GRAZE_SHARE, "a fast answerer's wider window"
        r = R.Reaction("defend", None, [], 1.0, 1.0, True)
        r.t = 1.0 + R.LATE + 0.01
        r.press("dodge")
        assert r.pressed is None and r.settled and r.outcome == "hit", "too late"
        n += 1
        from collections import Counter
        total: Counter = Counter()
        for seed in range(1, 5):  # (which moves Machamp picks is up to chance)
            b, seen = _play("machamp", "perfect", seed)
            assert b.won and all(c.monster.hp == c.monster.max_hp for c in b.party), "perfect: untouched"
            total += seen
        assert total[("defend", "parry")] and total[("strike", "clean")], f"perfect answers: {dict(total)}"
        n += 1
        b, seen = _play("lapras", "dodge")
        assert b.won and all(c.monster.hp == c.monster.max_hp for c in b.party) and not seen[("defend", "parry")]
        n += 1
        for answer in ("late", "none"):
            b, seen = _play("machamp", answer)
            assert any(c.monster.hp < c.monster.max_hp for c in b.party), f"{answer}: hit"
            assert not seen[("defend", "parry")] and not seen[("defend", "dodge")]
            n += 1
        b, _ = _play("gengar", "perfect")
        check.frame(b)
        n += 1
    except Exception:
        check.fail("reactive")
    return n
