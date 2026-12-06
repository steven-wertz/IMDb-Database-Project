""""The games database application UI"""

import tkinter as tk
import tkinter.ttk as ttk
import tkinter.font as tkfont
from tkinter import messagebox
import login
import db
from tooltip import Tooltip

PAD=2

class Application(ttk.Frame):
    """Application object for the music database UI."""
    def __init__(self, master=None):
        ttk.Frame.__init__(self,  master)
        self.setup_style()
        self.make_resizable()

        self.login_page = LoginPage(self)
        self.search_page = SearchPage(self)
        self.edit_page = EditPage(self)
        self.season_page = SeasonPage(self)
        #self.episode_page = EpisodePage(self)

        self.genre_retrieval_warning = False
        self.genres = []

        self.show_login()

    def make_resizable(self):
        """Ensure the Application frame and its children can grow/shrink"""
        self.grid(sticky=tk.N+tk.S+tk.E+tk.W)
        top=self.winfo_toplevel()
        top.rowconfigure(0, weight=1, minsize=400)
        top.columnconfigure(0, weight=1, minsize=600)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def setup_style(self):
        """
        Apply the "alt" theme, then find a (hopefully) sans-serif font and set
        it as the default
        """
        s = ttk.Style()
        s.theme_use('alt')
        self.font = None
        preferred = ['Noto Sans', 'DejaVu Sans', 'Arial', 'Geneva', 'Helvetica']
        fams = tkfont.families()
        for f in preferred:
            if f in fams:
                self.font = tkfont.Font(family=f, size=12)
                self.titlefont = tkfont.Font(family=f, size=14, weight='bold')
                break
        if self.font is None:
            # take default font, size it up
            self.font = tkfont.Font(size=12)
            self.titlefont = tkfont.Font(size=14, weight='bold')

        s.configure('.', font=self.font)

    def show_login(self):
        """Start and show the login page"""
        self.login_page.start()

    def show_search(self):
        """Start and show the search page, stop the login page"""
        self.login_page.stop()
        self.search_page.start()

    def show_add(self):
        """Start and show the edit page (for adding), hide the search page"""
        self.search_page.hide()
        self.edit_page.start(is_add=True)

    def show_edit(self):
        """Start and show the edit page (for editing), hide the search page"""
        series_data = self.search_page.get_current_series_data()
        if series_data is None:
            messagebox.showerror('Edit Series Error', 'No series selected.')
            return

        self.search_page.hide()
        self.edit_page.start(is_add=False, series_data=series_data)

    def hide_edit(self, clear):
        """Stop the edit page, unhide the search page"""
        self.edit_page.stop()
        if clear:
            self.search_page.reset()
        self.search_page.show()

    def show_seasons(self):

        series_data = self.search_page.get_current_series_data()

        if series_data is None:
            return

        self.search_page.hide()

        if not self.season_page.start(series_data):
            self.search_page.show()


    def hide_seasons(self):
        """Return to the search page."""

        self.season_page.stop()
        self.search_page.show()

    def hide_add(self):
        """Same as hide_edit()"""
        self.hide_edit()

    def get_genres(self):
        """Get the list of genres"""
        if self.genres is None or len(self.genres) == 0:
            self.genres, error = db.retrieve_genres()
            if error:
                if not self.genre_retrieval_warning:
                    messagebox.showwarning('Warning', 'Could not retrieve genre list.')
                    self.genre_retrieval_warning = True
                self.genres = []

        return self.genres

