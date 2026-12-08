import json
import random
import re
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
import urllib.parse
import urllib.request

USER_AGENT = "SixDegreesOfWikipedia/1.0 (https://github.com/kthomsen24/google-jules-simple-games)"

OFFLINE_NOTICE = "⚠ Wikipedia is unavailable, so this game uses built-in offline links. Try New Game to reconnect."

# Offline fallback graph for offline testing and fast deterministic fallback
FALLBACK_GRAPH = {
    "Python (programming language)": ["Guido van Rossum", "Linux", "C (programming language)", "JavaScript", "FreeBSD"],
    "Guido van Rossum": ["Netherlands", "Python (programming language)", "Google", "Dropbox"],
    "Netherlands": ["Amsterdam", "Europe", "European Union", "Dutch language"],
    "Amsterdam": ["Netherlands", "Capital city", "North Holland", "Canal"],
    "Europe": ["Continent", "European Union", "Asia", "Earth"],
    "European Union": ["Europe", "Brussels", "Euro", "Treaty of Maastricht"],
    "C (programming language)": ["Dennis Ritchie", "Bell Labs", "Unix", "C++"],
    "Dennis Ritchie": ["C (programming language)", "Unix", "Turing Award", "Harvard University"],
    "Unix": ["Operating system", "Bell Labs", "Linux", "POSIX"],
    "Linux": ["Operating system", "Linus Torvalds", "Unix", "Free software"],
    "Linus Torvalds": ["Linux", "Git", "Finland", "Helsinki"],
    "Finland": ["Helsinki", "Europe", "Nordic countries", "Swedish language"],
    "Helsinki": ["Finland", "Capital city", "Baltic Sea"],
    "JavaScript": ["Brendan Eich", "Web browser", "HTML", "Netscape"],
    "HTML": ["World Wide Web", "SGML", "Tim Berners-Lee", "HTTP"],
    "Tim Berners-Lee": ["World Wide Web", "CERN", "HTML", "HTTP"],
    "World Wide Web": ["Internet", "Hypertext", "Tim Berners-Lee", "URI"],
    "Internet": ["Computer network", "IP address", "World Wide Web", "ARPANET"],
    "Earth": ["Planet", "Solar System", "Sun", "Moon"],
    "Solar System": ["Sun", "Planet", "Milky Way", "Gravitational bound system"],
    "Sun": ["Star", "Solar System", "Hydrogen", "Helium"],
    "Moon": ["Natural satellite", "Earth", "Apollo 11", "Gravity"]
}


def strip_non_prose(wikitext):
    """Removes infoboxes, hatnotes, tables, references, comments and images from wikitext."""
    text = re.sub(r"<!--.*?-->", "", wikitext, flags=re.DOTALL)
    text = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", text, flags=re.DOTALL)

    # Templates can nest, so remove the innermost ones until none are left
    previous = None
    while text != previous:
        previous = text
        text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\{\|.*?\|\}", "", text, flags=re.DOTALL)

    # Image captions can contain links, so match brackets to find where each image ends
    while True:
        match = re.search(r"\[\[(?:File|Image):", text, flags=re.IGNORECASE)
        if not match:
            return text
        depth, index = 0, match.start()
        while index < len(text):
            if text.startswith("[[", index):
                depth += 1
                index += 2
            elif text.startswith("]]", index):
                depth -= 1
                index += 2
                if depth == 0:
                    break
            else:
                index += 1
        text = text[:match.start()] + text[index:]


class WikipediaUnavailable(Exception):
    """Wikipedia could not be reached or refused the request (e.g. HTTP 429)."""


