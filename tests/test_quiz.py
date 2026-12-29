import re
import unittest

from quiz import (QUESTION_TYPES, answers_match, generate_fallback_question,
                  parse_question, parse_verdict)


class AnswersMatch(unittest.TestCase):
    def test_equivalent(self):
        for user, correct in [
            ("27", "27"), (" 27.0 ", "27"), ("$1,000", "1000"), ("₹1,00,000", "100000"),
            ("20%", "20"), ("20 percent", "20%"), ("60 km/h", "60"), ("60 kmph", "60 km/h"),
            ("1/2", "0.5"), ("Rs. 100", "100"), ("33.33", "33.333333"), ("-5", "-5"),
            ("-$5", "-5"), (".5", "0.5"), ("3 : 4", "3:4"), ("27", 27), ("0", "0"),
        ]:
            self.assertTrue(answers_match(user, correct), (user, correct))

    def test_different(self):
        for user, correct in [
            ("", "27"), ("28", "27"), ("0.004", "0.001"), ("-5", "5"), ("5 lakh", "5"),
            ("5 hours", "5 minutes"), ("$5", "₹5"), ("nan", "27"), ("1/0", "1"),
            ("12 or 27", "27"), ("abc", "27"), ("", ""),
        ]:
            self.assertFalse(answers_match(user, correct), (user, correct))


class ParseReplies(unittest.TestCase):
    def test_question_formats(self):
        body = '{"question": "q {x}", "answer": 4, "explanation": "e"}'
        for text in (body, f"```json\n{body}\n```", f"```JSON\n{body}\n```", f"Here you go:\n```\n{body}\n```\nEnjoy"):
            self.assertEqual(parse_question(text), {"question": "q {x}", "answer": "4", "explanation": "e"})

    def test_zero_is_a_valid_answer(self):
        self.assertEqual(parse_question('{"question":"q","answer":0,"explanation":"e"}')["answer"], "0")

    def test_bad_questions(self):
        for text in ("", "sorry", '{"question": "q"}', '{"question":"q","answer":"","explanation":"e"}'):
            with self.assertRaises(ValueError):
                parse_question(text)

    def test_verdict(self):
        self.assertIs(parse_verdict("True.\n"), True)
        self.assertIs(parse_verdict("false"), False)
        self.assertIsNone(parse_verdict("not sure"))


class FallbackQuestions(unittest.TestCase):
    def test_every_type_and_level(self):
        for kind in QUESTION_TYPES:
            for level in range(1, 6):
                seen = set()
                for _ in range(100):
                    q = generate_fallback_question(level, kind)
                    self.assertGreater(float(q["answer"]), 0, q)
                    self.assertTrue(answers_match(q["answer"], q["answer"]))
                    seen.add(q["question"])
                self.assertGreater(len(seen), 4, (kind, level))

    def test_answers_are_right(self):
        """Recompute answers from the question text alone."""
        solve = {
            "Time and Distance": lambda d, h: d / h,
            "Profit and Loss": lambda c, p: c + c * p / 100,
            "Percentages": lambda p, b: p * b / 100,
            "Simple Interest": lambda p, r, y: p * r * y / 100,
            "Compound Interest": lambda p, r, y: p * ((1 + r / 100) ** y - 1),
            "Ratios and Proportions": lambda b, g, n: n / b * g,
            "Averages": lambda *n: sum(n) / len(n),
            "Mixtures and Allegations": lambda t, p: t * p / 100,
            "Work and Time": lambda a, b: 1 / (1 / a + 1 / b),
        }
        for kind, formula in solve.items():
            for level in range(1, 6):
                for _ in range(100):
                    q = generate_fallback_question(level, kind)
                    numbers = [int(n) for n in re.findall(r"\d+", q["question"])]
                    self.assertAlmostEqual(float(q["answer"]), formula(*numbers), places=2, msg=q)

    def test_series_has_constant_second_difference(self):
        for level in range(1, 6):
            q = generate_fallback_question(level, "Number Series")
            terms = [int(n) for n in re.findall(r"\d+", q["question"])] + [int(q["answer"])]
            gaps = [b - a for a, b in zip(terms, terms[1:])]
            self.assertEqual({b - a for a, b in zip(gaps, gaps[1:])}, {level - 1})


if __name__ == "__main__":
    unittest.main()