class LoginPage(ttk.Frame):
    """Implements the login page UI"""
    def __init__(self, master):
        ttk.Frame.__init__(self,  master)
        self.grid(sticky=tk.N+tk.S+tk.E+tk.W)
        self.create_widgets()

    def create_widgets(self):
        """Create all widgets, do not (yet) grid them"""
        self.widgets = WidgetMap()
        wframe = self.widgets.create('wframe', ttk.Frame, self, 0, 0)
        self.widgets.create('title', ttk.Label, wframe, 0, 0, 
                            columnspan=2, pady=4, text='Please Login', font=self.master.titlefont)
        self.widgets.create('ulabel', ttk.Label, wframe, 1, 0, pad=PAD, text='Username:')
        uinput = self.widgets.create('uinput', ttk.Entry, wframe, 1, 1, pad=PAD, width=30)
        self.widgets.create('plabel', ttk.Label, wframe, 2, 0, pad=PAD, text='Password:')
        pinput = self.widgets.create('pinput', ttk.Entry, wframe, 2, 1, pad=PAD, width=30, show='*')
        bframe = self.widgets.create('bframe', ttk.Frame, wframe, 3, 0, columnspan=2)
        self.widgets.create('okbutton', ttk.Button, bframe, 0, 0, pad=PAD,
                            text='Login', command=self.login_action, state=tk.DISABLED)
        self.widgets.create('quitbutton', ttk.Button, bframe, 0, 1, pad=PAD,
                            text='Quit', command=quit)

        uinput.bind('<KeyRelease>', self.key_event)
        pinput.bind('<KeyRelease>', self.key_event)

    def start(self):
        """Render all widgets, including self"""
        self.widgets.render_all()
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.grid(row=0, column=0, sticky=tk.N+tk.E+tk.S+tk.W)
        top = self.winfo_toplevel()
        top.bind('<Return>', self.login_action)
        self.widgets.get('uinput').focus_set()

    def stop(self):
        """Remove the login page"""
        self.grid_forget()
        top = self.winfo_toplevel()
        top.unbind('<Return>')

    def login_action(self, event=None):
        """Request a login to the database"""
        ok, error = login.login(
            self.widgets.get('uinput').get(),
            self.widgets.get('pinput').get(),
            'public' #self.widgets.get('uinput').get()
        )
        if ok:
            self.master.show_search()
        else:
            messagebox.showerror('Login Failed', error)

    def key_event(self, _):
        """Key pressed on an input field; check to see if we should enable/disable login buton"""
        lbutton = self.widgets.get('okbutton')
        if len(self.widgets.get('uinput').get()) > 0 and len(self.widgets.get('pinput').get()) > 0:
            lbutton.config(state=tk.NORMAL)
        else:
            lbutton.config(state=tk.DISABLED)

