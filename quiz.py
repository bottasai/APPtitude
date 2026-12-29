"""Question parsing, answer checking and built-in questions (no UI, no network)."""
import json
import random
import re
from typing import Any, Dict, Optional, Tuple

QUESTION_TYPES = [
    "Time and Distance",
    "Profit and Loss",
    "Percentages",
    "Number Series",
    "Simple Interest",
    "Compound Interest",
    "Ratios and Proportions",
    "Averages",
    "Mixtures and Allegations",
    "Work and Time"
]

# Spellings of the same unit map to one name so that "60 kmph" equals "60 km/h".
# Magnitude words (lakh, dozen, k...) are deliberately absent: they change the value.
_UNITS = {
    "%": "%", "percent": "%", "per cent": "%",
    "km/h": "km/h", "kmph": "km/h", "km/hr": "km/h", "kph": "km/h",
    "m/s": "m/s", "mph": "mph",
    "km": "km", "kms": "km", "kilometers": "km", "kilometres": "km",
    "m": "m", "meters": "m", "metres": "m", "cm": "cm", "miles": "miles",
    "hours": "h", "hour": "h", "hrs": "h", "hr": "h", "h": "h",
    "minutes": "min", "minute": "min", "mins": "min", "min": "min",
    "seconds": "s", "second": "s", "secs": "s", "sec": "s", "s": "s",
    "days": "days", "day": "days", "years": "years", "year": "years",
    "liters": "l", "litres": "l", "liter": "l", "litre": "l", "l": "l",
    "kg": "kg", "g": "g",
    "rupees": "₹", "dollars": "$",
}
_CURRENCY = {"₹": "₹", "rs.": "₹", "rs": "₹", "inr": "₹", "$": "$", "usd": "$", "€": "€", "£": "£"}
_NUMBER = re.compile(
    r"(?P<sign>[-+]?)\s*(?P<currency>₹|rs\.?|inr|\$|usd|€|£)?\s*"
    r"(?P<num>[-+]?(?:\d+\.?\d*|\.\d+))"
    r"(?:\s*/\s*(?P<den>\d+(?:\.\d+)?))?"
    r"\s*(?P<unit>[a-z%][a-z%/ ]*)?\.?"
)


