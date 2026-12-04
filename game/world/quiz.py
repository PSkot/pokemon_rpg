"""Blaine's quiz (the Cinnabar Gym, `Route.puzzle` "quiz"; the machines
are scenes/quiz.py's): hard questions about type matchups (this world's
chart), dual types, evolution levels and base stats. Each is (question,
right answer, wrong, wrong); the answers are shuffled when asked. A trip asks `MACHINES` of them, picked from the
trip's seed, none twice.
"""

from __future__ import annotations

import random

QUESTIONS: tuple[tuple[str, str, str, str], ...] = (
    # Type matchups (this world's chart: Gen 1's, Ghost hitting Psychic hard)
    ("How well does a Ground move hit Charizard?", "No effect", "Super effective", "Not very effective"),
    ("How hard does an Electric move hit Gyarados?", "Four times as hard", "Twice as hard", "Normally"),
    ("How hard does a Poison move hit Gengar?", "A quarter as hard", "Half as hard", "Normally"),
    ("Which type hits Dragonite four times as hard?", "Ice", "Rock", "Dragon"),
    ("How hard does a Grass move hit Rhydon?", "Four times as hard", "Twice as hard", "Normally"),
    ("Which type resists Fire, Water, Grass and Electric?", "Dragon", "Water", "Grass"),
    ("Which two types can't touch a Ghost Pokémon at all?", "Normal and Fighting", "Normal and Psychic",
     "Fighting and Poison"),
    ("Which of these types resists Psychic moves?", "Psychic", "Ghost", "Rock"),
    ("Besides Fire, Flying and Rock, which type hits Bug super effectively?", "Poison", "Ground", "Fighting"),
    ("How hard does an Ice move hit Lapras?", "A quarter as hard", "Half as hard", "Normally"),
    ("How well does a Fire move hit Cloyster?", "Normally", "Super effective", "Not very effective"),
    ("Which of these takes no damage from Electric moves?", "Dugtrio", "Magneton", "Dragonite"),
    ("Which of these is weak to Ground moves?", "Magneton", "Golbat", "Butterfree"),
    ("How well does a Bug move hit Alakazam?", "Super effective", "Not very effective", "Normally"),
    # Types
    ("What types is Starmie?", "Water and Psychic", "Water", "Water and Ice"),
    ("What types is Jynx?", "Ice and Psychic", "Ice", "Ice and Fighting"),
    ("What types is Aerodactyl?", "Rock and Flying", "Rock and Dragon", "Dragon and Flying"),
    ("What types is Omastar?", "Rock and Water", "Water", "Water and Ice"),
    ("Which of these is NOT part Poison?", "Butterfree", "Venomoth", "Golbat"),
    ("Which of these is NOT part Flying?", "Dragonair", "Gyarados", "Aerodactyl"),
    # Evolution
    ("At what level does Charmeleon evolve?", "36", "32", "40"),
    ("At what level does Ponyta evolve into Rapidash?", "40", "35", "30"),
    ("At what level does Dragonair evolve?", "55", "50", "45"),
    ("At what level does Magikarp evolve?", "20", "25", "30"),
    ("Which stone evolves Shellder?", "The Water Stone", "The Moon Stone", "The Leaf Stone"),
    ("Which of these does a Moon Stone NOT evolve?", "Vulpix", "Clefairy", "Nidorino"),
    # Base stats
    ("Which of these has the highest base Speed?", "Electrode", "Aerodactyl", "Alakazam"),
    ("Which of these has the highest base Defense?", "Cloyster", "Onix", "Golem"),
    ("Which of these has the most base HP?", "Chansey", "Snorlax", "Lapras"),
    ("Which Fire Pokémon has the highest base Attack?", "Arcanine", "Rapidash", "Magmar"),
)
MACHINES = 3  # one before each of the gym's waves


def pick(seed: int, n: int = MACHINES) -> list[tuple[str, tuple[str, str, str], int]]:
    """`n` questions for a trip: (question, its three answers shuffled, the
    right one's index)."""
    rng = random.Random(seed * 31 + 7)
    out = []
    for question, right, *wrong in rng.sample(QUESTIONS, n):
        answers = [right, *wrong]
        rng.shuffle(answers)
        out.append((question, tuple(answers), answers.index(right)))
    return out
