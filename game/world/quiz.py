"""Blaine's quiz (the Cinnabar Gym, `Route.puzzle` "quiz"; the machines
are scenes/quiz.py's): questions about Pokémon, types and the journey so
far. Each is (question, right answer, wrong, wrong); the answers are
shuffled when asked. A trip asks `MACHINES` of them, picked from the
trip's seed, none twice.
"""

from __future__ import annotations

import random

QUESTIONS: tuple[tuple[str, str, str, str], ...] = (
    ("Which type is super effective against Fire?", "Water", "Grass", "Ice"),
    ("Which type is weak to Water, Ground and Rock?", "Fire", "Grass", "Electric"),
    ("Which type can't be hurt by Electric moves?", "Ground", "Rock", "Flying"),
    ("Which of these is NOT a Fire type?", "Muk", "Ponyta", "Vulpix"),
    ("What type is Magmar?", "Fire", "Fire and Psychic", "Fire and Fighting"),
    ("What type is Ponyta?", "Fire", "Fire and Normal", "Normal"),
    ("Which Pokémon is Ice and Flying?", "Articuno", "Dewgong", "Lapras"),
    ("What does a Fire Stone evolve Growlithe into?", "Arcanine", "Ninetales", "Rapidash"),
    ("Which Pokémon evolves into Rapidash?", "Ponyta", "Vulpix", "Growlithe"),
    ("How many tails does Vulpix have?", "Six", "Nine", "Three"),
    ("How many tails does Ninetales have?", "Nine", "Six", "Seven"),
    ("What does Charmander evolve into?", "Charmeleon", "Magmar", "Arcanine"),
    ("What does Kabuto evolve into?", "Kabutops", "Omastar", "Aerodactyl"),
    ("Which fossil does Omanyte come back from?", "The Helix Fossil", "The Dome Fossil", "The Old Amber"),
    ("Which Pokémon comes back from the Old Amber?", "Aerodactyl", "Kabuto", "Omanyte"),
    ("Who handed you the Excavation Kit?", "The Cinnabar Lab's scientist", "Pewter's Geodude", "Bill"),
    ("Which HM lets you push boulders?", "Strength", "Surf", "Cut"),
    ("Which item wakes a sleeping Snorlax?", "The Poké Flute", "The Silph Scope", "The Card Key"),
    ("Which item lets you see the ghosts in the Pokémon Tower?", "The Silph Scope", "The Poké Flute",
     "The Card Key"),
    ("Whose ghost haunted the Pokémon Tower's 6F?", "Marowak's", "Gengar's", "Haunter's"),
    ("Which kind of Pokémon fill the Fuchsia Gym?", "Poison", "Psychic", "Ghost"),
    ("Where is the Thunder Badge won?", "Vermilion City", "Cerulean City", "Saffron City"),
    ("Which badge is won in Saffron City?", "The Marsh Badge", "The Soul Badge", "The Rainbow Badge"),
    ("Which legendary Pokémon once nested in the Seafoam Islands?", "Articuno", "Moltres", "Zapdos"),
    ("Where did you find the Secret Key?", "The Pokémon Mansion", "The Seafoam Islands", "Silph Co."),
    ("What did the Mansion's scientists name the Pokémon they found in the jungle?", "Mew", "Mewtwo", "Ditto"),
    ("Which Pokémon broke out of the Pokémon Mansion's lab?", "Mewtwo", "Mew", "Magmar"),
    ("Which island are you standing on?", "Cinnabar Island", "The Seafoam Islands", "Fuchsia Island"),
    ("What blocks Route 12 until it's woken?", "A Snorlax", "An Onix", "A Geodude"),
    ("Which Pokémon leads the Saffron Gym?", "Alakazam", "Mr. Mime", "Hypno"),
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
