# -*- coding: utf-8 -*-
"""Offline unit tests for the pure game logic."""

import unittest

from games import (
    best_xo_move,
    format_xo,
    normalize_digits,
    rps_result,
    xo_winner,
)


class GameLogicTests(unittest.TestCase):
    def test_arabic_digits_are_normalized(self):
        self.assertEqual(normalize_digits("١٢٣٤٥"), "12345")

    def test_xo_player_win(self):
        board = [1, 1, 1, 2, 0, 2, 0, 0, 0]
        self.assertEqual(xo_winner(board), 1)

    def test_xo_bot_win(self):
        board = [2, 1, 1, 2, 2, 0, 0, 0, 2]
        self.assertEqual(xo_winner(board), 2)

    def test_xo_draw(self):
        board = [1, 2, 1, 1, 2, 2, 2, 1, 1]
        self.assertEqual(xo_winner(board), 0)

    def test_xo_unfinished(self):
        board = [1, 0, 0, 0, 2, 0, 0, 0, 0]
        self.assertIsNone(xo_winner(board))

    def test_rock_paper_scissors(self):
        self.assertEqual(rps_result("rock", "scissors"), "win")
        self.assertEqual(rps_result("rock", "paper"), "loss")
        self.assertEqual(rps_result("paper", "paper"), "draw")

    def test_ai_takes_immediate_win(self):
        board = [2, 2, 0, 1, 1, 0, 0, 0, 0]
        self.assertEqual(best_xo_move(board), 2)

    def test_ai_blocks_immediate_loss(self):
        board = [1, 1, 0, 2, 0, 0, 0, 0, 0]
        self.assertEqual(best_xo_move(board), 2)

    def test_board_display(self):
        text = format_xo([1, 0, 2, 0, 1, 0, 2, 0, 1])
        self.assertIn("❌", text)
        self.assertIn("⭕", text)


if __name__ == "__main__":
    unittest.main()
