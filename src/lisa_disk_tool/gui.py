"""Tkinter GUI for Lisa Disk Image Tool."""

from __future__ import annotations

from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .core import (
    LisaDiskError,
    LisaDiskImage,
    LisaFileInfo,
    SourceFile,
    create_image,
    prepare_source_files,
    windows_name,
)


APP_NAME = "Lisa Disk Image Tool"
APP_VERSION = __version__


def resource_path(filename: str) -> Path:
    """Locate a bundled file in source and PyInstaller one-file builds."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / filename


class LisaDiskToolApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("980x650")
        self.minsize(820, 560)
        self.option_add("*Font", ("Segoe UI", 9))

        self.sources: list[SourceFile] = []
        self.source_paths: list[Path] = []
        self.open_image: LisaDiskImage | None = None
        self.open_files: list[LisaFileInfo] = []

        self._configure_style()
        self._build_menu()
        self._build_ui()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 15))
        style.configure("Section.TLabelframe.Label", font=("Segoe UI Semibold", 10))
        style.configure("Treeview", rowheight=24)

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="Open Image...", command=self.browse_open_image)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menu.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="About", command=self.show_about)
        menu.add_cascade(label="Help", menu=help_menu)
        self.config(menu=menu)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(outer, text=APP_NAME, style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            outer,
            text="Create, inspect, and extract Apple Lisa LOS 3.0 400 KB DC42 images.",
        ).pack(anchor=tk.W, pady=(0, 10))

        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        self.create_tab = ttk.Frame(self.notebook, padding=12)
        self.browse_tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(self.create_tab, text="Create Image")
        self.notebook.add(self.browse_tab, text="Browse / Extract")
        self._build_create_tab()
        self._build_browse_tab()

        self.status_var = tk.StringVar(value="Ready")
        ttk.Separator(outer).pack(fill=tk.X, pady=(8, 4))
        ttk.Label(outer, textvariable=self.status_var).pack(anchor=tk.W)

    @staticmethod
    def _path_row(
        parent: ttk.Frame,
        row: int,
        label: str,
        variable: tk.StringVar,
        command,
        button_text: str = "Browse...",
    ) -> None:
        ttk.Label(parent, text=label, width=16).grid(
            row=row, column=0, sticky=tk.W, padx=(0, 6), pady=4
        )
        ttk.Entry(parent, textvariable=variable).grid(
            row=row, column=1, sticky=tk.EW, pady=4
        )
        ttk.Button(parent, text=button_text, command=command).grid(
            row=row, column=2, padx=(6, 0), pady=4
        )

    def _build_create_tab(self) -> None:
        paths = ttk.LabelFrame(
            self.create_tab, text="Image Sources", padding=10, style="Section.TLabelframe"
        )
        paths.pack(fill=tk.X)
        paths.columnconfigure(1, weight=1)

        bundled_template = resource_path("blank_template.dc42")
        self.template_var = tk.StringVar(
            value=str(bundled_template) if bundled_template.exists() else ""
        )
        self.folder_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self._path_row(paths, 0, "Blank template:", self.template_var, self.choose_template)
        self._path_row(paths, 1, "Source folder:", self.folder_var, self.choose_source_folder)
        self._path_row(paths, 2, "Output image:", self.output_var, self.choose_output)

        options = ttk.Frame(self.create_tab)
        options.pack(fill=tk.X, pady=8)
        self.transform_names_var = tk.BooleanVar(value=True)
        self.convert_text_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            options,
            text="Convert '-' in filenames to Lisa '/'",
            variable=self.transform_names_var,
            command=self.refresh_sources,
        ).pack(side=tk.LEFT, padx=(0, 18))
        ttk.Checkbutton(
            options,
            text="Convert .TEXT files to Lisa Workshop format",
            variable=self.convert_text_var,
            command=self.refresh_sources,
        ).pack(side=tk.LEFT)
        ttk.Button(options, text="Clear", command=self.clear_sources).pack(
            side=tk.RIGHT
        )
        ttk.Button(options, text="Remove Selected", command=self.remove_sources).pack(
            side=tk.RIGHT, padx=(0, 6)
        )
        ttk.Button(options, text="Add Files...", command=self.choose_source_files).pack(
            side=tk.RIGHT, padx=(0, 6)
        )

        preview = ttk.LabelFrame(
            self.create_tab, text="Files to Add", padding=8, style="Section.TLabelframe"
        )
        preview.pack(fill=tk.BOTH, expand=True)
        self.source_tree = ttk.Treeview(
            preview,
            columns=("lisa", "host", "original", "stored", "type"),
            show="headings",
            selectmode="browse",
        )
        columns = (
            ("lisa", "Lisa name", 245),
            ("host", "Windows file", 245),
            ("original", "Original", 80),
            ("stored", "On disk", 80),
            ("type", "Type", 70),
        )
        for key, title, width in columns:
            self.source_tree.heading(key, text=title)
            self.source_tree.column(key, width=width, anchor=tk.W)
        source_scroll = ttk.Scrollbar(
            preview, orient=tk.VERTICAL, command=self.source_tree.yview
        )
        self.source_tree.configure(yscrollcommand=source_scroll.set)
        self.source_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        source_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        actions = ttk.Frame(self.create_tab)
        actions.pack(fill=tk.X, pady=(8, 0))
        self.create_summary_var = tk.StringVar(value="No source folder selected.")
        ttk.Label(actions, textvariable=self.create_summary_var).pack(side=tk.LEFT)
        ttk.Button(actions, text="Build DC42 Image", command=self.build_image).pack(
            side=tk.RIGHT
        )

    def _build_browse_tab(self) -> None:
        path_frame = ttk.LabelFrame(
            self.browse_tab, text="Disk Image", padding=10, style="Section.TLabelframe"
        )
        path_frame.pack(fill=tk.X)
        path_frame.columnconfigure(1, weight=1)
        self.image_var = tk.StringVar()
        self._path_row(
            path_frame, 0, "DC42 image:", self.image_var, self.browse_open_image, "Open..."
        )

        info = ttk.Frame(self.browse_tab)
        info.pack(fill=tk.X, pady=8)
        self.image_info_var = tk.StringVar(value="No image opened.")
        ttk.Label(info, textvariable=self.image_info_var).pack(side=tk.LEFT)
        self.show_system_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            info,
            text="Show system files",
            variable=self.show_system_var,
            command=self.refresh_image_list,
        ).pack(side=tk.RIGHT)

        listing = ttk.LabelFrame(
            self.browse_tab, text="Image Files", padding=8, style="Section.TLabelframe"
        )
        listing.pack(fill=tk.BOTH, expand=True)
        self.image_tree = ttk.Treeview(
            listing,
            columns=("id", "name", "size", "type"),
            show="headings",
            selectmode="extended",
        )
        for key, title, width in (
            ("id", "File ID", 70),
            ("name", "Lisa name", 420),
            ("size", "Size", 110),
            ("type", "Type", 90),
        ):
            self.image_tree.heading(key, text=title)
            self.image_tree.column(key, width=width, anchor=tk.W)
        image_scroll = ttk.Scrollbar(
            listing, orient=tk.VERTICAL, command=self.image_tree.yview
        )
        self.image_tree.configure(yscrollcommand=image_scroll.set)
        self.image_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        image_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        buttons = ttk.Frame(self.browse_tab)
        buttons.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(
            buttons, text="Extract Selected...", command=self.extract_selected
        ).pack(side=tk.RIGHT)
        ttk.Button(buttons, text="Extract All...", command=self.extract_all).pack(
            side=tk.RIGHT, padx=(0, 8)
        )

    @staticmethod
    def _human_size(size: int) -> str:
        if size >= 1024:
            return f"{size / 1024:.1f} KB"
        return f"{size} B"

    def choose_template(self) -> None:
        path = filedialog.askopenfilename(
            title="Select blank Lisa DC42 image",
            filetypes=[("DiskCopy 4.2 images", "*.dc42"), ("All files", "*.*")],
        )
        if path:
            self.template_var.set(path)
            if not self.output_var.get():
                source = Path(path)
                self.output_var.set(str(source.with_name(source.stem + "_populated.dc42")))

    def choose_source_folder(self) -> None:
        path = filedialog.askdirectory(title="Select folder to add")
        if path:
            self.folder_var.set(path)
            root = Path(path)
            self.source_paths = [
                item
                for item in sorted(p for p in root.rglob("*") if p.is_file())
                if not any(
                    part.startswith(".") for part in item.relative_to(root).parts
                )
            ]
            self.refresh_sources()

    def choose_source_files(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Select files to add",
            filetypes=[("All files", "*.*")],
        )
        if paths:
            current = {path.resolve() for path in self.source_paths}
            current.update(Path(path).resolve() for path in paths)
            self.source_paths = sorted(current)
            self.folder_var.set(f"{len(self.source_paths)} selected file(s)")
            self.refresh_sources()

    def choose_output(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save Lisa disk image",
            defaultextension=".dc42",
            filetypes=[("DiskCopy 4.2 images", "*.dc42"), ("All files", "*.*")],
        )
        if path:
            self.output_var.set(path)

    def refresh_sources(self) -> None:
        for item in self.source_tree.get_children():
            self.source_tree.delete(item)
        self.sources = []
        if not self.source_paths:
            folder = self.folder_var.get().strip()
            if folder and Path(folder).is_dir():
                root = Path(folder)
                self.source_paths = [
                    item
                    for item in sorted(p for p in root.rglob("*") if p.is_file())
                    if not any(
                        part.startswith(".") for part in item.relative_to(root).parts
                    )
                ]
        if not self.source_paths:
            self.create_summary_var.set("No source files selected.")
            return
        try:
            self.sources = prepare_source_files(
                self.source_paths,
                transform_names=self.transform_names_var.get(),
                convert_text=self.convert_text_var.get(),
            )
            total = 0
            for index, source in enumerate(self.sources):
                total += len(source.stored_data)
                self.source_tree.insert(
                    "",
                    tk.END,
                    iid=str(index),
                    values=(
                        source.lisa_name,
                        source.source_path.name,
                        self._human_size(source.original_size),
                        self._human_size(len(source.stored_data)),
                        "TEXT" if source.is_text else "Binary",
                    ),
                )
            self.create_summary_var.set(
                f"{len(self.sources)} file(s), approximately {self._human_size(total)}"
            )
            self.status_var.set("Source preview updated.")
        except LisaDiskError as exc:
            self.create_summary_var.set(str(exc))
            self.status_var.set("Source preview failed.")

    def remove_sources(self) -> None:
        selection = self.source_tree.selection()
        if not selection:
            return
        remove_paths = {
            self.sources[int(item_id)].source_path.resolve() for item_id in selection
        }
        self.source_paths = [
            path for path in self.source_paths if path.resolve() not in remove_paths
        ]
        self.folder_var.set(f"{len(self.source_paths)} selected file(s)")
        self.refresh_sources()

    def clear_sources(self) -> None:
        self.source_paths = []
        self.sources = []
        self.folder_var.set("")
        for item in self.source_tree.get_children():
            self.source_tree.delete(item)
        self.create_summary_var.set("No source files selected.")
        self.status_var.set("Source list cleared.")

    def build_image(self) -> None:
        template = self.template_var.get().strip()
        output = self.output_var.get().strip()
        if not template or not output or not self.sources:
            messagebox.showwarning(
                APP_NAME,
                "Select a blank template, a source folder, and an output image first.",
            )
            return
        if Path(template).resolve() == Path(output).resolve():
            messagebox.showerror(
                APP_NAME,
                "Output image must be different from the blank template.",
            )
            return
        try:
            self.config(cursor="watch")
            self.update_idletasks()
            result = create_image(
                template,
                self.sources,
                output,
                progress=self.status_var.set,
            )
            self.status_var.set(f"Created {result.name}")
            messagebox.showinfo(
                APP_NAME,
                f"Image created and verified successfully:\n\n{result}",
            )
        except (LisaDiskError, OSError) as exc:
            messagebox.showerror(APP_NAME, str(exc))
            self.status_var.set("Image creation failed.")
        finally:
            self.config(cursor="")

    def browse_open_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Open Lisa DC42 image",
            filetypes=[("DiskCopy 4.2 images", "*.dc42"), ("All files", "*.*")],
        )
        if path:
            self.image_var.set(path)
            self.load_image()
            self.notebook.select(self.browse_tab)

    def load_image(self) -> None:
        path = self.image_var.get().strip()
        if not path:
            return
        try:
            self.open_image = LisaDiskImage.open(path)
            data_ok, tag_ok = self.open_image.checksum_status
            checksum = "OK" if data_ok and tag_ok else "Warning"
            self.image_info_var.set(
                f"Volume: {self.open_image.volume_name}   |   "
                f"Free: {self._human_size(self.open_image.free_bytes)}   |   "
                f"Checksums: {checksum}"
            )
            self.refresh_image_list()
            self.status_var.set(f"Opened {Path(path).name}")
        except (LisaDiskError, OSError) as exc:
            self.open_image = None
            messagebox.showerror(APP_NAME, str(exc))
            self.status_var.set("Could not open image.")

    def refresh_image_list(self) -> None:
        for item in self.image_tree.get_children():
            self.image_tree.delete(item)
        self.open_files = []
        if self.open_image is None:
            return
        try:
            self.open_files = self.open_image.list_files(
                include_system=self.show_system_var.get()
            )
            for index, info in enumerate(self.open_files):
                self.image_tree.insert(
                    "",
                    tk.END,
                    iid=str(index),
                    values=(
                        f"{info.file_id:04X}",
                        info.name,
                        self._human_size(info.size),
                        info.type_name,
                    ),
                )
        except LisaDiskError as exc:
            messagebox.showerror(APP_NAME, str(exc))

    def extract_selected(self) -> None:
        if self.open_image is None:
            return
        selection = self.image_tree.selection()
        if not selection:
            messagebox.showwarning(APP_NAME, "Select one or more files first.")
            return
        destination = filedialog.askdirectory(title="Extract selected files to")
        if not destination:
            return
        try:
            for item_id in selection:
                info = self.open_files[int(item_id)]
                output = Path(destination) / windows_name(info.name)
                self.open_image.extract_file(info, output)
                self.status_var.set(f"Extracted {info.name}")
            messagebox.showinfo(
                APP_NAME, f"Extracted {len(selection)} file(s) successfully."
            )
        except (LisaDiskError, OSError) as exc:
            messagebox.showerror(APP_NAME, str(exc))

    def extract_all(self) -> None:
        if self.open_image is None:
            return
        destination = filedialog.askdirectory(title="Extract all files to")
        if not destination:
            return
        try:
            outputs = self.open_image.extract_all(
                destination,
                include_system=self.show_system_var.get(),
                progress=self.status_var.set,
            )
            messagebox.showinfo(
                APP_NAME, f"Extracted {len(outputs)} file(s) successfully."
            )
        except (LisaDiskError, OSError) as exc:
            messagebox.showerror(APP_NAME, str(exc))

    def show_about(self) -> None:
        messagebox.showinfo(
            f"About {APP_NAME}",
            f"{APP_NAME} {APP_VERSION}\n\n"
            "Creates and reads 400 KB Apple Lisa LOS 3.0 DC42 floppy images.\n"
            "Unofficial community project; not affiliated with Apple Inc.",
        )


def main() -> int:
    try:
        app = LisaDiskToolApp()
        app.mainloop()
        return 0
    except tk.TclError as exc:
        print(f"Could not start the GUI: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