def fetch_opening_links(title, use_network=True):
    """
    Fetches the opening text Wikipedia links for a given title.

    With use_network=True the result is always real Wikipedia data: a page that
    is missing or has no links returns (title, []), and WikipediaUnavailable is
    raised if the request fails. With use_network=False the built-in offline
    graph is used instead.
    """
    if use_network:
        try:
            url = f"https://en.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(title)}&prop=revisions&rvprop=content&format=json&redirects=1"
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            page = list(data["query"]["pages"].values())[0]
        except Exception as exc:
            raise WikipediaUnavailable(str(exc)) from exc

        actual_title = page.get("title", title)
        if "missing" in page or "revisions" not in page:
            return actual_title, []

        wikitext = page["revisions"][0]["*"]
        intro = strip_non_prose(re.split(r"^==|__TOC__", wikitext, flags=re.MULTILINE)[0])
        raw_links = re.findall(r"\[\[([^\]\|#]+)(?:\|[^\]]+)?\]\]", intro)
        filtered = []
        ignore_namespaces = [
            "Category", "File", "Image", "Help", "Special",
            "Wikipedia", "Template", "Portal", "Draft", "User", "Talk"
        ]
        for l in raw_links:
            l_str = l.strip()
            if l_str and not any(l_str.startswith(ns + ":") for ns in ignore_namespaces):
                l_norm = l_str[0].upper() + l_str[1:]
                if l_norm not in filtered and l_norm != actual_title:
                    filtered.append(l_norm)
        return actual_title, filtered

    # Offline graph lookup
    norm_title = title[0].upper() + title[1:] if title else title
    if norm_title in FALLBACK_GRAPH:
        return norm_title, list(FALLBACK_GRAPH[norm_title])

    # Case-insensitive search in fallback graph
    for key in FALLBACK_GRAPH:
        if key.lower() == title.lower():
            return key, list(FALLBACK_GRAPH[key])

    # Synthetic fallback for custom title
    synthetic_links = random.sample(list(FALLBACK_GRAPH.keys()), min(4, len(FALLBACK_GRAPH)))
    return norm_title, synthetic_links


