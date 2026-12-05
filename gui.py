"""Tkinter GUI for the Nested Function Calls Syntax Checker.

Run directly:
    python gui.py [optional_file.src]
Or via the CLI:
    python main.py --gui [optional_file.src]
"""
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional

from checker import check_source
from checker import ast_nodes as ast
from checker.errors import CheckerError, LEXICAL, SEMANTIC, SYNTAX
from checker.lexer import tokenize
from checker.tokens import KEYWORDS, TT, Token
from checker.tree import _label_children, format_tree

EXAMPLES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples")
DEFAULT_SAMPLE = os.path.join(EXAMPLES_DIR, "valid_program.src")

THEMES: Dict[str, Dict[str, str]] = {
    "dark": {
        "bg": "#1e1e2e",
        "panel": "#252536",
        "surface": "#2b2b3d",
        "border": "#3b3b52",
        "fg": "#cdd6f4",
        "muted": "#8c93b0",
        "accent": "#89b4fa",
        "gutter_bg": "#1a1a28",
        "gutter_fg": "#6c7086",
        "cursor": "#f5e0dc",
        "select_bg": "#45475a",
        "line_hl": "#26263a",
        "err_bg": "#45232e",
        "err_fg": "#f38ba8",
        "warn_fg": "#fab387",
        "ok_bg": "#1f3a2e",
        "ok_fg": "#a6e3a1",
        "kw": "#cba6f7",
        "num": "#fab387",
        "op": "#89dceb",
        "call": "#89b4fa",
    },
    "light": {
        "bg": "#f4f5f8",
        "panel": "#ffffff",
        "surface": "#eef0f5",
        "border": "#d0d5e0",
        "fg": "#1e2230",
        "muted": "#5c6478",
        "accent": "#2563eb",
        "gutter_bg": "#ebedf3",
        "gutter_fg": "#7b8399",
        "cursor": "#1e2230",
        "select_bg": "#cfe0ff",
        "line_hl": "#eef2fb",
        "err_bg": "#fde8ea",
        "err_fg": "#c81e32",
        "warn_fg": "#b45309",
        "ok_bg": "#e6f6ec",
        "ok_fg": "#157347",
        "kw": "#7c3aed",
        "num": "#c2410c",
        "op": "#0369a1",
        "call": "#1d4ed8",
    },
}

GRAMMAR_REFERENCE = """Corrected Grammar Implemented
=============================
Program      -> TopLevel*
TopLevel     -> FunctionDecl | VarDecl | CallStmt
FunctionDecl -> ReturnType IDENT '(' ParamList ')' Block
ParamList    -> Param (',' Param)* | ε
Param        -> Type IDENT
ReturnType   -> 'int' | 'float' | 'void'
Type         -> 'int' | 'float'
Block        -> '{' Stmt* '}'
Stmt         -> VarDecl | Assign | CallStmt | ReturnStmt
VarDecl      -> Type IDENT '=' Expr ';'
Assign       -> IDENT '=' Expr ';'
CallStmt     -> FunctionCall ';'
ReturnStmt   -> 'return' Expr ';'
Expr         -> Term ('+' Term)*
Term         -> Factor ('*' Factor)*
Factor       -> NUM | IDENT | FunctionCall | '(' Expr ')'
FunctionCall -> IDENT '(' ArgList ')'
ArgList      -> Expr (',' Expr)* | ε

Semantic Rules (Strict, No Implicit Conversions)
================================================
• int and float never convert implicitly.
• Functions must be declared before they are called (recursion allowed).
• Argument count and types must match the declaration exactly.
• void functions cannot be used inside expressions or return a value.
• Return value type must match the function's declared return type.
• Both operands of '+' and '*' must have the exact same type.
• Numbers containing '.' are float (e.g., 3.0); others are int.
"""


def _enable_hidpi() -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


class LineNumberCanvas(tk.Canvas):
    """Synchronized line-number gutter attached to a tk.Text widget."""

    def __init__(self, master: tk.Widget, text_widget: tk.Text, **kwargs):
        super().__init__(master, highlightthickness=0, bd=0, **kwargs)
        self.text_widget = text_widget
        self.fg_color = "#6c7086"
        self.font = ("Consolas", 11)

    def redraw(self) -> None:
        self.delete("all")
        i = self.text_widget.index("@0,0")
        while True:
            dline = self.text_widget.dlineinfo(i)
            if dline is None:
                break
            y = dline[1]
            linenum = str(i).split(".")[0]
            self.create_text(
                self.winfo_width() - 8,
                y,
                anchor="ne",
                text=linenum,
                fill=self.fg_color,
                font=self.font,
            )
            i = self.text_widget.index(f"{i}+1line")