class SearchPage(ttk.Frame):
    """Implements the search page UI"""
    def __init__(self, master):
        ttk.Frame.__init__(self,  master)
        self.grid(sticky=tk.N+tk.S+tk.E+tk.W)
        self.rowconfigure(0, weight=0)
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self.result_rows = None
        self.genre_retrieval_warning = False
        self.series_text = tk.StringVar()
        self.start_year_text = tk.StringVar()
        self.end_year_text = tk.StringVar()
        self.rating_text = tk.StringVar()
        self.genre_text = tk.StringVar()
        self.create_widgets()

    def create_widgets(self):
        """Create all widgets, do not (yet) grid them"""
        self.widgets = WidgetMap()

        # Search criteria
        upperbox = self.widgets.create('upperbox', ttk.Frame, self, 0, 0, pad=2*PAD,
                                       sticky=tk.N+tk.E+tk.S+tk.W, relief=tk.GROOVE)
        upperbox.columnconfigure(0, weight=1)

        self.widgets.create('stitle', ttk.Label, upperbox, 0, 0, pad=PAD, sticky=tk.W,
                            text='Enter Search Criteria', font=self.master.titlefont)
        sframe = self.widgets.create('sframe', ttk.Frame, upperbox, 1, 0, pad=PAD,
                                     sticky=tk.N+tk.E+tk.S+tk.W)

        self.widgets.create('title_label', ttk.Label, sframe, 1, 0, pad=PAD, sticky=tk.E, text='Series Title:')
        self.widgets.create('title_input', ttk.Entry, sframe, 1, 1, pad=PAD, width=20, textvariable=self.series_text)
        self.widgets.create('syear_label', ttk.Label, sframe, 1, 2, pad=PAD, sticky=tk.E, text='Start Year:')
        self.widgets.create('syear_input', ttk.Entry, sframe, 1, 3, pad=PAD, sticky=tk.W, width=8, textvariable=self.start_year_text)
        self.widgets.create('eyear_label', ttk.Label, sframe, 1, 4, pad=PAD, sticky=tk.E, text='End Year:')
        self.widgets.create('eyear_input', ttk.Entry, sframe, 1, 5, pad=PAD, width=8, sticky=tk.W, textvariable=self.end_year_text)
        self.widgets.create('rating_label', ttk.Label, sframe, 2, 0, pad=PAD, sticky=tk.E, text='Rating >=:')
        self.widgets.create('rating_input', ttk.Entry, sframe, 2, 1, pad=PAD, sticky=tk.W, width=5, textvariable=self.rating_text)
        self.widgets.create('genre_label', ttk.Label, sframe, 2, 4, pad=PAD, sticky=tk.E, text='Genres:')
        self.widgets.create('genre_dropdown', ttk.Combobox, sframe, 2, 5, pad=PAD, sticky=tk.W, width=14, textvariable=self.genre_text)

        sbframe = self.widgets.create('sbframe', ttk.Frame, upperbox, 2, 0, pad=PAD, sticky=tk.W+tk.E)
        self.widgets.create('sbutton', ttk.Button, sbframe, 0, 0, pad=2*PAD, sticky=tk.E,
                            text='Search', command=self.search_action)
        self.widgets.create('spacer2', ttk.Label, sbframe, 0, 1, padx=6, text='')
        # Results
        lowerbox = self.widgets.create('lowerbox', ttk.Frame, self, 1, 0, pad=2*PAD,
                                         sticky=tk.N+tk.E+tk.S+tk.W, relief=tk.GROOVE)
        lowerbox.columnconfigure(0, weight=1)
        lowerbox.rowconfigure(0, weight=0)
        lowerbox.rowconfigure(1, weight=1)
        lowerbox.rowconfigure(2, weight=0)

        self.widgets.create('rtitle', ttk.Label, lowerbox, 0, 0, pad=PAD, sticky=tk.W,
                            text='Results', font=self.master.titlefont)
        rframe = self.widgets.create('rframe', ttk.Frame, lowerbox, 1, 0,
                                     pad=2*PAD, sticky=tk.N+tk.E+tk.S+tk.W)
        rframe.rowconfigure(0, weight=0)
        rframe.rowconfigure(1, weight=1)
        rframe.columnconfigure(0, weight=2)
        rframe.columnconfigure(1, weight=2)
        rframe.columnconfigure(2, weight=1)
        rframe.columnconfigure(3, weight=2)

        # Kludge to handle weird listbox behavior after resize
        rframe.bind('<Configure>', self.resize)

        rscroll = self.widgets.create('rscroll', ttk.Scrollbar, rframe, 1, 6, sticky=tk.N+tk.S)
        rscroll.config(command=self.scroll)

        # Results table labels
        for i, s in enumerate(['title', 'start_year', 'end_year', 'genre', 'rating', 'episodes']):
            self.widgets.create(
                'rtable' + s.lower() + 'label', ttk.Label, rframe, 0, i, sticky=tk.W, text=s
            )


        # Results table. The base tkinter does not have a table widget, so simulate one using
        # listboxes.  This is somewhat fragile - some race conditions seem to occur when
        # resizing - but good enough and worth it to avoid installing additional packages.
        self.listboxes = []
        for i, name in enumerate(['result_title', 'result_start_year', 'result_end_year', 'result_genres', 'result_ratings', 'result_episodes']):
            w = self.widgets.create(
                name, tk.Listbox, rframe, 1, i, sticky=tk.N+tk.S+tk.E+tk.W,
                exportselection=0, takefocus=False
            )
            # Give smaller width to year/number columns, wider to title
            if name in ['result_start_year', 'result_end_year', 'result_ratings', 'result_episodes']:
                w.config(width = 6)
            elif name == 'result_genres':
                w.config(width = 15)
            else:
                w.config(width = 25)

            # I don't know where this virtual event is defined, but it works :(
            w.bind('<<ListboxSelect>>', self.selected)
            self.listboxes.append(w)
        self.listboxes[0].config(yscrollcommand=rscroll.set)

        # Data operations buttons
        bbframe = self.widgets.create('bbframe', ttk.Frame, lowerbox, 2, 0,
                                      sticky=tk.N+tk.S+tk.E+tk.W)
        bbframe.columnconfigure(0, weight=1)
        bbframe.columnconfigure(1, weight=1)
        opframe = self.widgets.create('opframe', ttk.Frame, bbframe, 0, 0, 
                                      sticky=tk.N+tk.S+tk.E+tk.W)

        self.widgets.create('addbutton', ttk.Button, opframe, 0, 0, pad=PAD, sticky=tk.W,
                            text='Add New', command=self.add_action)
        self.widgets.create('editbutton', ttk.Button, opframe, 0, 1, pad=PAD, sticky=tk.W,
                            text='Edit', command=self.edit_action, state=tk.DISABLED)
        self.widgets.create('deletebutton', ttk.Button, opframe, 0, 2, pad=PAD, sticky=tk.W,
                            text='Delete', command=self.delete_action, state=tk.DISABLED)
        #seasonbutton widget
        self.widgets.create('seasonbutton', ttk.Button, opframe, 0, 3, pad=PAD, sticky=tk.W,
                            text='View Seasons', command=self.master.show_seasons)
        self.widgets.create('quitbutton', ttk.Button, bbframe, 0, 1, pad=PAD , sticky=tk.E,
                            text='Quit', command=quit)

    def start(self):
        """Render all widgets, including self"""
        genres = self.master.get_genres()
        self.widgets.get('genre_dropdown').config(values=genres)

        self.widgets.render_all()
        self.set_button_state()
        self.rowconfigure(0, weight=0)
        self.rowconfigure(1, weight=1)
        self.rowconfigure(2, weight=0)
        self.columnconfigure(0, weight=1)
        self.grid(row=0, column=0, sticky=tk.N+tk.E+tk.S+tk.W)
        top = self.winfo_toplevel()
        top.bind('<Return>', self.search_action)

    def reset(self):
        """Clear search criteria and results"""
        self.series_text.set('')
        self.start_year_text.set('')
        self.end_year_text.set('')
        self.rating_text.set('')
        self.genre_text.set('')
        self.set_button_state()

        self.result_rows = None
        self.update_results()

    def show(self):
        """Re-grid the hidden page"""
        self.grid()
        top = self.winfo_toplevel()
        top.bind('<Return>', self.search_action)

    def hide(self):
        """Temporarily hide the page"""
        self.grid_remove()
        top = self.winfo_toplevel()
        top.unbind('<Return>')
    #this was wrong
    def get_current_series_data(self):
        """Return the currently selected series."""

        sel = self.widgets.get('result_title').curselection()

        if len(sel) > 0:
            idx = sel[0]

            series_data = {
                'tconst': self.result_rows[idx][0],
                'title': self.result_rows[idx][1],
                'start_year': self.result_rows[idx][2],
                'end_year': self.result_rows[idx][3],
                'genres': self.result_rows[idx][4],
                'rating': self.result_rows[idx][5],
                'episodes': self.result_rows[idx][6]
            }

            return series_data
        else:
            return None

    def update_results(self):
        """Populate results table"""
        # Clear any previous results
        for w in self.listboxes:
            w.selection_clear(0, tk.END)
            w.delete(0, w.size())

        self.set_button_state()

        if self.result_rows is None:
            return

        # Result set should have title,  (in that order)
        for row in self.result_rows:
            # Change None to show that the show is current
            if row[3] == None:
                row[3] = 'Current'
            for i, w in enumerate(self.listboxes):
                w.insert(tk.END, str(row[i+1]))

    def set_button_state(self):
        """Update buttons based on whether a series is selected."""

        sel = self.widgets.get('result_title').curselection()

        if len(sel) > 0:
            self.widgets.get('editbutton').config(state=tk.NORMAL)
            self.widgets.get('deletebutton').config(state=tk.NORMAL)
            self.widgets.get('seasonbutton').grid()
        else:
            self.widgets.get('editbutton').config(state=tk.DISABLED)
            self.widgets.get('deletebutton').config(state=tk.DISABLED)
            self.widgets.get('seasonbutton').grid_remove()
    def selected(self, event):
        """Propagate row selection to all listboxes."""

        sel = event.widget.curselection()

        if len(sel) > 0:
            idx = sel[0]

            for w in self.listboxes:
                w.selection_clear(0, tk.END)
                w.selection_set(idx)
                w.activate(idx)
        else:
            for w in self.listboxes:
                w.selection_clear(0, tk.END)

        self.set_button_state()

    def resize(self, event):
        """Kludge to deal with weird listbox scrolling on resize"""
        sc = self.widgets.get('rscroll')
        sc.after(100, sc.grid)
        for w in self.listboxes:
            w.after(100, w.grid())

    def scroll(self, *args):
        """Propagate scroll to all list boxes"""
        for w in self.listboxes:
            w.yview(*args)


    """
    TODO: Season specifc ratings not showing, search for genre, add/delete/edit

    Jonathan: Testing above, season comparisons, create a new class that shows different seasons for shows
    i.e. click on a show, press on a button that only appears when a show is highlighted, brings up a new page that shows season information
    performance tuning


    For presentation: pre record video and talk over it
    """
    def search_action(self, event=None):
        """Request search results from the database and populate results"""
        # Create search criteria dictionary
        criteria = {}
        t = self.series_text.get()
        s = self.start_year_text.get()
        e = self.end_year_text.get()
        r = self.rating_text.get()
        g = self.genre_text.get()

        if len(t) > 0:
            criteria['title'] = t

        if len(s) > 0:
            try:
                criteria['start_year'] = int(s)
            except ValueError:
                messagebox.showerror('Invalid Start Year Entry', 'Start Year must be a number!')
                return
        if len(e) > 0:
            try:
                criteria['end_year'] = int(e)
            except ValueError:
                messagebox.showerror('Invalid End Year Entry', 'End Year must be a number!')
                return
        if len(r) > 0:
            try:
                criteria['rating'] = float(r)
            except ValueError:
                messagebox.showerror('Invalid Rating Entry', 'Rating must be a number!')
                return
        if len(g) > 0:
            criteria['genre'] = g


        # Request search
        self.result_rows, error = db.search_series(criteria)
        if error:
            messagebox.showerror('Search Error', error)
            self.result_rows = None

        self.update_results()

    def add_action(self):
        """Open dialog to add a new album"""
        self.master.show_add()

    def edit_action(self):
        """Open dialog to edit an existing album"""
        self.master.show_edit()

    def delete_action(self):
        """Open dialog to confirm deletion of an existing album, and delete the album"""
        series_data = self.get_current_series_data()
        if series_data is None:
            messagebox.showerror('Delete Series Error', 'No series selected.')
            return

        confirmed = messagebox.askyesno(
            'Confirm Delete',
            f'Are you sure you want to delete "{series_data["title"]}"?'
        )
        if not confirmed:
            return

        error = db.delete_series(series_data['tconst'])
        if error is not None:
            messagebox.showerror('Delete Album Error', error)
            return

        self.result_rows = None
        self.update_results()

