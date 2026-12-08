import unittest
import tkinter as tk
from games.snake import SnakeGame, UP, DOWN, LEFT, RIGHT, GRID_SIZE


class TestSnakeGame(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()  # Hide window during test
        self.game = SnakeGame(self.root)

    def tearDown(self):
        if self.game.timer_id:
            self.game.after_cancel(self.game.timer_id)
        self.game.destroy()
        self.root.update_idletasks()
        self.root.destroy()

    def test_initialization(self):
        self.assertEqual(self.game.score, 0)
        self.assertFalse(self.game.game_over)
        self.assertEqual(len(self.game.snake), 3)
        self.assertIsNotNone(self.game.food)

    def test_direction_change(self):
        self.game.direction = RIGHT
        self.game.next_direction = RIGHT
        self.game.change_direction(UP)
        self.assertEqual(self.game.next_direction, UP)

        # 180 turn relative to next_direction should be ignored
        self.game.change_direction(DOWN)
        self.assertEqual(self.game.next_direction, UP)

        # Rapid turn check: direction is RIGHT, player pressed UP then LEFT before tick
        # next_direction became UP
        # Player now presses LEFT (opposite to current direction RIGHT)
        self.game.change_direction(LEFT)
        self.assertEqual(self.game.next_direction, UP)

    def test_movement_and_food_eat(self):
        initial_head = self.game.snake[0]
        # Place food right in front of snake
        self.game.direction = RIGHT
        self.game.next_direction = RIGHT
        target_food = (initial_head[0] + 1, initial_head[1])
        self.game.food = target_food

        self.game.update_state()

        self.assertEqual(self.game.snake[0], target_food)
        self.assertEqual(self.game.score, 10)
        self.assertEqual(len(self.game.snake), 4)

    def test_wall_collision(self):
        self.game.snake = [(GRID_SIZE - 1, 0), (GRID_SIZE - 2, 0), (GRID_SIZE - 3, 0)]
        self.game.direction = RIGHT
        self.game.next_direction = RIGHT

        self.game.update_state()
        self.assertTrue(self.game.game_over)

    def test_self_collision(self):
        # Snake in a loop
        self.game.snake = [(2, 2), (2, 3), (1, 3), (1, 2), (1, 1)]
        self.game.direction = LEFT
        self.game.next_direction = LEFT

        self.game.update_state()
        self.assertTrue(self.game.game_over)

    def test_reset(self):
        self.game.game_over = True
        self.game.score = 50
        self.game.reset_game()

        self.assertFalse(self.game.game_over)
        self.assertEqual(self.game.score, 0)
        self.assertEqual(len(self.game.snake), 3)

    def stop_timer(self):
        self.game.after_cancel(self.game.timer_id)
        self.game.timer_id = None

    def test_can_move_into_cell_the_tail_is_leaving(self):
        self.stop_timer()
        self.game.snake = [(5, 5), (5, 6), (6, 6), (6, 5)]
        self.game.direction = self.game.next_direction = RIGHT
        self.game.food = (0, 0)
        self.game.update_state()
        self.assertFalse(self.game.game_over)
        self.assertEqual(self.game.snake[0], (6, 5))

    def test_hitting_body_other_than_tail_still_ends_game(self):
        self.stop_timer()
        self.game.snake = [(5, 5), (5, 6), (6, 6), (6, 5), (7, 5)]
        self.game.direction = self.game.next_direction = RIGHT
        self.game.food = (0, 0)
        self.game.update_state()
        self.assertTrue(self.game.game_over)
        self.assertFalse(self.game.game_won)

    def test_filling_the_board_wins(self):
        self.stop_timer()
        cells = []
        for y in range(GRID_SIZE):
            xs = range(GRID_SIZE) if y % 2 == 0 else range(GRID_SIZE - 1, -1, -1)
            cells.extend((x, y) for x in xs)
        # The head is beside the only empty cell, which holds the food
        self.game.food = cells[0]
        self.game.snake = cells[1:]
        self.game.direction = self.game.next_direction = LEFT

        self.game.update_state()
        self.assertEqual(len(self.game.snake), GRID_SIZE * GRID_SIZE)
        self.assertTrue(self.game.game_won)
        self.assertTrue(self.game.game_over)

        self.game.draw()
        texts = [self.game.canvas.itemcget(item, "text") for item in self.game.canvas.find_all()
                 if self.game.canvas.type(item) == "text"]
        self.assertIn("YOU WIN!", texts)

    def test_restart_clears_win(self):
        self.stop_timer()
        self.game.game_won = self.game.game_over = True
        self.game.reset_game()
        self.assertFalse(self.game.game_won)
        self.assertFalse(self.game.game_over)


if __name__ == "__main__":
    unittest.main()