class SyntaxCheckerApp:
    """Main desktop window for editing and checking nested function call programs."""

    def __init__(self, root: tk.Tk, initial_file: Optional[str] = None):
        self.root = root
        self.root.title("Nested Function Calls Syntax Checker")
        self.root.geometry("1180x740")
        self.root.minsize(860, 540)

        self.theme_name = "dark"
        self.current_file: Optional[str] = None
        self.dirty = False
        self._live_after_id: Optional[str] = None
        self._last_errors: List[CheckerError] = []
        self._last_tokens: List[Token] = []
        self._node_positions: Dict[str, tuple] = {}

        self.syntax_only_var = tk.BooleanVar(value=False)
        self.live_check_var = tk.BooleanVar(value=True)
        self.ascii_tree_var = tk.BooleanVar(value=False)

        self.code_font = ("Consolas", 11)
        self.ui_font = ("Segoe UI", 10)
        self.bold_font = ("Segoe UI", 10, "bold")

        self._build_menu()
        self._build_ui()
        self._bind_shortcuts()
        self._apply_theme()

        target = initial_file or (DEFAULT_SAMPLE if os.path.isfile(DEFAULT_SAMPLE) else None)
        if target:
            self.load_file(target)
        else:
            self.run_check()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="New", accelerator="Ctrl+N", command=self.new_file)
        file_menu.add_command(label="Open...", accelerator="Ctrl+O", command=self.open_file)
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save_file)
        file_menu.add_command(label="Save As...", accelerator="Ctrl+Shift+S", command=self.save_file_as)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        examples_menu = tk.Menu(menubar, tearoff=0)
        for path, label in self._discover_examples():
            examples_menu.add_command(label=label, command=lambda p=path: self.load_file_confirm(p))
        menubar.add_cascade(label="Examples", menu=examples_menu)

        run_menu = tk.Menu(menubar, tearoff=0)
        run_menu.add_command(label="Check Program", accelerator="F5", command=self.run_check)
        run_menu.add_checkbutton(label="Syntax Only", variable=self.syntax_only_var, command=self.run_check)
        run_menu.add_checkbutton(label="Live Check", variable=self.live_check_var)
        menubar.add_cascade(label="Run", menu=run_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Toggle Dark / Light Theme", accelerator="Ctrl+T", command=self.toggle_theme)
        menubar.add_cascade(label="View", menu=view_menu)

        self.root.config(menu=menubar)

    def _discover_examples(self) -> List[tuple]:
        if not os.path.isdir(EXAMPLES_DIR):
            return []
        entries = []
        for name in sorted(os.listdir(EXAMPLES_DIR)):
            if name.endswith(".src"):
                entries.append((os.path.join(EXAMPLES_DIR, name), name))
        return entries

    def _build_ui(self) -> None:
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        # Top toolbar
        self.toolbar = tk.Frame(self.root, padx=10, pady=7)
        self.toolbar.pack(fill=tk.X)

        self.btn_open = ttk.Button(self.toolbar, text="Open", command=self.open_file)
        self.btn_open.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_save = ttk.Button(self.toolbar, text="Save", command=self.save_file)
        self.btn_save.pack(side=tk.LEFT, padx=(0, 10))

        examples = self._discover_examples()
        if examples:
            self.example_label = tk.Label(self.toolbar, text="Example:", font=self.ui_font)
            self.example_label.pack(side=tk.LEFT, padx=(0, 4))
            self.example_combo = ttk.Combobox(
                self.toolbar,
                state="readonly",
                width=24,
                values=[label for _, label in examples],
            )
            self.example_combo.pack(side=tk.LEFT, padx=(0, 10))
            self.example_combo.bind("<<ComboboxSelected>>", self._on_example_selected)
        else:
            self.example_label = None
            self.example_combo = None

        self.btn_check = ttk.Button(self.toolbar, text="▶ Check (F5)", style="Accent.TButton", command=self.run_check)
        self.btn_check.pack(side=tk.LEFT, padx=(0, 10))

        self.chk_syntax = ttk.Checkbutton(
            self.toolbar, text="Syntax only", variable=self.syntax_only_var, command=self.run_check
        )
        self.chk_syntax.pack(side=tk.LEFT, padx=(0, 8))

        self.chk_live = ttk.Checkbutton(
            self.toolbar, text="Live check", variable=self.live_check_var, command=self._on_live_toggle
        )
        self.chk_live.pack(side=tk.LEFT)

        self.btn_theme = ttk.Button(self.toolbar, text="Light Theme", command=self.toggle_theme)
        self.btn_theme.pack(side=tk.RIGHT)

        # Main split pane
        self.paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        self._build_editor_pane()
        self._build_inspector_pane()

        # Bottom status bar
        self.statusbar = tk.Frame(self.root, padx=10, pady=4)
        self.statusbar.pack(fill=tk.X)

        self.file_status_var = tk.StringVar(value="Untitled")
        self.cursor_status_var = tk.StringVar(value="Ln 1, Col 1")
        self.result_badge_var = tk.StringVar(value="READY")

        self.lbl_file = tk.Label(self.statusbar, textvariable=self.file_status_var, anchor="w", font=self.ui_font)
        self.lbl_file.pack(side=tk.LEFT)

        self.lbl_badge = tk.Label(
            self.statusbar, textvariable=self.result_badge_var, padx=10, pady=2, font=self.bold_font
        )
        self.lbl_badge.pack(side=tk.RIGHT, padx=(8, 0))

        self.lbl_cursor = tk.Label(self.statusbar, textvariable=self.cursor_status_var, font=self.ui_font)
        self.lbl_cursor.pack(side=tk.RIGHT, padx=10)

    def _build_editor_pane(self) -> None:
        self.editor_container = tk.Frame(self.paned, bd=1, relief=tk.SOLID)
        self.paned.add(self.editor_container, weight=3)

        editor_header = tk.Frame(self.editor_container, padx=8, pady=5)
        editor_header.pack(fill=tk.X)
        self.editor_header = editor_header
        self.editor_title = tk.Label(editor_header, text="Source Code", font=self.bold_font)
        self.editor_title.pack(side=tk.LEFT)

        body = tk.Frame(self.editor_container)
        body.pack(fill=tk.BOTH, expand=True)

        self.text = tk.Text(
            body,
            wrap=tk.NONE,
            undo=True,
            maxundo=-1,
            font=self.code_font,
            padx=8,
            pady=6,
            borderwidth=0,
            highlightthickness=0,
            tabs=("4c",),
        )
        self.gutter = LineNumberCanvas(body, self.text, width=44)
        self.gutter.font = self.code_font

        self.editor_vscroll = ttk.Scrollbar(body, orient=tk.VERTICAL, command=self._on_vscroll)
        self.editor_hscroll = ttk.Scrollbar(body, orient=tk.HORIZONTAL, command=self.text.xview)
        self.text.configure(yscrollcommand=self._on_text_yscroll, xscrollcommand=self.editor_hscroll.set)

        self.gutter.grid(row=0, column=0, sticky="ns")
        self.text.grid(row=0, column=1, sticky="nsew")
        self.editor_vscroll.grid(row=0, column=2, sticky="ns")
        self.editor_hscroll.grid(row=1, column=1, sticky="ew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)

        self.text.bind("<KeyRelease>", self._on_editor_key_release)
        self.text.bind("<ButtonRelease-1>", self._on_cursor_moved)
        self.text.bind("<Configure>", lambda _e: self.gutter.redraw())
        self.text.bind("<<Modified>>", self._on_text_modified)
        self.text.bind("<Tab>", self._insert_spaces)

    def _build_inspector_pane(self) -> None:
        self.inspector_container = tk.Frame(self.paned)
        self.paned.add(self.inspector_container, weight=2)

        self.notebook = ttk.Notebook(self.inspector_container)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # --- Tab 1: Diagnostics ---
        self.diag_tab = tk.Frame(self.notebook, padx=8, pady=8)
        self.notebook.add(self.diag_tab, text="Diagnostics")

        self.summary_banner = tk.Label(
            self.diag_tab,
            text="",
            anchor="w",
            justify=tk.LEFT,
            padx=12,
            pady=10,
            font=self.bold_font,
        )
        self.summary_banner.pack(fill=tk.X, pady=(0, 8))

        self.diag_tree = ttk.Treeview(
            self.diag_tab,
            columns=("category", "pos", "message"),
            show="headings",
            height=6,
        )
        self.diag_tree.heading("category", text="Category")
        self.diag_tree.heading("pos", text="Line:Col")
        self.diag_tree.heading("message", text="Message")
        self.diag_tree.column("category", width=110, stretch=False)
        self.diag_tree.column("pos", width=75, anchor="center", stretch=False)
        self.diag_tree.column("message", width=260, stretch=True)
        self.diag_tree.pack(fill=tk.X, pady=(0, 8))
        self.diag_tree.bind("<<TreeviewSelect>>", self._on_diag_selected)
        self.diag_tree.bind("<Double-1>", self._on_diag_selected)

        self.diag_detail_lbl = tk.Label(self.diag_tab, text="Details (click a diagnostic to jump to source)", anchor="w", font=self.ui_font)
        self.diag_detail_lbl.pack(fill=tk.X, pady=(0, 4))

        self.diag_detail = tk.Text(
            self.diag_tab,
            wrap=tk.WORD,
            font=self.code_font,
            state=tk.DISABLED,
            padx=8,
            pady=8,
            borderwidth=0,
            highlightthickness=1,
        )
        self.diag_detail.pack(fill=tk.BOTH, expand=True)

        # --- Tab 2: AST / Call Tree ---
        self.tree_tab = tk.Frame(self.notebook, padx=8, pady=8)
        self.notebook.add(self.tree_tab, text="AST / Call Tree")

        tree_controls = tk.Frame(self.tree_tab)
        tree_controls.pack(fill=tk.X, pady=(0, 6))
        self.tree_controls = tree_controls

        self.btn_expand_all = ttk.Button(tree_controls, text="Expand All", command=lambda: self._set_tree_open(True))
        self.btn_expand_all.pack(side=tk.LEFT, padx=(0, 4))
        self.btn_collapse_all = ttk.Button(tree_controls, text="Collapse All", command=lambda: self._set_tree_open(False))
        self.btn_collapse_all.pack(side=tk.LEFT, padx=(0, 10))
        self.chk_ascii = ttk.Checkbutton(
            tree_controls, text="ASCII text tree", variable=self.ascii_tree_var, command=self._refresh_text_tree
        )
        self.chk_ascii.pack(side=tk.LEFT)
        self.btn_copy_tree = ttk.Button(tree_controls, text="Copy Text Tree", command=self._copy_text_tree)
        self.btn_copy_tree.pack(side=tk.RIGHT)

        self.tree_split = ttk.PanedWindow(self.tree_tab, orient=tk.VERTICAL)
        self.tree_split.pack(fill=tk.BOTH, expand=True)

        ast_frame = tk.Frame(self.tree_split)
        self.ast_tree = ttk.Treeview(ast_frame, columns=("pos",), show="tree headings")
        self.ast_tree.heading("#0", text="AST Node")
        self.ast_tree.heading("pos", text="Ln:Col")
        self.ast_tree.column("#0", width=310, stretch=True)
        self.ast_tree.column("pos", width=70, anchor="center", stretch=False)
        ast_scroll = ttk.Scrollbar(ast_frame, orient=tk.VERTICAL, command=self.ast_tree.yview)
        self.ast_tree.configure(yscrollcommand=ast_scroll.set)
        self.ast_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ast_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.ast_tree.bind("<<TreeviewSelect>>", self._on_ast_node_selected)
        self.tree_split.add(ast_frame, weight=3)

        text_tree_frame = tk.Frame(self.tree_split)
        self.text_tree = tk.Text(
            text_tree_frame,
            wrap=tk.NONE,
            font=self.code_font,
            state=tk.DISABLED,
            padx=8,
            pady=6,
            borderwidth=0,
            highlightthickness=1,
        )
        tt_v = ttk.Scrollbar(text_tree_frame, orient=tk.VERTICAL, command=self.text_tree.yview)
        tt_h = ttk.Scrollbar(text_tree_frame, orient=tk.HORIZONTAL, command=self.text_tree.xview)
        self.text_tree.configure(yscrollcommand=tt_v.set, xscrollcommand=tt_h.set)
        self.text_tree.grid(row=0, column=0, sticky="nsew")
        tt_v.grid(row=0, column=1, sticky="ns")
        tt_h.grid(row=1, column=0, sticky="ew")
        text_tree_frame.grid_rowconfigure(0, weight=1)
        text_tree_frame.grid_columnconfigure(0, weight=1)
        self.tree_split.add(text_tree_frame, weight=2)

        # --- Tab 3: Tokens ---
        self.tokens_tab = tk.Frame(self.notebook, padx=8, pady=8)
        self.notebook.add(self.tokens_tab, text="Tokens")

        self.token_table = ttk.Treeview(
            self.tokens_tab,
            columns=("idx", "type", "lexeme", "pos"),
            show="headings",
        )
        self.token_table.heading("idx", text="#")
        self.token_table.heading("type", text="Token Type")
        self.token_table.heading("lexeme", text="Lexeme")
        self.token_table.heading("pos", text="Ln:Col")
        self.token_table.column("idx", width=45, anchor="center", stretch=False)
        self.token_table.column("type", width=120, stretch=False)
        self.token_table.column("lexeme", width=160, stretch=True)
        self.token_table.column("pos", width=70, anchor="center", stretch=False)
        tok_scroll = ttk.Scrollbar(self.tokens_tab, orient=tk.VERTICAL, command=self.token_table.yview)
        self.token_table.configure(yscrollcommand=tok_scroll.set)
        self.token_table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tok_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.token_table.bind("<<TreeviewSelect>>", self._on_token_selected)

        # --- Tab 4: Grammar & Rules ---
        self.ref_tab = tk.Frame(self.notebook, padx=8, pady=8)
        self.notebook.add(self.ref_tab, text="Grammar")

        self.ref_text = tk.Text(
            self.ref_tab,
            wrap=tk.WORD,
            font=self.code_font,
            padx=10,
            pady=10,
            borderwidth=0,
            highlightthickness=1,
        )
        self.ref_text.insert("1.0", GRAMMAR_REFERENCE)
        self.ref_text.configure(state=tk.DISABLED)
        self.ref_text.pack(fill=tk.BOTH, expand=True)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-n>", lambda _e: self.new_file())
        self.root.bind("<Control-o>", lambda _e: self.open_file())
        self.root.bind("<Control-s>", lambda _e: self.save_file())
        self.root.bind("<Control-S>", lambda _e: self.save_file_as())
        self.root.bind("<Control-t>", lambda _e: self.toggle_theme())
        self.root.bind("<Control-Return>", lambda _e: self.run_check())
        self.root.bind("<F5>", lambda _e: self.run_check())
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------------
    # Theme handling
    # ------------------------------------------------------------------
    def toggle_theme(self) -> None:
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self._apply_theme()

    def _apply_theme(self) -> None:
        t = THEMES[self.theme_name]
        self.btn_theme.configure(text="Dark Theme" if self.theme_name == "light" else "Light Theme")

        self.root.configure(bg=t["bg"])
        self.toolbar.configure(bg=t["bg"])
        self.statusbar.configure(bg=t["bg"])
        self.editor_container.configure(bg=t["border"])
        self.editor_header.configure(bg=t["surface"])
        self.editor_title.configure(bg=t["surface"], fg=t["fg"])
        self.inspector_container.configure(bg=t["bg"])

        for frame in (self.diag_tab, self.tree_tab, self.tree_controls, self.tokens_tab, self.ref_tab):
            frame.configure(bg=t["panel"])

        if self.example_label is not None:
            self.example_label.configure(bg=t["bg"], fg=t["fg"])

        self.lbl_file.configure(bg=t["bg"], fg=t["muted"])
        self.lbl_cursor.configure(bg=t["bg"], fg=t["muted"])
        self.diag_detail_lbl.configure(bg=t["panel"], fg=t["muted"])

        self.text.configure(
            bg=t["panel"],
            fg=t["fg"],
            insertbackground=t["cursor"],
            selectbackground=t["select_bg"],
        )
        self.gutter.configure(bg=t["gutter_bg"])
        self.gutter.fg_color = t["gutter_fg"]

        for txt in (self.diag_detail, self.text_tree, self.ref_text):
            txt.configure(
                bg=t["surface"],
                fg=t["fg"],
                selectbackground=t["select_bg"],
                highlightbackground=t["border"],
                highlightcolor=t["accent"],
            )

        # Text tags
        self.text.tag_configure("current_line", background=t["line_hl"])
        self.text.tag_configure("kw", foreground=t["kw"])
        self.text.tag_configure("num", foreground=t["num"])
        self.text.tag_configure("op", foreground=t["op"])
        self.text.tag_configure("call", foreground=t["call"])
        self.text.tag_configure("error_line", background=t["err_bg"])
        self.text.tag_configure("error_token", underline=True, foreground=t["err_fg"], background=t["err_bg"])
        self.text.tag_raise("sel")

        # ttk styling
        self.style.configure("TFrame", background=t["bg"])
        self.style.configure("TPanedwindow", background=t["bg"])
        self.style.configure("TLabel", background=t["bg"], foreground=t["fg"], font=self.ui_font)
        self.style.configure(
            "TCheckbutton",
            background=t["bg"],
            foreground=t["fg"],
            font=self.ui_font,
        )
        self.style.map("TCheckbutton", background=[("active", t["bg"])])
        self.style.configure(
            "TButton",
            background=t["surface"],
            foreground=t["fg"],
            bordercolor=t["border"],
            padding=(10, 4),
            font=self.ui_font,
        )
        self.style.map("TButton", background=[("active", t["select_bg"])])
        self.style.configure(
            "Accent.TButton",
            background=t["accent"],
            foreground="#11111b" if self.theme_name == "dark" else "#ffffff",
            bordercolor=t["accent"],
            padding=(12, 4),
            font=self.bold_font,
        )
        self.style.map("Accent.TButton", background=[("active", t["accent"])])

        self.style.configure("TNotebook", background=t["bg"], borderwidth=0)
        self.style.configure(
            "TNotebook.Tab",
            background=t["surface"],
            foreground=t["muted"],
            padding=(12, 6),
            font=self.ui_font,
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", t["panel"])],
            foreground=[("selected", t["fg"])],
        )

        self.style.configure(
            "Treeview",
            background=t["surface"],
            fieldbackground=t["surface"],
            foreground=t["fg"],
            bordercolor=t["border"],
            rowheight=24,
            font=self.ui_font,
        )
        self.style.map("Treeview", background=[("selected", t["select_bg"])], foreground=[("selected", t["fg"])])
        self.style.configure(
            "Treeview.Heading",
            background=t["gutter_bg"],
            foreground=t["fg"],
            bordercolor=t["border"],
            font=self.bold_font,
        )
        self.style.configure(
            "TCombobox",
            fieldbackground=t["surface"],
            background=t["surface"],
            foreground=t["fg"],
        )

        self._style_status_indicators()
        self.gutter.redraw()

    def _style_status_indicators(self) -> None:
        t = THEMES[self.theme_name]
        if not self._last_errors:
            self.summary_banner.configure(bg=t["ok_bg"], fg=t["ok_fg"])
            self.lbl_badge.configure(bg=t["ok_bg"], fg=t["ok_fg"])
        else:
            self.summary_banner.configure(bg=t["err_bg"], fg=t["err_fg"])
            self.lbl_badge.configure(bg=t["err_bg"], fg=t["err_fg"])

    # ------------------------------------------------------------------
    # Editor sync & highlighting
    # ------------------------------------------------------------------
    def _on_vscroll(self, *args) -> None:
        self.text.yview(*args)
        self.gutter.redraw()

    def _on_text_yscroll(self, first: str, last: str) -> None:
        self.editor_vscroll.set(first, last)
        self.gutter.redraw()

    def _insert_spaces(self, _event=None) -> str:
        self.text.insert(tk.INSERT, "    ")
        return "break"

    def _on_text_modified(self, _event=None) -> None:
        if self.text.edit_modified():
            self.dirty = True
            self._update_title_and_file_label()
            self.text.edit_modified(False)

    def _on_editor_key_release(self, event=None) -> None:
        self._update_cursor_status()
        self.gutter.redraw()
        if event and event.keysym in ("Up", "Down", "Left", "Right", "Home", "End", "Prior", "Next"):
            return
        if self.live_check_var.get():
            if self._live_after_id is not None:
                self.root.after_cancel(self._live_after_id)
            self._live_after_id = self.root.after(280, self.run_check)

    def _on_cursor_moved(self, _event=None) -> None:
        self._update_cursor_status()

    def _on_live_toggle(self) -> None:
        if self.live_check_var.get():
            self.run_check()

    def _update_cursor_status(self) -> None:
        idx = self.text.index(tk.INSERT)
        line, col = idx.split(".")
        self.cursor_status_var.set(f"Ln {line}, Col {int(col) + 1}")
        self.text.tag_remove("current_line", "1.0", tk.END)
        self.text.tag_add("current_line", f"{line}.0", f"{line}.0 lineend+1c")

    def _highlight_tokens(self, tokens: List[Token]) -> None:
        for tag in ("kw", "num", "op", "call"):
            self.text.tag_remove(tag, "1.0", tk.END)

        for i, tok in enumerate(tokens):
            if tok.type == TT.EOF:
                continue
            start = f"{tok.line}.{tok.col - 1}"
            end = f"{tok.line}.{tok.col - 1 + len(tok.lexeme)}"
            if tok.lexeme in KEYWORDS:
                self.text.tag_add("kw", start, end)
            elif tok.type == TT.NUM:
                self.text.tag_add("num", start, end)
            elif tok.type in (TT.PLUS, TT.STAR, TT.ASSIGN):
                self.text.tag_add("op", start, end)
            elif tok.type == TT.IDENT and i + 1 < len(tokens) and tokens[i + 1].type == TT.LPAREN:
                self.text.tag_add("call", start, end)

    def _highlight_errors(self, errors: List[CheckerError]) -> None:
        self.text.tag_remove("error_line", "1.0", tk.END)
        self.text.tag_remove("error_token", "1.0", tk.END)
        for err in errors:
            line = max(1, err.line)
            col = max(1, err.col)
            self.text.tag_add("error_line", f"{line}.0", f"{line}.0 lineend+1c")
            start = f"{line}.{col - 1}"
            end = f"{line}.{col - 1} wordend"
            # Ensure at least one character is underlined even on punctuation/EOF.
            if self.text.compare(start, "==", end):
                end = f"{line}.{col}"
            self.text.tag_add("error_token", start, end)

    def _jump_to(self, line: int, col: int) -> None:
        line = max(1, line)
        col = max(1, col)
        pos = f"{line}.{col - 1}"
        self.text.mark_set(tk.INSERT, pos)
        self.text.see(pos)
        self._update_cursor_status()
        self.gutter.redraw()
        self.text.focus_set()

    # ------------------------------------------------------------------
    # Checker execution & inspector population
    # ------------------------------------------------------------------
    def run_check(self) -> None:
        self._live_after_id = None
        source = self.text.get("1.0", "end-1c")
        syntax_only = self.syntax_only_var.get()

        # Tokenize separately so we can still show tokens & highlight syntax
        # up to the point of any syntax/semantic issue.
        tokens: List[Token] = []
        try:
            tokens = tokenize(source)
        except CheckerError:
            tokens = []
        self._last_tokens = tokens
        self._highlight_tokens(tokens)
        self._populate_tokens(tokens)

        program, errors = check_source(source, syntax_only=syntax_only)
        self._last_errors = errors
        self._last_program = program

        self._highlight_errors(errors)
        self._populate_diagnostics(errors, syntax_only)
        self._populate_ast(program)
        self._style_status_indicators()
        self.gutter.redraw()

    def _populate_diagnostics(self, errors: List[CheckerError], syntax_only: bool) -> None:
        for item in self.diag_tree.get_children():
            self.diag_tree.delete(item)

        scope = "syntax only" if syntax_only else "syntax & semantics"
        if not errors:
            self.summary_banner.configure(text=f"✓  VALID ({scope}) — No issues found.")
            self.result_badge_var.set("VALID")
            self._set_readonly_text(
                self.diag_detail,
                f"Result: VALID ({scope})\n\nAll checks passed for the current program.",
            )
            return

        first = errors[0]
        if first.category == LEXICAL:
            badge = "LEXICAL ERROR"
        elif first.category == SYNTAX:
            badge = "INVALID SYNTAX"
        else:
            badge = f"{len(errors)} SEMANTIC ERROR(S)"
        self.result_badge_var.set(badge)
        self.summary_banner.configure(
            text=f"✕  {len(errors)} error(s) detected ({first.category})"
        )

        for idx, err in enumerate(errors):
            self.diag_tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(err.category, f"{err.line}:{err.col}", err.message),
            )

        self.diag_tree.selection_set("0")
        self._set_readonly_text(self.diag_detail, errors[0].format())

    def _populate_ast(self, program: Optional[ast.Program]) -> None:
        for item in self.ast_tree.get_children():
            self.ast_tree.delete(item)
        self._node_positions.clear()

        if program is None:
            self._set_readonly_text(self.text_tree, "(AST unavailable while lexical or syntax errors exist.)")
            return

        self._insert_ast_node("", program, expand=True)
        self._refresh_text_tree()

    def _insert_ast_node(self, parent_id: str, node, expand: bool = True) -> None:
        label, children = _label_children(node)
        line = getattr(node, "line", None)
        col = getattr(node, "col", None)
        pos_str = f"{line}:{col}" if line and col else ""
        iid = self.ast_tree.insert(parent_id, tk.END, text=label, values=(pos_str,), open=expand)
        if line and col:
            self._node_positions[iid] = (line, col)
        for child in children:
            self._insert_ast_node(iid, child, expand=expand)

    def _refresh_text_tree(self) -> None:
        program = getattr(self, "_last_program", None)
        if program is None:
            return
        tree_str = format_tree(program, ascii_only=self.ascii_tree_var.get())
        self._set_readonly_text(self.text_tree, tree_str)

    def _populate_tokens(self, tokens: List[Token]) -> None:
        for item in self.token_table.get_children():
            self.token_table.delete(item)
        for idx, tok in enumerate(tokens, 1):
            lex = "<EOF>" if tok.type == TT.EOF else tok.lexeme
            self.token_table.insert(
                "",
                tk.END,
                iid=str(idx - 1),
                values=(idx, tok.type.name, lex, f"{tok.line}:{tok.col}"),
            )

    def _set_tree_open(self, is_open: bool) -> None:
        def walk(item_id: str) -> None:
            self.ast_tree.item(item_id, open=is_open)
            for child in self.ast_tree.get_children(item_id):
                walk(child)

        for top in self.ast_tree.get_children():
            walk(top)

    def _copy_text_tree(self) -> None:
        content = self.text_tree.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.result_badge_var.set("TREE COPIED")

    @staticmethod
    def _set_readonly_text(widget: tk.Text, content: str) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.configure(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # Inspector click handlers
    # ------------------------------------------------------------------
    def _on_diag_selected(self, _event=None) -> None:
        sel = self.diag_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._last_errors):
            err = self._last_errors[idx]
            self._set_readonly_text(self.diag_detail, err.format())
            self._jump_to(err.line, err.col)

    def _on_ast_node_selected(self, _event=None) -> None:
        sel = self.ast_tree.selection()
        if not sel:
            return
        pos = self._node_positions.get(sel[0])
        if pos:
            self._jump_to(*pos)

    def _on_token_selected(self, _event=None) -> None:
        sel = self.token_table.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._last_tokens):
            tok = self._last_tokens[idx]
            self._jump_to(tok.line, tok.col)

    # ------------------------------------------------------------------
    # File operations
    # ------------------------------------------------------------------
    def _confirm_discard_if_dirty(self) -> bool:
        if not self.dirty:
            return True
        ans = messagebox.askyesnocancel(
            "Unsaved Changes",
            "Save changes to the current file before continuing?",
        )
        if ans is None:
            return False
        if ans:
            return self.save_file()
        return True

    def _update_title_and_file_label(self) -> None:
        name = os.path.basename(self.current_file) if self.current_file else "Untitled"
        star = " *" if self.dirty else ""
        self.root.title(f"{name}{star} — Nested Function Calls Syntax Checker")
        path_display = self.current_file or "Untitled"
        self.file_status_var.set(f"{path_display}{star}")

    def new_file(self) -> None:
        if not self._confirm_discard_if_dirty():
            return
        self.current_file = None
        self.text.delete("1.0", tk.END)
        self.text.edit_modified(False)
        self.dirty = False
        self._update_title_and_file_label()
        self.run_check()

    def open_file(self) -> None:
        if not self._confirm_discard_if_dirty():
            return
        initial_dir = os.path.dirname(self.current_file) if self.current_file else EXAMPLES_DIR
        path = filedialog.askopenfilename(
            title="Open Source File",
            initialdir=initial_dir if os.path.isdir(initial_dir) else None,
            filetypes=[("Source files", "*.src *.c *.txt"), ("All files", "*.*")],
        )
        if path:
            self.load_file(path)

    def load_file_confirm(self, path: str) -> None:
        if self._confirm_discard_if_dirty():
            self.load_file(path)

    def load_file(self, path: str) -> None:
        try:
            with open(path, encoding="utf-8") as fh:
                content = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            messagebox.showerror("Error Reading File", str(exc))
            return

        self.current_file = os.path.abspath(path)
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", content)
        self.text.edit_modified(False)
        self.dirty = False
        self._update_title_and_file_label()

        if self.example_combo is not None:
            base = os.path.basename(path)
            if base in self.example_combo["values"]:
                self.example_combo.set(base)
            else:
                self.example_combo.set("")

        self._jump_to(1, 1)
        self.run_check()

    def _on_example_selected(self, _event=None) -> None:
        if self.example_combo is None:
            return
        name = self.example_combo.get()
        if not name:
            return
        path = os.path.join(EXAMPLES_DIR, name)
        if os.path.isfile(path):
            self.load_file_confirm(path)

    def save_file(self) -> bool:
        if not self.current_file:
            return self.save_file_as()
        try:
            with open(self.current_file, "w", encoding="utf-8") as fh:
                fh.write(self.text.get("1.0", "end-1c"))
        except OSError as exc:
            messagebox.showerror("Error Saving File", str(exc))
            return False
        self.text.edit_modified(False)
        self.dirty = False
        self._update_title_and_file_label()
        return True

    def save_file_as(self) -> bool:
        path = filedialog.asksaveasfilename(
            title="Save Source File",
            defaultextension=".src",
            filetypes=[("Source files", "*.src"), ("All files", "*.*")],
        )
        if not path:
            return False
        self.current_file = os.path.abspath(path)
        return self.save_file()

    def on_close(self) -> None:
        if self._confirm_discard_if_dirty():
            self.root.destroy()


def launch_gui(initial_file: Optional[str] = None) -> int:
    _enable_hidpi()
    root = tk.Tk()
    SyntaxCheckerApp(root, initial_file=initial_file)
    root.mainloop()
    return 0


if __name__ == "__main__":
    arg_file = sys.argv[1] if len(sys.argv) > 1 else None
    sys.exit(launch_gui(arg_file))
