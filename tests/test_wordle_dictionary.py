import string
import unittest
from games.wordle_dictionary import ANSWER_WORDS, VALID_GUESSES

LENGTHS = range(4, 11)


class TestWordleDictionary(unittest.TestCase):
    def test_every_supported_length_is_present(self):
        self.assertEqual(set(ANSWER_WORDS), set(LENGTHS))
        self.assertEqual(set(VALID_GUESSES), set(LENGTHS))

    def test_words_are_well_formed(self):
        for length in LENGTHS:
            for words in (ANSWER_WORDS[length], VALID_GUESSES[length]):
                for word in words:
                    self.assertEqual(len(word), length, word)
                    self.assertTrue(word.isascii() and word.isalpha() and word.isupper(), word)
            self.assertEqual(len(ANSWER_WORDS[length]), len(set(ANSWER_WORDS[length])))

    def test_every_answer_can_be_guessed(self):
        for length in LENGTHS:
            self.assertLessEqual(set(ANSWER_WORDS[length]), VALID_GUESSES[length])

    def test_lists_are_not_cut_off_alphabetically(self):
        # The previous lists stopped partway through the alphabet
        for length in LENGTHS:
            initials = {word[0] for word in ANSWER_WORDS[length]}
            self.assertGreaterEqual(len(initials), 20, length)
            self.assertLessEqual(initials, set(string.ascii_uppercase))
            self.assertGreaterEqual(len(ANSWER_WORDS[length]), 1000, length)
            self.assertGreater(len(VALID_GUESSES[length]), len(ANSWER_WORDS[length]), length)

    def test_common_words_are_answers(self):
        for word in ("HOUSE", "WATER", "CRANE", "WORLD", "MUSIC", "WORD", "TREE", "PLANET",
                     "SUMMER", "DIAMOND", "BUILDING", "MORNING", "COMPUTER", "MOUNTAIN", "ELEPHANT",
                     "BEAUTIFUL", "TELEVISION"):
            self.assertIn(word, ANSWER_WORDS[len(word)])

    def test_inflected_forms_are_guesses_but_not_answers(self):
        for word in ("HOUSES", "WALKED", "SOAKING", "MELLOWEST", "FORESTING"):
            self.assertIn(word, VALID_GUESSES[len(word)])
            self.assertNotIn(word, ANSWER_WORDS[len(word)])

    def test_junk_from_previous_list_is_rejected(self):
        for word in ("HIGRA", "SUYOG", "AARON", "ABABDEH"):
            self.assertNotIn(word, VALID_GUESSES[len(word)])

    def test_excluded_words_are_not_answers(self):
        for word in ("SQUAW", "LEMME"):
            self.assertNotIn(word, ANSWER_WORDS[len(word)])


if __name__ == "__main__":
    unittest.main()