class SixDegreesGame(tk.Frame):
    def __init__(self, parent, return_to_menu_callback=None, use_network=True, show_dialogs=True):
        super().__init__(parent, bg="#1a252f")
        self.parent = parent
        self.return_to_menu_callback = return_to_menu_callback
        self.use_network = use_network
        self.show_dialogs = show_dialogs

        # Configurable settings
        self.random_start = True
        self.chain_length = 6
        self.max_attempts = 6
        self.infinite_attempts = False
        self.sort_order = "Article Order"

        # Game State
        self.start_page = ""
        self.target_page = ""
        self.chain = []
        self.attempts_used = 0
        self.current_links = []
        self.game_over = False
        self.game_won = False

        # Whether the current game uses live Wikipedia data (re-tried each new game)
        self.network_active = use_network
        # Avoids repeat requests and keeps offline links stable on revisits
        self.links_cache = {}

        self.setup_ui()
        self.reset_game()

    def setup_ui(self):
        self.pack(fill=tk.BOTH, expand=True)

        # Header bar
        self.header_frame = tk.Frame(self, bg="#2c3e50")
        self.header_frame.pack(fill=tk.X, side=tk.TOP)

        title_label = tk.Label(
            self.header_frame,
            text="🌐 Six Degrees of Wikipedia",
            font=("Helvetica", 14, "bold"),
            fg="#ecf0f1",
            bg="#2c3e50",
            padx=10,
            pady=8,
        )
        title_label.pack(side=tk.LEFT)

        if self.return_to_menu_callback:
            self.back_btn = tk.Button(
                self.header_frame,
                text="Main Menu",
                command=self.return_to_menu,
                bg="#e74c3c",
                fg="white",
                font=("Helvetica", 10, "bold"),
                relief=tk.FLAT,
                padx=8,
            )
            self.back_btn.pack(side=tk.RIGHT, padx=10, pady=5)

        self.restart_btn = tk.Button(
            self.header_frame,
            text="New Game",
            command=self.reset_game,
            bg="#3498db",
            fg="white",
            font=("Helvetica", 10, "bold"),
            relief=tk.FLAT,
            padx=8,
        )
        self.restart_btn.pack(side=tk.RIGHT, padx=5, pady=5)

        # Configuration Panel
        self.config_frame = tk.Frame(self, bg="#243342", padx=10, pady=8)
        self.config_frame.pack(fill=tk.X, padx=15, pady=10)

        # Random Start Toggle
        self.random_start_var = tk.BooleanVar(value=True)
        self.random_cb = tk.Checkbutton(
            self.config_frame,
            text="Random Start Page",
            variable=self.random_start_var,
            command=self.on_config_change,
            bg="#243342",
            fg="#ecf0f1",
            selectcolor="#1a252f",
            activebackground="#243342",
            activeforeground="#ecf0f1",
            font=("Helvetica", 9, "bold"),
        )
        self.random_cb.grid(row=0, column=0, sticky="w", padx=5)

        # Chain Length Option
        tk.Label(
            self.config_frame, text="Chain Length:", bg="#243342", fg="#ecf0f1", font=("Helvetica", 9, "bold")
        ).grid(row=0, column=1, sticky="e", padx=(15, 2))

        digits_only = (self.register(lambda text: text == "" or text.isdigit()), "%P")

        self.chain_length_var = tk.IntVar(value=6)
        self.chain_spin = tk.Spinbox(
            self.config_frame, from_=2, to=10, width=3, textvariable=self.chain_length_var, font=("Helvetica", 9),
            validate="key", validatecommand=digits_only,
        )
        self.chain_spin.grid(row=0, column=2, sticky="w", padx=2)

        # Max Attempts Option
        tk.Label(
            self.config_frame, text="Max Attempts:", bg="#243342", fg="#ecf0f1", font=("Helvetica", 9, "bold")
        ).grid(row=0, column=3, sticky="e", padx=(15, 2))

        self.max_attempts_var = tk.IntVar(value=6)
        self.attempts_spin = tk.Spinbox(
            self.config_frame, from_=1, to=20, width=3, textvariable=self.max_attempts_var, font=("Helvetica", 9),
            validate="key", validatecommand=digits_only,
        )
        self.attempts_spin.grid(row=0, column=4, sticky="w", padx=2)

        self.infinite_var = tk.BooleanVar(value=False)
        self.infinite_cb = tk.Checkbutton(
            self.config_frame,
            text="Unlimited",
            variable=self.infinite_var,
            bg="#243342",
            fg="#ecf0f1",
            selectcolor="#1a252f",
            activebackground="#243342",
            activeforeground="#ecf0f1",
            font=("Helvetica", 9),
        )
        self.infinite_cb.grid(row=1, column=3, columnspan=2, sticky="e", pady=(6, 0))

        self.apply_cfg_btn = tk.Button(
            self.config_frame,
            text="Apply Settings",
            command=self.apply_settings_and_reset,
            bg="#2ecc71",
            fg="white",
            font=("Helvetica", 9, "bold"),
            relief=tk.FLAT,
            padx=6,
        )
        self.apply_cfg_btn.grid(row=1, column=0, sticky="w", padx=5, pady=(6, 0))

        # Target Objective Banner
        self.objective_frame = tk.Frame(self, bg="#1a252f", pady=5)
        self.objective_frame.pack(fill=tk.X, padx=15)

        self.target_label = tk.Label(
            self.objective_frame,
            text="",
            font=("Helvetica", 11, "bold"),
            fg="#f1c40f",
            bg="#1a252f",
            wraplength=480,
            justify=tk.CENTER,
        )
        self.target_label.pack()

        self.notice_label = tk.Label(
            self.objective_frame,
            text="",
            font=("Helvetica", 9, "bold"),
            fg="#e67e22",
            bg="#1a252f",
            wraplength=500,
            justify=tk.CENTER,
        )
        self.notice_label.pack()

        # Chain Progress Display
        self.chain_frame = tk.LabelFrame(
            self, text="Current Chain", bg="#1a252f", fg="#bdc3c7", font=("Helvetica", 9, "bold"), padx=10, pady=5
        )
        self.chain_frame.pack(fill=tk.X, padx=15, pady=5)

        # Counter Label for Chain Length
        self.chain_count_label = tk.Label(
            self.chain_frame,
            text="Chain: 0 / Target: 6",
            font=("Helvetica", 10, "bold"),
            fg="#f39c12",
            bg="#1a252f",
            padx=5,
        )
        self.chain_count_label.pack(side=tk.TOP, anchor="w", pady=(0, 2))

        self.chain_label = tk.Label(
            self.chain_frame,
            text="",
            font=("Helvetica", 10),
            fg="#2ecc71",
            bg="#1a252f",
            wraplength=460,
            justify=tk.LEFT,
        )
        self.chain_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.undo_btn = tk.Button(
            self.chain_frame,
            text="↩ Undo Move",
            command=self.undo_step,
            bg="#e67e22",
            fg="white",
            font=("Helvetica", 9, "bold"),
            relief=tk.FLAT,
            padx=6,
        )
        self.undo_btn.pack(side=tk.RIGHT)

        # Links Selector Header Frame (Listbox title & Sort controls)
        self.links_header_frame = tk.Frame(self, bg="#1a252f")
        self.links_header_frame.pack(fill=tk.X, padx=15, pady=(5, 0))

        tk.Label(
            self.links_header_frame,
            text="Opening Text Links:",
            font=("Helvetica", 10, "bold"),
            fg="#bdc3c7",
            bg="#1a252f",
        ).pack(side=tk.LEFT)

        # Sorting Options
        tk.Label(
            self.links_header_frame,
            text="Sort:",
            font=("Helvetica", 9, "bold"),
            fg="#bdc3c7",
            bg="#1a252f",
        ).pack(side=tk.LEFT, padx=(15, 2))

        self.sort_var = tk.StringVar(value="Article Order")
        self.sort_menu = tk.OptionMenu(
            self.links_header_frame,
            self.sort_var,
            "Article Order",
            "Alphabetical (A-Z)",
            "Alphabetical (Z-A)",
            command=self.on_sort_change,
        )
        self.sort_menu.config(
            font=("Helvetica", 8, "bold"),
            bg="#34495e",
            fg="white",
            activebackground="#2c3e50",
            activeforeground="white",
            bd=1,
            highlightthickness=0,
            padx=4,
            pady=1,
        )
        self.sort_menu["menu"].config(bg="#2c3e50", fg="white")
        self.sort_menu.pack(side=tk.LEFT)

        # Links Selector Listbox with scrollbar
        self.links_frame = tk.Frame(self, bg="#1a252f")
        self.links_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)

        self.scrollbar = tk.Scrollbar(self.links_frame)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.links_listbox = tk.Listbox(
            self.links_frame,
            font=("Helvetica", 11),
            bg="#2c3e50",
            fg="#ecf0f1",
            selectbackground="#3498db",
            selectforeground="white",
            yscrollcommand=self.scrollbar.set,
            bd=0,
            highlightthickness=0,
        )
        self.links_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.config(command=self.links_listbox.yview)

        self.links_listbox.bind("<Double-Button-1>", self.on_link_double_click)

        # Action bar under listbox
        self.action_frame = tk.Frame(self, bg="#1a252f", pady=5)
        self.action_frame.pack(fill=tk.X, padx=15, pady=(0, 10))

        self.add_link_btn = tk.Button(
            self.action_frame,
            text="Follow Selected Link",
            command=self.follow_selected_link,
            bg="#3498db",
            fg="white",
            font=("Helvetica", 10, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=4,
        )
        self.add_link_btn.pack(side=tk.LEFT)

        self.status_label = tk.Label(
            self.action_frame,
            text="",
            font=("Helvetica", 10, "italic"),
            fg="#bdc3c7",
            bg="#1a252f",
        )
        self.status_label.pack(side=tk.RIGHT)

    def on_config_change(self):
        pass

    def on_sort_change(self, value):
        self.sort_order = value
        self.update_listbox_display()

    def apply_settings_and_reset(self):
        try:
            chain_length = int(self.chain_length_var.get())
            max_attempts = int(self.max_attempts_var.get())
        except (ValueError, tk.TclError):
            self.show_settings_error("Chain length and max attempts must be whole numbers.")
            return
        if not 2 <= chain_length <= 10:
            self.show_settings_error("Chain length must be between 2 and 10.")
            return
        if not 1 <= max_attempts <= 20:
            self.show_settings_error("Max attempts must be between 1 and 20.")
            return

        self.chain_length = chain_length
        self.max_attempts = max_attempts
        self.infinite_attempts = self.infinite_var.get()
        self.random_start = self.random_start_var.get()
        self.reset_game()

    def show_settings_error(self, message):
        self.notice_label.config(text=f"⚠ {message}")
        if self.show_dialogs:
            messagebox.showerror("Invalid Settings", message)

    def get_links(self, title):
        """Returns (actual_title, links), raising WikipediaUnavailable if a live lookup fails."""
        key = (self.network_active, title)
        if key not in self.links_cache:
            self.links_cache[key] = fetch_opening_links(title, use_network=self.network_active)
        return self.links_cache[key]

    def generate_game_pair(self):
        if not self.random_start and self.show_dialogs:
            prompt_title = simpledialog.askstring("Start Page", "Enter a starting Wikipedia page title:", parent=self)
            if prompt_title and prompt_title.strip():
                starts = [prompt_title.strip()]
            else:
                starts = ["Python (programming language)"]
        elif not self.random_start:
            starts = ["Python (programming language)"]
        else:
            starts = random.sample(list(FALLBACK_GRAPH), len(FALLBACK_GRAPH))

        self.network_active = self.use_network
        try:
            return self.pick_game_pair(starts)
        except WikipediaUnavailable:
            # Never mix live and offline pages: play this whole game offline
            self.network_active = False
            return self.pick_game_pair(starts)

    def pick_game_pair(self, starts):
        """Starts from the first page with links, since a page with none can't be played."""
        for start in starts:
            if self.get_links(start)[1]:
                return self.walk_to_target(start)
        return self.walk_to_target(starts[0])

    def walk_to_target(self, start):
        curr_title, links = self.get_links(start)

        # Perform random walk up to chain_length steps to pick a target page
        current = curr_title

        for _ in range(min(self.chain_length, 6)):
            if not links:
                break
            next_page = random.choice(links)
            t_title, t_links = self.get_links(next_page)
            # Dead ends (including pages that don't exist) make poor targets
            if t_links:
                current = t_title
                links = t_links

        if current != curr_title:
            return curr_title, current
        if links:
            return curr_title, self.get_links(links[0])[0]
        return curr_title, "Earth"

    def reset_game(self):
        self.game_over = False
        self.game_won = False
        self.attempts_used = 0

        self.start_page, self.target_page = self.generate_game_pair()
        self.chain = [self.start_page]

        self.update_game_state()

    def update_game_state(self):
        curr_page = self.chain[-1]
        base_notice = OFFLINE_NOTICE if self.use_network and not self.network_active else ""
        notice = base_notice
        try:
            actual_title, self.current_links = self.get_links(curr_page)
        except WikipediaUnavailable:
            actual_title, self.current_links = curr_page, []
            notice = f"⚠ Couldn't load '{curr_page}' from Wikipedia. Use Undo to go back and try again."
        else:
            if not self.current_links:
                next_step = "Use Undo to try another route." if len(self.chain) > 1 else "Start a new game."
                notice = f"'{curr_page}' has no opening links. {next_step}"
        self.notice_label.config(text=notice)

        # Update labels
        attempts_str = "Unlimited" if self.infinite_attempts else f"{self.attempts_used}/{self.max_attempts}"
        self.target_label.config(
            text=f"Connect: '{self.start_page}' ➔ '{self.target_page}' (Max Chain: {self.chain_length})"
        )

        current_chain_len = len(self.chain) - 1
        self.chain_count_label.config(text=f"Chain Length: {current_chain_len} / Max: {self.chain_length}")

        chain_str = " ➔ ".join(self.chain)
        self.chain_label.config(text=chain_str)

        self.status_label.config(text=f"Attempts Used: {attempts_str}", fg="#bdc3c7")

        self.update_listbox_display()

        # Check Win / Loss condition. The link text may be a redirect, so also
        # compare the title of the page it actually leads to.
        target = self.target_page.lower()
        if target in (curr_page.lower(), actual_title.lower()):
            self.game_won = True
            self.game_over = True
            self.notice_label.config(text=base_notice)
            self.status_label.config(text="🎉 YOU WIN! Target Reached!", fg="#2ecc71")
            if self.show_dialogs:
                messagebox.showinfo("Victory!", f"Congratulations! You connected to '{self.target_page}' in {len(self.chain) - 1} steps!")
        elif not self.infinite_attempts and self.attempts_used >= self.max_attempts:
            self.game_over = True
            self.notice_label.config(text=base_notice)
            self.status_label.config(text="❌ Game Over! Max Attempts Reached.", fg="#e74c3c")
        elif not self.infinite_attempts and current_chain_len >= self.chain_length:
            self.game_over = True
            self.notice_label.config(text=base_notice)
            self.status_label.config(text="❌ Game Over! Max Chain Length Reached.", fg="#e74c3c")
        elif current_chain_len >= self.chain_length:
            # Unlimited attempts: the route is still capped, but Undo stays available
            self.notice_label.config(text="Max chain length reached. Use Undo to try another route.")

    def update_listbox_display(self):
        links_to_show = list(self.current_links)
        if self.sort_order == "Alphabetical (A-Z)":
            links_to_show.sort()
        elif self.sort_order == "Alphabetical (Z-A)":
            links_to_show.sort(reverse=True)

        self.links_listbox.delete(0, tk.END)
        for link in links_to_show:
            self.links_listbox.insert(tk.END, link)

    def follow_selected_link(self):
        if self.game_over or len(self.chain) - 1 >= self.chain_length:
            return

        sel = self.links_listbox.curselection()
        if not sel:
            return

        chosen_link = self.links_listbox.get(sel[0])

        # Load the page first so a failed request doesn't cost the player a move
        try:
            self.get_links(chosen_link)
        except WikipediaUnavailable:
            self.notice_label.config(
                text=f"⚠ Couldn't reach Wikipedia to load '{chosen_link}'. This move wasn't counted, so try again."
            )
            return

        self.attempts_used += 1
        self.chain.append(chosen_link)
        self.update_game_state()

    def on_link_double_click(self, event):
        self.follow_selected_link()

    def undo_step(self):
        if self.game_over or len(self.chain) <= 1:
            return

        self.chain.pop()
        self.attempts_used = max(0, self.attempts_used - 1)
        self.update_game_state()

    def return_to_menu(self):
        self.destroy()
        if self.return_to_menu_callback:
            self.return_to_menu_callback()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Six Degrees of Wikipedia")
    root.geometry("550x650")
    game = SixDegreesGame(root)
    root.mainloop()
