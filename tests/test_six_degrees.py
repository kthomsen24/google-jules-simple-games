import io
import json
import unittest
import urllib.error
import urllib.parse
from unittest import mock
import tkinter as tk
from games.six_degrees import SixDegreesGame, FALLBACK_GRAPH, WikipediaUnavailable, fetch_opening_links
from main import GameLauncher


def fake_wikipedia(pages, redirects=None):
    """Returns a urlopen stand-in serving wikitext from `pages`, with no real network access."""
    redirects = redirects or {}

    def urlopen(req, timeout=0):
        title = urllib.parse.unquote(req.full_url.split("titles=")[1].split("&")[0])
        title = redirects.get(title, title)
        if title in pages:
            page = {"title": title, "revisions": [{"*": pages[title]}]}
        else:
            page = {"title": title, "missing": ""}
        return io.BytesIO(json.dumps({"query": {"pages": {"1": page}}}).encode("utf-8"))

    return urlopen


def rate_limited(req, timeout=0):
    error = urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
    error.close()
    raise error


class TestSixDegreesGame(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.game = SixDegreesGame(self.root, use_network=False, show_dialogs=False)

    def tearDown(self):
        self.game.destroy()
        self.root.destroy()

    def test_initialization(self):
        self.assertTrue(self.game.random_start)
        self.assertEqual(self.game.chain_length, 6)
        self.assertEqual(self.game.max_attempts, 6)
        self.assertFalse(self.game.infinite_attempts)
        self.assertIsNotNone(self.game.start_page)
        self.assertIsNotNone(self.game.target_page)
        self.assertEqual(len(self.game.chain), 1)

    def test_fetch_opening_links_offline(self):
        title, links = fetch_opening_links("Python (programming language)", use_network=False)
        self.assertEqual(title, "Python (programming language)")
        self.assertTrue(len(links) > 0)
        self.assertIn("Guido van Rossum", links)

    def test_follow_link_and_chain_building(self):
        self.game.start_page = "Python (programming language)"
        self.game.target_page = "Netherlands"
        self.game.chain = ["Python (programming language)"]
        self.game.attempts_used = 0
        self.game.update_game_state()

        # Select first link ("Guido van Rossum")
        self.game.links_listbox.selection_clear(0, tk.END)
        self.game.links_listbox.selection_set(0)
        self.game.follow_selected_link()

        self.assertEqual(self.game.attempts_used, 1)
        self.assertEqual(len(self.game.chain), 2)
        self.assertEqual(self.game.chain[-1], "Guido van Rossum")
        self.assertIn("Chain Length: 1 / Max: 6", self.game.chain_count_label.cget("text"))

    def test_undo_step_decrements_attempts(self):
        self.game.chain = ["Python (programming language)", "Guido van Rossum"]
        self.game.attempts_used = 1
        self.game.update_game_state()

        self.game.undo_step()
        self.assertEqual(len(self.game.chain), 1)
        self.assertEqual(self.game.attempts_used, 0)
        self.assertEqual(self.game.chain[0], "Python (programming language)")
        self.assertIn("Chain Length: 0 / Max: 6", self.game.chain_count_label.cget("text"))

    def test_link_list_sorting(self):
        self.game.chain = ["Python (programming language)"]
        self.game.update_game_state()

        # Check default article order
        article_order_list = list(self.game.links_listbox.get(0, tk.END))

        # Test Alphabetical (A-Z)
        self.game.on_sort_change("Alphabetical (A-Z)")
        az_list = list(self.game.links_listbox.get(0, tk.END))
        self.assertEqual(az_list, sorted(article_order_list))

        # Test Alphabetical (Z-A)
        self.game.on_sort_change("Alphabetical (Z-A)")
        za_list = list(self.game.links_listbox.get(0, tk.END))
        self.assertEqual(za_list, sorted(article_order_list, reverse=True))

        # Return to Article Order
        self.game.on_sort_change("Article Order")
        restored_list = list(self.game.links_listbox.get(0, tk.END))
        self.assertEqual(restored_list, article_order_list)

    def test_win_condition(self):
        self.game.start_page = "Python (programming language)"
        self.game.target_page = "Guido van Rossum"
        self.game.chain = ["Python (programming language)", "Guido van Rossum"]
        self.game.update_game_state()

        self.assertTrue(self.game.game_won)
        self.assertTrue(self.game.game_over)

    def test_max_attempts_exceeded(self):
        self.game.max_attempts = 2
        self.game.attempts_used = 2
        self.game.start_page = "Python (programming language)"
        self.game.target_page = "Earth"
        self.game.chain = ["Python (programming language)"]
        self.game.update_game_state()

        self.assertTrue(self.game.game_over)
        self.assertFalse(self.game.game_won)

    def test_infinite_attempts(self):
        self.game.infinite_attempts = True
        self.game.max_attempts = 2
        self.game.attempts_used = 5
        self.game.start_page = "Python (programming language)"
        self.game.target_page = "Earth"
        self.game.chain = ["Python (programming language)"]
        self.game.update_game_state()

        self.assertFalse(self.game.game_over)

    def select_link(self, game, name):
        links = list(game.links_listbox.get(0, tk.END))
        game.links_listbox.selection_clear(0, tk.END)
        game.links_listbox.selection_set(links.index(name))

    def play_route(self, target, chain_length=6, max_attempts=6, infinite=False):
        self.game.chain_length = chain_length
        self.game.max_attempts = max_attempts
        self.game.infinite_attempts = infinite
        self.game.start_page = "Python (programming language)"
        self.game.target_page = target
        self.game.chain = ["Python (programming language)"]
        self.game.attempts_used = 0
        self.game.game_over = self.game.game_won = False
        self.game.update_game_state()

    def test_win_exactly_at_max_chain(self):
        self.play_route("Netherlands", chain_length=2)
        self.select_link(self.game, "Guido van Rossum")
        self.game.follow_selected_link()
        self.assertFalse(self.game.game_over)
        self.select_link(self.game, "Netherlands")
        self.game.follow_selected_link()
        self.assertTrue(self.game.game_won)

    def test_reaching_max_chain_without_target_loses(self):
        self.play_route("Amsterdam", chain_length=2)
        self.select_link(self.game, "Guido van Rossum")
        self.game.follow_selected_link()
        self.select_link(self.game, "Netherlands")
        self.game.follow_selected_link()
        self.assertTrue(self.game.game_over)
        self.assertFalse(self.game.game_won)
        self.assertIn("Max Chain", self.game.status_label.cget("text"))

        # The target can no longer be reached past the limit
        self.select_link(self.game, "Amsterdam")
        self.game.follow_selected_link()
        self.assertEqual(len(self.game.chain), 3)
        self.assertFalse(self.game.game_won)

    def test_unlimited_attempts_caps_route_but_allows_undo(self):
        self.play_route("Amsterdam", chain_length=2, infinite=True)
        self.select_link(self.game, "Guido van Rossum")
        self.game.follow_selected_link()
        self.select_link(self.game, "Netherlands")
        self.game.follow_selected_link()
        self.assertFalse(self.game.game_over)
        self.assertIn("Max chain", self.game.notice_label.cget("text"))

        self.select_link(self.game, "Amsterdam")
        self.game.follow_selected_link()
        self.assertEqual(len(self.game.chain), 3)

        self.game.undo_step()
        self.assertEqual(len(self.game.chain), 2)
        self.assertEqual(self.game.notice_label.cget("text"), "")

    def test_generated_target_differs_from_start(self):
        self.game.chain_length = 3
        for _ in range(50):
            start, target = self.game.generate_game_pair()
            self.assertNotEqual(start.lower(), target.lower())


class TestSixDegreesOnline(unittest.TestCase):
    """Live-mode behaviour, using a fake Wikipedia rather than the real site."""

    PAGES = {
        "Python (programming language)": "[[Earth]] and [[UK]] and [[Nowhere page]]",
        "Earth": "[[Moon]] and [[UK]]",
        "Moon": "[[Earth]]",
        "United Kingdom": "[[Earth]]",
    }

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.urlopen = mock.patch(
            "urllib.request.urlopen",
            side_effect=fake_wikipedia(self.PAGES, redirects={"UK": "United Kingdom"}),
        )
        self.mock_urlopen = self.urlopen.start()
        self.game = SixDegreesGame(self.root, use_network=True, show_dialogs=False)
        self.start("Python (programming language)", "United Kingdom")

    def tearDown(self):
        self.urlopen.stop()
        self.root.destroy()

    def start(self, start, target):
        self.game.start_page = start
        self.game.target_page = target
        self.game.chain = [start]
        self.game.attempts_used = 0
        self.game.game_over = self.game.game_won = False
        self.game.update_game_state()

    def follow(self, name):
        links = list(self.game.links_listbox.get(0, tk.END))
        self.game.links_listbox.selection_clear(0, tk.END)
        self.game.links_listbox.selection_set(links.index(name))
        self.game.follow_selected_link()

    def test_following_redirect_to_target_wins(self):
        self.follow("UK")
        self.assertTrue(self.game.game_won)

    def test_following_other_link_does_not_win(self):
        self.follow("Earth")
        self.assertFalse(self.game.game_won)

    def test_missing_page_returns_no_links(self):
        self.assertEqual(fetch_opening_links("Nowhere page"), ("Nowhere page", []))

    def test_missing_page_has_no_fake_links_and_can_be_undone(self):
        self.follow("Nowhere page")
        self.assertEqual(self.game.links_listbox.size(), 0)
        self.assertIn("no opening links", self.game.notice_label.cget("text"))

        self.game.undo_step()
        self.assertEqual(self.game.chain, ["Python (programming language)"])
        self.assertEqual(self.game.notice_label.cget("text"), "")

    def test_dead_end_on_final_move_does_not_offer_undo(self):
        self.game.chain_length = 1
        self.game.max_attempts = 1
        self.follow("Nowhere page")
        self.assertTrue(self.game.game_over)
        self.assertEqual(self.game.notice_label.cget("text"), "")

    def test_fetch_raises_when_rate_limited(self):
        self.mock_urlopen.side_effect = rate_limited
        with self.assertRaises(WikipediaUnavailable):
            fetch_opening_links("Earth")

    def test_failed_move_costs_nothing_and_can_be_retried(self):
        links_before = list(self.game.links_listbox.get(0, tk.END))
        self.game.links_cache.clear()  # Game setup may already have visited this link
        working = self.mock_urlopen.side_effect
        self.mock_urlopen.side_effect = rate_limited

        self.follow("Earth")
        self.assertEqual(self.game.chain, ["Python (programming language)"])
        self.assertEqual(self.game.attempts_used, 0)
        self.assertEqual(list(self.game.links_listbox.get(0, tk.END)), links_before)
        self.assertIn("Couldn't reach Wikipedia", self.game.notice_label.cget("text"))

        self.mock_urlopen.side_effect = working
        self.follow("Earth")
        self.assertEqual(self.game.chain[-1], "Earth")
        self.assertEqual(self.game.attempts_used, 1)
        self.assertEqual(self.game.notice_label.cget("text"), "")

    def test_new_game_without_wikipedia_is_offline_and_says_so(self):
        working = self.mock_urlopen.side_effect
        self.mock_urlopen.side_effect = rate_limited
        self.game.links_cache.clear()

        self.game.reset_game()
        self.assertFalse(self.game.network_active)
        self.assertIn("offline", self.game.notice_label.cget("text"))
        self.assertTrue(self.game.current_links)

        # The next game tries Wikipedia again
        self.mock_urlopen.side_effect = working
        self.game.reset_game()
        self.assertTrue(self.game.network_active)
        self.assertNotIn("offline", self.game.notice_label.cget("text"))

    def test_rate_limit_during_setup_does_not_mix_live_and_offline_pages(self):
        working = self.mock_urlopen.side_effect
        calls = []

        def fail_after_first(req, timeout=0):
            calls.append(req)
            if len(calls) > 1:
                return rate_limited(req)
            return working(req)

        self.game.links_cache.clear()
        self.game.random_start = False  # A start page the fake Wikipedia has links for
        self.mock_urlopen.side_effect = fail_after_first
        self.game.reset_game()
        self.assertGreater(len(calls), 1)
        self.assertFalse(self.game.network_active)
        self.assertIn("offline", self.game.notice_label.cget("text"))

    def test_revisited_pages_are_not_requested_again(self):
        self.follow("Earth")
        requests = self.mock_urlopen.call_count
        self.game.undo_step()
        self.follow("Earth")
        self.assertEqual(self.mock_urlopen.call_count, requests)


class TestSixDegreesLayout(unittest.TestCase):
    def test_controls_are_inside_launcher_window(self):
        app = GameLauncher()
        try:
            app.current_frame.destroy()
            game = SixDegreesGame(app, use_network=False, show_dialogs=False)
            app.current_frame = game
            app.update()
            right_edge = app.winfo_rootx() + app.winfo_width()
            bottom_edge = app.winfo_rooty() + app.winfo_height()
            controls = [
                game.random_cb, game.chain_spin, game.attempts_spin, game.infinite_cb,
                game.apply_cfg_btn, game.undo_btn, game.add_link_btn, game.status_label,
            ]
            for widget in controls:
                self.assertTrue(widget.winfo_ismapped(), widget)
                self.assertLessEqual(widget.winfo_rootx() + widget.winfo_width(), right_edge, widget)
                self.assertLessEqual(widget.winfo_rooty() + widget.winfo_height(), bottom_edge, widget)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
