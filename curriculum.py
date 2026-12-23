from fractions import Fraction

# Each pair is (numerator, denominator). Quiz 2 changes the position of the answer.
TOPICS = {
    "unit": {
        "title": "One piece",
        "path": ["Equal wholes", "Equal parts", "Unit fractions"],
        "pairs": [((1, 8), (1, 6)), ((1, 4), (1, 9)), ((1, 7), (1, 5))],
        "trap": "The larger denominator always wins.",
        "rule": "With equal wholes, more equal pieces make each piece smaller.",
        "hint": "Imagine sharing one loaf among six friends, then eight. Which group gives each friend more?",
    },
    "count": {
        "title": "Counting pieces",
        "path": ["Equal wholes", "Equal parts", "Numerator"],
        "pairs": [((5, 8), (3, 8)), ((2, 7), (4, 7)), ((6, 9), (5, 9))],
        "trap": "Fewer shaded pieces always mean more.",
        "rule": "When pieces are the same size, more shaded pieces give a larger amount.",
        "hint": "Compare three eighths with five eighths. Each extra eighth adds the same amount.",
    },
    "mixed": {
        "title": "Different cuts",
        "path": ["Unit fractions", "Numerator", "Common denominators"],
        "pairs": [((3, 8), (2, 5)), ((3, 5), (4, 8)), ((5, 9), (4, 7))],
        "trap": "The larger numerator always wins.",
        "rule": "When piece sizes differ, convert to equal-sized parts before comparing counts.",
        "hint": "Use fortieths. Three eighths is 15/40 and two fifths is 16/40. The second amount is larger.",
    },
}

def grade(pair, choice):
    left, right = (Fraction(*f) for f in pair)
    if left == right:
        raise ValueError("Two distinct amounts are required")
    return choice == ("A" if left > right else "B")

def diagnose(correct, reason, topic):
    if reason == "unsure":
        return "Insufficient evidence. Try explaining what each number counts."
    if reason == "trap":
        return "Possible misconception: " + topic["trap"]
    if not correct:
        return "The stated rule fits, but the selection conflicts with it. Check the calculation."
    return "Your choice and stated rule agree."

# Edges point to prerequisites. Probe them independently on uncertain mixed comparisons.
PREREQUISITES = {"mixed": ("unit", "count")}
