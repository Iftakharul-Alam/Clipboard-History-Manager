"""Clipboard History Manager - opt-in, text-only Tkinter clipboard manager."""
import csv
import json
import re
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

MAX_TEXT_LENGTH = 10000
SENSITIVE = [
    re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----', re.I),
    re.compile(r'\b(?:password|passwd|secret|api[_ -]?key|access[_ -]?token|authorization)\s*[:=]\s*\S+', re.I),
    re.compile(r'\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,})\b'),
]


def is_sensitive(text):
    return any(pattern.search(text) for pattern in SENSITIVE)


class ClipboardManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Clipboard History Manager | Python Automation')
        self.geometry('1080x690')
        self.minsize(820, 550)
        self.configure(bg='#eef3fa')
        self.items = []
        self.next_id = 1
        self.monitoring = False
        self.last_seen = None
        self.ignore_once = None
        self.search = tk.StringVar()
        self.favorites_only = tk.BooleanVar(value=False)
        self.limit = tk.IntVar(value=200)
        self.status = tk.StringVar(value='Monitoring is OFF — press Start to opt in')
        self.count = tk.StringVar(value='0 entries')
        self._build()
        self.after(500, self._poll)
        self.protocol('WM_DELETE_WINDOW', self.destroy)

    def _build(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('Treeview', rowheight=32, font=('Segoe UI', 10), background='white', fieldbackground='white')
        style.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'))
        top = tk.Frame(self, bg='#102746', pady=15, padx=20)
        top.pack(fill='x')
        tk.Label(top, text='▣  Clipboard History Manager', bg='#102746', fg='white', font=('Segoe UI', 19, 'bold')).pack(side='left')
        tk.Label(top, text='LOCAL • TEXT ONLY • OPT-IN', bg='#102746', fg='#b6d5f7', font=('Segoe UI', 9)).pack(side='right')

        toolbar = tk.Frame(self, bg='#eef3fa', padx=15, pady=12)
        toolbar.pack(fill='x')
        self.toggle_btn = ttk.Button(toolbar, text='▶ Start Monitoring', command=self.toggle)
        self.toggle_btn.pack(side='left', padx=(0, 8))
        ttk.Button(toolbar, text='Add Clipboard Now', command=self.capture_now).pack(side='left', padx=4)
        ttk.Button(toolbar, text='Import JSON', command=self.import_json).pack(side='left', padx=4)
        ttk.Button(toolbar, text='Export JSON', command=self.export_json).pack(side='left', padx=4)
        ttk.Button(toolbar, text='Export CSV', command=self.export_csv).pack(side='left', padx=4)
        ttk.Button(toolbar, text='Clear All', command=self.clear_all).pack(side='right')

        filters = tk.Frame(self, bg='#eef3fa', padx=15)
        filters.pack(fill='x')
        ttk.Label(filters, text='Search:').pack(side='left')
        search_box = ttk.Entry(filters, textvariable=self.search, width=45)
        search_box.pack(side='left', padx=8)
        self.search.trace_add('write', lambda *_: self.refresh())
        ttk.Checkbutton(filters, text='Favorites only', variable=self.favorites_only, command=self.refresh).pack(side='left', padx=12)
        ttk.Label(filters, text='Max entries:').pack(side='left')
        ttk.Spinbox(filters, from_=10, to=2000, increment=10, textvariable=self.limit, width=6, command=self.trim).pack(side='left', padx=6)
        ttk.Label(filters, textvariable=self.count).pack(side='right')

        body = tk.PanedWindow(self, orient='horizontal', sashwidth=5, bg='#eef3fa', bd=0)
        body.pack(fill='both', expand=True, padx=15, pady=12)
        left = tk.Frame(body, bg='white')
        right = tk.Frame(body, bg='white')
        body.add(left, minsize=420, stretch='always')
        body.add(right, minsize=290, stretch='always')
        tk.Label(left, text='Clipboard History', bg='white', fg='#102746', font=('Segoe UI', 13, 'bold'), anchor='w', padx=12, pady=10).pack(fill='x')
        frame = tk.Frame(left, bg='white')
        frame.pack(fill='both', expand=True, padx=10)
        self.tree = ttk.Treeview(frame, columns=('favorite', 'time', 'preview'), show='headings', selectmode='browse')
        self.tree.heading('favorite', text='★')
        self.tree.heading('time', text='Captured')
        self.tree.heading('preview', text='Text preview')
        self.tree.column('favorite', width=40, anchor='center', stretch=False)
        self.tree.column('time', width=145, stretch=False)
        self.tree.column('preview', width=350)
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        self.tree.bind('<<TreeviewSelect>>', self.show_selected)
        actions = tk.Frame(left, bg='white', padx=10, pady=10)
        actions.pack(fill='x')
        for label, callback in [('Copy Again', self.copy_selected), ('★ Favorite', self.toggle_favorite), ('Edit', self.edit_selected), ('Delete', self.delete_selected)]:
            ttk.Button(actions, text=label, command=callback).pack(side='left', padx=3)

        tk.Label(right, text='Selected Entry', bg='white', fg='#102746', font=('Segoe UI', 13, 'bold'), anchor='w', padx=12, pady=10).pack(fill='x')
        self.details = tk.StringVar(value='Select a clipboard entry to preview')
        ttk.Label(right, textvariable=self.details, wraplength=320).pack(anchor='w', padx=12, pady=5)
        self.preview = tk.Text(right, wrap='word', font=('Consolas', 10), bg='#f7faff', fg='#1a2d44', relief='flat', padx=12, pady=12)
        self.preview.pack(fill='both', expand=True, padx=12, pady=(5, 12))
        self.preview.configure(state='disabled')
        footer = tk.Frame(self, bg='#102746', padx=14, pady=8)
        footer.pack(fill='x')
        tk.Label(footer, textvariable=self.status, bg='#102746', fg='white', anchor='w').pack(fill='x')

    def clipboard_text(self):
        try:
            value = self.clipboard_get()
            return value if isinstance(value, str) else None
        except tk.TclError:
            return None

    def toggle(self):
        self.monitoring = not self.monitoring
        if self.monitoring:
            # Ignore clipboard contents already present before opting in.
            self.last_seen = self.clipboard_text()
        self.toggle_btn.configure(text='⏸ Pause Monitoring' if self.monitoring else '▶ Start Monitoring')
        self.status.set('Monitoring ON (text only)' if self.monitoring else 'Monitoring paused')

    def _poll(self):
        if self.monitoring:
            current = self.clipboard_text()
            if current is not None and current != self.last_seen:
                self.last_seen = current
                if current == self.ignore_once:
                    self.ignore_once = None
                else:
                    self.add_text(current)
        self.after(500, self._poll)

    def add_text(self, text):
        if not text or not text.strip():
            return
        if len(text) > MAX_TEXT_LENGTH:
            self.status.set('Skipped text longer than 10,000 characters')
            return
        if is_sensitive(text):
            self.status.set('Skipped text matching a sensitive-data pattern')
            return
        if self.items and self.items[0]['text'] == text:
            return
        self.items.insert(0, {'id': self.next_id, 'text': text, 'time': datetime.now().isoformat(timespec='seconds'), 'favorite': False})
        self.next_id += 1
        self.trim()
        self.status.set('Captured a new text entry')

    def trim(self):
        try:
            max_entries = max(10, min(2000, int(self.limit.get())))
        except (ValueError, tk.TclError):
            max_entries = 200
        # Preserve favorites when trimming, when possible.
        while len(self.items) > max_entries:
            index = next((i for i in range(len(self.items) - 1, -1, -1) if not self.items[i]['favorite']), len(self.items) - 1)
            self.items.pop(index)
        self.refresh()

    def refresh(self):
        selected = self.tree.selection()
        selected_id = selected[0] if selected else None
        self.tree.delete(*self.tree.get_children())
        query = self.search.get().casefold()
        for item in sorted(self.items, key=lambda x: (not x['favorite'], -x['id'])):
            if query not in item['text'].casefold() or (self.favorites_only.get() and not item['favorite']):
                continue
            snippet = item['text'].replace('\n', ' ↵ ').replace('\r', '')[:90]
            self.tree.insert('', 'end', iid=str(item['id']), values=('★' if item['favorite'] else '', item['time'].replace('T', ' '), snippet))
        if selected_id and self.tree.exists(selected_id):
            self.tree.selection_set(selected_id)
        self.count.set(f'{len(self.items)} entries')

    def selected(self):
        selection = self.tree.selection()
        if not selection:
            return None
        return next((x for x in self.items if str(x['id']) == selection[0]), None)

    def show_selected(self, *_):
        item = self.selected()
        self.preview.configure(state='normal')
        self.preview.delete('1.0', 'end')
        if item:
            self.preview.insert('1.0', item['text'])
            self.details.set(f"Captured: {item['time']}  |  {len(item['text'])} characters  |  {len(item['text'].split())} words")
        else:
            self.details.set('Select a clipboard entry to preview')
        self.preview.configure(state='disabled')

    def capture_now(self):
        value = self.clipboard_text()
        if value is None:
            messagebox.showinfo('Clipboard', 'No text is available on the clipboard.')
        else:
            self.last_seen = value
            self.add_text(value)

    def copy_selected(self):
        item = self.selected()
        if item:
            self.clipboard_clear()
            self.clipboard_append(item['text'])
            self.update()
            self.last_seen = item['text']
            self.ignore_once = item['text']
            self.status.set('Selected text copied to clipboard')

    def toggle_favorite(self):
        item = self.selected()
        if item:
            item['favorite'] = not item['favorite']
            self.refresh()

    def edit_selected(self):
        item = self.selected()
        if not item:
            return
        new = simpledialog.askstring('Edit snippet', 'Edit selected text (single line):', initialvalue=item['text'], parent=self)
        if new is not None:
            if not new.strip() or len(new) > MAX_TEXT_LENGTH or is_sensitive(new):
                messagebox.showwarning('Invalid snippet', 'Text is empty, too long, or appears sensitive.')
                return
            item['text'] = new
            self.refresh()
            self.show_selected()

    def delete_selected(self):
        item = self.selected()
        if item:
            self.items.remove(item)
            self.refresh()
            self.show_selected()
            self.status.set('Entry deleted')

    def clear_all(self):
        if self.items and messagebox.askyesno('Clear history', 'Remove all clipboard history from memory?'):
            self.items.clear()
            self.refresh()
            self.show_selected()
            self.status.set('History cleared')

    def export_json(self):
        path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('JSON', '*.json')])
        if path:
            try:
                Path(path).write_text(json.dumps(self.items, ensure_ascii=False, indent=2), encoding='utf-8')
                self.status.set(f'Exported JSON to {path}')
            except OSError as exc:
                messagebox.showerror('Export failed', str(exc))

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV', '*.csv')])
        if path:
            try:
                with open(path, 'w', newline='', encoding='utf-8-sig') as stream:
                    writer = csv.DictWriter(stream, fieldnames=['time', 'favorite', 'text'])
                    writer.writeheader()
                    for item in self.items:
                        writer.writerow({key: item[key] for key in ['time', 'favorite', 'text']})
                self.status.set(f'Exported CSV to {path}')
            except OSError as exc:
                messagebox.showerror('Export failed', str(exc))

    def import_json(self):
        path = filedialog.askopenfilename(filetypes=[('JSON', '*.json')])
        if not path:
            return
        try:
            raw = json.loads(Path(path).read_text(encoding='utf-8'))
            if not isinstance(raw, list):
                raise ValueError('Expected a JSON list')
            imported = 0
            for entry in raw[:2000]:
                if not isinstance(entry, dict) or not isinstance(entry.get('text'), str):
                    continue
                value = entry['text']
                if not value.strip() or len(value) > MAX_TEXT_LENGTH or is_sensitive(value):
                    continue
                self.items.insert(0, {'id': self.next_id, 'text': value,
                    'time': str(entry.get('time', datetime.now().isoformat(timespec='seconds')))[:32],
                    'favorite': bool(entry.get('favorite', False))})
                self.next_id += 1
                imported += 1
            self.trim()
            self.status.set(f'Imported {imported} entries')
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror('Import failed', str(exc))


if __name__ == '__main__':
    ClipboardManager().mainloop()