class EditPage(ttk.Frame):
    """Implements the search page UI"""
    def __init__(self, master):
        ttk.Frame.__init__(self,  master)
        self.grid(sticky=tk.N+tk.S+tk.E+tk.W)
        self.is_add = False
        self.album_id = None
        self.artist_list = []
        self.tconst = tk.StringVar()
        self.title = tk.StringVar()
        self.start_year = tk.StringVar()
        self.end_year = tk.StringVar()
        self.rating = tk.StringVar()
        self.genre_list = []
        #self.search_icon = tk.BitmapImage(file='search.xbm')
        self.create_widgets()

    def create_widgets(self):
        """Create all widgets, do not (yet) grid them"""
        self.widgets = WidgetMap()

        self.title_text = tk.StringVar()

        self.widgets.create('stitle', ttk.Label, self, 0, 0, pad=PAD, sticky=tk.W,
                            textvariable=self.title_text, font=self.master.titlefont)

        lframe = self.widgets.create('lframe', ttk.Frame, self, 1, 0, pad=PAD, sticky=tk.W+tk.N)
        self.widgets.create('tspacer', ttk.Label, lframe, 0, 0, pad=PAD, text='')
        self.widgets.create('tconst_label', ttk.Label, lframe, 1, 0, pad=PAD, sticky=tk.E, text='Tconst:')
        self.widgets.create('enter_tconst', ttk.Entry, lframe, 1, 1, pad=PAD, sticky=tk.W, width=20, textvariable=self.tconst)
        self.widgets.create('etitle_label', ttk.Label, lframe, 2, 0, pad=PAD, sticky=tk.E, text='Title:')
        self.widgets.create('enter_title', ttk.Entry, lframe, 2, 1, pad=PAD, sticky=tk.W, width=20, textvariable=self.title)
        #aframe = self.widgets.create('aframe', ttk.Frame, lframe, 1, 1, width=25, sticky=tk.W)
        #aframe.columnconfigure(0, weight=1)
        #aframe.columnconfigure(1, weight=0)
        #ainput = self.widgets.create('ainput', ttk.Combobox, aframe, 0, 0, pad=PAD, sticky=tk.W+tk.E, textvariable=self.artist)
        #asearchbutton = self.widgets.create('asearchbutton', ttk.Button, aframe, 0, 1, pad=PAD,
        #                   image=self.search_icon, command=self.lookup_artist_action)
        #Tooltip(asearchbutton, text='Populate list with matching artists.')
        self.widgets.create('esyear_label', ttk.Label, lframe, 3, 0, pad=PAD, sticky=tk.E, text='Start Year:')
        tinput = self.widgets.create('enter_syear', ttk.Entry, lframe, 3, 1, pad=PAD, width=5, sticky=tk.W, textvariable=self.start_year)
        self.widgets.create('eeyear_label', ttk.Label, lframe, 4, 0, pad=PAD, sticky=tk.E, text='End Year:')
        self.widgets.create('enter_eyear', ttk.Entry, lframe, 4, 1, pad=PAD, sticky=tk.W, width=5, textvariable=self.end_year)
        self.widgets.create('erating_label', ttk.Label, lframe, 5, 0, pad=PAD, sticky=tk.E, text='Rating')
        self.widgets.create('enter_rating', ttk.Entry, lframe, 5, 1, pad=PAD, sticky=tk.W, width=5, textvariable=self.rating)
        rframe = self.widgets.create('rframe', ttk.Frame, self, 1, 1, pad=PAD, sticky=tk.W+tk.N)
        self.widgets.create('egenre_label', ttk.Label, rframe, 0, 0, pady=PAD, sticky=tk.E+tk.W, text='Select Genres')
        self.widgets.create('enter_genre', tk.Listbox, rframe, 1, 0, pad=PAD, width=10, height=8, selectmode=tk.MULTIPLE)
        bframe = self.widgets.create('bframe', ttk.Frame, self, 2, 0, columnspan=4)
        self.widgets.create('savebutton', ttk.Button, bframe, 0, 0, pad=PAD, text='Save',
                            command=self.save_action, state=tk.DISABLED)
        self.widgets.create('cancelbutton', ttk.Button, bframe, 0, 1, pad=PAD, text='Cancel',
                            command=self.cancel_action)

        tinput.bind('<KeyRelease>', self.key_event)
        #ainput.bind('<KeyRelease>', self.key_event)
        #ainput.bind('<<ComboboxSelected>>', self.key_event)

    def start(self, is_add, series_data=None):
        """Render all widgets, including self"""
        self.is_add = is_add
        if is_add:
            self.title_text.set('Add New Series')
        else:
            self.title_text.set('Edit Series')
            self.widgets.get('savebutton').config(state=tk.NORMAL)

        self.genre_list = self.master.get_genres()
        glist = self.widgets.get('enter_genre')
        for g in self.genre_list:
            glist.insert(tk.END, g)

        self.tconst.set('')
        self.title.set('')
        self.start_year.set('')
        self.end_year.set('')
        self.rating.set('')
        glist.selection_clear(0, tk.END)

        if not is_add:
            self.widgets.get('enter_tconst').config(state="readonly")
            self.tconst.set(series_data['tconst'])
            self.title.set(series_data['title'])
            self.start_year.set(series_data['start_year'])
            self.end_year.set(series_data['end_year'])
            self.rating.set(series_data['rating'])
            selected_genres = series_data['genres'].split(', ')
            glist = self.widgets.get('enter_genre')
            gindexes = [ self.genre_list.index(g) for g in selected_genres ]
            for i in gindexes:
                #print(i, self.genre_list[i]) for debugging only
                glist.selection_set(i)
                glist.activate(i)
        #self.widgets.get('ainput').config(state=tk.NORMAL)
        #self.widgets.get('asearchbutton').config(state=tk.NORMAL)
        """
        if not is_add:
            self.widgets.get('ainput').config(state=tk.DISABLED)
            #self.widgets.get('asearchbutton').config(state=tk.DISABLED)

            self.album_id = album_data['album_id']
            self.artist.set(album_data['artist'])
            self.title.set(album_data['title'])
            self.year.set(album_data['year'])
            # This is a bit fragile, but it saves us requiring another db
            # method to retrieve genres for an album
            selected_genres = album_data['genre'].split(', ')
            glist = self.widgets.get('glist')
            gindexes = [ self.genre_list.index(g) for g in selected_genres ]
            for i in gindexes:
                print(i, self.genre_list[i])
                glist.selection_set(i)
                glist.activate(i)
        """

        self.widgets.render_all()
        self.grid(row=0, column=0)

    def stop(self):
        """Remove the edit page"""
        self.grid_forget()

    def key_event(self, _=None):
        """Edit action occurred on an input field; enable/disable save button as needed"""
        sbutton = self.widgets.get('savebutton')
        if len(self.widgets.get('enter_title').get()) > 0 and len(self.widgets.get('enter_tconst').get()) > 0:
            sbutton.config(state=tk.NORMAL)
        else:
            sbutton.config(state=tk.DISABLED)

    def lookup_artist_action(self):
        """Retrieve artists matching the string typed in, offer to add artist"""
        ainput = self.widgets.get('ainput')
        artist_pattern = ainput.get()
        matching_artists, error = db.search_artists(artist_pattern)
        if error is not None:
            messagebox.showerror('Error Retrieving Artists', error)
        else:
            self.artist_list = [ a[1] for a in matching_artists ]
            ainput.configure(values=self.artist_list)
            if len(self.artist_list) > 0:
                ainput.current(0)
                self.key_event()

    def save_action(self):
        """Save changes to database and return to search screen"""
        if self.is_add:
            self.save_add_action()
        else:
            self.save_edit_action()

    def save_add_action(self):
        """Add album and possibly artist to the database"""
        tconst = self.widgets.get('enter_tconst').get()
        title = self.widgets.get('enter_title').get()
        start_year = self.widgets.get('enter_syear').get()
        end_year = self.widgets.get('enter_eyear').get()
        rating = self.widgets.get('enter_rating').get()
        glist = self.widgets.get('enter_genre')
        genres = [ g for i, g in enumerate(self.genre_list) if i in glist.curselection() ]
        error = db.add_series(tconst, title, start_year, end_year, rating, genres)

        if error is not None:
            messagebox.showerror('Error Saving Album', error)
            return

        # If successful, go back to the search screen
        self.master.hide_edit(clear=True)

    def save_edit_action(self):
        """Update album in database"""
        tconst = self.widgets.get('enter_tconst').get()
        title = self.widgets.get('enter_title').get()
        start_year = self.widgets.get('enter_syear').get()
        end_year = self.widgets.get('enter_eyear').get()
        rating = self.widgets.get('enter_rating').get()
        glist = self.widgets.get('enter_genre')
        genres = [ g for i, g in enumerate(self.genre_list) if i in glist.curselection() ]

        error = db.update_series(tconst, title, start_year, end_year, rating, genres)

        if error is not None:
            messagebox.showerror('Error Saving Album', error)
            return

        # If successful, go back to the search screen
        self.master.hide_edit(clear=True)

    def cancel_action(self):
        """Discard changes and return to search screen"""
        self.master.hide_edit(clear=False)

