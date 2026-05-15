import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import pandas as pd
import numpy as np
import threading
import os
import sys
import json
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import seaborn as sns

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from api.api import get_summary_data

try:
    plt.style.use('seaborn-v0_8-darkgrid')
except:
    plt.style.use('bmh')


class USDeathDashboardApp:
    def __init__(self, root):
        self.root = root
        self.root.title("US Causes of Death - Analytics Dashboard v2.0")
        self.root.geometry("1400x900")
        self.root.configure(bg='#ecf0f1')

        self.df = None
        self.df_filtered = None
        self.filepath = None
        self.current_figures = {}

        self.setup_styles()
        self.create_ui()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')

        self.colors = {
            'primary':   '#2c3e50',
            'secondary': '#34495e',
            'accent':    '#3498db',
            'success':   '#27ae60',
            'warning':   '#e67e22',
            'danger':    '#c0392b',
            'light':     '#ecf0f1',
            'white':     '#ffffff'
        }

        style.configure('Action.TButton',  font=('Segoe UI', 10, 'bold'), background=self.colors['accent'],  foreground='white')
        style.map('Action.TButton',  background=[('active', '#2980b9')])

        style.configure('Success.TButton', font=('Segoe UI', 10, 'bold'), background=self.colors['success'], foreground='white')
        style.map('Success.TButton', background=[('active', '#2ecc71')])

        style.configure('Danger.TButton',  font=('Segoe UI', 10, 'bold'), background=self.colors['danger'],  foreground='white')
        style.map('Danger.TButton',  background=[('active', '#e74c3c')])

    def create_ui(self):
        header = tk.Frame(self.root, bg=self.colors['primary'], height=70)
        header.pack(fill='x', side='top')
        header.pack_propagate(False)

        tk.Label(
            header, text="US MORTALITY ANALYTICS",
            font=('Segoe UI', 18, 'bold'),
            bg=self.colors['primary'], fg='white'
        ).pack(side='left', padx=20)

        main_container = tk.Frame(self.root, bg=self.colors['light'])
        main_container.pack(fill='both', expand=True, padx=10, pady=10)

        sidebar = tk.Frame(main_container, bg='white', width=320, relief='groove', bd=1)
        sidebar.pack(side='left', fill='y', padx=(0, 10))
        sidebar.pack_propagate(False)

        self.create_sidebar_content(sidebar)

        content_area = tk.Frame(main_container, bg=self.colors['light'])
        content_area.pack(side='left', fill='both', expand=True)

        self.create_dashboard_content(content_area)

        self.status_bar = tk.Label(
            self.root, text="Ready - Load a CSV file to begin",
            bd=1, relief=tk.SUNKEN, anchor=tk.W, font=('Segoe UI', 9)
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def create_sidebar_content(self, parent):
        lf_file = tk.LabelFrame(parent, text="DATA SOURCE", font=('Segoe UI', 9, 'bold'), bg='white', fg=self.colors['secondary'])
        lf_file.pack(fill='x', padx=10, pady=10)

        self.btn_load = ttk.Button(lf_file, text="Load CSV Data", style='Action.TButton', command=self.start_file_load)
        self.btn_load.pack(fill='x', padx=5, pady=5)

        self.lbl_filename = tk.Label(lf_file, text="No file loaded", bg='white', fg='gray', font=('Segoe UI', 8))
        self.lbl_filename.pack(pady=(0, 5))

        lf_filter = tk.LabelFrame(parent, text="FILTERS", font=('Segoe UI', 9, 'bold'), bg='white', fg=self.colors['secondary'])
        lf_filter.pack(fill='both', expand=True, padx=10, pady=10)

        tk.Label(lf_filter, text="Year Range:", bg='white', font=('Segoe UI', 9, 'bold')).pack(anchor='w', padx=5, pady=(5, 0))
        year_frame = tk.Frame(lf_filter, bg='white')
        year_frame.pack(fill='x', padx=5)
        self.spin_year_start = tk.Spinbox(year_frame, width=8)
        self.spin_year_start.pack(side='left')
        tk.Label(year_frame, text="-", bg='white').pack(side='left', padx=5)
        self.spin_year_end = tk.Spinbox(year_frame, width=8)
        self.spin_year_end.pack(side='left')

        tk.Label(lf_filter, text="State:", bg='white', font=('Segoe UI', 9, 'bold')).pack(anchor='w', padx=5, pady=(10, 0))
        self.combo_state = ttk.Combobox(lf_filter, state='readonly')
        self.combo_state.pack(fill='x', padx=5)

        tk.Label(lf_filter, text="Causes (Multi-select):", bg='white', font=('Segoe UI', 9, 'bold')).pack(anchor='w', padx=5, pady=(10, 0))
        frame_list = tk.Frame(lf_filter)
        frame_list.pack(fill='both', expand=True, padx=5, pady=2)

        scrollbar = tk.Scrollbar(frame_list)
        scrollbar.pack(side='right', fill='y')
        self.list_causes = tk.Listbox(frame_list, selectmode='multiple', yscrollcommand=scrollbar.set, height=10)
        self.list_causes.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.list_causes.yview)

        btn_frame = tk.Frame(lf_filter, bg='white')
        btn_frame.pack(fill='x', pady=10, padx=5)
        ttk.Button(btn_frame, text="Apply Filters", style='Success.TButton', command=self.apply_filters).pack(side='left', fill='x', expand=True, padx=(0, 2))
        ttk.Button(btn_frame, text="Reset",         style='Danger.TButton',  command=self.reset_filters).pack(side='left', fill='x', expand=True, padx=(2, 0))

        lf_api = tk.LabelFrame(parent, text="API TOOLS", font=('Segoe UI', 9, 'bold'), bg='white', fg=self.colors['secondary'])
        lf_api.pack(fill='x', padx=10, pady=(0, 5))
        ttk.Button(lf_api, text="Use Summary API", style='Action.TButton', command=self.show_summary_modal).pack(fill='x', padx=5, pady=6)

        ttk.Button(parent, text="Export Filtered Data", command=self.export_data).pack(fill='x', padx=10, pady=10, side='bottom')

    def create_dashboard_content(self, parent):
        self.metrics_frame = tk.Frame(parent, bg=self.colors['light'])
        self.metrics_frame.pack(fill='x', pady=(0, 10))

        self.metric_widgets = {}
        for key, title in [('total', 'Total Deaths'), ('growth', 'YoY Growth'), ('rate', 'Avg Death Rate')]:
            card = tk.Frame(self.metrics_frame, bg='white', padx=15, pady=10, relief='raised')
            card.pack(side='left', fill='x', expand=True, padx=5)
            tk.Label(card, text=title, font=('Segoe UI', 10), fg='gray', bg='white').pack()
            lbl_val = tk.Label(card, text="--", font=('Segoe UI', 16, 'bold'), fg=self.colors['primary'], bg='white')
            lbl_val.pack()
            self.metric_widgets[key] = lbl_val

        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill='both', expand=True)

        self.tabs = {}
        for key, name in [
            ('summary', 'Summary'),
            ('trend',   'Time Trends'),
            ('causes',  'Leading Causes'),
            ('states',  'Geo Analysis'),
            ('scatter', 'Correlation'),
        ]:
            frame = tk.Frame(self.notebook, bg='white')
            self.notebook.add(frame, text=name)
            self.tabs[key] = frame

        self.txt_summary = scrolledtext.ScrolledText(self.tabs['summary'], font=('Consolas', 10))
        self.txt_summary.pack(fill='both', expand=True, padx=10, pady=10)

    def start_file_load(self):
        file_path = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if not file_path:
            return

        self.status_bar.config(text="Loading large dataset... please wait")
        self.btn_load.config(state='disabled')

        threading.Thread(target=self.load_data_thread, args=(file_path,), daemon=True).start()

    def load_data_thread(self, file_path):
        try:
            df = pd.read_csv(file_path)

            cols_required = ['Year', 'Cause Name', 'State', 'Deaths', 'Age-adjusted Death Rate']
            if not all(col in df.columns for col in cols_required):
                raise ValueError(f"CSV must contain columns: {cols_required}")

            df['Year']                    = pd.to_numeric(df['Year'],                    errors='coerce')
            df['Deaths']                  = pd.to_numeric(df['Deaths'],                  errors='coerce')
            df['Age-adjusted Death Rate'] = pd.to_numeric(df['Age-adjusted Death Rate'], errors='coerce')
            df.dropna(subset=['Year', 'Deaths'], inplace=True)

            self.root.after(0, lambda: self.on_load_success(df, file_path))

        except Exception as e:
            self.root.after(0, lambda: self.on_load_error(str(e)))

    def on_load_success(self, df, filepath):
        self.df = df
        self.df_filtered = df.copy()
        self.filepath = filepath
        self.lbl_filename.config(text=os.path.basename(filepath))
        self.btn_load.config(state='normal')
        self.status_bar.config(text="Data loaded successfully")

        years = sorted(self.df['Year'].unique())
        self.spin_year_start.config(from_=min(years), to=max(years))
        self.spin_year_start.delete(0, 'end')
        self.spin_year_start.insert(0, min(years))

        self.spin_year_end.config(from_=min(years), to=max(years))
        self.spin_year_end.delete(0, 'end')
        self.spin_year_end.insert(0, max(years))

        states = ['All'] + sorted(self.df['State'].unique().tolist())
        self.combo_state['values'] = states
        self.combo_state.current(0)

        causes = sorted(self.df['Cause Name'].unique().tolist())
        self.list_causes.delete(0, 'end')
        for c in causes:
            self.list_causes.insert('end', c)

        self.refresh_dashboard()
        messagebox.showinfo("Success", f"Loaded {len(df):,} records.")

    def on_load_error(self, error_msg):
        self.btn_load.config(state='normal')
        self.status_bar.config(text="Error loading file")
        messagebox.showerror("Load Error", error_msg)

    def apply_filters(self):
        if self.df is None:
            return

        try:
            start = int(self.spin_year_start.get())
            end   = int(self.spin_year_end.get())
            temp_df = self.df[(self.df['Year'] >= start) & (self.df['Year'] <= end)]

            state = self.combo_state.get()
            if state != 'All':
                temp_df = temp_df[temp_df['State'] == state]

            indices = self.list_causes.curselection()
            if indices:
                selected = [self.list_causes.get(i) for i in indices]
                temp_df = temp_df[temp_df['Cause Name'].isin(selected)]

            self.df_filtered = temp_df
            self.refresh_dashboard()
            self.status_bar.config(text=f"Filter applied: {len(temp_df):,} records found")

        except Exception as e:
            messagebox.showerror("Filter Error", str(e))

    def reset_filters(self):
        if self.df is None:
            return
        self.df_filtered = self.df.copy()
        self.list_causes.selection_clear(0, 'end')
        self.combo_state.current(0)
        self.refresh_dashboard()

    def export_data(self):
        if self.df_filtered is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if path:
            self.df_filtered.to_csv(path, index=False)
            messagebox.showinfo("Export", "Data exported successfully!")

    def show_summary_modal(self):
        if self.df_filtered is None:
            messagebox.showwarning("No Data", "Please load a CSV file first.")
            return

        data = get_summary_data(self.df_filtered)

        modal = tk.Toplevel(self.root)
        modal.title("Summary API Response")
        modal.geometry("500x560")
        modal.resizable(False, False)
        modal.grab_set()
        modal.configure(bg='white')

        hdr = tk.Frame(modal, bg=self.colors['primary'], height=55)
        hdr.pack(fill='x')
        hdr.pack_propagate(False)
        tk.Label(
            hdr, text="Summary API",
            font=('Segoe UI', 14, 'bold'),
            bg=self.colors['primary'], fg='white'
        ).pack(side='left', padx=15, pady=12)
        tk.Label(
            hdr, text="api.py  |  get_summary_data()",
            font=('Segoe UI', 8),
            bg=self.colors['primary'], fg='#95a5a6'
        ).pack(side='right', padx=15)

        if "error" in data:
            tk.Label(
                modal, text=data["error"],
                fg=self.colors['danger'], font=('Segoe UI', 11), bg='white'
            ).pack(pady=40)
        else:
            cards_frame = tk.Frame(modal, bg='#f0f3f4', padx=15, pady=15)
            cards_frame.pack(fill='x')

            cards = [
                ("Total Deaths",    f"{data['total_deaths']:,}",                          self.colors['danger']),
                ("Records",         f"{data['record_count']:,}",                          self.colors['primary']),
                ("Mean Death Rate", str(data['mean_death_rate']),                         self.colors['warning']),
                ("Min Death Rate",  str(data['min_death_rate']),                          self.colors['success']),
                ("Max Death Rate",  str(data['max_death_rate']),                          self.colors['danger']),
                ("States Covered",  str(data['states_covered']),                          self.colors['accent']),
                ("Causes Covered",  str(data['causes_covered']),                          self.colors['secondary']),
                ("Year Range",      f"{data['year_range'][0]} - {data['year_range'][1]}", self.colors['primary']),
            ]

            for i, (label, value, color) in enumerate(cards):
                row, col = divmod(i, 2)
                card = tk.Frame(cards_frame, bg='white', padx=12, pady=10, relief='groove', bd=1)
                card.grid(row=row, column=col, padx=6, pady=6, sticky='nsew')
                tk.Label(card, text=label, font=('Segoe UI', 8),        fg='gray',  bg='white').pack(anchor='w')
                tk.Label(card, text=value,  font=('Segoe UI', 15, 'bold'), fg=color, bg='white').pack(anchor='w')

            cards_frame.columnconfigure(0, weight=1)
            cards_frame.columnconfigure(1, weight=1)

            tk.Label(
                modal, text="Raw JSON Response",
                font=('Segoe UI', 9, 'bold'),
                bg='white', fg=self.colors['secondary']
            ).pack(anchor='w', padx=18, pady=(12, 2))

            json_box = scrolledtext.ScrolledText(
                modal, height=8, font=('Consolas', 9),
                bg='#2c3e50', fg='#2ecc71',
                insertbackground='white', relief='flat'
            )
            json_box.pack(fill='x', padx=15, pady=(0, 10))
            json_box.insert('1.0', json.dumps(data, indent=2))
            json_box.config(state='disabled')

        ttk.Button(modal, text="Close", command=modal.destroy).pack(pady=(0, 15))

    def refresh_dashboard(self):
        self.update_metrics()
        self.update_summary()
        self.plot_trend()
        self.plot_causes()
        self.plot_states()
        self.plot_scatter()

    def update_metrics(self):
        total = self.df_filtered['Deaths'].sum()
        rate  = self.df_filtered['Age-adjusted Death Rate'].mean()

        years = self.df_filtered.groupby('Year')['Deaths'].sum()
        if len(years) > 1:
            growth = ((years.iloc[-1] - years.iloc[-2]) / years.iloc[-2]) * 100
            growth_str = f"{growth:+.1f}%"
        else:
            growth_str = "N/A"

        self.metric_widgets['total'].config(text=f"{total:,.0f}")
        self.metric_widgets['growth'].config(
            text=growth_str,
            fg='green' if 'N/A' not in growth_str and float(growth_str[:-1]) < 0 else 'red'
        )
        self.metric_widgets['rate'].config(text=f"{rate:.1f}")

    def update_summary(self):
        self.txt_summary.delete('1.0', 'end')
        if self.df_filtered.empty:
            return

        stats      = self.df_filtered.describe().to_string()
        top_causes = self.df_filtered.groupby('Cause Name')['Deaths'].sum().sort_values(ascending=False).head(10)

        report = (
            f"DATA SUMMARY REPORT\n{'='*30}\n\n"
            f"Top 10 Causes of Death (Filtered View):\n{'-'*30}\n{top_causes.to_string()}\n\n"
            f"Statistical Details:\n{'-'*30}\n{stats}"
        )
        self.txt_summary.insert('1.0', report)

    def embed_plot(self, fig, tab_key):
        for widget in self.tabs[tab_key].winfo_children():
            widget.destroy()

        canvas = FigureCanvasTkAgg(fig, master=self.tabs[tab_key])
        canvas.draw()

        toolbar = NavigationToolbar2Tk(canvas, self.tabs[tab_key])
        toolbar.update()

        canvas.get_tk_widget().pack(fill='both', expand=True)

    def plot_trend(self):
        if self.df_filtered.empty:
            return

        top_causes = self.df_filtered.groupby('Cause Name')['Deaths'].sum().nlargest(5).index
        data  = self.df_filtered[self.df_filtered['Cause Name'].isin(top_causes)]
        pivot = data.pivot_table(index='Year', columns='Cause Name', values='Deaths', aggfunc='sum')

        fig = Figure(figsize=(8, 5), dpi=100)
        ax  = fig.add_subplot(111)
        pivot.plot(kind='line', ax=ax, marker='o')
        ax.set_title("Trends of Top 5 Causes (Over Time)")
        ax.set_ylabel("Deaths")
        ax.legend(loc='upper left', bbox_to_anchor=(1, 1), fontsize='small')
        fig.tight_layout()

        self.embed_plot(fig, 'trend')

    def plot_causes(self):
        if self.df_filtered.empty:
            return

        data = self.df_filtered.groupby('Cause Name')['Deaths'].sum().nlargest(10).sort_values()

        fig = Figure(figsize=(8, 5), dpi=100)
        ax  = fig.add_subplot(111)
        data.plot(kind='barh', ax=ax, color='#3498db', width=0.8)
        ax.set_title("Top 10 Leading Causes of Death")
        ax.set_xlabel("Total Deaths")
        fig.tight_layout()

        self.embed_plot(fig, 'causes')

    def plot_states(self):
        if self.df_filtered.empty:
            return

        data = self.df_filtered.groupby('State')['Deaths'].sum().nlargest(15)

        fig = Figure(figsize=(8, 5), dpi=100)
        ax  = fig.add_subplot(111)
        sns.barplot(x=data.values, y=data.index, ax=ax, palette='viridis')
        ax.set_title("Highest Mortality by State")
        fig.tight_layout()

        self.embed_plot(fig, 'states')

    def plot_scatter(self):
        if self.df_filtered.empty:
            return

        agg = self.df_filtered.groupby('Cause Name').agg({'Deaths': 'sum', 'Age-adjusted Death Rate': 'mean'})

        fig = Figure(figsize=(8, 5), dpi=100)
        ax  = fig.add_subplot(111)
        ax.scatter(agg['Deaths'], agg['Age-adjusted Death Rate'], alpha=0.6, edgecolors='w', s=100)
        ax.set_title("Correlation: Total Deaths vs. Adjusted Death Rate")
        ax.set_xlabel("Total Deaths")
        ax.set_ylabel("Age-Adjusted Rate")
        ax.grid(True)
        fig.tight_layout()

        self.embed_plot(fig, 'scatter')


if __name__ == "__main__":
    root = tk.Tk()
    app = USDeathDashboardApp(root)
    root.mainloop()