"""Original, reviewable notes and simulation presets for the three demo paths."""

import re
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Note:
    name: str
    minutes: int
    goal: str
    rule: str
    example: str
    analogy: str
    trap: str
    hint: str
    question: str
    simulation: str = "fractions"
    values: tuple = (1, 6, 1, 8)


NOTES = {
    "equal_parts": Note(
        "Equal parts",
        3,
        "Split one whole into equal-sized pieces.",
        "A fraction counts equal parts of a whole. Each part must have the same size. Compare shares using the same-sized whole.",
        "Cut a bar into four equal pieces. Each piece is $1/4$. Four unequal pieces would not all be quarters.",
        "Four friends sharing a sandwich fairly should each get the same amount.",
        "Four pieces alone do not guarantee four quarters. Check their sizes.",
        "Compare the widths of the pieces before counting them.",
        "Would four unequal slices of one cake each count as a quarter?",
        values=(1, 4, 2, 4),
    ),
    "denominator": Note(
        "Understanding denominators",
        4,
        "See how the bottom number changes the size of a part.",
        "The denominator tells you how many equal parts make one whole. For the same whole, a larger denominator means smaller pieces.",
        "In $1/4$ the whole has four equal pieces. In $1/8$ it has eight. Two eighths fit in one quarter.",
        "Fold a sheet in half. Fold again. You doubled the number of strips and halved their width.",
        "Eight is bigger than four, but one eighth is smaller than one quarter of the same whole.",
        "Keep the numerator at one and increase the denominator.",
        "If we cut each sixth into two, what fraction is one new piece?",
        values=(1, 4, 1, 8),
    ),
    "unit_fractions": Note(
        "Comparing unit fractions",
        5,
        "Compare one piece from two equally sized wholes.",
        "A unit fraction has a numerator of one. With equal wholes, more equal pieces make each piece smaller. The smaller denominator gives the larger unit fraction.",
        "Compare $1/6$ and $1/8$. Cut each whole into 24 parts. A sixth covers four parts, an eighth covers three. So $1/6 > 1/8$.",
        "Share one loaf among six friends, then an identical loaf among eight. Each of the six friends receives more.",
        "A larger denominator does not make a unit fraction larger. It describes more, smaller pieces.",
        "Keep the wholes the same size. Which one was split fewer times?",
        "Which gives you more of the same bar, one fifth or one ninth? Why?",
    ),
    "numerator": Note(
        "Counting pieces",
        3,
        "Count selected pieces when the sizes are equal.",
        "The numerator counts selected parts. With the same positive denominator, more shaded pieces give a larger amount.",
        "Five eighths covers two more eighths than three eighths. So $5/8 > 3/8$.",
        "Count the tiles you have colored in two identical grids.",
        "Comparing top numbers alone fails when the pieces differ in size.",
        "First check whether the denominators match.",
        "Which is greater, $3/7$ or $4/7$?",
        values=(5, 8, 3, 8),
    ),
    "equivalent_fractions": Note(
        "Equivalent fractions",
        4,
        "Rename a fraction without changing its value.",
        "Multiply or divide the numerator and denominator by the same positive number. The shaded amount stays constant.",
        "Split every third into two pieces. One third is now two sixths, so $1/3 = 2/6$.",
        "Cut a pizza slice in half and keep both halves. You still have the same amount of pizza.",
        "Adding the same number to the top and bottom generally changes the fraction.",
        "Find a scale factor that applies to both numbers.",
        "Can you show why $3/4 = 6/8$?",
        values=(1, 3, 2, 6),
    ),
    "fraction_comparison": Note(
        "Comparing unlike fractions",
        5,
        "Compare shares by giving both fractions the same denominator.",
        "Use equal wholes. When piece sizes differ, convert to equal-sized parts before comparing counts. Multiply the top and bottom by the same factor.",
        "Compare $3/8$ and $2/5$. In fortieths they are $15/40$ and $16/40$. The second amount is larger.",
        "You cannot compare stacks of coins by their counts if one stack has different coins. Convert both to cents first.",
        "The larger numerator alone cannot tell you which share is larger when the denominators differ.",
        "Try a denominator divisible by both bottom numbers.",
        "Which is larger, $3/5$ or $4/8$? Show the common units.",
        values=(3, 8, 2, 5),
    ),
    "inverse_operations": Note(
        "Inverse operations",
        4,
        "Undo an operation while keeping both sides equal.",
        "Addition and subtraction undo one another. Multiplication and division by a nonzero number do too. Do the same operation on both sides to preserve equality.",
        "Start with $2x+4=10$. Subtract four from both sides. Now $2x=6$.",
        "Remove equal weights from both pans of a balanced scale. It stays level.",
        "Removing four from only one side breaks equality, even if that side looks simpler.",
        "Undo the outermost operation first.",
        "Why does subtracting four from just the left side change the solution?",
        "algebra",
        (2, 4, 10),
    ),
    "linear_equations": Note(
        "Solving linear equations",
        5,
        "Isolate the variable and check the result.",
        "Use inverse operations on both sides. Undo addition first, then divide every term by the coefficient. Substitute to check.",
        "From $2x+4=10$, subtract four on both sides to get $2x=6$. Divide both sides by two. Check $2(3)+4=10$.",
        "Unwrap a parcel in reverse order. Undo the last layer before opening the next.",
        "Dividing only one term on a side changes the equation.",
        "Check the solution in the original equation.",
        "How would you solve $3x+6=18$ and verify your answer?",
        "algebra",
        (2, 4, 10),
    ),
    "graphs": Note(
        "Reading coordinates",
        3,
        "Measure the horizontal and vertical change between points.",
        "Read the horizontal coordinate first, then the vertical one. Subtract coordinates in the same order to find run and rise.",
        "From $(1,2)$ to $(4,8)$ the run is $4-1=3$ and the rise is $8-2=6$.",
        "A street map tells you how many blocks to go across and then up.",
        "Reversing only one subtraction flips the sign.",
        "Trace a horizontal step, then a vertical one.",
        "Moving from $(1,1)$ to $(4,3)$, how far did you move horizontally?",
        "slope",
        (-2, -1, 2, 3),
    ),
    "slope": Note(
        "Finding slope",
        5,
        "Use rise over run to describe how steep a line is.",
        "Slope is vertical change divided by horizontal change, or rise over run. Use the same point order for both differences. A horizontal line has slope zero. A vertical line has undefined slope because the run is zero.",
        r"From $(1,2)$ to $(4,8)$ the rise is 6 and the run is 3. So $m=\frac{8-2}{4-1}=2$.",
        "For every meter of horizontal travel, a ramp rises a certain distance. That ratio describes its steepness.",
        "Zero rise gives zero slope if the run is nonzero. Zero run gives undefined slope.",
        "Find the change in y first. Divide it by the change in x.",
        "What happens to slope if the second point moves directly above the first?",
        "slope",
        (-2, -2, 1, 4),
    ),
}
NOTES["rate_of_change"] = NOTES["slope"]


def visual_for(note):
    """Choose only a supported model. The original skill still owns the lesson and grading."""
    topic = note.name + " " + note.goal
    if re.search(r"\b(fractions?|denominators?|numerators?|eighths?|fourths?)\b", topic, re.I):
        return NOTES["denominator"]
    if re.search(r"\b(slopes?|rise over run|gradient of a line)\b", topic, re.I):
        return NOTES["slope"]
    if re.search(r"\b(linear equations?|inverse operations?|solving for x|equation balance)\b", topic, re.I):
        return NOTES["linear_equations"]
    return None


def note_for(plan, concept):
    if plan.materials:
        material = plan.materials[concept]
        note = Note(**material["note"])
        example, practice = material["items"][:2]
        # Rebuild these fields for saved plans too. A true/false prompt may be a false assertion.
        options = practice["options"]
        choices = "\n\n" + "\n".join("- " + o for o in options) if options else ""
        visual = visual_for(note)
        return replace(note,
                       question=practice["prompt"] + choices,
                       example=f"**Question**\n\n{example['prompt']}\n\n**Answer** {example['expected']}",
                       analogy=visual.analogy if visual else note.analogy)
    return NOTES[concept]