#Jonathan Code:
class SeasonPage(ttk.Frame):

    def __init__(self, master):
        ttk.Frame.__init__(self, master)

        self.result_rows = None
        self.series_data = None
        self.title_text = tk.StringVar()

        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self.create_widgets()

    def create_widgets(self):

        self.widgets = WidgetMap()

        # Page title
        self.widgets.create(
            'title', ttk.Label, self, 0, 0,
            pad=PAD,
            textvariable=self.title_text,
            font=self.master.titlefont
        )

        # Results frame
        rframe = self.widgets.create(
            'rframe', ttk.Frame, self, 1, 0,
            pad=PAD,
            sticky=tk.NSEW
        )

        rframe.rowconfigure(0, weight=1)
        rframe.columnconfigure(0, weight=1)

        # Season results table
        self.table = self.widgets.create(
            'season_table', ttk.Treeview,
            rframe, 0, 0,
            columns=('season', 'rating', 'episodes'),
            show='headings',
            sticky=tk.NSEW
        )

        self.table.heading('season', text='Season')
        self.table.heading('rating', text='Average Rating')
        self.table.heading('episodes', text='Episodes')

        self.table.column('season', anchor=tk.CENTER)
        self.table.column('rating', anchor=tk.CENTER)
        self.table.column('episodes', anchor=tk.CENTER)

        # Scrollbar
        scrollbar = self.widgets.create(
            'scrollbar', ttk.Scrollbar,
            rframe, 0, 1,
            sticky=tk.NS,
            command=self.table.yview
        )

        self.table.config(yscrollcommand=scrollbar.set)

        # Back button
        self.widgets.create(
            'backbutton', ttk.Button, self, 2, 0,
            pad=PAD,
            text='Back to Search',
            command=self.back_action
        )

    def start(self, series_data):
        """Retrieve season data and display the page."""

        self.series_data = series_data

        self.title_text.set(
            series_data['title'] + ' - Season Comparison'
        )

        self.result_rows, error = db.retrieve_seasons(
            series_data['tconst']
        )

        if error is not None:
            messagebox.showerror('Season Error', error)
            return False

        self.update_results()

        self.widgets.render_all()

        self.grid(
            row=0, column=0,
            sticky=tk.NSEW
        )

        return True

    def update_results(self):
        """Populate the season results table."""

        # Clear previous results
        for item in self.table.get_children():
            self.table.delete(item)

        if self.result_rows is None:
            return

        # Insert new results
        for row in self.result_rows:

            season_number = row[0]
            average_rating = row[1]
            num_episodes = row[2]

            if average_rating is None:
                average_rating = 'N/A'

            self.table.insert(
                '', tk.END,
                values=(
                    season_number,
                    average_rating,
                    num_episodes
                )
            )

    def stop(self):
        """Remove the season page."""

        self.grid_remove()

    def back_action(self):
        """Return to the search page."""

        self.master.hide_seasons()