def parse_question(text: str) -> Dict[str, str]:
    """Extract and validate the question JSON from an LLM reply."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("No JSON object in response")
    data = json.loads(text[start:end + 1])
    question = {}
    for field in ("question", "answer", "explanation"):
        value = data.get(field)
        if value is None or not str(value).strip():
            raise ValueError(f"Missing '{field}' in response")
        question[field] = str(value).strip()
    return question


def parse_verdict(text: str) -> Optional[bool]:
    """Read a true/false LLM reply; None if it is neither."""
    word = text.strip().strip(".!`*\"' \n").lower()
    return {"true": True, "false": False}.get(word)


def _parse_number(text: str) -> Optional[Tuple[float, Optional[str]]]:
    """Return (value, unit) for answers such as '$1,000', '20%', '1/2' or '60 km/h'."""
    text = re.sub(r"(?<=\d),(?=\d{2,3}(?!\d))", "", text.strip().lower())
    match = _NUMBER.fullmatch(text)
    if not match:
        return None
    unit_text = (match["unit"] or "").strip()
    if unit_text and unit_text not in _UNITS:
        return None
    value = float(match["num"])
    if match["den"]:
        if float(match["den"]) == 0:
            return None
        value /= float(match["den"])
    if match["sign"] == "-":
        value = -value
    return value, _UNITS.get(unit_text) or _CURRENCY.get(match["currency"])


def answers_match(user_answer: str, correct_answer: str) -> bool:
    """Compare two answers without an LLM."""
    user, correct = _parse_number(str(user_answer)), _parse_number(str(correct_answer))
    if user is None or correct is None:
        def normalise(value):
            return re.sub(r"\s+", "", str(value)).lower()
        return normalise(user_answer) != "" and normalise(user_answer) == normalise(correct_answer)

    if user[1] and correct[1] and user[1] != correct[1]:
        return False
    difference = abs(user[0] - correct[0])
    # Accept rounding (33.33 for 33.333) but not a different small number.
    return difference < 1e-9 or (difference < 0.01 and difference <= 0.005 * abs(correct[0]))


def _fmt(value: float) -> str:
    return f"{round(value, 2):g}" if abs(value) < 100000 else f"{round(value, 2):.2f}".rstrip("0").rstrip(".")


def generate_fallback_question(level: int, question_type: str = "Random") -> Dict[str, Any]:
    """Build a question of the requested type locally, for when the AI is unavailable."""
    if question_type not in QUESTION_TYPES:
        question_type = random.choice(QUESTION_TYPES)
    pick = random.randint

    if question_type == "Time and Distance":
        speed, hours = 10 * pick(2, 4 + 2 * level), pick(2, 3 + level)
        question = f"A train travels {speed * hours} km in {hours} hours. What is its speed in km/h?"
        answer, explanation = speed, f"Speed = distance ÷ time = {speed * hours} ÷ {hours} = {speed} km/h"
    elif question_type == "Profit and Loss":
        cost, percent = 100 * pick(1, 4 * level), 5 * pick(1, 4 + level)
        answer = cost * (100 + percent) / 100
        question = f"An item bought for ₹{cost} is sold at a {percent}% profit. What is the selling price in ₹?"
        explanation = f"Profit = {percent}% of {cost} = {_fmt(answer - cost)}, so the price is {cost} + {_fmt(answer - cost)} = {_fmt(answer)}"
    elif question_type == "Percentages":
        percent, base = 5 * pick(1, 6 + 2 * level), 20 * pick(2, 10 * level)
        answer = percent * base / 100
        question = f"What is {percent}% of {base}?"
        explanation = f"{percent} × {base} ÷ 100 = {_fmt(answer)}"
    elif question_type == "Number Series":
        first, step, growth = pick(1, 10), pick(2, 4 + level), level - 1
        terms = [first]
        for i in range(5):
            terms.append(terms[-1] + step + i * growth)
        answer = terms.pop()
        question = f"What comes next in the series: {', '.join(map(str, terms))}, ?"
        gaps = ", ".join(str(step + i * growth) for i in range(5))
        explanation = f"The gaps between terms are {gaps}, so the next term is {terms[-1]} + {step + 4 * growth} = {answer}"
    elif question_type == "Simple Interest":
        principal, rate, years = 500 * pick(1, 4 * level), pick(2, 5 + level), pick(2, 2 + level)
        answer = principal * rate * years / 100
        question = f"What is the simple interest in ₹ on ₹{principal} at {rate}% per year for {years} years?"
        explanation = f"Interest = {principal} × {rate} × {years} ÷ 100 = {_fmt(answer)}"
    elif question_type == "Compound Interest":
        principal, rate = 1000 * pick(1, 4 * level), 5 * pick(1, 1 + level)
        answer = principal * (1 + rate / 100) ** 2 - principal
        question = f"What is the compound interest in ₹ on ₹{principal} at {rate}% per year for 2 years, compounded annually?"
        explanation = f"Amount = {principal} × (1 + {rate}/100)² = {_fmt(principal + answer)}, so the interest is {_fmt(answer)}"
    elif question_type == "Ratios and Proportions":
        boys, extra, part = pick(2, 3 + level), pick(1, 3), pick(3, 5 + 2 * level)
        girls = boys + extra
        answer = girls * part
        question = f"The ratio of boys to girls in a class is {boys}:{girls}. If there are {boys * part} boys, how many girls are there?"
        explanation = f"One part = {boys * part} ÷ {boys} = {part}, so girls = {girls} × {part} = {answer}"
    elif question_type == "Averages":
        numbers = [pick(5, 20 * level) for _ in range(1 + level)]
        average = pick(5, 20 * level)
        last = average * (len(numbers) + 1) - sum(numbers)
        while last <= 0:
            average += 5
            last = average * (len(numbers) + 1) - sum(numbers)
        numbers.append(last)
        answer = average
        question = f"What is the average of {', '.join(map(str, numbers))}?"
        explanation = f"Sum = {sum(numbers)}, and {sum(numbers)} ÷ {len(numbers)} = {average}"
    elif question_type == "Mixtures and Allegations":
        total, percent = 20 * pick(1, 2 * level), 5 * pick(2, 8 + level)
        answer = total * percent / 100
        question = f"A {total}-litre mixture of milk and water is {percent}% water. How many litres of water does it contain?"
        explanation = f"Water = {percent}% of {total} = {_fmt(answer)} litres"
    else:  # Work and Time
        # a = k(m+n)m and b = k(m+n)n gives a whole number of days together: kmn
        k, m, n = pick(1, level), pick(1, 3), pick(1, 3)
        a, b = k * (m + n) * m, k * (m + n) * n
        answer = k * m * n
        question = f"A can finish a job alone in {a} days and B alone in {b} days. How many days do they take working together?"
        explanation = f"Together: ({a} × {b}) ÷ ({a} + {b}) = {answer} days"

    return {"question": question, "answer": _fmt(answer), "explanation": explanation}