"""
class EpisodePage(ttk.Frame):

    def __init__(self, master):
        ttk.Frame.__init__(self, master)

        #self.result_rows = None
        #self.series_data = None
        self.title_text = tk.StringVar()
        self.parent_tconst = tk.StringVar()
        self.tconst = tk.StringVar()
        self.episode_num = tk.StringVar()
        self.season_num = tk.StringVar()

        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self.create_widgets()

    def create_widgets(self):
        self.widgets = WidgetMap()


        self.widgets.create('title', ttk.Label, self, 0, 0, pad=PAD, sticky=tk.W,
                            textvariable=self.title_text, font=self.master.titlefont)
        eframe = self.widgets.create('eframe', ttk.Frame, self, 1, 0, pad=PAD, sticky=tk.W+tk.N)
        self.widgets.create('tspacer', ttk.Label, eframe, 0, 0, pad=PAD, text='')
        self.widgets.create('ptconst_label', ttk.Label, eframe, 1, 0, pad=PAD, sticky=tk.E, text='Parent Tconst:')
        self.widgets.create('ptconst', ttk.Label, eframe, 1, 1, pad=PAD, sticky=tk.W, width=20, textvariable=self.parent_tconst)
        self.widgets.create('tconst_label', ttk.Label, eframe, 2, 0, pad=PAD, sticky=tk.E, text='Tconst:')
        self.widgets.create('enter_tconst', ttk.Entry, eframe, 2, 1, pad=PAD, sticky=tk.W, width=20, textvariable=self.tconst)
        self.widgets.create('episodes_label', ttk.Label, eframe, 3, 0, pad=PAD, sticky=tk.E, text='Episode Number:')
        self.widgets.create('enter_episode', ttk.Entry, eframe, 3, 1, pad=PAD, sticky=tk.W, width=20, textvariable=self.episode_num)
        self.widgets.create('seasons_label', ttk.Label, eframe, 4, 0, pad=PAD, sticky=tk.E, text='Season Number:')
        self.widgets.create('enter_season', ttk.Entry, eframe, 4, 1, pad=PAD, sticky=tk.W, width=20, textvariable=self.season_num)

        bframe = self.widgets.create('bframe', ttk.Frame, self, 2, 0, columnspan=4)
        self.widgets.create('savebutton', ttk.Button, bframe, 0, 0, pad=PAD, text='Save',
                            command=self.save_action, state=tk.DISABLED)
        self.widgets.create('cancelbutton', ttk.Button, bframe, 0, 1, pad=PAD, text='Cancel',
                            command=self.cancel_action)
        
    def start(self, series_data):
        self.title_text.set("Add Episodes for " + series_data['title'])
        self.parent_tconst.set(series_data['tconst'])
        self.tconst.set('')
        self.episode_num.set('')
        self.season_num.set('')

        self.widgets.render_all()
        self.grid(row=0, column=0)

    def stop(self):
        self.grid_forget()


    def cancel_action(self):
        self.master.hide_edit(clear=False)

    def save_action(self):
        return None
"""



class WidgetMap():
    """Utility class to manage sets of widgets for a page"""
    def __init__(self):
        self.widgets = {}

    def create(
        self, name, wclass, parent, row, column,      # positional args, common to all
        pad=None, padx=None, pady=None, sticky=None,  # .grid() keyword args (sort of)
        rowspan=None, columnspan=None,                # more .grid() keyword args
        **kwargs                                      # widget constructor keyword args
    ):
        """Create a widget and store its grid settings under the given name"""
        w = {
            'widget': wclass(parent, **kwargs),
            'row': row,
            'column': column
        }
        if pad:
            w['padx'] = pad
            w['pady'] = pad
        else:
            if padx:
                w['padx'] = padx
            if pady:
                w['pady'] = pady
        if sticky:
            w['sticky'] = sticky
        if columnspan:
            w['columnspan'] = columnspan
        if rowspan:
            w['rowspan'] = rowspan
        self.widgets[name] = w
        return w['widget']

    def get(self, name):
        """Return the widget (not the entry) for name"""
        return self.widgets[name]['widget']

    def render_all(self):
        """Invoke the .grid() method with appropriate arguments for every stored widget"""
        for _, entry in self.widgets.items():
            entry['widget'].grid(**{ a: b for a, b in entry.items() if a != 'widget' })


############################
# application startup code #
############################

app = Application()
app.master.title('IMDb Database')
app.mainloop()

